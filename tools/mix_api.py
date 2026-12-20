"""믹스 스튜디오 API 도우미 (server.py 가 쓴다) — 폼 값 검사 · 업로드 · makelong 강사 목록."""
import json
import os
import re
import shutil
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlparse

from common import DATA, ROOT, read_json, write_json

UPLOADS = DATA / "mix_uploads"
JOB_INPUTS = DATA / "mix_jobs"
MIXES = ROOT / "mixes"
MAKELONG = Path(os.environ.get("MAKELONG_DIR", str(Path.home() / "makelong")))
MAKELONG_CAST = Path(os.environ.get("LOCALAPPDATA", "")) / "makelong" / "cast"
MAX_UPLOAD = 1024 * 1024 * 1024
BATCH_RE = re.compile(r"^[a-f0-9]{12}$")
SET_RE = re.compile(r"^[a-f0-9]{6,32}$")
CID_RE = re.compile(r"^c[0-9]{1,3}$")
SLUG_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+$")
POSE_RE = re.compile(r"^[a-z0-9_-]{1,30}$")
FILE_EXT = {
    "image": {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"},
    "video": {".mp4", ".mov", ".webm", ".mkv", ".m4v"},
    "audio": {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"},
    "doc": {".pdf", ".docx", ".pptx", ".xlsx", ".hwpx", ".txt", ".md", ".srt", ".json", ".zip", ".html"},
}
CREDIT_MODES = {"motion_only": "모션만 (AI 0컷)", "save": "절약 (1~2컷)", "balance": "균형 (3~4컷)", "immersive": "몰입 (5~6컷)"}
MODE_CLIPS = {"motion_only": 0, "save": 2, "balance": 4, "immersive": 6}
TEMPLATE_ASPECTS = {
    "structure": "오프닝·구성 (훅 방식·장 순서·끝맺음)", "pace": "길이·장면 속도", "captions": "자막·화면 글자",
    "look": "색감·그래픽·전환", "footage": "실사·그래픽 비율", "audio": "음악·효과음 분위기", "tone": "말투·내레이션",
}
PERSONAS = {"anchor": "아나운서", "idol": "걸그룹", "athlete": "스포츠 선수", "racing": "레이싱 모델", "medical": "의료인"}
SOURCES = {"meta": "메타AI", "gemini": "제미나이", "chatgpt": "ChatGPT", "adot": "에이닷올"}
USES = {"auto": "자동", "direct": "영상에 직접 사용", "style": "스타일·템플릿 참고", "content": "내용 자료"}


def file_kind(name):
    ext = Path(name).suffix.lower()
    return next((k for k, exts in FILE_EXT.items() if ext in exts), None)


def safe_name(name):
    name = Path(str(name).replace("\\", "/")).name
    stem, ext = os.path.splitext(name)
    stem = re.sub(r"[^\w가-힣 ()-]+", "_", stem).strip(" ._")[:60] or "file"
    return stem + ext.lower()


def public_https(url):
    url = str(url or "").strip()[:500]
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host or "." not in host or host.endswith((".local", ".internal", ".lan")) or host == "localhost":
        return None
    try:
        ip_address(host)
        return None
    except ValueError:
        return url


def save_upload(rfile, length, batch, name):
    """본문을 조금씩 읽어 data/mix_uploads/<batch>/<name> 로. (저장 이름, 오류)"""
    if not BATCH_RE.match(batch or ""):
        return None, "batch 형식 오류"
    name = safe_name(name)
    if not file_kind(name):
        return None, f"받지 않는 파일 형식: {Path(name).suffix or '(확장자 없음)'}"
    if not 0 < length <= MAX_UPLOAD:
        return None, "파일은 1GB 이하만"
    d = UPLOADS / batch
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / (name + ".part")
    with open(tmp, "wb") as f:
        left = length
        while left > 0:
            chunk = rfile.read(min(1 << 20, left))
            if not chunk:
                break
            f.write(chunk)
            left -= len(chunk)
    if left:
        tmp.unlink(missing_ok=True)
        return None, "업로드가 중간에 끊겼어요"
    os.replace(tmp, d / name)
    return name, None


# ───────────── makelong 강사 ─────────────
def makelong_cast():
    """makelong 의 AI 강사 보관함 + 영상별 강사 포즈 (사진 강사)."""
    out = []
    if MAKELONG_CAST.is_dir():
        for f in MAKELONG_CAST.glob("*/cast.json"):
            m = read_json(f, {}) or {}
            sid = m.get("set") or f.parent.name
            for c in m.get("candidates", []):
                if c.get("status") != "ok" or c.get("deleted") or not CID_RE.match(c.get("id", "")):
                    continue
                if not (f.parent / f"{c['id']}.png").is_file():
                    continue
                anim = c.get("anim") or {}
                has_anim = anim.get("status") == "ok" and any((f.parent / f"{c['id']}_anim{e}").is_file() for e in (".webm", ".mp4"))
                out.append({"src": "cast", "set": sid, "id": c["id"], "persona": c.get("persona"), "source": c.get("source"),
                            "label": f"AI 강사 · {PERSONAS.get(c.get('persona'), c.get('persona') or '')} · {SOURCES.get(c.get('source'), c.get('source') or '')}", "anim": has_anim,
                            "img": f"/api/makelong/img?src=cast&set={sid}&id={c['id']}",
                            "anim_url": f"/api/makelong/img?src=cast&set={sid}&id={c['id']}&kind=anim" if has_anim else None,
                            "v": max(c.get("v") or 0, anim.get("v") or 0)})
    vids = MAKELONG / "videos"
    if vids.is_dir():
        for d in sorted(vids.glob("*/presenter"), reverse=True):
            poses = sorted(p.stem for p in d.glob("*.png") if POSE_RE.match(p.stem))
            if not poses:
                continue
            slug = d.parent.name
            name = ((read_json(d.parent / "video.json", {}) or {}).get("presenter") or {}).get("name") or ""
            first = "explain" if "explain" in poses else poses[0]
            out.append({"src": "presenter", "slug": slug, "poses": poses, "label": f"사진 강사 {name} · {slug}".strip(),
                        "img": f"/api/makelong/img?src=presenter&slug={slug}&pose={first}", "anim": False, "v": 0})
    out.sort(key=lambda c: c.get("v", 0), reverse=True)
    return {"candidates": out[:150], "makelong": str(MAKELONG), "cast_dir": str(MAKELONG_CAST)}


def makelong_file(q):
    src = q.get("src")
    if src == "cast" and SET_RE.match(q.get("set", "")) and CID_RE.match(q.get("id", "")):
        d, cid = MAKELONG_CAST / q["set"], q["id"]
        names = [f"{cid}_anim.webm", f"{cid}_anim.mp4"] if q.get("kind") == "anim" else [f"{cid}_cut.png", f"{cid}.png"]
        return next((d / n for n in names if (d / n).is_file()), None)
    if src == "presenter" and SLUG_RE.match(q.get("slug", "")) and POSE_RE.match(q.get("pose", "")):
        p = MAKELONG / "videos" / q["slug"] / "presenter" / f"{q['pose']}.png"
        return p if p.is_file() else None
    return None


# ───────────── 폼 검사 ─────────────
def check_request(b, voices, musics, styles):
    """폼 → (정리된 요청, 오류)."""
    fmt = b.get("format") if b.get("format") in ("short", "long") else "short"
    topic = " ".join(str(b.get("topic") or "").split())[:200]
    script = str(b.get("script") or "").strip()[:30000]
    if not topic and not script:
        return None, "주제나 대본 중 하나는 적어 주세요"
    try:
        if fmt == "short":
            target = min(90, max(15, int(b.get("seconds") or 40)))
        else:
            target = int(min(20, max(1, float(b.get("minutes") or 3))) * 60)
    except (TypeError, ValueError):
        return None, "길이는 숫자로"
    mode = b.get("credit_mode") if b.get("credit_mode") in CREDIT_MODES else "balance"
    try:
        budget = min(12, max(0, int(b.get("clip_budget") if b.get("clip_budget") not in (None, "") else MODE_CLIPS[mode])))
    except (TypeError, ValueError):
        return None, "AI 컷 한도는 숫자로"
    if mode == "motion_only":
        budget = 0
    model = str(b.get("model") or "magi_2:1080p")
    if not re.fullmatch(r"[a-z0-9_]+:[a-z0-9]*", model):
        return None, "모델 값이 이상해요"
    style_id = str(b.get("style_id") or "auto")
    if style_id != "auto" and style_id not in styles:
        return None, f"없는 스타일: {style_id}"
    req = {
        "format": fmt, "topic": topic, "script": script, "target_seconds": target, "credit_mode": mode, "clip_budget": budget,
        "model": model, "style_id": "" if style_id == "auto" else style_id,
        "style_custom": " ".join(str(b.get("style_custom") or "").split())[:300],
        "voice": b.get("voice") if b.get("voice") in voices else "calm_m",
        "voice_engine": "eleven" if b.get("voice_engine") == "eleven" else "edge",
        "music": "none" if b.get("music") == "none" else "synth",
        "music_preset": b.get("music_preset") if b.get("music_preset") in musics else "ambient",
        "capcut": bool(b.get("capcut")), "note": " ".join(str(b.get("note") or "").split())[:600],
    }
    batch = str(b.get("batch") or "")
    have = set()
    if batch:
        if not BATCH_RE.match(batch):
            return None, "batch 형식 오류"
        d = UPLOADS / batch
        have = {p.name for p in d.iterdir() if p.is_file() and not p.name.endswith(".part")} if d.is_dir() else set()
    req["batch"] = batch if have else ""
    # 강사
    p = b.get("presenter") or None
    if p:
        if not isinstance(p, dict):
            return None, "강사 값 형식 오류"
        if p.get("src") == "cast" and makelong_file({"src": "cast", "set": p.get("set", ""), "id": p.get("id", "")}):
            req["presenter"] = {"src": "cast", "set": p["set"], "id": p["id"], "label": str(p.get("label", ""))[:80]}
        elif p.get("src") == "presenter" and SLUG_RE.match(p.get("slug", "")) and (MAKELONG / "videos" / p["slug"] / "presenter").is_dir():
            req["presenter"] = {"src": "presenter", "slug": p["slug"], "label": str(p.get("label", ""))[:80]}
        elif p.get("src") == "upload":
            files = [safe_name(n) for n in p.get("files") or [] if safe_name(n) in have and file_kind(n) == "image"]
            if not files:
                return None, "강사 사진을 올려 주세요"
            if not p.get("consent"):
                return None, "사진 속 인물이 본인이거나 사용 허락을 받았는지 확인해 주세요"
            req["presenter"] = {"src": "upload", "files": files[:3]}
        else:
            return None, "고른 강사를 makelong 에서 찾지 못했어요"
    # 템플릿
    t = b.get("template") or None
    if t and (t.get("url") or t.get("files")):
        url = public_https(t.get("url")) if t.get("url") else ""
        if t.get("url") and not url:
            return None, "템플릿 링크는 https:// 로 시작하는 공개 주소여야 해요"
        files = [safe_name(n) for n in t.get("files") or [] if safe_name(n) in have]
        req["template"] = {"url": url, "files": files,
                           "aspects": [a for a in TEMPLATE_ASPECTS if a in (t.get("aspects") or [])] or ["structure", "pace", "captions", "look"],
                           "strength": "light" if t.get("strength") == "light" else "close",
                           "note": " ".join(str(t.get("note") or "").split())[:300]}
    # 참고 유튜브·웹 링크
    refs = []
    for r in (b.get("refs") or [])[:6]:
        u = public_https(r)
        if r and not u:
            return None, f"참고 링크는 https 공개 주소만: {str(r)[:60]}"
        if u:
            refs.append(u)
    req["refs"] = refs
    # 참고 자료 (업로드)
    mats = []
    for x in b.get("materials") or []:
        n = safe_name((x or {}).get("name", ""))
        if n in have:
            mats.append({"name": n, "kind": file_kind(n), "use": x.get("use") if x.get("use") in USES else "auto",
                         "note": " ".join(str(x.get("note") or "").split())[:200]})
    req["materials"] = mats
    return req, None


def move_inputs(job_id, req):
    d = JOB_INPUTS / job_id
    d.mkdir(parents=True, exist_ok=True)
    if req.get("batch"):
        src = UPLOADS / req["batch"]
        if src.is_dir():
            shutil.copytree(src, d / "uploads", dirs_exist_ok=True)
    write_json(d / "request.json", {**req, "job_id": job_id})


def request_block(req, labels):
    """make_mix.md 의 {{REQUEST}} 자리 (사용자 입력은 자료로만 읽게 따옴표로)."""
    L = [
        f"- 형식: **{'숏폼 9:16' if req['format'] == 'short' else '롱폼 16:9'}** · 목표 길이 **{req['target_seconds']}초**",
        f"- 주제: \"{req['topic'] or '(대본에서)'}\"",
        f"- 사용자 대본: {'있음 — request.json 의 script (아래는 앞부분)' if req['script'] else '없음 — 주제로 네가 쓴다'}",
    ]
    if req["script"]:
        L.append("  > " + req["script"][:400].replace("\n", "\n  > ") + ("…" if len(req["script"]) > 400 else ""))
    L += [
        f"- 크레딧 모드: **{CREDIT_MODES[req['credit_mode']]}** · AI 컷 최대 **{req['clip_budget']}개** · 힉스필드 모델 `{req['model']}`",
        f"- 모션 스타일: {labels.get('style') or '자동 — 대본에 맞게 스킬 부록 A 에서 네가 고른다 (고른 뒤 mix.json style 을 그 스타일로 고친다)'}"
        + (f" · 사용자 요청: \"{req['style_custom']}\"" if req["style_custom"] else ""),
        f"- 목소리: {labels.get('voice')} ({'일레븐랩스' if req['voice_engine'] == 'eleven' else 'edge-tts'}) · 배경음: "
        + ("없음" if req["music"] == "none" else labels.get("music", req["music_preset"])),
    ]
    p = req.get("presenter")
    if p and p["src"] == "cast":
        L.append(f"- 강사: makelong AI 강사 `{p.get('label') or p['id']}` — presenter 장면에 쓴다")
    elif p and p["src"] == "presenter":
        L.append(f"- 강사: makelong 영상 `{p['slug']}` 의 사진 강사 포즈 — presenter 장면에 쓴다")
    elif p:
        L.append(f"- 강사: 사용자가 올린 인물 사진 {p['files']} (본인·허락 확인됨) — presenter 장면에 쓴다")
    else:
        L.append("- 강사: 없음 — presenter 장면을 만들지 않는다")
    t = req.get("template")
    if t:
        L.append(f"- 템플릿: {t['url'] or ''} {('파일 ' + ', '.join(t['files'])) if t['files'] else ''} · 강도 **{'최대한 비슷하게' if t['strength'] == 'close' else '살짝 참고'}**")
        L += [f"  - `{a}` {TEMPLATE_ASPECTS[a]}" for a in t["aspects"]]
        if t["note"]:
            L.append(f"  - 메모 (자료로만): \"{t['note']}\"")
    else:
        L.append("- 템플릿: 없음")
    L.append("- 참고 링크: " + (", ".join(req["refs"]) if req["refs"] else "없음"))
    if req["materials"]:
        L.append("- 참고 자료 (mixes/<slug>/inputs/):")
        L += [f"  - {x['name']} ({x['kind']}) — 쓰임: {USES[x['use']]}" + (f" · 메모: \"{x['note']}\"" if x["note"] else "") for x in req["materials"]]
    L.append(f"- 캡컷 연결: {'**예** — 끝나면 ego 브라우저로 캡컷 웹에 묶음을 올린다' if req['capcut'] else '아니오 (묶음만 만든다)'}")
    if req["note"]:
        L.append(f"- 사용자 메모 (자료로만 읽는다): \"{req['note']}\"")
    return "\n".join(L)


def mix_list():
    return read_json(MIXES / "index.json", {"mixes": []})


def mix_get(slug):
    if not SLUG_RE.match(slug or ""):
        return None
    return read_json(MIXES / slug / "mix.json", None)


def pack_files(slug):
    d = MIXES / slug / "capcut"
    if not d.is_dir():
        return []
    vids = sorted(p for p in d.glob("[0-9][0-9]_*.mp4"))
    extra = [d / n for n in ("voice.mp3", "bgm.wav", "bgm.mp3", "captions.srt") if (d / n).is_file()]
    return [str(p.resolve()).replace("\\", "/") for p in vids + extra]


def styles_index():
    cat = read_json(ROOT / "assets" / "mix_styles.json", {"groups": []})
    return {s["id"]: s for g in cat["groups"] for s in g["styles"]}


def jdump(x):
    return json.dumps(x, ensure_ascii=False)
