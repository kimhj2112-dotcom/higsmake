"""🆓 무료 크레딧으로 영상 만들기 — 장면 보드 ⑤ 탭 (makelong 의 「무료 크레딧 앱」과 같은 앱 · 같은 방식).

날마다 무료 크레딧을 주는 영상 앱(구글 Flow · Dreamina · Leonardo)을 앱마다 따로 켜면, 아직 영상이 없는 장면을 그 앱의 하루 무료 몫만큼씩 만든다.
여러 앱을 함께 켜면 한 보드에서 앱을 하나씩 차례로 돌려 하루에 더 많은 장면을 만든다. 힉스필드 크레딧은 쓰지 않는다.
켜짐 · 단가 · 잔액은 PC 마다 다르므로 data/ 에만 둔다 (git 에 안 올라감 → 두 PC 가 같은 보드를 동시에 만들지 않는다).

  python tools/free_apps.py show [<보드 slug>]      앱 · 단가 · 잔액 (+ 오늘 몫)
  python tools/free_apps.py cost dreamina 40        생성 버튼에서 읽은 클립 하나의 값 기록 (다음 계획부터 씀)
  python tools/free_apps.py balance dreamina 80     앱 화면에서 읽은 잔액 기록
"""
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA, read_json, write_json  # noqa: E402

DAILY_FILE = DATA / "free_daily.json"   # {slug: {app: {on, hour, since, last, last_job}}} — 앱마다 따로 켠다 · 서버만 쓴다
APPS_FILE = DATA / "free_apps.json"     # {app: {clip_cost, cost_at, balance, balance_at}} — 에이전트 · 사이트가 쓴다
DEFAULT_HOUR = 9

# 하루 무료 · 단가는 makelong tools/board.py 의 VIDEO_APPS 와 같은 값 (2027-01-01).
# Flow 만 공식 단가가 있고, 나머지는 추정으로 시작해 실제로 쓴 값을 `cost` 로 고친다.
APPS = {
    "flow": {"name": "구글 Flow", "model": "Veo 3.1 Lite", "unit": "크레딧", "daily_free": 50, "clip_cost": 10, "clip_max": 8, "official": True,
             "url": "https://labs.google/fx/tools/flow", "note": "클립 4 · 6 · 8초 · 720p · 공식 도움말의 단가"},
    "dreamina": {"name": "Dreamina", "model": "Dreamina Video 1.0", "unit": "크레딧", "daily_free": 120, "clip_cost": 40, "clip_max": 5,
                 "official": False, "url": "https://dreamina.capcut.com/ai-tool/home",
                 "note": "무료 계정은 Dreamina Video 1.0 만 — Seedance 2.0 · 2.0 Mini 는 구독이 필요해 고르지 않아요 · 클립 값은 추정"},
    "leonardo": {"name": "Leonardo AI", "model": "Auto Video", "unit": "토큰", "daily_free": 150, "clip_cost": 90, "clip_max": 5,
                 "official": False, "url": "https://app.leonardo.ai/", "note": "무료 계정의 영상 모델은 Auto Video (클립당 약 75~90 토큰) · 클립 값은 추정"},
    "muse": {"name": "Muse Video 2", "model": "Muse Video 2", "unit": "크레딧", "daily_free": None, "clip_cost": None, "clip_max": 5,
             "official": False, "url": "https://muse.ai/", "note": "무료 분량이 확인되지 않아 아직 고를 수 없어요"},
}
DEFAULT_APP = "flow"


def now():
    return datetime.now().isoformat(timespec="seconds")


def cfg(app):
    """앱 기본값 + 이 PC 에서 실제로 잰 클립 값."""
    if app not in APPS:
        raise ValueError(f"모르는 앱: {app}")
    c = {**APPS[app], "id": app, "how": "공식" if APPS[app]["official"] else "추정", "ready": bool(APPS[app]["daily_free"])}
    got = read_json(APPS_FILE, {}).get(app, {}).get("clip_cost")
    if c["ready"] and isinstance(got, (int, float)) and got > 0:
        c.update(clip_cost=got, how="잰 값")
    return c


def _record(app, **kw):
    cfg(app)
    d = read_json(APPS_FILE, {})
    d[app] = {**d.get(app, {}), **kw}
    write_json(APPS_FILE, d)


def set_cost(app, v):
    v = float(v)
    if not 0 < v <= 100000:
        raise ValueError("클립 값은 0보다 커야 해요")
    _record(app, clip_cost=int(v) if v == int(v) else v, cost_at=now())


def myfolder_checks():
    """myfolder 대시보드의 「직접 확인」 잔액 파일 — makelong 과 함께 쓴다 (없으면 None)."""
    for d in (os.environ.get("MYFOLDER_DIR"), Path.home() / "github" / "myfolder", Path.home() / "myfolder"):
        if d and (Path(d) / "my-app" / "credit-checks.json").is_file():
            return Path(d) / "my-app" / "credit-checks.json"
    return None


def set_balance(app, v):
    v = int(float(v))
    if v < 0:
        raise ValueError("잔액은 0 이상이어야 해요")
    _record(app, balance=v, balance_at=now())
    f = myfolder_checks()
    if f:
        d = read_json(f, {})
        d[app] = {"value": v, "at": datetime.now().astimezone().isoformat(timespec="seconds")}
        write_json(f, d)


def balances():
    """앱마다 가장 최근에 읽은 잔액 {app: {value, at}}."""
    f = myfolder_checks()
    mine, other, out = read_json(APPS_FILE, {}), read_json(f, {}) if f else {}, {}
    for app in APPS:
        got = []
        if isinstance(mine.get(app, {}).get("balance"), (int, float)):
            got.append({"value": mine[app]["balance"], "at": mine[app].get("balance_at") or ""})
        o = other.get(app)
        if isinstance(o, dict) and isinstance(o.get("value"), (int, float)):
            got.append({"value": o["value"], "at": o.get("at") or ""})
        if got:
            out[app] = max(got, key=lambda r: str(r["at"])[:19])
    return out


def plan(b, app):
    """오늘 몫 — 영상이 없는 장면을 앞에서부터 하루 무료 안에서. 장면마다 클립 하나."""
    c = cfg(app)
    todo = [s["n"] for s in b.get("scenes", []) if not (s.get("video") or {}).get("file")]
    per = int(c["daily_free"] // c["clip_cost"]) if c["ready"] else 0
    pick = todo[:per]
    return {"scenes": pick, "credits": round(len(pick) * (c["clip_cost"] or 0), 2), "todo": len(todo), "total": len(b.get("scenes", [])),
            "days": -(-len(todo) // per) if per else None}


def _norm(d):
    """옛 모양 {on, app, hour, since, last, last_app, last_job} (보드에 앱 하나) → 앱마다 {on, hour, since, last, last_job}."""
    if not isinstance(d, dict):
        return {}
    if "app" in d or "on" in d:
        app = d.get("app") or DEFAULT_APP
        one = {k: d[k] for k in ("on", "hour", "since", "last", "last_job") if k in d}
        if d.get("last_app") and d.get("last_app") != app:
            one.pop("last", None)
        return {app: one} if app in APPS else {}
    return {a: v for a, v in d.items() if a in APPS and isinstance(v, dict)}


def daily(slug=None):
    """{slug: {app: {...}}} — slug 를 주면 그 보드의 {app: {...}}."""
    d = {k: _norm(v) for k, v in read_json(DAILY_FILE, {}).items()}
    return d if slug is None else d.get(slug, {})


def set_daily(slug, app, **kw):
    """서버가 lock 안에서 부른다 — 한 앱의 켜짐 · 시각 · 마지막 실행."""
    cfg(app)
    d = {k: _norm(v) for k, v in read_json(DAILY_FILE, {}).items()}
    b = d.setdefault(slug, {})
    b[app] = {**b.get(app, {}), **kw}
    write_json(DAILY_FILE, d)
    return b[app]


def view(b):
    """사이트 카드용 — 앱마다 단가 · 잔액 · 오늘 몫 · 이 보드에서 켜짐."""
    bal, mine = balances(), daily(b["slug"])
    return {"apps": [{**cfg(a), "balance": bal.get(a), "plan": plan(b, a), "daily": mine.get(a, {})} for a in APPS],
            "default_app": DEFAULT_APP, "default_hour": DEFAULT_HOUR}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show"); p.add_argument("slug", nargs="?")
    for name in ("cost", "balance"):
        p = sub.add_parser(name); p.add_argument("app", choices=list(APPS)); p.add_argument("value", type=float)
    a = ap.parse_args()
    try:
        if a.cmd == "cost":
            set_cost(a.app, a.value)
        elif a.cmd == "balance":
            set_balance(a.app, a.value)
        b = None
        if a.cmd == "show" and a.slug:
            import board
            b = board.load(a.slug)
        bal = balances()
        for k in APPS:
            c = cfg(k)
            line = f"{k:9} {c['name']} · 하루 무료 {c['daily_free']} · 클립당 {c['clip_cost']} {c['unit']} ({c['how']}) · 잔액 {bal.get(k, {}).get('value', '기록 없음')}"
            if b and c["ready"]:
                t = plan(b, k)
                line += f" · 오늘 장면 {t['scenes']} · 남은 {t['todo']}/{t['total']} · 약 {t['days']}일"
            print(line)
    except ValueError as e:
        print(f"오류: {e}")
        sys.exit(2)
