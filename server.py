"""higsmake 로컬 서버 — 힉스필드 영상 쇼츠 제작 작업실.

  python server.py            → http://localhost:8772
  환경변수 HIGSMAKE_HOST=0.0.0.0  → 폰(Tailscale)에서도 접속 (버튼이 에이전트를 실행하므로 신뢰하는 망에서만)

API
  GET  /api/shorts   shorts/index.json
  GET  /api/jobs     작업 목록 (+ Paseo 에이전트 상태)
  GET  /api/health
  POST /api/make     {"topic": "주제 힌트" | null, "force": false, "variant": {"look": "stage_glow", ...} | null}
                     → 생성 버전(주제 형식·영상 룩·자막·음악·목소리·클립 경로)을 뽑아 Paseo로 Claude 쇼츠 제작 에이전트 실행
                       (메타AI 연예 소식 → 제미나이 100만 쇼츠 프롬프트 → Claude 대본·프롬프트 → 힉스필드 magi-2 → AI 음악 → 렌더)
  GET  /api/variants  고를 수 있는 프리셋 + 다음 버전 미리보기 (?look=neon_city&model=wan3_0:720p 처럼 고정 가능)
  GET  /api/higgs     힉스필드 영상 모델·화질별 클립 크레딧 · 남은 크레딧 · 요금제 (data/higgs_models.json)
  POST /api/higgs/scan  CLI 로 남은 크레딧·견적 다시 재기 (뒤에서 · 크레딧 안 씀)
  POST /api/render   {"slug": "..."}                                → 이 PC에서 render.py 다시 실행 (대본·클립 고친 뒤)
  POST /api/sheet    {"slug": "..."}                                → 힉스필드 프롬프트표 higgs_prompts.md 다시 만들기
  PUT  /api/clip?slug=...&scene=N&name=a.mp4  (본문 = 영상)          → 손으로 만든 힉스필드 클립을 clips/sceneN 으로
  GET  /api/settings  플랫폼별 내 업로드 주소
  POST /api/settings  {"upload_urls": {"youtube": "https://studio.youtube.com/channel/.../videos/upload", ...}}
  POST /api/upload   {"slug": "...", "platforms": ["youtube", ...], "privacy": "private"}
                     → Paseo로 업로드 에이전트 실행 (ego 브라우저, 로그인된 계정)

믹스 스튜디오 (studio.html · 힉스필드 AI 실사 + HyperFrames 모션그래픽 · 숏폼/롱폼 · prompts/make_mix.md)
  GET  /api/mix/options   스타일 59개 · 목소리 · 음악 · 크레딧 모드 · 템플릿 항목
  GET  /api/mixes         mixes/index.json      GET /api/mix?slug=   mix.json
  GET  /api/makelong/cast makelong 의 AI 강사 보관함 + 영상별 사진 강사   GET /api/makelong/img?src=cast&set=&id=[&kind=anim] | src=presenter&slug=&pose=
  POST /api/mix/upload?batch=&name=   (본문 = 파일, 헤더 X-Higsmake-Upload: 1)  템플릿·참고 자료·강사 사진
  POST /api/mix/make      폼 값 → Paseo 로 믹스 제작 에이전트
  POST /api/mix/assemble  {"slug"}   이 PC 에서 다시 합치기 + 캡컷 묶음
  POST /api/mix/capcut    {"slug"}   ego 브라우저로 캡컷 웹 편집기에 묶음 올리기 (prompts/capcut_mix.md)

장면 보드 (board.html · 장면 글 → 장면표 → 화면 고치기 → 힉스필드 밑그림 → Nano Banana 3 이미지 → 영상(기본 Muse Video 2) · tools/board.py)
  GET  /api/boards           boards/index.json        GET /api/board?slug=   board.json      GET /api/board/options  영상 모델 등
  POST /api/board/new        {"text", "seconds", "aspect", "title", "style"}   → 장면 수에 맞춘 장면표 (시간·화면·소리·카메라)
  POST /api/board/save       {"slug", "scenes": [{"n", "visual", ...}], "video_model", "stage"}
  POST /api/board/refine     {"slug"}                      Claude 가 장면표를 다듬음 (Paseo · 크레딧 안 씀)
  POST /api/board/blockout   {"slug"}                      이 PC 에서 덩어리 참고 그림 (무료)
  POST /api/board/animatic   {"slug", "draft"}             이 PC 에서 덩어리 모션 animatic.mp4 (무료)
  POST /api/board/final      {"slug", "model", "credit_cap", "confirm": true}  밑그림 → 장면 이미지 → 영상 → 이어 붙이기를 한 번에 (크레딧)
  POST /api/board/sketch     {"slug", "credit_cap", "confirm": true}   힉스필드 밑그림 도구로 장면별 덩어리 밑그림 (크레딧)
  POST /api/board/image      {"slug", "credit_cap", "confirm": true}   Nano Banana 3 로 실제 장면 이미지 (크레딧)
  POST /api/board/video      {"slug", "model", "credit_cap", "confirm": true}  고른 모델로 장면 영상 (크레딧)
  POST /api/board/free       {"slug", "app", "on", "hour", "now"?, "confirm"}  🆓 앱마다 날마다 무료 크레딧으로 장면 영상 (힉스필드 안 씀 · tools/free_apps.py)
  POST /api/board/free-cost  {"slug", "app", "value"}     클립 하나의 값 고치기        GET /api/board/free?slug=   앱 · 오늘 몫 · 켜짐
  POST /api/board/join       {"slug"}                      장면 영상 이어 붙이기 → final.mp4
  PUT  /api/board/file?slug=&stage=sketch|image|video&scene=N&name=  (본문 = 파일)  손으로 만든 결과 넣기

샷리스트 (board.html ⓪ 탭 · 대본 전에 인물 얼굴·정면·뒷면 / 배경 / 소품 참고 샷 · tools/shotlist.py)
  GET  /api/shotlists        shotlists/index.json     GET /api/shotlist?slug=   shotlist.json   GET /api/shotlist/options  종류·기본 샷
  POST /api/shotlist/new     {"title", "story", "style"}
  POST /api/shotlist/add     {"slug", "kind": "character|place|prop"}   👤 · 🏞 · 🧸 버튼 — 기본 샷 붙은 항목 하나
  POST /api/shotlist/save    {"slug", "rev", "title", "story", "style", "items": [...]}   (rev 가 다르면 409)
  POST /api/shotlist/fill    {"slug"}                      Claude 가 이야기에서 인물·배경·소품을 채움 (Paseo · 크레딧 안 씀)
  PUT  /api/shotlist/file?slug=&item=c1&shot=face&name=   (본문 = 그림)  참고 그림 넣기
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "tools"))
from common import INDEX_FILE, JOBS_FILE, ROOT, SHORTS, read_json, write_json  # noqa: E402
import variant as variants  # noqa: E402
import clips as cliptool  # noqa: E402
import higgs_models  # noqa: E402
import mix_api  # noqa: E402
import board as boardtool  # noqa: E402
import free_apps  # noqa: E402
import shotlist as shottool  # noqa: E402

_scan = {"running": False, "log": []}


def start_scan():
    """힉스필드 남은 크레딧 · 모델별 견적을 뒤에서 다시 잰다 (CLI 가 느려 몇 분 걸림 · 크레딧 안 씀)."""
    with lock:
        if _scan["running"]:
            return False
        _scan.update(running=True, log=[], started=datetime.now().isoformat(timespec="seconds"))

    def work():
        try:
            higgs_models.scan(log=lambda m: _scan["log"].append(m))
        except Exception as e:  # noqa: BLE001
            _scan["log"].append(f"실패: {e}")
        finally:
            _scan["running"] = False

    threading.Thread(target=work, daemon=True).start()
    return True

MAX_CLIP = 500 * 1024 * 1024

HOST = os.environ.get("HIGSMAKE_HOST", "127.0.0.1")
PORT = int(os.environ.get("HIGSMAKE_PORT", "8772"))
PROVIDER = os.environ.get("HIGSMAKE_PROVIDER", "claude")
# 기본 "auto" = 결제가 아니면 묻지 않고 끝까지 (사용자 지시 2026-12-01). 매번 허가를 받으려면 HIGSMAKE_MODE=default
MODE = os.environ.get("HIGSMAKE_MODE", "auto")
if MODE == "default":
    MODE = ""
PROMPTS = ROOT / "prompts"


# 에이전트가 쓸 브라우저 — 윈도우 노트북은 ego 브라우저, 리눅스 PC는 Claude in Chrome.
# 환경변수 AGENT_BROWSER=ego|chrome 으로 바꿀 수 있다.
AGENT_BROWSER = os.environ.get("AGENT_BROWSER") or ("ego" if os.name == "nt" else "chrome")


def pick_browser(text):
    """프롬프트의 <!--ego-->…<!--/ego--> · <!--chrome-->…<!--/chrome--> 중 이 PC 쪽만 남긴다."""
    drop = "chrome" if AGENT_BROWSER == "ego" else "ego"
    text = re.sub(rf"<!--{drop}-->\n.*?<!--/{drop}-->\n", "", text, flags=re.S)
    return re.sub(rf"<!--/?{AGENT_BROWSER}-->\n", "", text)
PLATFORMS = {"youtube", "tiktok", "instagram", "facebook"}
ACTIVE = {"queued", "topic", "scripting", "visuals", "voice", "rendering", "reviewing", "uploading"}
MIX_SLUG_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+$")
SLUG_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+$")
SETTINGS_FILE = ROOT / "data" / "settings.json"
# 업로드 주소는 그 플랫폼 도메인만 받는다 (에이전트가 영상을 올리는 곳이므로)
PLATFORM_HOSTS = {
    "youtube": ("youtube.com", "youtu.be"),
    "tiktok": ("tiktok.com",),
    "instagram": ("instagram.com",),
    "facebook": ("facebook.com", "fb.com"),
}
lock = threading.Lock()


def check_upload_url(platform, url):
    from urllib.parse import urlparse
    u = urlparse(url.strip())
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host:
        return "https:// 로 시작하는 주소를 넣어 주세요"
    if not any(host == h or host.endswith("." + h) for h in PLATFORM_HOSTS[platform]):
        return f"{platform} 주소가 아니에요 ({host})"
    return None


def get_settings():
    return {"upload_urls": read_json(SETTINGS_FILE, {}).get("upload_urls", {})}


def paseo_cmd():
    """Windows에서는 paseo.cmd 대신 node로 직접 실행 (한글 인자 깨짐 방지)."""
    if os.name == "nt":
        js = Path(os.environ.get("APPDATA", "")) / "npm" / "node_modules" / "@getpaseo" / "cli" / "bin" / "paseo"
        node = shutil.which("node")
        if js.is_file() and node:
            return [node, "--disable-warning=DEP0040", str(js)]
    exe = shutil.which("paseo")
    if not exe:
        raise RuntimeError("paseo CLI를 찾지 못했습니다 (npm install -g @getpaseo/cli)")
    return [exe]


def run_paseo(args, timeout=60):
    r = subprocess.run(paseo_cmd() + args, capture_output=True, timeout=timeout,
                       encoding="utf-8", errors="replace", cwd=str(ROOT))
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:800])
    return r.stdout


_agent_cache = {"t": 0, "data": {}}


def agent_statuses():
    if time.time() - _agent_cache["t"] < 5:
        return _agent_cache["data"]
    data = {}
    try:
        out = run_paseo(["ls", "-a", "--json", "--label", "app=higsmake"], timeout=20)
        for a in json.loads(out or "[]"):
            data[a["id"]] = a.get("status")
            data[a.get("shortId", "")] = a.get("status")
    except Exception as e:  # paseo 데몬이 꺼져 있어도 사이트는 돈다
        data["_error"] = str(e)
    _agent_cache.update(t=time.time(), data=data)
    return data


def jobs_view():
    jobs = read_json(JOBS_FILE, [])
    st = agent_statuses()
    for j in jobs:
        if j.get("agent_id"):
            j["agent_status"] = st.get(j["agent_id"], "unknown")
            if j.get("status") in ACTIVE and j["agent_status"] not in ("running", "initializing", "unknown"):
                j["stale"] = True
    return sorted(jobs, key=lambda j: j.get("created", ""), reverse=True)


def new_job_id():
    return datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]


def launch(kind, prompt_file, replace, title, extra=None, force=False, before=None):
    with lock:
        jobs = read_json(JOBS_FILE, [])
        st = agent_statuses()
        running = [j for j in jobs if j.get("kind", "make") == kind and j.get("status") in ACTIVE
                   and st.get(j.get("agent_id", ""), "running") == "running"]
        if running and not force:
            return 409, {"error": "이미 진행 중인 작업이 있습니다", "job": running[-1]}
        job_id = new_job_id()
        if before:  # 작업 id 가 정해진 뒤 입력 파일을 옮기고, 지시서에 넣을 값을 더 받는다
            replace = {**replace, **(before(job_id) or {})}
        prompt = pick_browser((PROMPTS / prompt_file).read_text(encoding="utf-8")).replace("{{JOB_ID}}", job_id)
        for k, v in replace.items():
            prompt = prompt.replace("{{" + k + "}}", v)
        job = {"id": job_id, "kind": kind, "status": "queued", "created": datetime.now().isoformat(timespec="seconds"),
               **(extra or {})}
        try:
            out = run_paseo([
                "run", "--no-wait", "--json", "--provider", PROVIDER,
                *(["--mode", MODE] if MODE else []),
                "--title", f"{title} · {job_id[:13]}",
                "--label", "app=higsmake", "--label", f"job={job_id}", "--label", f"kind={kind}",
                "--cwd", str(ROOT), prompt,
            ], timeout=90)
            info = json.loads(out[out.find("{"):]) if "{" in out else {}
            job["agent_id"] = info.get("agentId") or info.get("id") or ""
            job["mode"] = MODE or "default"
        except Exception as e:
            job["status"] = "failed"
            job["log"] = [f"Paseo 실행 실패: {e}"]
        jobs.append(job)
        write_json(JOBS_FILE, jobs)
        _agent_cache["t"] = 0
        return (201 if job["status"] != "failed" else 502), job


def set_job(job_id, **kw):
    with lock:
        jobs = read_json(JOBS_FILE, [])
        for j in jobs:
            if j["id"] == job_id:
                log = kw.pop("log", None)
                j.update(kw)
                if log:
                    j.setdefault("log", []).append(log)
                j["updated"] = datetime.now().isoformat(timespec="seconds")
        write_json(JOBS_FILE, jobs)


def local_render(slug):
    """에이전트 없이 이 PC에서 바로 다시 렌더 (대본·장면을 고친 뒤)."""
    job_id = new_job_id()
    with lock:
        jobs = read_json(JOBS_FILE, [])
        jobs.append({"id": job_id, "kind": "render", "status": "rendering", "slug": slug, "topic": slug,
                     "created": datetime.now().isoformat(timespec="seconds")})
        write_json(JOBS_FILE, jobs)

    def work():
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "render.py"), slug], capture_output=True,
                           encoding="utf-8", errors="replace", cwd=str(ROOT))
        if r.returncode == 0:
            subprocess.run([sys.executable, str(ROOT / "tools" / "build_index.py")], cwd=str(ROOT))
            set_job(job_id, status="done", log="다시 렌더 완료")
        else:
            set_job(job_id, status="failed", log=(r.stderr or r.stdout)[-600:])

    threading.Thread(target=work, daemon=True).start()
    return {"id": job_id, "status": "rendering", "slug": slug}


def mix_assemble(slug):
    """에이전트 없이 이 PC에서 다시 합치기 + 캡컷 묶음 (대본·클립·motion 을 고친 뒤)."""
    job_id = new_job_id()
    with lock:
        jobs = read_json(JOBS_FILE, [])
        jobs.append({"id": job_id, "kind": "mix-render", "status": "rendering", "slug": slug, "topic": slug,
                     "created": datetime.now().isoformat(timespec="seconds")})
        write_json(JOBS_FILE, jobs)

    def work():
        mix = str(ROOT / "tools" / "mix.py")
        for cmd in ("assemble", "pack"):
            r = subprocess.run([sys.executable, mix, cmd, slug], capture_output=True, encoding="utf-8", errors="replace", cwd=str(ROOT))
            if r.returncode != 0:
                return set_job(job_id, status="failed", log=f"{cmd}: " + (r.stderr or r.stdout)[-600:])
        set_job(job_id, status="done", log="다시 합치기 · 캡컷 묶음 완료")

    threading.Thread(target=work, daemon=True).start()
    return {"id": job_id, "status": "rendering", "slug": slug}


def mix_options():
    import variant as V
    return {"styles": read_json(ROOT / "assets" / "mix_styles.json", {"groups": []}),
            "voices": {k: v["label"] for k, v in V.VOICES.items()},
            "musics": {k: v["label"] for k, v in V.MUSICS.items()},
            "credit_modes": mix_api.CREDIT_MODES, "mode_clips": mix_api.MODE_CLIPS,
            "template_aspects": mix_api.TEMPLATE_ASPECTS, "uses": mix_api.USES,
            "upload_ext": {k: sorted(v) for k, v in mix_api.FILE_EXT.items()}}


def mix_make(b):
    import variant as V
    styles = mix_api.styles_index()
    req, err = mix_api.check_request(b, V.VOICES, V.MUSICS, styles)
    if err:
        return 400, {"error": err}
    st = styles.get(req["style_id"])
    labels = {"style": f"#{st['n']} {st['name']} (`{st['id']}`) — {st['look']}" if st else "",
              "voice": V.VOICES[req["voice"]]["label"], "music": V.MUSICS[req["music_preset"]]["label"]}

    def before(job_id):
        mix_api.move_inputs(job_id, req)
        return {"REQUEST": mix_api.request_block(req, labels)}

    title = req["topic"] or req["script"][:30].replace("\n", " ")
    return launch("mix", "make_mix.md", {"DATE": datetime.now().strftime("%Y-%m-%d")},
                  f"higsmake 믹스 · {'숏폼' if req['format'] == 'short' else '롱폼'} · {title}",
                  {"topic": title, "format": req["format"], "style": req["style_id"] or "auto",
                   "credit_mode": req["credit_mode"], "clip_budget": req["clip_budget"]},
                  bool(b.get("force")), before=before)


def mix_capcut(slug):
    m = mix_api.mix_get(slug)
    files = mix_api.pack_files(slug)
    if not files:
        return 400, {"error": "캡컷 묶음이 아직 없어요 — 먼저 「다시 합치기」(또는 제작이 끝날 때까지 기다리기)"}
    return launch("capcut", "capcut_mix.md",
                  {"SLUG": slug, "TITLE": (m.get("title") or slug).replace("`", ""), "ASPECT": m.get("aspect", "9:16"),
                   "PACK_DIR": str((ROOT / "mixes" / slug / "capcut").resolve()).replace("\\", "/"),
                   "FILES": "\n".join(f"   - `{f}`" for f in files)},
                  f"higsmake 캡컷 · {slug}", {"slug": slug, "topic": m.get("title") or slug}, force=True)


# ── 장면 보드 ─────────────────────────────────────────
BOARD_STEPS = {  # 단계: (지시서, 작업 종류, 제목)
    "refine": ("board_table.md", "board-refine", "장면표 다듬기"),
    "sketch": ("board_sketch.md", "board-sketch", "밑그림"),
    "image": ("board_image.md", "board-image", "장면 이미지"),
    "video": ("board_video.md", "board-video", "장면 영상"),
    "final": ("board_final.md", "board-final", "최종 영상(한 번에)"),
}
MAX_BOARD_FILE = 500 * 1024 * 1024


def board_options():
    return {"video_models": boardtool.VIDEO_MODELS, "default_video_model": boardtool.DEFAULT_VIDEO_MODEL,
            "image_model": boardtool.IMAGE_MODEL, "aspects": list(boardtool.ASPECTS), "stages": boardtool.STAGES}


def board_launch(step, b):
    """힉스필드 단계는 사이트에서 크레딧 한도를 정하고 「크레딧 사용」에 체크해야만 실행 (충전·요금제 변경은 지시서가 막는다)."""
    slug = b.get("slug") or ""
    bd = boardtool.load(slug)
    prompt_file, kind, label = BOARD_STEPS[step]
    rep = {"SLUG": slug, "TITLE": (bd.get("title") or slug).replace("`", ""), "ASPECT": bd.get("aspect", "9:16"),
           "BOARD_DIR": str(boardtool.path_of(slug).resolve()).replace("\\", "/"),
           "TABLE": boardtool.table_md(bd), "IMAGE_MODEL": boardtool.IMAGE_MODEL, "SHOTLIST": shotlist_brief(bd)}
    extra = {"slug": slug, "topic": bd.get("title") or slug, "board_step": step}
    if step in ("video", "final") and not b.get("force") and video_busy(slug, ("board-free",)):
        return 409, {"error": "🆓 무료 크레딧 작업이 이 보드의 영상을 만드는 중이에요"}
    if step != "refine":
        if b.get("confirm") is not True:
            return 400, {"error": "힉스필드 크레딧이 드는 단계예요 — 크레딧 한도를 정하고 「크레딧 사용」에 체크해 주세요"}
        try:
            cap = float(b.get("credit_cap"))
        except (TypeError, ValueError):
            cap = -1
        if not 0 < cap <= 2000:
            return 400, {"error": "크레딧 한도는 1~2000 사이 숫자로 적어 주세요"}
        rep["CREDIT_CAP"] = f"{cap:g}"
        extra["credit_cap"] = cap
        if step == "final" and not any(s.get("blockout") for s in bd["scenes"]):
            return 400, {"error": "먼저 ③ 탭에서 무료 덩어리 모션(또는 참고 그림)을 만들어 주세요"}
        need = {"image": "sketch", "video": "image"}.get(step)
        if need and not any((s.get(need) or {}).get("file") or (need == "sketch" and s.get("blockout")) for s in bd["scenes"]):
            return 400, {"error": f"먼저 앞 단계({ {'sketch': '밑그림', 'image': '장면 이미지'}[need] })를 만들어 주세요"}
    if step in ("video", "final"):
        mid = b.get("model") or bd.get("video_model") or boardtool.DEFAULT_VIDEO_MODEL
        m = next((x for x in boardtool.VIDEO_MODELS if x["id"] == mid), None)
        if not m:
            return 400, {"error": f"모르는 영상 모델: {mid}"}
        boardtool.update(slug, {"video_model": mid})
        rep.update(VIDEO_MODEL=m["label"], VIDEO_MODEL_ID=mid, MIN_SEC=str(m["min"]), MAX_SEC=str(m["max"]),
                   SOUND="이 모델은 소리까지 만든다 — 프롬프트에 장면의 「소리」 칸을 넣는다" if m["sound"]
                   else "이 모델은 소리를 만들지 않는다 — 소리 칸은 나중에 편집에서 넣으므로 프롬프트에서 뺀다")
        extra["model"] = mid
    stage_now = {"sketch": "sketch", "image": "image", "video": "video", "final": "sketch"}.get(step)
    if stage_now:
        boardtool.update(slug, {"stage": stage_now})
    return launch(kind, prompt_file, rep, f"higsmake 보드 {label} · {bd.get('title', slug)[:30]}", extra, force=bool(b.get("force")))


# ── 🆓 날마다 무료 크레딧으로 영상 만들기 (⑤ 탭 · tools/free_apps.py) ──────
def video_busy(slug, kinds):
    return [j for j in jobs_view() if j.get("slug") == slug and j.get("kind") in kinds and j.get("status") in ACTIVE and not j.get("stale")]


def job_failed(job_id):
    """오늘 몫이 실패했거나 에이전트가 멈췄으면 같은 날 다시 할 수 있다."""
    j = next((x for x in jobs_view() if x["id"] == job_id), None)
    return j is None or j.get("status") == "failed" or bool(j.get("stale"))


def free_set(b):
    """앱 하나를 켜고 끈다 — 켜면 오늘 몫을 바로 시작하고, 내일부터는 free_tick 이 그 앱의 시각에 이어서 한다.
    처음 켤 때는 「무료 크레딧 사용을 허락합니다」 체크(confirm)가 있어야 한다 (구매 · 충전 · 구독은 지시서가 막는다)."""
    slug = b["slug"]
    try:
        c = free_apps.cfg(b.get("app") or free_apps.DEFAULT_APP)
    except ValueError as e:
        return 400, {"error": str(e)}
    app = c["id"]
    if b.get("on") is not True:
        with lock:
            free_apps.set_daily(slug, app, on=False)
        return 200, {"note": f"{c['name']} 자동 제작을 껐어요"}
    if not c["ready"]:
        return 400, {"error": f"{c['name']} — {c['note']}"}
    try:
        hour = int(b.get("hour", free_apps.DEFAULT_HOUR))
    except (TypeError, ValueError):
        hour = -1
    if not 0 <= hour <= 23:
        return 400, {"error": "시작 시각은 0~23시"}
    if not any(s.get("blockout") for s in boardtool.load(slug)["scenes"]):
        return 400, {"error": "먼저 ③ 탭에서 무료 덩어리 모션(또는 참고 그림)을 만들어 주세요"}
    with lock:
        old = free_apps.daily(slug).get(app, {})
        if not old.get("on") and b.get("confirm") is not True:
            return 400, {"error": f"「{c['name']} 무료 크레딧 사용을 허락합니다」에 체크해 주세요"}
        free_apps.set_daily(slug, app, on=True, hour=hour, since=old.get("since") if old.get("on") else free_apps.now())
    if old.get("on") and not b.get("now"):  # 이미 켜져 있음 → 시작 시각만 바꿈
        return 200, {"note": f"{c['name']} 시작 시각을 {hour}시로 바꿨어요"}
    code, r = free_run(slug, app)
    if code == 201:
        return 200, {"job": r}
    return (200 if code == 409 else code), {"note": r.get("error"), **({"error": r.get("error") or (r.get("log") or ["시작하지 못했어요"])[-1]} if code != 409 else {})}


_free_lock = threading.Lock()


def free_run(slug, app):
    """앱 하나의 오늘 몫을 띄운다. 오늘 했거나, 그 앱의 무료 몫을 다른 보드가 썼거나, 이 보드의 영상 작업이 돌고 있으면 409.
    한 보드에 여러 앱을 켜 두면 하나씩 차례로 — 앞 앱이 끝나면 다음 확인(1분)에 남은 장면으로 이어 간다."""
    with _free_lock:
        bd = boardtool.load(slug)
        c, p = free_apps.cfg(app), free_apps.plan(bd, app)
        if not p["todo"]:
            with lock:
                for a, v in free_apps.daily(slug).items():
                    if v.get("on"):
                        free_apps.set_daily(slug, a, on=False)
            return 409, {"error": "모든 장면에 영상이 있어요 — 자동 제작을 껐어요"}
        if not p["scenes"]:
            return 409, {"error": f"한 장면 값({c['clip_cost']})이 하루 무료({c['daily_free']})보다 커서 만들 수 없어요"}
        today = datetime.now().strftime("%Y-%m-%d")
        for other, apps in free_apps.daily().items():  # 앱의 하루 무료는 계정에 하나 — 보드끼리 나눠 쓰지 않는다
            o = apps.get(app, {})
            if o.get("last") == today and not job_failed(o.get("last_job")):
                return 409, {"error": f"오늘 {c['name']} 몫은 이미 시작했어요 — 내일 이어서 해요" if other == slug
                             else f"오늘 {c['name']} 무료 몫은 다른 보드가 쓰고 있어요 — 내일 이어서 해요"}
        if video_busy(slug, ("board-free", "board-video", "board-final")):
            return 409, {"error": "이 보드의 영상 작업이 돌고 있어요 — 끝나면 이어서 해요"}
        bal = free_apps.balances().get(app)
        rep = {"SLUG": slug, "TITLE": (bd.get("title") or slug).replace("`", ""), "ASPECT": bd.get("aspect", "9:16"),
               "BOARD_DIR": str(boardtool.path_of(slug).resolve()).replace("\\", "/"), "TABLE": boardtool.table_md(bd), "SHOTLIST": shotlist_brief(bd),
               "APP_ID": app, "APP_NAME": c["name"], "APP_URL": c["url"], "APP_MODEL": c["model"], "APP_NOTE": c["note"], "APP_UNIT": c["unit"], "APP_HOW": c["how"],
               "APP_CLIP": f"{c['clip_cost']:g}", "APP_CLIP_MAX": str(c["clip_max"]), "APP_DAILY": str(c["daily_free"]),
               "APP_BALANCE": f"{bal['value']} ({str(bal['at'])[:16]})" if bal else "기록 없음 — 화면에서 읽는다",
               "SCENES": ", ".join(map(str, p["scenes"])), "CREDITS": f"{p['credits']:g}"}
        code, job = launch("board-free", "board_free.md", rep, f"higsmake 🆓 무료 영상 · {c['name']} · {bd.get('title', slug)[:24]}",
                           {"slug": slug, "topic": bd.get("title") or slug, "board_step": "free", "app": app, "scenes": p["scenes"], "credits": p["credits"]})
        if code in (201, 502):  # 실행 실패도 적어 둔다 — 1분마다 되풀이하지 않게 (다시 누르면 바로 또 한다)
            with lock:
                free_apps.set_daily(slug, app, last=today, last_job=job["id"])
        if code == 201:
            boardtool.update(slug, {"stage": "video"})
        return code, job


def free_tick():
    """켜 둔 (보드, 앱) 을 켠 순서대로 — 그 앱의 시각이 지났고 오늘 아직 안 했으면 오늘 몫을 시작한다."""
    t = datetime.now()
    todo = [(v.get("since") or "", slug, app, v) for slug, apps in free_apps.daily().items() for app, v in apps.items()]
    for _, slug, app, d in sorted(todo, key=lambda x: x[0]):
        if not d.get("on") or t.hour < int(d.get("hour", free_apps.DEFAULT_HOUR)) or d.get("last") == t.strftime("%Y-%m-%d"):
            continue
        try:
            code, r = free_run(slug, app)
            if code not in (201, 409):
                print("무료 영상 시작 실패:", slug, app, r.get("error") or r.get("log"), flush=True)
        except Exception as e:  # noqa: BLE001 — 보드 하나가 잘못돼도 다음 보드는 한다
            print("무료 영상 확인 실패:", slug, app, e, flush=True)


def free_loop():
    while True:
        time.sleep(60)
        try:
            free_tick()
        except Exception as e:  # noqa: BLE001
            print("무료 영상 확인 실패:", e, flush=True)


def shotlist_brief(bd):
    """보드에 이어 둔 샷리스트(대본 전에 정한 인물·배경·소품)를 지시서용 글로."""
    if not bd.get("shotlist"):
        return "(이어 둔 샷리스트 없음)"
    try:
        sl = shottool.load(bd["shotlist"])
    except ValueError:
        return "(이어 둔 샷리스트를 찾지 못함)"
    return f"샷리스트 `{sl['slug']}` ({sl.get('title', '')}) — 장면마다 아래 생김새를 그대로 지킨다:\n" + shottool.brief(sl)


def shotlist_fill(slug):
    sl = shottool.load(slug)
    if not (sl.get("story") or "").strip():
        return 400, {"error": "먼저 「이야기」 칸에 한두 줄 적어 주세요 — Claude 가 거기서 인물·배경·소품을 골라요"}
    return launch("shotlist-fill", "shotlist_fill.md",
                  {"SLUG": slug, "TITLE": (sl.get("title") or slug).replace("`", ""), "STORY": sl["story"],
                   "STYLE": sl.get("style") or "(없음)", "LIST": shottool.to_md(sl, prompts=False)},
                  f"higsmake 샷리스트 채우기 · {sl.get('title', slug)[:30]}", {"slug": slug, "topic": sl.get("title") or slug})


def board_bg(slug, kind, fn, done_msg):
    """이 PC 에서 바로 하는 일(덩어리 그림 · 이어 붙이기)을 뒤에서."""
    job_id = new_job_id()
    with lock:
        jobs = read_json(JOBS_FILE, [])
        jobs.append({"id": job_id, "kind": kind, "status": "rendering", "slug": slug, "topic": slug,
                     "created": datetime.now().isoformat(timespec="seconds")})
        write_json(JOBS_FILE, jobs)

    def work():
        try:
            fn(slug)
            set_job(job_id, status="done", log=done_msg)
        except Exception as e:  # noqa: BLE001
            set_job(job_id, status="failed", log=str(e)[-600:])

    threading.Thread(target=work, daemon=True).start()
    return {"id": job_id, "status": "rendering", "slug": slug}


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mp4": "video/mp4", ".srt": "text/plain; charset=utf-8",
                      ".md": "text/plain; charset=utf-8", ".json": "application/json; charset=utf-8"}

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, fmt, *args):
        if args and "/api/" in str(args[0]):
            return
        super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return {}

    def send_file(self, fp):
        """사이트 폴더 밖 파일(makelong 강사)을 보낸다 — 경로는 호출한 쪽에서 검사한 것만."""
        data = Path(fp).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(str(fp)))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_range(self, path):
        """<video> 앞뒤 이동을 위한 Range 응답."""
        fp = Path(self.translate_path(path))
        if not fp.is_file():
            return self.send_error(404)
        size = fp.stat().st_size
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        start = int(m.group(1)) if m and m.group(1) else 0
        end = int(m.group(2)) if m and m.group(2) else size - 1
        end = min(end, size - 1)
        self.send_response(206 if m else 200)
        self.send_header("Content-Type", self.guess_type(str(fp)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if m:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with open(fp, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (ConnectionResetError, BrokenPipeError):
                    break
                left -= len(chunk)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/shorts":
            return self.send_json(200, read_json(INDEX_FILE, {"shorts": []}))
        if path == "/api/health":
            return self.send_json(200, {"provider": PROVIDER, "mode": MODE or "default"})
        if path == "/api/jobs":
            return self.send_json(200, {"jobs": jobs_view()})
        if path == "/api/settings":
            return self.send_json(200, get_settings())
        if path == "/api/higgs":
            return self.send_json(200, {**higgs_models.summary(), "scan": {k: v for k, v in _scan.items()}})
        if path == "/api/mix/options":
            return self.send_json(200, mix_options())
        if path == "/api/mixes":
            return self.send_json(200, mix_api.mix_list())
        if path in ("/api/mix", "/api/makelong/img"):
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            if path == "/api/mix":
                m = mix_api.mix_get(q.get("slug", ""))
                return self.send_json(200, m) if m else self.send_json(404, {"error": "없는 믹스"})
            fp = mix_api.makelong_file(q)
            if not fp:
                return self.send_error(404)
            if fp.suffix in (".mp4", ".webm"):
                return self.send_file(fp)
            return self.send_file(fp)
        if path == "/api/boards":
            return self.send_json(200, read_json(boardtool.BOARDS / "index.json", {"boards": []}))
        if path == "/api/board/options":
            return self.send_json(200, board_options())
        if path == "/api/board":
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                return self.send_json(200, boardtool.load(q.get("slug", "")))
            except ValueError as e:
                return self.send_json(404, {"error": str(e)})
        if path == "/api/board/free":
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                return self.send_json(200, free_apps.view(boardtool.load(q.get("slug", ""))))
            except ValueError as e:
                return self.send_json(404, {"error": str(e)})
        if path == "/api/shotlists":
            return self.send_json(200, read_json(shottool.SHOTLISTS / "index.json", {"shotlists": []}))
        if path == "/api/shotlist/options":
            return self.send_json(200, {"kinds": {k: {"label": v["label"], "icon": v["icon"], "shots": [x[1] for x in v["shots"]]}
                                                  for k, v in shottool.KINDS.items()}})
        if path == "/api/shotlist":
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                return self.send_json(200, shottool.load(q.get("slug", "")))
            except ValueError as e:
                return self.send_json(404, {"error": str(e)})
        if path == "/api/makelong/cast":
            return self.send_json(200, mix_api.makelong_cast())
        if path == "/api/variants":
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            v = variants.pick(q)
            return self.send_json(200, {"catalog": variants.catalog(), "next": v, "labels": variants.describe(v)})
        if path.startswith(("/.git", "/.claude/", "/data/", "/prompts/", "/tools/")) or path.endswith((".py", ".bat")) or "/_tmp/" in path:
            return self.send_error(404)
        if path.endswith((".mp4", ".wav", ".mp3")):
            return self.send_range(path)
        return super().do_GET()

    def do_POST(self):
        path = self.path.split("?")[0]
        if path.startswith("/api/mix/"):
            return self.mix_post(path)
        if path.startswith("/api/board/"):
            return self.board_post(path)
        if path.startswith("/api/shotlist/"):
            return self.shotlist_post(path)
        b = self.body()
        if path == "/api/higgs/scan":
            return self.send_json(202, {"started": start_scan(), "scan": _scan})
        if path == "/api/make":
            topic = (b.get("topic") or "").strip()[:200]
            want = b.get("variant") if isinstance(b.get("variant"), dict) else {}
            try:
                v = variants.pick({k: x for k, x in want.items() if isinstance(x, str) and x != "auto"})
            except ValueError as e:
                return self.send_json(400, {"error": str(e)})
            labels = variants.describe(v)
            code, data = launch("make", "make_short.md",
                                {"DATE": datetime.now().strftime("%Y-%m-%d"), "TOPIC_HINT": topic or "(없음)",
                                 "VARIANT": variants.prompt_block(v)},
                                f"higsmake 쇼츠 v{v['version']} · {labels.get('look', '')} · {topic or '자동 선정'}",
                                {"topic": topic, "variant": v, "variant_labels": labels}, bool(b.get("force")))
            return self.send_json(code, data)
        if path == "/api/settings":
            urls = {}
            for p, url in (b.get("upload_urls") or {}).items():
                if p not in PLATFORMS or not isinstance(url, str):
                    continue
                if url.strip():
                    err = check_upload_url(p, url)
                    if err:
                        return self.send_json(400, {"error": err, "platform": p})
                    urls[p] = url.strip()
            with lock:
                st = read_json(SETTINGS_FILE, {})
                st["upload_urls"] = urls
                write_json(SETTINGS_FILE, st)
            return self.send_json(200, get_settings())
        slug = b.get("slug") or ""
        if not SLUG_RE.match(slug) or not (SHORTS / slug / "short.json").is_file():
            return self.send_json(400, {"error": f"없는 쇼츠입니다: {slug}"})
        if path == "/api/render":
            return self.send_json(201, local_render(slug))
        if path == "/api/upload":
            plats = [p for p in b.get("platforms") or [] if p in PLATFORMS]
            if not plats:
                return self.send_json(400, {"error": "플랫폼을 하나 이상 고르세요"})
            if not (SHORTS / slug / "final.mp4").is_file():
                return self.send_json(400, {"error": "final.mp4 가 아직 없습니다"})
            privacy = b.get("privacy") if b.get("privacy") in ("private", "unlisted", "public") else "private"
            code, data = launch("upload", "upload_short.md",
                                {"SLUG": slug, "PLATFORMS": ", ".join(plats), "PRIVACY": privacy,
                                 "UPLOAD_URLS": "\n".join(f"  - {p}: {u}" for p, u in get_settings()["upload_urls"].items() if p in plats)
                                 or "  - (지정 없음 — 아래 표의 기본 주소)"},
                                f"higsmake 업로드 · {slug} → {'/'.join(plats)}",
                                {"slug": slug, "topic": slug, "platforms": plats, "privacy": privacy}, force=True)
            return self.send_json(code, data)
        if path == "/api/sheet":
            cliptool.cmd_sheet(type("A", (), {"slug": slug}))
            return self.send_json(200, {"sheet": f"shorts/{slug}/higgs_prompts.md"})
        return self.send_error(404)

    def mix_post(self, path):
        """믹스 스튜디오 POST — 다른 사이트가 몰래 보내지 못하게 JSON(또는 업로드 전용 헤더)만 받는다."""
        if path == "/api/mix/upload":
            if self.headers.get("X-Higsmake-Upload") != "1":
                return self.send_json(403, {"error": "업로드 헤더 없음"})
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            name, err = mix_api.save_upload(self.rfile, int(self.headers.get("Content-Length") or 0), q.get("batch", ""), q.get("name", ""))
            return self.send_json(400, {"error": err}) if err else self.send_json(201, {"name": name, "kind": mix_api.file_kind(name)})
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.send_json(415, {"error": "JSON 으로 보내 주세요"})
        b = self.body()
        if path == "/api/mix/make":
            code, data = mix_make(b)
            return self.send_json(code, data)
        slug = b.get("slug") or ""
        if not MIX_SLUG_RE.match(slug) or not (ROOT / "mixes" / slug / "mix.json").is_file():
            return self.send_json(400, {"error": f"없는 믹스입니다: {slug}"})
        if path == "/api/mix/assemble":
            return self.send_json(201, mix_assemble(slug))
        if path == "/api/mix/capcut":
            code, data = mix_capcut(slug)
            return self.send_json(code, data)
        return self.send_error(404)

    def board_post(self, path):
        """장면 보드 POST — JSON 만 받는다 (다른 사이트가 몰래 보내지 못하게)."""
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.send_json(415, {"error": "JSON 으로 보내 주세요"})
        b = self.body()
        try:
            if path == "/api/board/new":
                bd = boardtool.create(str(b.get("text") or "")[:20000], b.get("seconds") or None, b.get("aspect") or "9:16",
                                      str(b.get("title") or ""), str(b.get("style") or ""))
                if b.get("shotlist"):  # 대본 전에 만든 샷리스트를 이어 둔다
                    shottool.load(b["shotlist"])
                    bd = boardtool.update(bd["slug"], {"shotlist": b["shotlist"]})
                return self.send_json(201, bd)
            slug = b.get("slug") or ""
            boardtool.load(slug)  # 없는 보드면 ValueError
            if path == "/api/board/save":
                return self.send_json(200, boardtool.update(slug, b))
            if path == "/api/board/blockout":
                return self.send_json(201, board_bg(slug, "board-blockout", boardtool.blockout, "덩어리 참고 그림 완료"))
            if path == "/api/board/animatic":
                busy = [j for j in read_json(JOBS_FILE, []) if j.get("kind") == "board-animatic" and j.get("slug") == slug
                        and j.get("status") == "rendering" and j.get("created", "") > (datetime.now() - timedelta(minutes=40)).isoformat()]
                if busy:
                    return self.send_json(409, {"error": "덩어리 모션을 이미 만드는 중이에요", "job": busy[-1]})
                draft = bool(b.get("draft"))
                return self.send_json(201, board_bg(slug, "board-animatic", lambda s: boardtool.animatic(s, draft),
                                                    "덩어리 모션 완료 → animatic.mp4 · 다음은 🎬 최종 영상 만들기"))
            if path == "/api/board/free":
                code, data = free_set(b)
                return self.send_json(code, data)
            if path == "/api/board/free-cost":
                try:
                    free_apps.set_cost(b.get("app"), b.get("value"))
                except TypeError:
                    raise ValueError("클립 값은 숫자로 적어 주세요")
                return self.send_json(200, free_apps.view(boardtool.load(slug)))
            if path == "/api/board/join":
                return self.send_json(201, board_bg(slug, "board-join", boardtool.join, "장면 영상 이어 붙이기 완료 → final.mp4"))
            step = path.rsplit("/", 1)[-1]
            if step in BOARD_STEPS:
                code, data = board_launch(step, b)
                return self.send_json(code, data)
        except ValueError as e:
            return self.send_json(400, {"error": str(e)})
        return self.send_error(404)

    def shotlist_post(self, path):
        """샷리스트 POST — JSON 만 받는다."""
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.send_json(415, {"error": "JSON 으로 보내 주세요"})
        b = self.body()
        try:
            if path == "/api/shotlist/new":
                return self.send_json(201, shottool.create(str(b.get("title") or ""), str(b.get("story") or ""), str(b.get("style") or "")))
            slug = b.get("slug") or ""
            sl = shottool.load(slug)
            if path == "/api/shotlist/add":
                it = shottool.add_item(sl, b.get("kind"))
                return self.send_json(201, {**shottool.save(sl), "added": it["id"]})
            if path == "/api/shotlist/save":
                return self.send_json(200, shottool.update(slug, b))
            if path == "/api/shotlist/fill":
                code, data = shotlist_fill(slug)
                return self.send_json(code, data)
        except shottool.ConflictError as e:
            return self.send_json(409, {"error": str(e)})
        except ValueError as e:
            return self.send_json(400, {"error": str(e)})
        return self.send_error(404)

    def shotlist_put(self, u):
        from urllib.parse import parse_qs
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        name = Path(q.get("name", "ref.png")).name
        ext = Path(name).suffix.lower()
        n = int(self.headers.get("Content-Length") or 0)
        try:
            slug = q.get("slug", "")
            folder = shottool.path_of(slug)
            shottool.load(slug)
            if ext not in shottool.IMAGE_EXT or not 0 < n <= 50 * 1024 * 1024:
                return self.send_json(400, {"error": "참고 그림은 png·jpg·webp (50MB 이하)"})
            tmp = folder / "_tmp" / f"upload_{uuid.uuid4().hex[:6]}{ext}"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "wb") as f:
                left = n
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            try:
                info = shottool.place(slug, q.get("item", ""), q.get("shot", ""), tmp, f"upload:{name}")
            finally:
                tmp.unlink(missing_ok=True)
        except ValueError as e:
            return self.send_json(400, {"error": str(e)})
        return self.send_json(201, info)

    def board_put(self, u):
        from urllib.parse import parse_qs
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        name = Path(q.get("name", "file")).name
        ext = Path(name).suffix.lower()
        n = int(self.headers.get("Content-Length") or 0)
        stage = q.get("stage", "")
        try:
            slug = q.get("slug", "")
            folder = boardtool.path_of(slug)
            boardtool.load(slug)
            if stage not in boardtool.STAGE_EXT or ext not in boardtool.STAGE_EXT[stage] or not 0 < n <= MAX_BOARD_FILE:
                return self.send_json(400, {"error": "밑그림·이미지는 png·jpg·webp, 영상은 mp4·mov·webm (500MB 이하)"})
            tmp = folder / "_tmp" / f"upload_{uuid.uuid4().hex[:6]}{ext}"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "wb") as f:
                left = n
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            try:
                info = boardtool.place(slug, stage, int(q.get("scene", "0") or 0), tmp, f"upload:{name}")
            finally:
                tmp.unlink(missing_ok=True)
        except ValueError as e:
            return self.send_json(400, {"error": str(e)})
        return self.send_json(201, info)

    def do_PUT(self):
        """힉스필드 클립을 손으로 넣기: PUT /api/clip?slug=...&scene=2&name=xxx.mp4 (본문 = 영상 파일)."""
        from urllib.parse import parse_qs, urlparse
        u = urlparse(self.path)
        if u.path == "/api/board/file":
            return self.board_put(u)
        if u.path == "/api/shotlist/file":
            return self.shotlist_put(u)
        if u.path != "/api/clip":
            return self.send_error(404)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        slug, name = q.get("slug", ""), Path(q.get("name", "clip.mp4")).name
        if not SLUG_RE.match(slug) or not (SHORTS / slug / "short.json").is_file():
            return self.send_json(400, {"error": f"없는 쇼츠입니다: {slug}"})
        n = int(self.headers.get("Content-Length") or 0)
        ext = Path(name).suffix.lower()
        if ext not in cliptool.VIDEO_EXT or not 0 < n <= MAX_CLIP:
            return self.send_json(400, {"error": "mp4 · mov · webm 영상(500MB 이하)만 넣을 수 있어요"})
        folder, s = cliptool.load(slug)
        try:
            scene = int(q.get("scene", "0"))
        except ValueError:
            scene = 0
        if not 1 <= scene <= len(s["scenes"]):
            return self.send_json(400, {"error": f"장면 번호는 1~{len(s['scenes'])}"})
        tmp = folder / "_tmp" / f"upload_{uuid.uuid4().hex[:6]}{ext}"
        tmp.parent.mkdir(exist_ok=True)
        with open(tmp, "wb") as f:
            left = n
            while left > 0:
                chunk = self.rfile.read(min(1 << 20, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
        try:
            cliptool.place(folder, s, scene, tmp, name)
        except SystemExit as e:
            return self.send_json(400, {"error": str(e)})
        finally:
            tmp.unlink(missing_ok=True)
        return self.send_json(201, {"scene": scene, "higgs": s["scenes"][scene - 1].get("higgs")})


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"higsmake → http://{'localhost' if HOST == '127.0.0.1' else HOST}:{PORT}")
    threading.Thread(target=free_loop, daemon=True).start()
    srv.serve_forever()
