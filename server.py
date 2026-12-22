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
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "tools"))
from common import INDEX_FILE, JOBS_FILE, ROOT, SHORTS, read_json, write_json  # noqa: E402
import variant as variants  # noqa: E402
import clips as cliptool  # noqa: E402
import higgs_models  # noqa: E402
import mix_api  # noqa: E402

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

    def do_PUT(self):
        """힉스필드 클립을 손으로 넣기: PUT /api/clip?slug=...&scene=2&name=xxx.mp4 (본문 = 영상 파일)."""
        from urllib.parse import parse_qs, urlparse
        u = urlparse(self.path)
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
    srv.serve_forever()
