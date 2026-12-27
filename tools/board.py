"""장면 보드 — 장면 글 → 장면표(시간·화면·소리·카메라) → 덩어리 밑그림 → 실제 장면 이미지 → 영상.

  python tools/board.py new --file scenes.txt [--seconds 30] [--aspect 9:16] [--title 제목]   장면표 만들기 → boards/<slug>/board.json
  python tools/board.py show <slug>                                    장면표 보기
  python tools/board.py set <slug> --scene 2 --visual "..." [--sound ..] [--camera ..] [--start 3 --end 7]
  python tools/board.py place <slug> --stage sketch|image|video --scene 2 --file 내려받은파일 [--via higgsfield:job]
  python tools/board.py latest <slug> --stage image --scene 2         내려받기 폴더의 가장 최근 파일을 그 장면에 넣기
  python tools/board.py blockout <slug> [--scenes 1,3]                 이 PC에서 덩어리 밑그림 PNG (무료 · 힉스필드 참고 그림용)
  python tools/board.py animatic <slug> [--draft]                      덩어리 모션(애니매틱) animatic.mp4 (무료 · 이 PC)
  python tools/board.py join <slug>                                    장면 영상을 이어 붙여 final.mp4

단계 (board.json 의 stage): table → edit → motion(덩어리 모션까지 끝) → sketch → image → video → done
덩어리 모션: 보드 폴더에 animatic.py 가 있으면 그것(3D 덩어리 장면)을, 없으면 덩어리 그림을 장면 시간대로 이어 만든다.
"""
import argparse
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, read_json, write_json  # noqa: E402

BOARDS = ROOT / "boards"
SLUG_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+$")
STAGES = ["table", "edit", "motion", "sketch", "image", "video", "done"]
ASPECTS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".webm"}
STAGE_EXT = {"sketch": IMAGE_EXT, "image": IMAGE_EXT, "video": VIDEO_EXT}
MAX_SCENES = 30

# 영상 모델 — 기본 Muse Video 2 (Meta · 힉스필드 2026-12-16 출시 · 4~30초 · 720p · 소리 포함 · 참고 이미지 최대 20장)
VIDEO_MODELS = [
    {"id": "muse_video_2", "label": "Muse Video 2 (Meta)", "min": 4, "max": 30, "sound": True,
     "note": "기본 · 4~30초 · 720p · 소리까지 만든다 · 참고 이미지 여러 장"},
    {"id": "kling4_0", "label": "Kling 4.0", "min": 5, "max": 10, "sound": False, "note": "움직임 정확"},
    {"id": "kling_4_0_flash", "label": "Kling 4.0 Flash", "min": 5, "max": 10, "sound": False, "note": "빠르고 쌈"},
    {"id": "seedance_2_5", "label": "Seedance 2.5", "min": 5, "max": 10, "sound": False, "note": "고화질 · 비쌈"},
    {"id": "veo3_1", "label": "Google Veo 3.1", "min": 4, "max": 8, "sound": True, "note": "소리 포함 · 비쌈"},
    {"id": "wan3_0", "label": "Wan 3.0", "min": 5, "max": 10, "sound": False, "note": "쌈"},
    {"id": "minimax_hailuo", "label": "Minimax Hailuo 2.3", "min": 6, "max": 10, "sound": False, "note": ""},
    {"id": "magi_2", "label": "MAGI-2", "min": 5, "max": 5, "sound": False, "note": "쇼츠 작업실 기본"},
]
DEFAULT_VIDEO_MODEL = "muse_video_2"
IMAGE_MODEL = "Nano Banana 3"   # 힉스필드에 없으면 가장 새 Nano Banana (Pro → 2) 로 — 지시서 board_image.md

# ── 장면 나누기 ─────────────────────────────────────────
# 앞 번호: "1." "2)" "#3" "장면 4:" "S5 -" "씬6." (번호 뒤에 구분 기호나 공백이 있어야 뗀다 — "3명이" 는 그대로)
NUM_PREFIX = re.compile(r"^\s*#*\s*(?:장면|씬|scene|s|컷|cut)?\s*[\(\[]?\d{1,2}(?:[\)\].:：\-–—]\s*|\s+(?=\S))", re.I)


def split_scenes(text):
    """줄마다 한 장면. 한 줄(문단)뿐이면 문장으로 나눈다. 앞 번호(1. · 장면 2: · S3)는 뗀다."""
    text = (text or "").replace("\r", "").strip()
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    # 빈 줄로 묶인 여러 줄 문단이면 문단 = 장면
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if 1 < len(paras) < len(lines):
        lines = [re.sub(r"\s*\n\s*", " ", p) for p in paras]
    if len(lines) == 1:
        sents = [s.strip() for s in re.split(r"(?<=[.!?。])\s+|(?<=다\.)\s*", lines[0]) if s.strip()]
        if len(sents) > 1:
            lines = sents
    out = []
    for ln in lines:
        ln = NUM_PREFIX.sub("", ln, count=1)
        ln = ln.strip(" -•*·")
        if ln:
            out.append(ln)
    return out[:MAX_SCENES]


def split_time(texts, total):
    """전체 길이를 장면 글 길이에 맞춰 나눈다 (장면당 3~12초, 0.5초 단위)."""
    n = len(texts)
    if not total:
        total = n * 5
    w = [min(max(len(t), 12), 120) for t in texts]
    raw = [total * x / sum(w) for x in w]
    lo, hi = min(3.0, total / n), max(12.0, total / n)
    durs = [min(max(round(d * 2) / 2, lo), hi) for d in raw]
    # 합이 total 이 되게 가장 긴/짧은 장면부터 0.5초씩 맞춘다
    for _ in range(400):
        diff = round(total - sum(durs), 2)
        if abs(diff) < 0.25:
            break
        step = 0.5 if diff > 0 else -0.5
        i = (min if diff > 0 else max)(range(n), key=lambda k: durs[k] - raw[k])
        if lo <= durs[i] + step <= hi:
            durs[i] += step
        else:
            raw[i] += -step  # 다음에는 다른 장면이 골라지게
    t, rows = 0.0, []
    for d in durs:
        rows.append((round(t, 1), round(t + d, 1), d))
        t += d
    return rows


# ── 카메라 · 소리 (키워드 규칙 · Claude 로 다듬기 전의 초안) ─────────
CAMERA_RULES = [
    (r"내려다|위에서|높은 곳|옥상", "하이 앵글 · 위에서 내려다봄"),
    (r"올려다|거대|우뚝", "로우 앵글 · 아래에서 올려다봄"),
    (r"얼굴|표정|눈물|눈빛|미소|입술|눈을", "클로즈업 · 눈높이 · 얕은 심도"),
    (r"손|반지|편지|휴대폰|폰|컵|열쇠|글씨|화면을", "익스트림 클로즈업 · 손·물건 중심 · 천천히 포커스 이동"),
    (r"걷|달리|달려|뛰|쫓|따라|이동|차를 타|운전", "트래킹 샷 · 인물 옆을 따라감 · 미디엄"),
    (r"대화|마주|둘이|두 사람|말을 건|이야기", "오버숄더 투샷 · 미디엄 · 고정"),
    (r"도시|거리|하늘|바다|산|풍경|전경|마을|건물|들판|우주", "와이드 설정샷 · 드론처럼 천천히 앞으로"),
    (r"무대|공연|관객|군중|사람들", "와이드 · 낮은 앵글 · 천천히 크레인 업"),
    (r"쓰러|놀라|충격|폭발|번개|갑자기", "핸드헬드 · 빠른 줌 인 · 약간 흔들림"),
]
SOUND_RULES = [
    (r"비가|비 오|비오|빗|폭우|장마", "빗소리"), (r"바다|파도", "파도 소리"), (r"바람|들판|산", "바람 소리"),
    (r"도시|거리|차|자동차", "도시 소음 · 멀리 차 소리"), (r"밤|새벽|조용", "고요한 밤 공기 · 낮은 앰비언트"),
    (r"웃|기뻐|축하|파티", "웃음소리 · 밝은 리듬"), (r"울|슬프|이별|눈물", "피아노 · 느린 현악"),
    (r"무대|공연|노래|음악", "공연장 함성 · 비트"), (r"말|대화|이야기|속삭", "대사(목소리)"),
    (r"발걸음|걷|달리|달려|뛰", "발소리"), (r"문을|문이|문 열|문 닫|닫히|닫는", "문 여닫는 소리"), (r"폭발|번개|천둥|충격", "쿵 하는 효과음 · 저음"),
    (r"새|아침|숲", "새소리 · 아침 공기"), (r"카페|커피", "카페 잡음 · 잔 부딪치는 소리"),
]


def guess_camera(text, i, n):
    for pat, cam in CAMERA_RULES:
        if re.search(pat, text):
            return cam
    if i == 0:
        return "와이드 설정샷 · 천천히 앞으로(돌리 인)"
    if i == n - 1:
        return "미디엄에서 천천히 뒤로 빠짐(풀 아웃) · 마무리"
    return ["미디엄 샷 · 눈높이 · 고정", "미디엄 클로즈업 · 천천히 옆으로(패닝)", "풀샷 · 약간 낮은 앵글 · 천천히 앞으로"][i % 3]


def guess_sound(text, i, n):
    hits = [s for pat, s in SOUND_RULES if re.search(pat, text)]
    base = "배경음악 시작 · 잔잔하게" if i == 0 else ("배경음악 마무리 · 페이드 아웃" if i == n - 1 else "배경음악 이어짐")
    return " + ".join(hits[:2] + [base])


def guess_visual(text, aspect, style):
    frame = {"9:16": "세로 화면", "16:9": "가로 화면", "1:1": "정사각 화면"}.get(aspect, "")
    bits = [text.rstrip(".")]
    if style:
        bits.append(style)
    bits.append(f"{frame} 구도")
    return " · ".join(b for b in bits if b)


def build_table(text, seconds=None, aspect="9:16", style=""):
    texts = split_scenes(text)
    if not texts:
        raise ValueError("장면 글이 비었어요 — 한 줄에 한 장면씩 적어 주세요")
    n = len(texts)
    rows = []
    for i, (t, (a, b, d)) in enumerate(zip(texts, split_time(texts, seconds))):
        rows.append({"n": i + 1, "start": a, "end": b, "dur": d, "text": t,
                     "visual": guess_visual(t, aspect, style), "sound": guess_sound(t, i, n),
                     "camera": guess_camera(t, i, n)})
    return rows


# ── 저장 · 읽기 ─────────────────────────────────────────
def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")[:40]
    return f"{datetime.now():%Y-%m-%d}-{s or 'board'}"


def new_slug(title):
    base = slugify(title)
    slug, k = base, 2
    while (BOARDS / slug).exists():
        slug, k = f"{base}-{k}", k + 1
    return slug


def path_of(slug):
    if not SLUG_RE.match(slug or ""):
        raise ValueError(f"잘못된 보드 이름: {slug}")
    return BOARDS / slug


def load(slug):
    b = read_json(path_of(slug) / "board.json", None)
    if b is None:
        raise ValueError(f"없는 보드: {slug}")
    return b


def save(b):
    b["updated"] = datetime.now().isoformat(timespec="seconds")
    write_json(path_of(b["slug"]) / "board.json", b)
    rebuild_index()
    return b


def rebuild_index():
    items = []
    for f in sorted(BOARDS.glob("*/board.json"), reverse=True):
        b = read_json(f, {})
        if not b.get("slug"):
            continue
        sc = b.get("scenes", [])
        thumb = next((s.get(k, {}).get("file") for k in ("image", "sketch") for s in sc if s.get(k, {}).get("file")), None) \
            or next((s["blockout"] for s in sc if s.get("blockout")), None)
        items.append({"slug": b["slug"], "title": b.get("title"), "stage": b.get("stage"), "scenes": len(sc),
                      "seconds": b.get("seconds"), "updated": b.get("updated"), "thumb": thumb, "aspect": b.get("aspect"),
                      "shotlist": b.get("shotlist"), "animatic": (b.get("animatic") or {}).get("file"), "final": b.get("final"),
                      "done": {k: sum(1 for s in sc if (s.get(k) or {}).get("file")) for k in ("sketch", "image", "video")}})
    write_json(BOARDS / "index.json", {"boards": items})
    return items


def create(text, seconds=None, aspect="9:16", title="", style=""):
    if aspect not in ASPECTS:
        raise ValueError(f"화면 비율은 {', '.join(ASPECTS)} 중 하나")
    seconds = float(seconds) if seconds else None
    if seconds is not None and not 3 <= seconds <= 600:
        raise ValueError("전체 길이는 3~600초")
    rows = build_table(text, seconds, aspect, style.strip()[:200])
    title = (title or rows[0]["text"])[:60]
    slug = new_slug(title if re.search(r"[a-zA-Z]", title) else "")
    total = rows[-1]["end"]
    b = {"slug": slug, "title": title, "created": datetime.now().isoformat(timespec="seconds"), "aspect": aspect,
         "style": style.strip()[:200], "seconds": total, "source_text": text[:20000], "stage": "edit",
         "image_model": IMAGE_MODEL, "video_model": DEFAULT_VIDEO_MODEL, "scenes": rows}
    return save(b)


EDITABLE = {"text": 600, "visual": 1200, "sound": 400, "camera": 300}


def update(slug, patch):
    """화면에서 고친 값 저장. patch = {"scenes": [{"n":1, "visual": "..."}], "video_model": "...", "stage": "..."}"""
    b = load(slug)
    by_n = {s["n"]: s for s in b["scenes"]}
    for p in patch.get("scenes") or []:
        s = by_n.get(int(p.get("n", 0)))
        if not s:
            continue
        for k, lim in EDITABLE.items():
            if isinstance(p.get(k), str):
                s[k] = p[k].strip()[:lim]
        for k in ("start", "end"):
            if p.get(k) is not None:
                try:
                    s[k] = round(max(0.0, float(p[k])), 1)
                except (TypeError, ValueError):
                    pass
        s["dur"] = round(max(0.5, s["end"] - s["start"]), 1)
    if patch.get("video_model") in {m["id"] for m in VIDEO_MODELS}:
        b["video_model"] = patch["video_model"]
    if patch.get("stage") in STAGES:
        b["stage"] = patch["stage"]
    for k in ("title", "style"):
        if isinstance(patch.get(k), str):
            b[k] = patch[k].strip()[:200]
    if isinstance(patch.get("shotlist"), str) and (patch["shotlist"] == "" or SLUG_RE.match(patch["shotlist"])):
        b["shotlist"] = patch["shotlist"]  # 대본 전에 만든 샷리스트 (shotlists/<slug>)
    b["seconds"] = max((s["end"] for s in b["scenes"]), default=0)
    return save(b)


def place(slug, stage, n, src, via="upload"):
    """내려받은(또는 올린) 파일을 그 장면의 단계 결과로 넣는다 → boards/<slug>/<stage>/sceneN.ext"""
    b = load(slug)
    src = Path(src)
    ext = src.suffix.lower()
    if stage not in STAGE_EXT or ext not in STAGE_EXT[stage]:
        raise ValueError(f"{stage} 에는 {sorted(STAGE_EXT.get(stage, []))} 파일만 넣을 수 있어요")
    sc = next((s for s in b["scenes"] if s["n"] == n), None)
    if not sc:
        raise ValueError(f"장면 번호는 1~{len(b['scenes'])}")
    folder = path_of(slug) / stage
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"scene{n}.*"):
        old.unlink()
    dst = folder / f"scene{n}{'.jpg' if ext == '.jpeg' else ext}"
    shutil.copyfile(src, dst)
    sc[stage] = {"file": f"boards/{slug}/{stage}/{dst.name}", "via": via, "at": datetime.now().isoformat(timespec="seconds")}
    save(b)
    return sc[stage]


def downloads_dir():
    return Path(os.environ.get("USERPROFILE") or Path.home()) / "Downloads" if os.name == "nt" else Path.home() / "Downloads"


def latest(slug, stage, n, since_min=30):
    exts = STAGE_EXT[stage]
    files = [f for f in downloads_dir().glob("*") if f.suffix.lower() in exts and f.is_file()]
    files = [f for f in files if (datetime.now().timestamp() - f.stat().st_mtime) < since_min * 60]
    if not files:
        raise ValueError(f"{downloads_dir()} 에 최근 {since_min}분 안의 {'/'.join(sorted(exts))} 파일이 없음")
    f = max(files, key=lambda x: x.stat().st_mtime)
    return place(slug, stage, n, f, f"downloads:{f.name}"), f


# ── 무료 덩어리 밑그림 (힉스필드 밑그림 도구에 참고로 올릴 그림) ─────────
def blockout(slug, scenes=None):
    """카메라 구도에 맞춰 회색 덩어리(사람·땅·건물)만 그린 PNG. 크레딧 안 씀."""
    from PIL import Image, ImageDraw
    b = load(slug)
    W, H = ASPECTS.get(b.get("aspect"), (1080, 1920))
    W, H = W // 2, H // 2
    made = []
    for sc in b["scenes"]:
        if scenes and sc["n"] not in scenes:
            continue
        cam, txt = sc.get("camera", ""), sc.get("visual", "") + sc.get("text", "")
        im = Image.new("RGB", (W, H), (236, 236, 232))
        d = ImageDraw.Draw(im)
        low = "로우" in cam or "올려다" in cam
        high = "하이" in cam or "내려다" in cam
        horizon = int(H * (0.72 if low else 0.38 if high else 0.6))
        d.rectangle([0, horizon, W, H], fill=(198, 198, 192))            # 땅
        if re.search(r"도시|건물|거리|마을", txt):
            for k in range(6):
                bw = W // 7
                bh = int(H * (0.18 + 0.08 * ((k * 37) % 5)))
                d.rectangle([k * bw + 6, horizon - bh, k * bw + bw - 6, horizon], fill=(170, 170, 166))
        if re.search(r"산|들판|풍경|바다", txt):
            d.polygon([(0, horizon), (W * .3, horizon - H * .2), (W * .6, horizon - H * .08), (W, horizon - H * .25), (W, horizon)], fill=(180, 180, 175))
        # 사람 덩어리 — 구도별 크기
        if "익스트림" in cam:
            boxes = [(0.5, 0.55, 0.55)]
        elif "클로즈업" in cam:
            boxes = [(0.5, 0.62, 0.95)]
        elif "투샷" in cam or "오버숄더" in cam:
            boxes = [(0.22, 0.95, 0.9), (0.68, 0.7, 0.55)]
        elif "와이드" in cam or "설정샷" in cam:
            boxes = [(0.5, horizon / H + 0.02, 0.14)]
        elif "풀샷" in cam:
            boxes = [(0.5, horizon / H + 0.15, 0.55)]
        else:
            boxes = [(0.5, 0.98, 0.6)]
        for cx, foot, size in boxes:
            ph = H * size
            pw = ph * 0.36
            x, y = W * cx, H * foot
            head = pw * 0.42
            d.rounded_rectangle([x - pw / 2, y - ph + head * 1.25, x + pw / 2, y], radius=int(pw / 4), fill=(110, 110, 108))
            d.ellipse([x - head / 2, y - ph, x + head / 2, y - ph + head * 1.15], fill=(95, 95, 93))
        # 삼분할 안내선
        for k in (1, 2):
            d.line([(W * k / 3, 0), (W * k / 3, H)], fill=(215, 215, 210), width=1)
            d.line([(0, H * k / 3), (W, H * k / 3)], fill=(215, 215, 210), width=1)
        d.text((12, 10), f"S{sc['n']}", fill=(80, 80, 80))  # 기본 글꼴은 한글이 깨져 번호만
        folder = path_of(slug) / "blockout"
        folder.mkdir(parents=True, exist_ok=True)
        fp = folder / f"scene{sc['n']}.png"
        im.save(fp)
        sc["blockout"] = f"boards/{slug}/blockout/{fp.name}"
        made.append(fp)
    save(b)
    return made


# ── 덩어리 모션 (애니매틱) — 크레딧 안 씀 ─────────────────────
def animatic(slug, draft=False, log=print):
    """boards/<slug>/animatic.mp4. 보드 폴더의 animatic.py(장면 맞춤 3D 덩어리)가 있으면 그것으로,
    없으면 덩어리 그림(blockout)을 장면 시간만큼 천천히 밀어 들어가며 이어 붙인다."""
    folder = path_of(slug)
    b = load(slug)
    script = folder / "animatic.py"
    dst = folder / ("animatic_draft.mp4" if draft else "animatic.mp4")
    if script.is_file():
        for args in (["--stills"], ["--draft"] if draft else []):
            log("덩어리 장면 그림" if args == ["--stills"] else "덩어리 모션 렌더 (몇 분 걸려요)")
            r = subprocess.run([sys.executable, str(script), *args], cwd=str(ROOT), capture_output=True,
                               encoding="utf-8", errors="replace")
            if r.returncode != 0:
                raise ValueError("animatic.py 실패: " + (r.stderr or r.stdout)[-400:])
        b = load(slug)  # --stills 가 blockout 칸을 채웠다
    else:
        if not all(s.get("blockout") and (ROOT / s["blockout"]).is_file() for s in b["scenes"]):
            log("덩어리 그림 만들기")
            blockout(slug)
            b = load(slug)
        W, H = ASPECTS.get(b.get("aspect"), (1080, 1920))
        W, H = (W // 3, H // 3) if draft else (W * 2 // 3, H * 2 // 3)
        W, H = W - W % 2, H - H % 2
        ins, flt, cat = [], [], ""
        for i, s in enumerate(b["scenes"]):
            fr = max(1, round(s["dur"] * 24))
            ins += ["-loop", "1", "-t", f"{s['dur']:.2f}", "-i", str(ROOT / s["blockout"])]
            flt.append(f"[{i}:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                       f"zoompan=z='1+0.12*on/{fr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={fr}:s={W}x{H}:fps=24,"
                       f"setsar=1,trim=end_frame={fr}[v{i}]")
            cat += f"[v{i}]"
        flt.append(cat + f"concat=n={len(b['scenes'])}:v=1:a=0[v]")
        log("덩어리 그림 이어 붙이기")
        r = subprocess.run([ffmpeg(), "-y", *ins, "-filter_complex", ";".join(flt), "-map", "[v]",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", str(dst)],
                           capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise ValueError("ffmpeg 실패: " + r.stderr[-400:])
    if not dst.is_file():
        raise ValueError("animatic.mp4 가 만들어지지 않았어요")
    b["animatic"] = {"file": f"boards/{slug}/{dst.name}", "via": "animatic.py" if script.is_file() else "blockout",
                     "at": datetime.now().isoformat(timespec="seconds"), "draft": bool(draft)}
    if b.get("stage") in ("table", "edit"):
        b["stage"] = "motion"
    save(b)
    return dst


# ── 이어 붙이기 ─────────────────────────────────────────
def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise ValueError("ffmpeg 이 없어요 (pip install imageio-ffmpeg)")


def probe(path):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(path)], capture_output=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 5.0
    return {"dur": dur, "audio": bool(re.search(r"Stream #.*Audio:", r.stderr))}


def join(slug):
    b = load(slug)
    folder = path_of(slug)
    vids = [ROOT / s["video"]["file"] for s in b["scenes"] if (s.get("video") or {}).get("file")]
    vids = [v for v in vids if v.is_file()]
    if not vids:
        raise ValueError("이어 붙일 장면 영상이 없어요")
    W, H = ASPECTS.get(b.get("aspect"), (1080, 1920))
    ins, flt, cat = [], [], ""
    for i, v in enumerate(vids):
        ins += ["-i", str(v)]
        info = probe(v)
        flt.append(f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,setsar=1[v{i}]")
        # 소리 없는 클립(Kling 등)은 같은 길이의 무음을 채워, 소리 있는 클립(Muse Video 2 등)의 소리를 살린다
        if info["audio"]:
            flt.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo[a{i}]")
        else:
            flt.append(f"anullsrc=r=44100:cl=stereo,atrim=duration={info['dur']:.3f}[a{i}]")
        cat += f"[v{i}][a{i}]"
    flt.append(cat + f"concat=n={len(vids)}:v=1:a=1[v][a]")
    out = folder / "final.mp4"
    cmd = [ffmpeg(), "-y", *ins, "-filter_complex", ";".join(flt), "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)]
    r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise ValueError("ffmpeg 실패: " + r.stderr[-400:])
    b["final"] = f"boards/{slug}/final.mp4"
    b["stage"] = "done"
    save(b)
    return out


def table_md(b):
    rows = ["| # | 시간 | 화면 | 소리 | 카메라 구도 |", "|---|---|---|---|---|"]
    for s in b["scenes"]:
        rows.append(f"| {s['n']} | {s['start']:g}–{s['end']:g}초 ({s['dur']:g}초) | {s['visual']} | {s['sound']} | {s['camera']} |")
    return "\n".join(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new"); p.add_argument("--file", required=True); p.add_argument("--seconds", type=float)
    p.add_argument("--aspect", default="9:16"); p.add_argument("--title", default=""); p.add_argument("--style", default="")
    p = sub.add_parser("show"); p.add_argument("slug")
    p = sub.add_parser("set"); p.add_argument("slug"); p.add_argument("--scene", type=int, required=True)
    for k in ("text", "visual", "sound", "camera"):
        p.add_argument(f"--{k}")
    p.add_argument("--start", type=float); p.add_argument("--end", type=float)
    p = sub.add_parser("place"); p.add_argument("slug"); p.add_argument("--stage", required=True, choices=list(STAGE_EXT))
    p.add_argument("--scene", type=int, required=True); p.add_argument("--file", required=True); p.add_argument("--via", default="cli")
    p = sub.add_parser("latest"); p.add_argument("slug"); p.add_argument("--stage", required=True, choices=list(STAGE_EXT))
    p.add_argument("--scene", type=int, required=True); p.add_argument("--minutes", type=int, default=30)
    p = sub.add_parser("blockout"); p.add_argument("slug"); p.add_argument("--scenes")
    p = sub.add_parser("join"); p.add_argument("slug")
    p = sub.add_parser("animatic"); p.add_argument("slug"); p.add_argument("--draft", action="store_true")
    p = sub.add_parser("stage"); p.add_argument("slug"); p.add_argument("stage", choices=STAGES)
    a = ap.parse_args()
    try:
        if a.cmd == "new":
            b = create(Path(a.file).read_text(encoding="utf-8"), a.seconds, a.aspect, a.title, a.style)
            print(b["slug"]); print(table_md(b))
        elif a.cmd == "show":
            b = load(a.slug); print(f"{b['title']} · {b['aspect']} · {b['seconds']:g}초 · 단계 {b['stage']} · 영상 모델 {b['video_model']}")
            print(table_md(b))
        elif a.cmd == "set":
            p = {"n": a.scene, **{k: getattr(a, k) for k in ("text", "visual", "sound", "camera", "start", "end") if getattr(a, k) is not None}}
            b = update(a.slug, {"scenes": [p]}); print(table_md(b))
        elif a.cmd == "place":
            print(place(a.slug, a.stage, a.scene, a.file, a.via))
        elif a.cmd == "latest":
            info, f = latest(a.slug, a.stage, a.scene, a.minutes); print(f"{f.name} → {info['file']}")
        elif a.cmd == "blockout":
            for f in blockout(a.slug, [int(x) for x in a.scenes.split(",")] if a.scenes else None):
                print(f)
        elif a.cmd == "join":
            print(join(a.slug))
        elif a.cmd == "animatic":
            print(animatic(a.slug, a.draft))
        elif a.cmd == "stage":
            update(a.slug, {"stage": a.stage}); print(a.stage)
    except ValueError as e:
        print(f"오류: {e}")
        sys.exit(2)
