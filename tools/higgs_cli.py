"""힉스필드 공식 CLI(@higgsfield/cli)로 장면 클립 만들기 — ego 브라우저 클릭 대신 명령으로.

  python tools/higgs_cli.py status [--slug S | --model M]  로그인 · 남은 크레딧 · 고른 모델의 클립 비용
  (모델 = short.json 의 variant.model, 예 magi_2:1080p · wan3_0:720p — 사이트에서 고름. 목록: python tools/higgs_models.py show)
  python tools/higgs_cli.py make <slug> --dry-run           무엇을 몇 크레딧에 만들지 계획만 (크레딧 안 씀)
  python tools/higgs_cli.py make <slug>                     클립 없는 장면을 한도 안에서 생성 → clips/sceneN.mp4
  python tools/higgs_cli.py make <slug> --scenes 1,6        지정한 장면만 (이미 클립이 있어도 다시 만듦)
  python tools/higgs_cli.py fetch <slug> --scene 2 --job <job_id>   이미 만든 작업의 결과를 장면에 넣기 (크레딧 안 씀)

설치·로그인 (한 번): npm install -g @higgsfield/cli → higgsfield auth login → higgsfield workspace set <id>
- 크레딧은 웹 요금제와 같은 잔액을 쓴다. 충전·요금제 변경은 하지 않는다.
- 생성 수 = min(--budget 또는 variant.clip_budget − 이미 쓴 횟수, 남은 크레딧 ÷ 클립 비용).
  모자라면 훅(장면 1) → 마지막 장면 → 본문 순서로 만든다.
- 종료 코드: 0 성공(일부 실패 포함) · 2 CLI 없음/로그인 필요 · 3 크레딧·한도 부족으로 하나도 못 만듦
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import clips as cliptool  # noqa: E402
import higgs_models  # noqa: E402
from common import write_json  # noqa: E402

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
DONE_BAD = {"failed", "error", "canceled", "cancelled", "nsfw", "rejected"}


class CliError(Exception):
    pass


def hf(*args, timeout=120):
    exe = shutil.which("higgsfield") or shutil.which("hf")
    if not exe:
        raise CliError("higgsfield CLI 없음 — npm install -g @higgsfield/cli")
    r = subprocess.run([exe, *args], capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        if re.search(r"not authenticated|session expired|auth login", out, re.I):
            raise CliError("힉스필드 CLI 로그인 필요 — higgsfield auth login")
        if "No workspace selected" in out:
            raise CliError("작업 공간 미선택 — higgsfield workspace list → higgsfield workspace set <id>")
        raise CliError(out.strip()[-600:])
    return r.stdout


def hf_json(*args, timeout=120):
    out = hf(*args, "--json", timeout=timeout)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"_raw": out}


def credits():
    d = hf_json("account", "status")
    return float(d.get("credits") or 0), d.get("subscription_plan_type", "")


_model_cache = {}


def job_variant(s):
    """사이트에서 이 편을 시작할 때 고른 variant (data/jobs.json, 버전·시드로 찾음)."""
    v = s.get("variant") or {}
    try:
        jobs = json.loads((Path(__file__).resolve().parent.parent / "data" / "jobs.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    for j in reversed(jobs):
        jv = j.get("variant") or {}
        if j.get("kind", "make") == "make" and jv.get("model") and jv.get("version") == v.get("version") and jv.get("seed") == v.get("seed"):
            return jv
    return {}


def chosen(s):
    """사용자가 사이트에서 고른 모델을 우선 (short.json 이 빠뜨리거나 바꿨어도)."""
    v = s.setdefault("variant", {}) if isinstance(s, dict) else {}
    jv = job_variant(s)
    if jv.get("model") and v.get("model") != jv["model"]:
        if v.get("model"):
            print(f"! short.json 모델 {v['model']} → 사이트에서 고른 {jv['model']} 로 되돌림", file=sys.stderr)
        v["model"], v["model_label"] = jv["model"], jv.get("model_label", jv["model"])
    return v.get("model")


def model_of(s):
    """사이트에서 고른 모델·화질 (예: wan3_0:720p) → (job_type, 기본 인자). 모델이 아예 없을 때만 기본 MAGI-2."""
    oid = chosen(s) or higgs_models.DEFAULT_MODEL
    if oid not in _model_cache:
        try:
            _model_cache[oid] = higgs_models.cli_args(oid)
        except higgs_models.CliError as e:
            raise CliError(str(e))
    return _model_cache[oid]


def model_label(s):
    return (s.get("variant") or {}).get("model_label") or "MAGI-2 · 1080p"


def clip_params(s, sc):
    _, args = model_of(s)
    args = list(args)
    if "--duration" in args:  # 장면 길이 (모델이 길이를 받을 때만)
        args[args.index("--duration") + 1] = str(int(sc.get("clip_seconds") or 5))
    return ["--prompt", cliptool.full_prompt(s, sc), *args]


def cost(s, sc):
    out = hf("generate", "cost", model_of(s)[0], *clip_params(s, sc))
    m = re.search(r"([\d.]+)\s*credits?", out)
    if not m:
        raise CliError(f"비용을 못 읽음: {out.strip()[:200]}")
    return float(m.group(1))


def job_ids(obj):
    """create --json 결과에서 작업 id 찾기 (형식이 바뀌어도 견디게)."""
    if isinstance(obj, dict):
        for k in ("id", "job_id"):
            if isinstance(obj.get(k), str) and UUID.fullmatch(obj[k]):
                return [obj[k]]
        found = []
        for v in obj.values():
            found += job_ids(v)
        return found
    if isinstance(obj, list):
        return [i for v in obj for i in job_ids(v)]
    if isinstance(obj, str):
        return UUID.findall(obj)
    return []


def wait_job(job_id, timeout_s=1500, every=10):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        d = hf_json("generate", "get", job_id)
        st = str(d.get("status", "")).lower()
        if st == "completed" and d.get("result_url"):
            return d
        if st in DONE_BAD:
            raise CliError(f"작업 {job_id} 실패: {st}")
        time.sleep(every)
    raise CliError(f"작업 {job_id} 시간 초과")


def download(url, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=300) as r, open(dst, "wb") as f:
        shutil.copyfileobj(r, f)
    return dst


def has_clip(folder, i):
    return any((folder / "clips" / f"scene{i}{e}").is_file() for e in cliptool.VIDEO_EXT)


def priority(n):
    """훅 → 마지막 → 본문."""
    return [1, n] + list(range(2, n)) if n > 1 else [1]


def cmd_status(a):
    c, plan = credits()
    print(f"로그인 OK · 요금제 {plan} · 남은 크레딧 {c:g}")
    s = {"variant": {"model": a.model}} if a.model else {}
    if a.slug:
        s = cliptool.load(a.slug)[1]
    jt, args = model_of(s)
    out = hf("generate", "cost", jt, "--prompt", "test", *args)
    print(f"{s.get('variant', {}).get('model') or higgs_models.DEFAULT_MODEL} 9:16 소리 끔 클립 1개 = {out.strip()}")


def cmd_fetch(a):
    folder, s = cliptool.load(a.slug)
    d = hf_json("generate", "get", a.job)
    if d.get("status") != "completed" or not d.get("result_url"):
        raise SystemExit(f"아직 완성 안 됨: {d.get('status')}")
    tmp = download(d["result_url"], folder / "_tmp" / f"hf_{a.job}.mp4")
    cliptool.place(folder, s, a.scene, tmp, f"higgsfield:{a.job}")
    s["scenes"][a.scene - 1]["higgs"].update({"model": model_label(s), "job_id": a.job, "via": "cli", "status": "ok"})
    write_json(folder / "short.json", s)
    tmp.unlink(missing_ok=True)


def cmd_make(a):
    folder, s = cliptool.load(a.slug)
    scenes = s["scenes"]
    n = len(scenes)
    v = s.get("variant") or {}
    used = sum(int((sc.get("higgs") or {}).get("attempts", 0)) for sc in scenes)
    budget = a.budget if a.budget is not None else max(0, int(v.get("clip_budget", n)) - used)
    if a.scenes:
        want = [int(x) for x in a.scenes.split(",") if x.strip()]
    else:
        want = [i for i in priority(n) if not has_clip(folder, i)]
    want = [i for i in want if 1 <= i <= n]
    if not want:
        print("만들 장면 없음 (모든 장면에 클립이 있음)")
        return 0
    bal, plan = credits()
    per = cost(s, scenes[want[0] - 1])
    can = min(budget, int(bal // per) if per else budget, len(want))
    plan_scenes = want[:can]
    print(f"요금제 {plan} · 남은 {bal:g} · 클립당 {per:g} · 한도 {budget} → 이번에 {len(plan_scenes)}개: 장면 {plan_scenes}"
          f"{'  (건너뜀: ' + str(want[can:]) + ')' if want[can:] else ''}")
    hb = s.setdefault("higgs_budget", {})
    hb.setdefault("credits_before", bal)
    hb.update({"cost_per_clip": per, "plan": plan, "engine": "higgsfield-cli",
               "settings": f"{model_label(s)} · 9:16 · 소리 끔", "model": model_label(s)})
    if a.dry_run:
        for i in plan_scenes:
            print(f"  장면 {i}: {cliptool.full_prompt(s, scenes[i - 1])[:110]}…")
        return 0
    if not plan_scenes:
        s.setdefault("notes", []).append(f"힉스필드 CLI: 크레딧({bal:g})·한도({budget}) 부족으로 클립을 만들지 않음")
        write_json(folder / "short.json", s)
        return 3
    jobs = {}
    for i in plan_scenes:  # 한꺼번에 걸어 두고 기다린다
        sc = scenes[i - 1]
        try:
            ids = job_ids(hf_json("generate", "create", model_of(s)[0], *clip_params(s, sc)))
            if not ids:
                raise CliError("작업 id 를 못 읽음")
            jobs[i] = ids[0]
            h = sc.setdefault("higgs", {})
            h.update({"model": model_label(s), "via": "cli", "job_id": ids[0], "prompt": cliptool.full_prompt(s, sc),
                      "credits": per, "attempts": int(h.get("attempts", 0)) + 1, "status": "running"})
            print(f"  장면 {i} 생성 시작 · {ids[0]}")
        except CliError as e:
            print(f"  장면 {i} 생성 실패: {e}")
            sc.setdefault("higgs", {}).update({"status": "failed", "error": str(e)[:200]})
    write_json(folder / "short.json", s)
    for i, jid in jobs.items():
        sc = scenes[i - 1]
        try:
            d = wait_job(jid)
            tmp = download(d["result_url"], folder / "_tmp" / f"hf_{jid}.mp4")
            cliptool.place(folder, s, i, tmp, f"higgsfield:{jid}")
            sc["higgs"]["status"] = "ok"
            tmp.unlink(missing_ok=True)
        except (CliError, OSError) as e:
            print(f"  장면 {i} 실패: {e}")
            sc["higgs"].update({"status": "failed", "error": str(e)[:200]})
        write_json(folder / "short.json", s)
    try:
        hb["credits_after"] = credits()[0]
    except CliError:
        pass
    hb["clips_made"] = sum(1 for sc in scenes if (sc.get("higgs") or {}).get("status") == "ok")
    write_json(folder / "short.json", s)
    ok = sum(1 for i in jobs if scenes[i - 1]["higgs"].get("status") == "ok")
    print(f"완료 {ok}/{len(plan_scenes)} · 남은 크레딧 {hb.get('credits_after', '?')}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status"); p.add_argument("--slug"); p.add_argument("--model"); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("make"); p.add_argument("slug"); p.add_argument("--scenes"); p.add_argument("--budget", type=int)
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_make)
    p = sub.add_parser("fetch"); p.add_argument("slug"); p.add_argument("--scene", type=int, required=True)
    p.add_argument("--job", required=True); p.set_defaults(fn=cmd_fetch)
    a = ap.parse_args()
    try:
        sys.exit(a.fn(a) or 0)
    except CliError as e:
        print(f"오류: {e}")
        sys.exit(2)
