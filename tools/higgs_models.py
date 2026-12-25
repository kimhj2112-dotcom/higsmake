"""힉스필드 영상 모델 · 클립 비용 · 요금제 표 — 사이트가 열릴 때 모델을 고르고 예상 비용을 보여 주는 데 쓴다.

  python tools/higgs_models.py show                     지금 표 (요금제 페이지 값 + CLI 견적)
  python tools/higgs_models.py scan                     CLI 로 남은 크레딧 · 모델별 클립 견적을 다시 잰다 (견적만 — 크레딧 안 씀)
  python tools/higgs_models.py scan --only magi_2,wan3_0
  python tools/higgs_models.py args magi_2:1080p        그 모델·화질로 만들 때의 CLI 인자 (higgs_cli.py 가 씀)

- 기본 표(WEB)는 ego 브라우저로 higgsfield.ai/pricing 에서 확인한 「5초당 크레딧」. CLI 견적이 있으면 그 값이 우선한다.
- 요금제의 "무제한 모델 · 무료 생성"은 higgsfield.ai 웹에서만 — CLI 로 만들면 크레딧이 든다.
- 힉스필드 API 가 느리면 명령 하나에 몇 분씩 걸린다. 사이트는 저장된 표만 읽고, 다시 재기는 뒤에서 돈다.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA, read_json, write_json  # noqa: E402

CATALOG_FILE = DATA / "higgs_models.json"
DEFAULT_MODEL = "magi_2:1080p"
CHECKED = "2026-12-25"

# 요금제 (higgsfield.ai/pricing.md · Claude in Chrome · 2026-12-25 · 미국 기준 US$ · 세금 별도)
# monthly = 월 결제 정가(첫 달 할인은 first), yearly = 연 결제 시 월 환산
PLANS = [
    {"id": "starter", "label": "Starter", "monthly": 19, "yearly": 19, "credits": 270,
     "note": "동시 생성 영상 2 · 일부 모델만 (Seedance 2.0 Fast·Mini 등)"},
    {"id": "plus", "label": "Plus", "monthly": 59, "first": 47, "yearly": 30, "credits": 1200,
     "note": "모든 모델 · 동시 생성 영상 6 · 첫 달 US$47"},
    {"id": "ultra", "label": "Ultra 3000", "monthly": 129, "first": 79, "yearly": 45, "credits": 3000,
     "note": "모든 모델 · 무제한 동시 생성 · 첫 달 US$79"},
    {"id": "ultra6000", "label": "Ultra 6000", "monthly": 250, "first": 150, "yearly": 80, "credits": 6000, "note": ""},
    {"id": "ultra9000", "label": "Ultra 9000", "monthly": 375, "first": 225, "yearly": 115, "credits": 9000, "note": ""},
]
PLANS_NOTE = ("요금제의 무제한 모델·무료 생성은 higgsfield.ai 웹에서 사람이 직접 할 때만 된다 — CLI·MCP 는 크레딧이 들고, "
              "자동화 도구로 무제한을 쓰는 것은 약관상 금지(에이전트 생성은 크레딧으로). 구독 크레딧은 다음 달로 넘어가지 않는다. "
              "이 계정의 lite 는 지금 판매 목록에 없는 예전 요금제다. 충전·요금제 변경은 사이트에서 직접.")

# 글→영상(text-to-video)으로 쓸 수 있는 모델. web = 요금제 페이지의 클립당 크레딧 {화질: 크레딧}, sec = 그 값의 길이(초)
# 화질 키는 CLI 파라미터 값 그대로 (Kling 3.0 은 mode std=720p · pro=1080p)
MODELS = {
    "magi_2": {"label": "MAGI-2", "web": {"1080p": 12.5}, "sec": 5, "note": "지금까지 쓰던 기본 모델"},
    "wan3_0": {"label": "Wan 3.0", "web": {"480p": 3.75, "720p": 7.5, "1080p": 15}, "sec": 5},
    "wan3_0_prime": {"label": "Wan 3.0 Prime", "web": {"480p": 6.25, "720p": 13.75, "1080p": 27.5}, "sec": 5},
    "wan2_7": {"label": "Wan 2.7", "web": {"720p": 7.5, "1080p": 12.5}, "sec": 5},
    "wan2_6": {"label": "Wan 2.6", "web": {"480p": 5, "720p": 7, "1080p": 10}, "sec": 5},
    "kling3_0": {"label": "Kling 3.0", "web": {"std": 7, "pro": 8}, "sec": 5, "q_label": {"std": "720p", "pro": "1080p"}},
    "kling4_0": {"label": "Kling 4.0", "web": {"720p": 12.5, "1080p": 18.75}, "sec": 5},
    "kling_4_0_flash": {"label": "Kling 4.0 Flash", "web": {"720p": 7.5}, "sec": 5},
    "kling2_6": {"label": "Kling 2.6 (소리 없음)", "web": {"": 5}, "sec": 5},
    "seedance_2_5": {"label": "Seedance 2.5", "web": {"720p": 35, "1080p": 80}, "sec": 5},
    "seedance_2_0": {"label": "Seedance 2.0", "web": {"720p": 22, "1080p": 60}, "sec": 5},
    "happy_wan": {"label": "Happy Wan", "web": {"720p": 10, "1080p": 20}, "sec": 5},
    "happy_wan_prime": {"label": "Happy Wan Prime", "web": {"720p": 15, "1080p": 32.5}, "sec": 5},
    "grok_video": {"label": "Grok Video", "web": {"": 7}, "sec": 5},
    "veo3_1": {"label": "Google Veo 3.1", "web": {"720p": 40, "1080p": 40}, "sec": 4},
    "minimax_hailuo": {"label": "Minimax Hailuo 2.3", "web": {"768p": 6, "1080p": 10}, "sec": 6},
}
QUALITY_OK = {"480p", "512p", "720p", "768p", "1080p", "std", "pro"}  # 4K 는 쇼츠에 과해서 뺀다


class CliError(Exception):
    pass


def hf(*args, timeout=240):
    exe = shutil.which("higgsfield") or shutil.which("hf")
    if not exe:
        raise CliError("higgsfield CLI 없음")
    try:
        r = subprocess.run([exe, *args], capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CliError("힉스필드 CLI 응답 없음 (시간 초과)")
    if r.returncode != 0:
        raise CliError(((r.stdout or "") + (r.stderr or "")).strip()[-300:])
    return r.stdout


def option_args(params):
    """모델 정의(params) → 9:16 · 5초 · 소리 끔 CLI 인자 {화질: [args]}. 글만으로 못 만들면 {}."""
    ps = {p["name"]: p for p in params}
    if any(p.get("required") and n != "prompt" for n, p in ps.items()):
        return {}
    base = []
    ar = ps.get("aspect_ratio")
    if ar:
        if ar.get("enum") and "9:16" not in ar["enum"]:
            return {}
        base += ["--aspect_ratio", "9:16"]
    if "duration" in ps:
        opts = [int(x) for x in ps["duration"].get("enum") or [] if str(x).isdigit()]
        base += ["--duration", str(min(opts, key=lambda x: abs(x - 5)) if opts else 5)]
    if "generate_audio" in ps:
        base += ["--generate_audio", "false"]
    if "sound" in ps and "off" in (ps["sound"].get("enum") or ["off"]):
        base += ["--sound", "off"]
    for key in ("resolution", "mode", "quality"):
        if key in ps and ps[key].get("enum"):
            qs = [str(q) for q in ps[key]["enum"] if str(q).lower() in QUALITY_OK]
            if qs:
                return {q: base + [f"--{key}", q] for q in qs}
    return {"": base}


def model_args(job_type):
    return option_args(json.loads(hf("model", "get", job_type, "--json")).get("params") or [])


def probe(job_type):
    """한 모델: CLI 정의를 읽고 화질마다 견적 (크레딧 안 씀)."""
    out = {"job_type": job_type, "options": {}, "checked": datetime.now().isoformat(timespec="seconds")}
    try:
        opts = model_args(job_type)
    except (CliError, json.JSONDecodeError) as e:
        out["error"] = str(e)[:200]
        return out
    if not opts:
        out["error"] = "글만으로 9:16 영상을 만들 수 없음"
    for q, args in opts.items():
        o = {"args": args}
        try:
            txt = hf("generate", "cost", job_type, "--prompt", "cinematic stage, slow dolly in", *args)
            m = re.search(r"([\d.]+)\s*credits?", txt)
            if not m:
                raise CliError(txt.strip()[:120])
            o["credits"] = float(m.group(1))
        except CliError as e:
            o["error"] = str(e)[:160]
        out["options"][q] = o
    return out


def account():
    try:
        d = json.loads(hf("account", "status", "--json"))
        return {"ok": True, "credits": float(d.get("credits") or 0), "plan": d.get("subscription_plan_type", ""),
                "checked": datetime.now().isoformat(timespec="seconds")}
    except (CliError, json.JSONDecodeError) as e:
        return {"ok": False, "error": str(e)[:200], "checked": datetime.now().isoformat(timespec="seconds")}


def scan(only=None, log=print):
    cat = read_json(CATALOG_FILE, {})
    acc = account()
    if acc["ok"] or not cat.get("account", {}).get("ok"):
        cat["account"] = acc
    else:  # 실패하면 마지막으로 성공한 값 유지
        cat["account"]["last_error"] = acc["error"]
    log(f"계정: {cat['account']}")
    names = only or list(MODELS)
    cli = cat.setdefault("cli", {})
    with ThreadPoolExecutor(max_workers=2) as ex:
        for r in ex.map(probe, names):
            if r.get("error") and not r["options"] and r["job_type"] in cli:
                cli[r["job_type"]]["last_error"] = r["error"]  # 실패하면 예전 견적 유지
            else:  # 이번에 못 잰 화질은 예전 견적 유지
                for q, o in r["options"].items():
                    old = cli.get(r["job_type"], {}).get("options", {}).get(q, {})
                    if "credits" not in o and "credits" in old:
                        o["credits"] = old["credits"]
                cli[r["job_type"]] = r
            log(f"  {r['job_type']}: " + (r.get("error") or ", ".join(f"{q or '-'}={o.get('credits', '?')}" for q, o in r["options"].items())))
    cat["scanned"] = datetime.now().isoformat(timespec="seconds")
    write_json(CATALOG_FILE, cat)
    return cat


def options(cat=None):
    """고를 수 있는 (모델·화질) 목록 — CLI 견적 우선, 없으면 요금제 페이지 값. 싼 순."""
    cat = read_json(CATALOG_FILE, {}) if cat is None else cat
    rows = []
    for jt, m in MODELS.items():
        cli = (cat.get("cli") or {}).get(jt, {}).get("options", {})
        # CLI 로 모델 정의를 읽었으면 그 화질 목록이 정답 (웹 표와 이름이 다를 수 있음), 못 읽었으면 웹 표
        usable = any("credits" in o or q in m["web"] for q, o in cli.items())
        for q in sorted(cli if usable else m["web"]):
            c = cli.get(q, {})
            credits, src = (c["credits"], "cli") if "credits" in c else (m["web"].get(q), "web")
            if credits is None:
                continue
            ql = m.get("q_label", {}).get(q, q)
            rows.append({"id": f"{jt}:{q}", "job_type": jt, "quality": q, "label": f"{m['label']}{' · ' + ql if ql else ''}",
                         "credits": credits, "sec": m["sec"], "source": src, "note": m.get("note", "")})
    return sorted(rows, key=lambda r: (r["credits"], r["label"]))


def find(option_id, cat=None):
    return next((r for r in options(cat) if r["id"] == option_id), None)


def cli_args(option_id):
    """생성 때 쓸 CLI 인자. 저장된 견적에 있으면 그것, 없으면 CLI 에서 모델 정의를 읽어 만든다."""
    jt, _, q = option_id.partition(":")
    saved = (read_json(CATALOG_FILE, {}).get("cli") or {}).get(jt, {}).get("options", {}).get(q, {})
    if saved.get("args"):
        return jt, saved["args"]
    opts = model_args(jt)
    if q not in opts:
        raise CliError(f"{jt} 에 화질 {q or '(기본)'} 이 없음 — 가능: {list(opts)}")
    return jt, opts[q]


def summary():
    cat = read_json(CATALOG_FILE, {})
    return {"scanned": cat.get("scanned"), "account": cat.get("account") or {}, "options": options(cat),
            "default": DEFAULT_MODEL, "plans": PLANS, "plans_note": PLANS_NOTE, "checked": CHECKED,
            "settings": "9:16 · 소리 끔 · 클립 1개 기준"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan"); p.add_argument("--only")
    sub.add_parser("show")
    p = sub.add_parser("args"); p.add_argument("option")
    a = ap.parse_args()
    try:
        if a.cmd == "args":
            print(json.dumps(cli_args(a.option), ensure_ascii=False))
            sys.exit(0)
        if a.cmd == "scan":
            scan([x.strip() for x in a.only.split(",")] if a.only else None)
    except CliError as e:
        print(f"오류: {e}")
        sys.exit(2)
    s = summary()
    print(f"계정: {s['account'] or '(아직 안 잼)'}")
    for r in s["options"]:
        print(f"{r['credits']:>7g} 크레딧/{r['sec']}초  {r['label']:<28} {r['id']:<22} ({r['source']})")
