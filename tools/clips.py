"""힉스필드 클립 도우미.

  python tools/clips.py sheet  <slug>                        장면별 magi-2 프롬프트표 → shorts/<slug>/higgs_prompts.md
  python tools/clips.py latest <slug> --scene 2 [--dir D]     내려받기 폴더에서 가장 최근 mp4 → clips/scene2.mp4
  python tools/clips.py add    <slug> --scene 2 <파일>         지정한 파일 → clips/scene2.mp4
  python tools/clips.py check  <slug>                        장면마다 클립 유무 · 길이 · 해상도

클립 파일 이름은 clips/scene{N}.mp4 (N = 1부터). render.py 가 자동으로 장면에 깐다.
"""
import argparse
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import SHORTS, ffmpeg_exe, read_json, write_json  # noqa: E402

VIDEO_EXT = (".mp4", ".mov", ".webm")


def info(path):
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, encoding="utf-8", errors="replace")
    err = r.stderr or ""
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    m2 = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", err)
    size = (int(m2.group(1)), int(m2.group(2))) if m2 else (0, 0)
    return {"duration": round(dur, 2), "size": size, "audio": "Audio:" in err}


def load(slug):
    folder = SHORTS / slug
    s = read_json(folder / "short.json", None)
    if not s:
        raise SystemExit(f"{folder / 'short.json'} 없음")
    return folder, s


def full_prompt(s, sc):
    """장면 프롬프트 + 영상 룩(variant.look) 공통 꼬리."""
    p = (sc.get("higgs_prompt") or "").strip()
    try:
        from variant import LOOKS
        look = LOOKS.get((s.get("variant") or {}).get("look"), {})
    except Exception:
        look = {}
    tail = look.get("prompt", "")
    if tail and tail.lower() not in p.lower():
        p = f"{p}, {tail}" if p else tail
    if "9:16" not in p and "vertical" not in p.lower():
        p += ", vertical 9:16"
    return p


def cmd_sheet(a):
    folder, s = load(a.slug)
    m = (s.get("variant") or {}).get("model_label") or "MAGI-2 · 1080p"
    rows = [f"# 힉스필드 프롬프트표 — 모델: {m} (사이트에서 고른 모델 · 다른 모델로 바꾸지 않는다)", "", f"쇼츠: **{s.get('title', '')}** · 화면비 **9:16** · 장면당 5초 안팎", "",
            "> 실존 인물(연예인) 얼굴·이름·로고는 넣지 않는다. 뒷모습·실루엣·손·무대·소품으로 표현.", ""]
    for i, sc in enumerate(s["scenes"], 1):
        clip = folder / "clips" / f"scene{i}.mp4"
        rows += [f"## 장면 {i} — {sc.get('onscreen', '')}", "",
                 f"- 내레이션: {sc.get('narration', '')}",
                 f"- 카메라: {sc.get('camera', '-')} · 길이: {sc.get('clip_seconds', 5)}초 · 클립: {'✅ 있음' if clip.is_file() else '⬜ 없음'}",
                 "", "```", full_prompt(s, sc), "```", ""]
        if sc.get("negative_prompt"):
            rows += [f"- negative: `{sc['negative_prompt']}`", ""]
    out = folder / "higgs_prompts.md"
    out.write_text("\n".join(rows), encoding="utf-8")
    print(f"→ {out}")


def place(folder, s, scene, src, name=None):
    src = Path(src)
    if not src.is_file() or src.suffix.lower() not in VIDEO_EXT:
        raise SystemExit(f"영상 파일이 아님: {src}")
    dst = folder / "clips" / f"scene{scene}{src.suffix.lower()}"
    dst.parent.mkdir(exist_ok=True)
    for ext in VIDEO_EXT:  # 같은 장면의 다른 확장자 파일은 지운다 (render.py 가 헷갈리지 않게)
        old = folder / "clips" / f"scene{scene}{ext}"
        if old != dst and old.is_file():
            old.unlink()
    shutil.copy2(src, dst)
    meta = info(dst)
    sc = s["scenes"][scene - 1]
    sc.setdefault("higgs", {}).update({"file": dst.relative_to(folder).as_posix(), "source_name": name or src.name,
                                      "duration": meta["duration"], "size": f"{meta['size'][0]}x{meta['size'][1]}",
                                      "at": time.strftime("%Y-%m-%d %H:%M")})
    write_json(folder / "short.json", s)
    w, h = meta["size"]
    warn = "" if h > w else "  ⚠️ 세로(9:16)가 아님 — 가운데를 잘라 씀"
    print(f"장면 {scene} ← {src.name} · {meta['duration']}초 · {w}x{h}{warn}")


def cmd_add(a):
    folder, s = load(a.slug)
    place(folder, s, a.scene, a.file)


def cmd_latest(a):
    folder, s = load(a.slug)
    d = Path(a.dir).expanduser()
    files = [p for p in d.glob("*") if p.suffix.lower() in VIDEO_EXT and time.time() - p.stat().st_mtime < a.minutes * 60]
    if not files:
        raise SystemExit(f"{d} 에 최근 {a.minutes}분 안에 받은 영상이 없음")
    place(folder, s, a.scene, max(files, key=lambda p: p.stat().st_mtime))


def cmd_check(a):
    folder, s = load(a.slug)
    have = 0
    for i, sc in enumerate(s["scenes"], 1):
        found = next((folder / "clips" / f"scene{i}{e}" for e in VIDEO_EXT if (folder / "clips" / f"scene{i}{e}").is_file()), None)
        if sc.get("clip") and (folder / sc["clip"]).is_file():
            found = folder / sc["clip"]
        if found:
            have += 1
            m = info(found)
            extra = " · 소리 있음" if m["audio"] else ""
            if sc.get("clip_start"):
                extra += f" · {sc['clip_start']}초부터"
            print(f"장면 {i}: ✅ {found.relative_to(folder).as_posix()} · {m['duration']}초 · {m['size'][0]}x{m['size'][1]}{extra}")
        else:
            print(f"장면 {i}: ⬜ 없음 → 모션그래픽으로 채움")
    print(f"클립 {have}/{len(s['scenes'])}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheet"); p.add_argument("slug"); p.set_defaults(fn=cmd_sheet)
    p = sub.add_parser("check"); p.add_argument("slug"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("add"); p.add_argument("slug"); p.add_argument("--scene", type=int, required=True); p.add_argument("file"); p.set_defaults(fn=cmd_add)
    p = sub.add_parser("latest"); p.add_argument("slug"); p.add_argument("--scene", type=int, required=True)
    p.add_argument("--dir", default=str(Path.home() / "Downloads")); p.add_argument("--minutes", type=float, default=30)
    p.set_defaults(fn=cmd_latest)
    a = ap.parse_args()
    a.fn(a)
