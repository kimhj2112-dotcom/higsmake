"""Gemini CLI(@google/gemini-cli)로 제미나이에게 묻기 — ego 브라우저 대신 명령 한 줄로.

  python tools/gemini_cli.py ask --out shorts/<slug>/research/gemini_prompts.md --prompt-file q.txt [--search]
  python tools/gemini_cli.py ask --out a.md --prompt "질문"  [--models auto,flash,flash-lite]
  python tools/gemini_cli.py check                           # 로그인·할당량 빠른 확인 (짧은 질문 하나)

- 읽기 전용(--approval-mode plan)으로, 프로젝트와 상관없는 빈 임시 폴더에서 실행한다 (파일을 고치지 않음).
- 모델은 차례로 시도: 기본(auto) → flash → flash-lite. 할당량 초과(429)·과부하(503)·시간 초과면 다음 모델.
  무료 키의 일일 할당량이 끝났다는 오류가 보이면 Gemini CLI 의 재시도(최대 10번)를 기다리지 않고 바로 끊고,
  --search 일 때는 남은 검색 시도를 건너뛰고 마지막으로 flash-lite 에게 **검색 없이** 한 번 묻는다.
- --search: 웹검색(google_web_search)을 쓰라고 시킨다. 실제로 검색했는지는 결과 머리말에 적는다
  (검색 없이 답했으면 "웹검색 안 됨" — 예시 링크·조회수는 믿지 말고 따로 확인).
- 종료 코드: 0 성공 · 2 Gemini CLI 없음/모든 모델 실패 → 에이전트는 ego 브라우저 제미나이로 넘어간다.
인증은 Gemini CLI 설정을 그대로 쓴다 (지금은 환경변수 GEMINI_API_KEY). 키는 어디에도 적지 않는다.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

DEFAULT_MODELS = ["auto", "flash", "flash-lite"]
SEARCH_HINT = ("\n\n(반드시 google_web_search 도구로 최신 정보를 검색한 뒤 답하고, 링크는 검색 결과에서 실제로 본 것만 써줘. "
               "확인 못 한 조회수는 '확인 못 함'이라고 써줘.)")


DAILY = re.compile(r"exhausted your daily quota|per ?day", re.I)


def kill_tree(p):
    """Windows 에서는 gemini.cmd 아래 node 까지 같이 끈다."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            p.kill()
    except Exception:
        pass


def run(prompt, model, timeout):
    """gemini 한 번 실행. 일일 할당량 소진 문구가 보이면 재시도(최대 10번)를 기다리지 않고 바로 끊는다."""
    exe = shutil.which("gemini")
    if not exe:
        return None, "gemini CLI 없음 (npm install -g @google/gemini-cli)", False
    import gemini_gate as gate
    if not gate.free_key_set():  # 지금 GEMINI_API_KEY 는 결제가 붙어 있어 돈이 든다 → CLI 대신 브라우저 제미나이(무료)로
        return None, "무료 제미나이 키가 아직 없어서 CLI 를 쓰지 않음 (결제 키라 돈이 듦) → 브라우저 제미나이로", False
    args = [exe, "--skip-trust", "--approval-mode", "plan", "-o", "json", "-p", "위 요청에 답해줘."]
    if model and model != "auto":
        args[1:1] = ["-m", model]
    d = tempfile.mkdtemp(prefix="gemini-q-")
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         encoding="utf-8", errors="replace", cwd=d)
    err, chunks, daily = [], [], threading.Event()

    def pump_err():
        for line in p.stderr:
            err.append(line)
            if DAILY.search(line) and not daily.is_set():
                daily.set()
                kill_tree(p)

    def pump_out():
        chunks.append(p.stdout.read())

    ths = [threading.Thread(target=f, daemon=True) for f in (pump_err, pump_out)]
    for th in ths:
        th.start()
    try:
        p.stdin.write(prompt)
        p.stdin.close()
    except OSError:
        pass
    timed_out = False
    try:
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(p)
        p.wait(timeout=15)
    for th in ths:
        th.join(timeout=5)
    shutil.rmtree(d, ignore_errors=True)
    out = "".join(chunks)
    if timed_out and not daily.is_set():
        return None, f"{model}: 시간 초과({timeout}s)", False
    if daily.is_set():
        return None, f"{model}: 무료 일일 할당량 소진(429)", True
    if p.returncode != 0 or not out.strip():
        codes = sorted(set(re.findall(r"status: (\d{3})", "".join(err))))
        why = {"429": "할당량 초과", "503": "서버 과부하"}
        return None, f"{model}: 실패 " + (", ".join(f"{c} {why.get(c, '')}".strip() for c in codes) or "".join(err)[-200:]), False
    try:
        return json.loads(out[out.find("{"):]), None, False
    except json.JSONDecodeError:
        return {"response": out, "stats": {}}, None, False


def ask(prompt, models, search, timeout):
    """models 를 차례로. 일일 할당량이 끝났으면(웹검색도 같은 할당량을 씀) 남은 검색 시도를 건너뛰고
    마지막으로 flash-lite 에게 검색 없이 한 번 묻는다."""
    plan = [(m, search) for m in models]
    if search:
        plan.append(("flash-lite", False))
    errors, skip_search = [], False
    for m, use_search in plan:
        if use_search and skip_search:
            continue
        d, err, daily = run(prompt + (SEARCH_HINT if use_search else ""), m, timeout)
        if d and (d.get("response") or "").strip():
            stats = d.get("stats") or {}
            tools = (stats.get("tools") or {}).get("byName") or {}
            searched = sum(int((v or {}).get("count", 0)) for k, v in tools.items() if "search" in k)
            used = list((stats.get("models") or {}).keys()) or [m]
            return {"text": d["response"].strip(), "model": ", ".join(used), "searched": searched, "errors": errors}
        errors.append(err)
        skip_search = skip_search or daily
        time.sleep(2)
    return {"text": "", "errors": errors}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ask")
    p.add_argument("--out", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--prompt")
    g.add_argument("--prompt-file")
    p.add_argument("--search", action="store_true")
    p.add_argument("--models", default=",".join(DEFAULT_MODELS))
    p.add_argument("--timeout", type=int, default=180, help="모델 하나당 초")
    sub.add_parser("check")
    a = ap.parse_args()

    if a.cmd == "check":
        r = ask("1+1은? 숫자만", DEFAULT_MODELS, False, 90)
        if r["text"]:
            print(f"OK · {r['model']} · 답: {r['text'][:20]}" + (f" · 앞 모델 실패: {r['errors']}" if r["errors"] else ""))
            return 0
        print("실패:", r["errors"])
        return 2

    prompt = a.prompt if a.prompt else Path(a.prompt_file).read_text(encoding="utf-8")
    r = ask(prompt, [m.strip() for m in a.models.split(",") if m.strip()], a.search, a.timeout)
    if not r["text"]:
        print("Gemini CLI 실패 → ego 브라우저 제미나이로 넘어가세요:", r["errors"])
        return 2
    head = [f"<!-- gemini-cli · 모델 {r['model']} · {time.strftime('%Y-%m-%d %H:%M')} -->"]
    if a.search:
        head.append(f"<!-- 웹검색 {'사용 ' + str(r['searched']) + '회' if r['searched'] else '안 됨 — 예시 링크·조회수는 따로 확인할 것'} -->")
    if r["errors"]:
        head.append(f"<!-- 앞 모델 실패: {'; '.join(r['errors'])} -->")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(head) + "\n\n## 질문\n\n" + prompt.strip() + "\n\n## 답 (Gemini CLI)\n\n" + r["text"] + "\n",
                   encoding="utf-8")
    print(f"→ {out} · 모델 {r['model']} · 웹검색 {r['searched'] if a.search else '-'}회")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
