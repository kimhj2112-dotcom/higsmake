"""믹스 스튜디오 — 힉스필드 AI 실사 컷 + HyperFrames 모션그래픽 + 내레이션을 합친 숏폼(9:16)·롱폼(16:9).

`.claude/skills/gko-ai-video-mix` (그코 AI 영상 믹스) 흐름을 이 PC 에 맞게 옮긴 도구. 모션그래픽은 HyperFrames
(`.claude/skills/hyperframes`) 로 만든다. mixes/<slug>/mix.json 형식은 docs/MIX_SCHEMA.md.

  python tools/mix.py env                          준비 확인 (HyperFrames · FFmpeg · ffprobe · 힉스필드 CLI · 글꼴)
  python tools/mix.py new <slug> --job <job_id> [--title T]
                                                   사이트 요청(data/mix_jobs/<job>/request.json) → mixes/<slug>/mix.json · inputs/ · presenter/
  python tools/mix.py voice <slug> [--engine edge|eleven] [--voice calm_m]
                                                   scenes[].text → voice.mp3 · voice.srt · 장면 시작/끝 시간
  python tools/mix.py clips <slug> [--dry-run] [--scenes 1,4]
                                                   kind=ai 장면을 힉스필드 CLI 로 (mix.json model · 한도 clip_budget)
  python tools/mix.py motion-plan <slug>           모션 구간 표(모션 시간 at·dur) + motion/ HyperFrames 프로젝트 뼈대
  python tools/mix.py motion <slug> [--draft] [--snap 1.2,5]
                                                   motion/ 을 lint → 렌더(motion.mp4) 또는 확인 캡처(stills/)
  python tools/mix.py assemble <slug>              장면 이어 붙이기 + 소리 + 자막 → final.mp4 · final_sub.mp4 · thumb.jpg
  python tools/mix.py pack <slug>                  캡컷 편집용 묶음 → capcut/ (장면별 영상 · 음성 · 배경음 · 자막 · 순서표) + capcut.zip
  python tools/mix.py index                        mixes/index.json 다시 만들기
  python tools/mix.py styles                       스킬 부록 A(모션 스타일 59개) → assets/mix_styles.json
"""
import argparse
import asyncio
import csv
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, read_json, write_json  # noqa: E402

MIXES = ROOT / "mixes"
INDEX = MIXES / "index.json"
SKILL = ROOT / ".claude" / "skills" / "gko-ai-video-mix" / "SKILL.md"
FONT_DIR = ROOT / "data" / "fonts"
FONT_URL = "https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/public/static/Pretendard-ExtraBold.otf"  # 스킬의 gh 경로는 404
FPS = 30
SR = 44100
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080)}
SLUG_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+$")
GAP = 0.14  # 장면 사이 숨


# ───────────────────────── 공통 ─────────────────────────
def find_tool(name):
    """PATH → winget 으로 깐 FFmpeg → (ffmpeg 만) imageio-ffmpeg."""
    exe = shutil.which(name)
    if exe:
        return exe
    local = os.environ.get("LOCALAPPDATA", "")
    for p in glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin", name + ".exe")):
        return p
    if name == "ffmpeg":
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pass
    return None


def ff():
    exe = find_tool("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg 없음 — winget install --id Gyan.FFmpeg -e")
    return exe


def hf_env():
    env = dict(os.environ, HYPERFRAMES_SKIP_SKILLS="1", HYPERFRAMES_NO_UPDATE_CHECK="1")
    for name, key in (("ffmpeg", "HYPERFRAMES_FFMPEG_PATH"), ("ffprobe", "HYPERFRAMES_FFPROBE_PATH")):
        exe = find_tool(name)
        if exe:
            env[key] = exe
            env["PATH"] = str(Path(exe).parent) + os.pathsep + env.get("PATH", "")
    return env


def hyperframes():
    exe = shutil.which("hyperframes")
    if not exe:
        raise SystemExit("HyperFrames CLI 없음 — npm install -g hyperframes")
    return exe


def run(cmd, cwd=None, env=None, check=True):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, capture_output=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise SystemExit(f"실패: {' '.join(str(c) for c in cmd[:3])} …\n{(r.stderr or r.stdout)[-1500:]}")
    return r


def load(slug):
    if not SLUG_RE.match(slug or ""):
        raise SystemExit(f"slug 형식이 아님: {slug}")
    folder = MIXES / slug
    m = read_json(folder / "mix.json", None)
    if not m:
        raise SystemExit(f"{folder / 'mix.json'} 없음")
    return folder, m


def save(folder, m):
    m["updated"] = datetime.now().isoformat(timespec="seconds")
    write_json(folder / "mix.json", m)


def size_of(m):
    return SIZES.get(m.get("aspect") or ("16:9" if m.get("format") == "long" else "9:16"), SIZES["9:16"])


def vertical(m):
    w, h = size_of(m)
    return h > w


def duration(path):
    r = subprocess.run([ff(), "-hide_banner", "-i", str(path)], capture_output=True, encoding="utf-8", errors="replace")
    mm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
    return int(mm.group(1)) * 3600 + int(mm.group(2)) * 60 + float(mm.group(3)) if mm else 0.0


def hex_color(c, default="#000000"):
    c = str(c or default).strip()
    return c if re.fullmatch(r"#[0-9a-fA-F]{6}", c) else default


def style_colors(m):
    c = (m.get("style") or {}).get("colors") or {}
    return {k: hex_color(c.get(k), d) for k, d in
            (("bg", "#0B0B0B"), ("line", "#F5F5F2"), ("accent", "#B6F23C"), ("accent2", "#2F7DE1"), ("text", "#F5F5F2"))}


# ───────────────────────── env ─────────────────────────
def cmd_env(a):
    ok = True
    for name in ("ffmpeg", "ffprobe"):
        p = find_tool(name)
        print(f"{'✓' if p else '✗'} {name:10} {p or '없음 — winget install --id Gyan.FFmpeg -e'}")
        ok &= bool(p) or name == "ffprobe"
    hfx = shutil.which("hyperframes")
    v = run([hfx, "--version"], env=hf_env(), check=False).stdout.strip() if hfx else ""
    print(f"{'✓' if hfx else '✗'} hyperframes {v or '없음 — npm install -g hyperframes'}")
    hg = shutil.which("higgsfield") or shutil.which("hf")
    print(f"{'✓' if hg else '!'} higgsfield {hg or '없음 (AI 컷은 ego 브라우저로 만들거나 모션만 모드)'}")
    try:
        import edge_tts  # noqa: F401
        print("✓ edge-tts")
    except ImportError:
        print("✗ edge-tts — pip install edge-tts")
        ok = False
    try:
        from eleven import api_key
        print(f"{'✓' if api_key() else '·'} 일레븐랩스 키 {'있음' if api_key() else '없음 (edge-tts 사용)'}")
    except Exception:
        pass
    font = ensure_font()
    print(f"{'✓' if font else '!'} 자막 글꼴 {font or 'Pretendard 받기 실패 → 맑은 고딕'}")
    for s in ("gko-ai-video-mix", "hyperframes", "hyperframes-cli", "media-use"):
        p = ROOT / ".claude" / "skills" / s / "SKILL.md"
        print(f"{'✓' if p.is_file() else '✗'} 스킬 {s}")
    return 0 if ok and hfx else 1


def ensure_font():
    f = FONT_DIR / "Pretendard-ExtraBold.otf"
    if not f.is_file():
        try:
            FONT_DIR.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(FONT_URL, timeout=60) as r:
                data = r.read()
            if len(data) > 100_000:
                f.write_bytes(data)
        except OSError:
            return None
    return f if f.is_file() else None


# ───────────────────────── voice ─────────────────────────
def scene_text(sc):
    return " ".join(str(sc.get("text") or "").split())


def tts_edge(text, voice, rate_pct, pitch, mp3):
    from render import _tts, decode, restore_punct, trim
    words = asyncio.run(_tts(text, voice, f"{rate_pct:+d}%", mp3, pitch))
    return trim(decode(mp3), restore_punct(words, text))


def tts_eleven(text, voice_id, key, mp3):
    from render import decode, trim
    from eleven import MODEL, call
    data = call(f"/text-to-speech/{voice_id}?output_format=mp3_44100_128", key,
                {"text": text, "model_id": MODEL, "voice_settings": {"stability": 0.45, "similarity_boost": 0.8}})
    mp3.write_bytes(data)
    sig, _ = trim(decode(mp3), [])
    return sig, []


def cmd_voice(a):
    from render import chunk_words, clean_caption, srt_time
    from variant import VOICES
    folder, m = load(a.slug)
    scenes = [sc for sc in m.get("scenes", []) if scene_text(sc)]
    if not scenes:
        raise SystemExit("scenes[].text 가 비어 있음")
    vk = a.voice or (m.get("voice") or {}).get("preset") or "calm_m"
    preset = VOICES.get(vk, VOICES["calm_m"])
    engine = a.engine or (m.get("voice") or {}).get("engine") or "edge"
    tmp = folder / "_tmp" / "voice"
    tmp.mkdir(parents=True, exist_ok=True)
    override = folder / "voice_override.mp3"
    pieces = []
    if override.is_file():  # 직접 녹음·외부에서 만든 음성 하나 → 글자 수 비율로 장면을 나눈다
        from render import decode
        sig = decode(override)
        total_chars = sum(len(scene_text(sc).replace(" ", "")) for sc in scenes) or 1
        t0 = 0
        for sc in scenes:
            n = int(len(sig) * len(scene_text(sc).replace(" ", "")) / total_chars)
            pieces.append((sig[t0:t0 + n], []))
            t0 += n
        engine = "override"
    else:
        key, voice_id = "", ""
        if engine == "eleven":
            from eleven import api_key, call
            key = api_key()
            if key:
                try:
                    vs = json.loads(call("/voices", key)).get("voices", [])
                    want = [n.lower() for n in preset["eleven"]["names"]]
                    pick = next((v for n in want for v in vs if v["name"].split()[0].lower() == n), vs[0] if vs else None)
                    voice_id = pick["voice_id"] if pick else ""
                except Exception as e:  # noqa: BLE001
                    print(f"! 일레븐랩스 목소리 목록 실패 → edge-tts: {e}")
            if not voice_id:
                engine = "edge"
        rate = int(round((float((m.get("voice") or {}).get("speed") or preset.get("speed", 1.0)) - 1) * 100))
        for i, sc in enumerate(scenes, 1):
            mp3 = tmp / f"s{i}.mp3"
            if engine == "eleven":
                pieces.append(tts_eleven(scene_text(sc), voice_id, key, mp3))
            else:
                pieces.append(tts_edge(scene_text(sc), preset["edge"]["name"], rate, preset["edge"].get("pitch", "+0Hz"), mp3))
    gap = np.zeros(int(GAP * SR), dtype=np.float32)
    lead = np.zeros(int(0.25 * SR), dtype=np.float32)
    tail = np.zeros(int(0.7 * SR), dtype=np.float32)
    parts, subs, t = [lead], [], 0.25
    max_chars = 14 if vertical(m) else 22
    for k, (sc, (sig, words)) in enumerate(zip(scenes, pieces)):
        d = len(sig) / SR
        start = 0.0 if k == 0 else t
        for s0, s1, txt in chunk_words(words, scene_text(sc), t, t + d, max_chars=max_chars):
            subs.append((max(t, min(s0, t + d)), max(t, min(s1, t + d)), clean_caption(txt)))  # 장면 밖으로 넘치지 않게
        t += d
        parts.append(sig)
        if k < len(scenes) - 1:
            parts.append(gap)
            t += GAP
        sc["start"], sc["end"] = round(start, 3), round(t, 3)
    parts.append(tail)
    total = t + 0.7
    scenes[-1]["end"] = round(total, 3)
    subs = [s for s in subs if s[1] - s[0] > 0.05]
    for i in range(len(subs) - 1):  # 겹치지 않게
        if subs[i][1] > subs[i + 1][0]:
            subs[i] = (subs[i][0], subs[i + 1][0], subs[i][2])
    full = np.concatenate(parts)
    wav = tmp / "voice.wav"
    from render import write_wav
    write_wav(wav, np.stack([full, full], axis=1))
    run([ff(), "-y", "-v", "error", "-i", wav, "-c:a", "libmp3lame", "-b:a", "192k", folder / "voice.mp3"])
    with open(folder / "voice.srt", "w", encoding="utf-8") as f:
        for i, (s0, s1, txt) in enumerate(subs, 1):
            f.write(f"{i}\n{srt_time(s0)} --> {srt_time(s1)}\n{txt}\n\n")
    m["scenes"] = scenes
    m["duration"] = round(total, 3)
    m["voice"] = {**(m.get("voice") or {}), "preset": vk, "engine": engine, "file": "voice.mp3", "srt": "voice.srt"}
    save(folder, m)
    target = float(m.get("target_seconds") or 0)
    print(f"음성 {total:.2f}초 ({engine} · {preset['label']}) · 장면 {len(scenes)}개"
          + (f" · 목표 {target:g}초 대비 {total - target:+.1f}초" if target else ""))
    for sc in scenes:
        print(f"  #{sc.get('n')} {sc['start']:6.2f}–{sc['end']:6.2f}  {sc.get('kind', '?'):8} {scene_text(sc)[:40]}")


# ───────────────────────── clips (힉스필드) ─────────────────────────
def clip_prompt(m, sc):
    p = str(sc.get("prompt") or "").strip()
    c = style_colors(m)
    tail = []
    if "#" not in p and "shadows" not in p.lower():
        tail.append(f"color palette: deep {c['bg']} shadows with {c['accent']} highlights")
    if "cinematic" not in p.lower():
        tail.append("realistic cinematic")
    if "no text" not in p.lower():
        tail.append("No text, no subtitles, no logos")
    asp = m.get("aspect") or "9:16"
    if asp not in p:
        tail.append(f"{'vertical' if asp == '9:16' else 'horizontal'} {asp}")
    return ", ".join([p] + tail) if p else ", ".join(tail)


def model_args(m, sc):
    import higgs_models
    jt, args = higgs_models.cli_args(m.get("model") or higgs_models.DEFAULT_MODEL)
    args = list(args)
    if "--aspect_ratio" in args:
        args[args.index("--aspect_ratio") + 1] = m.get("aspect") or "9:16"
    return jt, ["--prompt", clip_prompt(m, sc), *args]


def has_clip(folder, sc):
    c = sc.get("clip")
    return bool(c) and (folder / c).is_file()


def cmd_clips(a):
    import higgs_cli as H
    folder, m = load(a.slug)
    scenes = m.get("scenes", [])
    ai = [sc for sc in scenes if sc.get("kind") == "ai"]
    if a.scenes:
        want_n = {int(x) for x in a.scenes.split(",") if x.strip()}
        todo = [sc for sc in ai if sc.get("n") in want_n]
    else:
        # 같은 컷을 두 장면에 쓰는 경우(clip_from) 는 원본 장면만 만든다
        todo = [sc for sc in ai if not has_clip(folder, sc) and not sc.get("clip_from")]
    if not todo:
        print("만들 AI 컷 없음")
        return 0
    used = int((m.get("credits") or {}).get("clips_made", 0))
    budget = max(0, int(m.get("clip_budget", len(todo))) - used)
    try:
        bal, plan = H.credits()
        jt, args = model_args(m, todo[0])
        out = H.hf("generate", "cost", jt, *args)
        per = float(re.search(r"([\d.]+)\s*credits?", out).group(1))
    except (H.CliError, AttributeError) as e:
        print(f"힉스필드 CLI 사용 불가: {e}")
        return 2
    can = min(budget, int(bal // per) if per else budget, len(todo))
    plan_sc = todo[:can]
    cr = m.setdefault("credits", {})
    cr.update({"plan": plan, "per_clip": per, "before": cr.get("before", bal), "model": m.get("model")})
    print(f"요금제 {plan} · 남은 {bal:g} · 컷당 {per:g} · 한도 {budget} → 이번 {len(plan_sc)}컷: "
          f"{[sc.get('n') for sc in plan_sc]}" + (f" (건너뜀 {[sc.get('n') for sc in todo[can:]]})" if todo[can:] else ""))
    if a.dry_run:
        for sc in plan_sc:
            print(f"  #{sc.get('n')}: {clip_prompt(m, sc)[:140]}…")
        save(folder, m)
        return 0
    if not plan_sc:
        save(folder, m)
        return 3
    jobs = {}
    for sc in plan_sc:
        jt, args = model_args(m, sc)
        try:
            ids = H.job_ids(H.hf_json("generate", "create", jt, *args))
            if not ids:
                raise H.CliError("작업 id 를 못 읽음")
            jobs[sc["n"]] = ids[0]
            sc["higgs"] = {"job_id": ids[0], "prompt": clip_prompt(m, sc), "status": "running", "credits": per}
            print(f"  #{sc['n']} 시작 {ids[0]}")
        except H.CliError as e:
            sc["higgs"] = {"status": "failed", "error": str(e)[:200]}
            print(f"  #{sc['n']} 실패: {e}")
    save(folder, m)
    for sc in plan_sc:
        jid = jobs.get(sc["n"])
        if not jid:
            continue
        try:
            d = H.wait_job(jid)
            dst = folder / "clips" / f"scene{sc['n']}.mp4"
            H.download(d["result_url"], dst)
            sc["clip"] = f"clips/scene{sc['n']}.mp4"
            sc["higgs"]["status"] = "ok"
            cr["clips_made"] = int(cr.get("clips_made", 0)) + 1
        except (H.CliError, OSError) as e:
            sc["higgs"].update({"status": "failed", "error": str(e)[:200]})
            print(f"  #{sc['n']} 실패: {e}")
        save(folder, m)
    for sc in scenes:  # 한 컷 두 번 쓰기
        src = next((x for x in scenes if x.get("n") == sc.get("clip_from")), None)
        if src and src.get("clip"):
            sc["clip"] = src["clip"]
    try:
        cr["after"] = H.credits()[0]
    except H.CliError:
        pass
    save(folder, m)
    print(f"완료 · 남은 크레딧 {cr.get('after', '?')}")
    return 0


# ───────────────────────── motion (HyperFrames) ─────────────────────────
def motion_segments(m):
    """모션으로 그릴 장면 → 모션 시간축(at·dur). ai 인데 클립이 없는 장면도 모션으로 메운다."""
    segs, at = [], 0.0
    folder = MIXES / m["slug"]
    for sc in m.get("scenes", []):
        if sc.get("kind") == "ai" and has_clip(folder, sc):
            continue
        if "start" not in sc:
            raise SystemExit("먼저 python tools/mix.py voice <slug> 로 장면 시간을 정하세요")
        dur = round(sc["end"] - sc["start"], 3)
        segs.append({"scene": sc.get("n"), "at": round(at, 3), "dur": dur, "kind": sc.get("kind"),
                     "text": scene_text(sc), "fallback": sc.get("kind") == "ai"})
        at += dur
    return segs, round(at, 3)


def cmd_motion_plan(a):
    folder, m = load(a.slug)
    segs, total = motion_segments(m)
    m["motion"] = {**(m.get("motion") or {}), "segments": segs, "duration": total, "project": "motion"}
    save(folder, m)
    proj = folder / "motion"
    if not (proj / "index.html").is_file():
        w, h = size_of(m)
        run([hyperframes(), "init", "motion", "--non-interactive", "--skip-skills",
             "--resolution", "portrait" if h > w else "landscape"], cwd=folder, env=hf_env())
        print(f"HyperFrames 프로젝트 만듦: {proj}")
    if (folder / "presenter").is_dir():  # 강사 그림은 motion/assets/presenter/ 에서 상대 경로로 쓴다
        shutil.copytree(folder / "presenter", proj / "assets" / "presenter", dirs_exist_ok=True)
        print(f"강사 파일 → motion/assets/presenter/ ({', '.join(p.name for p in (proj / 'assets' / 'presenter').iterdir())})")
    c = style_colors(m)
    print(f"모션 전체 {total:.2f}초 · 구간 {len(segs)}개 · 배경 {c['bg']} · 강조 {c['accent']}")
    print("  scene  at(모션 시간)  dur   내용")
    for s in segs:
        print(f"  #{s['scene']:<4} {s['at']:8.3f}  {s['dur']:6.3f}  {'[AI 대체] ' if s['fallback'] else ''}{s['text'][:44]}")
    print("→ motion/index.html 의 data-duration 을 전체 길이로, 각 구간을 위 at·dur 에 맞춰 쓴다 (data-start=at).")


def cmd_motion(a):
    folder, m = load(a.slug)
    proj = folder / "motion"
    if not (proj / "index.html").is_file():
        raise SystemExit("motion/index.html 없음 — 먼저 motion-plan")
    env = hf_env()
    lint = run([hyperframes(), "lint", "."], cwd=proj, env=env, check=False)
    print((lint.stdout or lint.stderr).strip()[-1200:])
    if a.snap:
        out = folder / "stills"
        r = run([hyperframes(), "snapshot", ".", "--at", a.snap, "--no-end", "-o", out], cwd=proj, env=env, check=False)
        print((r.stdout or r.stderr).strip()[-800:])
        print(f"확인 캡처 → {out}")
        return 0
    q = "draft" if a.draft else "looks"
    r = run([hyperframes(), "render", "-o", folder / "motion.mp4", "--fps", str(FPS), "-q", q], cwd=proj, env=env, check=False)
    tail = (r.stdout or "")[-1500:] + (r.stderr or "")[-800:]
    print(tail)
    if r.returncode != 0 or not (folder / "motion.mp4").is_file():
        raise SystemExit("HyperFrames 렌더 실패")
    m.setdefault("motion", {})["rendered"] = datetime.now().isoformat(timespec="seconds")
    save(folder, m)
    print(f"motion.mp4 {duration(folder / 'motion.mp4'):.2f}초")


# ───────────────────────── assemble ─────────────────────────
def seg_filter(w, h):
    return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},setsar=1,format=yuv420p"


def make_segment(folder, m, sc, prev, nxt, out, frames):
    w, h = size_of(m)
    need = frames / FPS
    bg = style_colors(m)["bg"].lstrip("#")
    fades = []
    if sc.get("_src") == "ai":
        if prev and prev.get("_src") != "ai":
            fades.append(f"fade=t=in:st=0:d=0.35:c=0x{bg}")
        if not nxt:
            fades.append(f"fade=t=out:st={max(0, need - 0.5):.3f}:d=0.5")
        elif nxt.get("_src") != "ai":
            fades.append(f"fade=t=out:st={max(0, need - 0.5):.3f}:d=0.5:c=0x{bg}")
    if sc["_src"] == "ai":
        clip = folder / sc["clip"]
        cs = float(sc.get("clip_start") or 0)
        have = max(0.1, duration(clip) - cs)
        slow = min(1.25, max(1.0, need / have))  # 0.8배 속도까지 늘리고, 모자라면 끝 프레임을 잡아 둔다
        vf = f"trim=start={cs:.3f},setpts=(PTS-STARTPTS)*{slow:.4f},{seg_filter(w, h)},tpad=stop_mode=clone:stop_duration={need + 1:.2f}"
        src = ["-i", clip]
    elif sc["_src"] == "motion":
        at = sc["_at"]
        vf = f"trim=start={at:.3f},setpts=PTS-STARTPTS,{seg_filter(w, h)},tpad=stop_mode=clone:stop_duration={need + 1:.2f}"
        src = ["-i", folder / "motion.mp4"]
    else:  # 아무 재료도 없으면 스타일 배경색
        vf = seg_filter(w, h)
        src = ["-f", "lavfi", "-i", f"color=c=0x{bg}:s={w}x{h}:r={FPS}"]
    vf = ",".join([vf] + fades)
    run([ff(), "-y", "-v", "error", *src, "-vf", vf, "-frames:v", str(frames), "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), out])


def ass_time(x):
    cs = int(round(x * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def wrap_line(text, limit):
    text = re.sub(r"[.,]+$", "", text.strip())
    if len(text) <= limit or " " not in text:
        return text
    words = text.split(" ")
    best, cut = None, 1
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        score = abs(len(a) - len(b))
        if best is None or score < best:
            best, cut = score, i
    return " ".join(words[:cut]).rstrip(",.") + r"\N" + " ".join(words[cut:])


def write_ass(folder, m, out):
    w, h = size_of(m)
    vert = h > w
    font = "Pretendard ExtraBold" if ensure_font() else "Malgun Gothic"
    size = 80 if vert else 60
    margin_lr = int(w * 0.06)
    margin_v = int(h * (0.24 if vert else 0.08))
    limit = 14 if vert else 22
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 2\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Default,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,4,1,2,"
            f"{margin_lr},{margin_lr},{margin_v},1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    lines = []
    srt = (folder / "voice.srt").read_text(encoding="utf-8")
    for block in re.split(r"\n\s*\n", srt.strip()):
        rows = block.strip().splitlines()
        if len(rows) < 3:
            continue
        mm = re.match(r"(\d+):(\d+):(\d+),(\d+)\s*-->\s*(\d+):(\d+):(\d+),(\d+)", rows[1])
        if not mm:
            continue
        g = [int(x) for x in mm.groups()]
        s0 = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        s1 = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        lines.append(f"Dialogue: 0,{ass_time(s0)},{ass_time(s1)},Default,,0,0,0,,{wrap_line(' '.join(rows[2:]), limit)}")
    out.write_text(head + "\n".join(lines) + "\n", encoding="utf-8-sig")


def build_audio(folder, m, total, out):
    voice = folder / "voice.mp3"
    music = next((p for p in (folder / "music" / "bgm.mp3", folder / "music" / "bgm.wav") if p.is_file()), None)
    bgm_mode = (m.get("music") or {}).get("mode", "synth")
    if not music and bgm_mode != "none":
        from render import synth_bgm, write_wav
        sig = synth_bgm(total + 1, (m.get("music") or {}).get("preset", "ambient"), seed=len(m.get("slug", "")))
        sig = sig if sig.ndim == 2 else np.stack([sig, sig], axis=1)
        music = folder / "_tmp" / "bgm.wav"
        write_wav(music, sig)
    if not music or bgm_mode == "none":
        run([ff(), "-y", "-v", "error", "-i", voice, "-af", f"apad=whole_dur={total:.3f}", "-t", f"{total:.3f}",
             "-c:a", "aac", "-b:a", "192k", out])
        return
    vol = float((m.get("music") or {}).get("volume", 0.22))
    fc = (f"[1:a]volume={vol},afade=t=in:d=0.8,afade=t=out:st={max(0, total - 1.5):.2f}:d=1.5[s];"
          f"[s][0:a]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[d];"
          f"[0:a]apad=whole_dur={total:.3f}[v];[v][d]amix=inputs=2:duration=first:normalize=0[a]")
    run([ff(), "-y", "-v", "error", "-i", voice, "-stream_loop", "-1", "-i", music, "-filter_complex", fc,
         "-map", "[a]", "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", out])


def cmd_assemble(a):
    folder, m = load(a.slug)
    scenes = m.get("scenes", [])
    if not scenes or "end" not in scenes[-1]:
        raise SystemExit("먼저 voice")
    segs = {s["scene"]: s for s in (m.get("motion") or {}).get("segments", [])}
    has_motion = (folder / "motion.mp4").is_file()
    for sc in scenes:
        if sc.get("kind") == "ai" and has_clip(folder, sc):
            sc["_src"] = "ai"
        elif has_motion and sc.get("n") in segs:
            sc["_src"], sc["_at"] = "motion", segs[sc["n"]]["at"]
        else:
            sc["_src"] = "color"
            print(f"! #{sc.get('n')} 재료 없음 → 배경색 (motion-plan·motion 을 다시 돌리세요)")
    tmp = folder / "_tmp" / "seg"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    files = []
    for i, sc in enumerate(scenes):
        f0, f1 = round(sc["start"] * FPS), round(sc["end"] * FPS)
        out = tmp / f"seg{i + 1:02d}.mp4"
        make_segment(folder, m, sc, scenes[i - 1] if i else None, scenes[i + 1] if i + 1 < len(scenes) else None, out, max(1, f1 - f0))
        files.append(out)
        print(f"  #{sc.get('n')} {sc['_src']:6} {(f1 - f0) / FPS:5.2f}초")
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in files), encoding="utf-8")
    run([ff(), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "../video.mp4"], cwd=tmp)
    total = round(scenes[-1]["end"] * FPS) / FPS
    build_audio(folder, m, total, folder / "_tmp" / "audio.m4a")
    run([ff(), "-y", "-v", "error", "-i", folder / "_tmp" / "video.mp4", "-i", folder / "_tmp" / "audio.m4a",
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", folder / "final.mp4"])
    # 자막 버전
    write_ass(folder, m, folder / "_tmp" / "voice.ass")
    fdir = folder / "_tmp" / "fonts"
    fdir.mkdir(exist_ok=True)
    if ensure_font():
        shutil.copy2(FONT_DIR / "Pretendard-ExtraBold.otf", fdir / "Pretendard-ExtraBold.otf")
    run([ff(), "-y", "-v", "error", "-i", "final.mp4", "-vf", "subtitles=_tmp/voice.ass:fontsdir=_tmp/fonts",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy",
         "-movflags", "+faststart", "final_sub.mp4"], cwd=folder)
    shutil.copy2(folder / "_tmp" / "voice.ass", folder / "voice.ass")
    first_ai = next((sc for sc in scenes if sc["_src"] == "ai"), scenes[0])
    run([ff(), "-y", "-v", "error", "-ss", f"{first_ai['start'] + 0.8:.2f}", "-i", folder / "final.mp4", "-frames:v", "1",
         "-vf", "scale=540:-2" if vertical(m) else "scale=960:-2", folder / "thumb.jpg"])
    for sc in scenes:
        sc.pop("_src", None)
        sc.pop("_at", None)
    m["outputs"] = {"final": "final.mp4", "final_sub": "final_sub.mp4", "thumb": "thumb.jpg", "voice": "voice.mp3",
                    "srt": "voice.srt", "ass": "voice.ass", "seconds": round(total, 2), "made": datetime.now().isoformat(timespec="seconds")}
    if m.get("status") not in ("done",):
        m["status"] = "assembled"
    save(folder, m)
    cmd_index(None)
    print(f"완성 final.mp4 · final_sub.mp4 ({total:.2f}초, {'x'.join(map(str, size_of(m)))})")


# ───────────────────────── pack (캡컷) ─────────────────────────
def cmd_pack(a):
    folder, m = load(a.slug)
    seg = folder / "_tmp" / "seg"
    if not (folder / "final.mp4").is_file() or not seg.is_dir():
        raise SystemExit("먼저 assemble")
    out = folder / "capcut"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    rows = []
    for i, sc in enumerate(m["scenes"], 1):
        src = seg / f"seg{i:02d}.mp4"
        kind = "ai" if sc.get("kind") == "ai" and has_clip(folder, sc) else "motion"
        name = f"{i:02d}_{kind}_scene{sc.get('n', i)}.mp4"
        if src.is_file():
            shutil.copy2(src, out / name)
        rows.append([i, f"{sc['start']:.3f}", f"{sc['end']:.3f}", f"{sc['end'] - sc['start']:.3f}", kind, name, scene_text(sc)])
    for src, name in ((folder / "voice.mp3", "voice.mp3"), (folder / "voice.srt", "captions.srt"),
                      (folder / "final.mp4", "reference_final.mp4"), (folder / "motion.mp4", "motion_full.mp4")):
        if src.is_file():
            shutil.copy2(src, out / name)
    for p in (folder / "music" / "bgm.mp3", folder / "_tmp" / "bgm.wav"):
        if p.is_file():
            shutil.copy2(p, out / ("bgm" + p.suffix))
            break
    clips = folder / "clips"
    if clips.is_dir():
        (out / "raw_ai_clips").mkdir()
        for p in clips.glob("*.mp4"):
            shutil.copy2(p, out / "raw_ai_clips" / p.name)
    with open(out / "timeline.csv", "w", encoding="utf-8-sig", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["순서", "시작", "끝", "길이", "종류", "파일", "대사"])
        wr.writerows(rows)
    w, h = size_of(m)
    (out / "README.txt").write_text(
        f"캡컷 편집용 묶음 — {m.get('title', m['slug'])}\n\n"
        f"1. 캡컷에서 새 프로젝트를 {w}x{h} ({m.get('aspect', '9:16')}) 로 만든다.\n"
        "2. 01_, 02_ … 순서대로 영상 트랙에 이어 놓는다 (각 파일이 그 장면 길이에 딱 맞게 잘려 있다).\n"
        "3. voice.mp3 를 0초에 놓는다. bgm 은 아래 트랙에, 볼륨 20% 안팎.\n"
        "4. 자막: captions.srt 를 불러오거나 캡컷 자동 자막.\n"
        "5. reference_final.mp4 는 비교용 완성본, raw_ai_clips/ 는 자르기 전 힉스필드 원본.\n"
        "timeline.csv 에 장면별 시작·끝·대사가 있다.\n", encoding="utf-8")
    z = folder / "capcut.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
        for p in out.rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(out))
    m.setdefault("outputs", {})["capcut"] = "capcut/"
    m["outputs"]["capcut_zip"] = "capcut.zip"
    save(folder, m)
    cmd_index(None)
    print(f"캡컷 묶음 {out} ({len(rows)}장면) · {z.name} {z.stat().st_size / 1e6:.1f}MB")


# ───────────────────────── new (사이트 요청 → mix.json) ─────────────────────────
JOB_INPUTS = ROOT / "data" / "mix_jobs"
MAKELONG = Path(os.environ.get("MAKELONG_DIR", str(Path.home() / "makelong")))
MAKELONG_CAST = Path(os.environ.get("LOCALAPPDATA", "")) / "makelong" / "cast"


def saturation(h):
    import colorsys
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    _, light, sat = colorsys.rgb_to_hls(r, g, b)
    return sat * (1 - abs(2 * light - 1))


def luma(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def style_from_catalog(sid):
    cat = read_json(ROOT / "assets" / "mix_styles.json", {"groups": []})
    for g in cat["groups"]:
        for s in g["styles"]:
            if s["id"] == sid:
                c = s["colors"] + ["#FFFFFF"] * 5
                # 표의 색 순서는 배경 → 글자·선 → 강조. 강조는 나머지 중 가장 선명한(채도 높은) 색
                rest = sorted(s["colors"][2:] or [c[2]], key=saturation, reverse=True) + [c[1]]
                ink = max(s["colors"][1:] or [c[1]], key=lambda h: abs(luma(h) - luma(c[0])))  # 배경과 가장 대비가 큰 색 = 글자
                return {"id": s["id"], "n": s["n"], "name": s["name"], "fonts": s["fonts"], "look": s["look"], "ai_link": s["ai"],
                        "palette": s["colors"],
                        "colors": {"bg": c[0], "line": ink, "text": ink, "accent": rest[0], "accent2": rest[1]}}
    return None


def copy_presenter(req, dst):
    """makelong 에서 고른 강사(AI 강사 보관함 · 영상별 강사 포즈) 또는 올린 인물 사진 → mixes/<slug>/presenter/."""
    p = req.get("presenter") or {}
    if not p:
        return None
    dst.mkdir(parents=True, exist_ok=True)
    out = {"source": p.get("src"), "files": [], "label": p.get("label", "")}
    if p.get("src") == "cast":
        d = MAKELONG_CAST / p["set"]
        meta = next((c for c in (read_json(d / "cast.json", {}) or {}).get("candidates", []) if c.get("id") == p["id"]), {})
        for name, as_name in ((f"{p['id']}_cut.png", "presenter.png"), (f"{p['id']}.png", "presenter_original.png"),
                              (f"{p['id']}_anim.webm", "presenter_anim.webm"), (f"{p['id']}_anim.mp4", "presenter_anim.mp4")):
            if (d / name).is_file():
                shutil.copy2(d / name, dst / as_name)
                out["files"].append(as_name)
        out.update(persona=meta.get("persona"), anim_cut=bool((meta.get("anim") or {}).get("cut")),
                   note="presenter.png = 배경 뺀 그림(없으면 original). presenter_anim.* = 5초 움직이는 영상"
                        + ("(배경 뺌)" if (meta.get("anim") or {}).get("cut") else "(배경 있음 → 둥근 창 안에)"))
    elif p.get("src") == "presenter":
        d = MAKELONG / "videos" / p["slug"] / "presenter"
        for f in sorted(d.glob("*.png")):
            shutil.copy2(f, dst / f.name)
            out["files"].append(f.name)
        out["note"] = "makelong 영상의 강사 포즈 (front·explain·point·welcome·think·board 등, 배경 투명)"
    elif p.get("src") == "upload":
        for name in p.get("files", []):
            f = JOB_INPUTS / req["job_id"] / "uploads" / Path(name).name
            if f.is_file():
                shutil.copy2(f, dst / f.name)
                out["files"].append(f.name)
        out["note"] = "사용자가 올린 인물 사진 (본인이거나 사용 허락 확인함). 배경이 있으면 둥근 카드로"
    return out


def cmd_new(a):
    if not SLUG_RE.match(a.slug):
        raise SystemExit("slug 는 YYYY-MM-DD-영문-소문자-하이픈")
    req = read_json(JOB_INPUTS / a.job / "request.json", None)
    if not req:
        raise SystemExit(f"요청 없음: data/mix_jobs/{a.job}/request.json")
    folder = MIXES / a.slug
    if (folder / "mix.json").is_file() and not a.force:
        raise SystemExit(f"이미 있음: {folder} (--force 로 덮어쓰기)")
    folder.mkdir(parents=True, exist_ok=True)
    up = JOB_INPUTS / a.job / "uploads"
    if up.is_dir():
        shutil.copytree(up, folder / "inputs", dirs_exist_ok=True)
    style = style_from_catalog(req.get("style_id") or "") or {"id": "custom", "name": "직접 정의", "colors": {}}
    if req.get("style_custom"):
        style["custom"] = req["style_custom"]
    aspect = "16:9" if req.get("format") == "long" else "9:16"
    m = {
        "slug": a.slug, "title": a.title or req.get("topic") or a.slug, "job_id": a.job, "status": "planning",
        "created": datetime.now().isoformat(timespec="seconds"),
        "format": req.get("format", "short"), "aspect": aspect, "target_seconds": req.get("target_seconds"),
        "topic": req.get("topic", ""), "script_input": req.get("script", ""),
        "credit_mode": req.get("credit_mode", "balance"), "clip_budget": int(req.get("clip_budget", 4)),
        "model": req.get("model") or "magi_2:1080p", "style": style,
        "voice": {"preset": req.get("voice", "calm_m"), "engine": req.get("voice_engine", "edge")},
        "music": {"mode": req.get("music", "synth"), "preset": req.get("music_preset", "ambient")},
        "presenter": copy_presenter(req, folder / "presenter"),
        "template": req.get("template"), "refs": req.get("refs", []), "materials": req.get("materials", []),
        "capcut": bool(req.get("capcut")), "scenes": [],
    }
    save(folder, m)
    cmd_index(None)
    print(f"{folder / 'mix.json'} · {aspect} · 스타일 {style.get('name')} · 모델 {m['model']} · AI 컷 한도 {m['clip_budget']}"
          + (f" · 강사 {len(m['presenter']['files'])}파일" if m["presenter"] else ""))


# ───────────────────────── index · styles ─────────────────────────
def cmd_index(a):
    items = []
    for f in sorted(MIXES.glob("*/mix.json"), reverse=True):
        m = read_json(f, {})
        o = m.get("outputs") or {}
        base = f"mixes/{f.parent.name}/"
        items.append({"slug": f.parent.name, "title": m.get("title") or f.parent.name, "format": m.get("format"),
                      "aspect": m.get("aspect"), "status": m.get("status"), "seconds": o.get("seconds") or m.get("duration"),
                      "style": (m.get("style") or {}).get("name"), "credit_mode": m.get("credit_mode"),
                      "ai_cuts": sum(1 for sc in m.get("scenes", []) if sc.get("kind") == "ai"),
                      "final": base + o["final"] if o.get("final") else None,
                      "final_sub": base + o["final_sub"] if o.get("final_sub") else None,
                      "thumb": base + o["thumb"] if o.get("thumb") else None,
                      "capcut_zip": base + o["capcut_zip"] if o.get("capcut_zip") else None,
                      "capcut_url": m.get("capcut_url"), "created": m.get("created"), "updated": m.get("updated")})
    write_json(INDEX, {"mixes": items, "built": datetime.now().isoformat(timespec="seconds")})
    if a is not None:
        print(f"mixes/index.json {len(items)}개")


def cmd_styles(a):
    text = SKILL.read_text(encoding="utf-8")
    sec = text.split("## 부록 A", 1)[1].split("## 부록 B", 1)[0]
    groups, cur = [], None
    for line in sec.splitlines():
        if line.startswith("### ") and "고르는 법" not in line:
            cur = {"group": line[4:].strip(), "styles": []}
            groups.append(cur)
        elif cur and re.match(r"\|\s*\d+\s*\|", line):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            colors = re.findall(r"#[0-9A-Fa-f]{6}", c[4])
            cur["styles"].append({"n": int(c[0]), "id": c[1], "name": c[2], "topics": c[3], "colors": colors,
                                  "fonts": c[5], "look": c[6], "ai": c[7]})
    dst = ROOT / "assets" / "mix_styles.json"
    write_json(dst, {"source": "gko-ai-video-mix 부록 A", "groups": groups})
    print(f"{dst} · {sum(len(g['styles']) for g in groups)}개")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("env").set_defaults(fn=cmd_env)
    p = sub.add_parser("new"); p.add_argument("slug"); p.add_argument("--job", required=True); p.add_argument("--title")
    p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_new)
    p = sub.add_parser("voice"); p.add_argument("slug"); p.add_argument("--engine", choices=["edge", "eleven"]); p.add_argument("--voice")
    p.set_defaults(fn=cmd_voice)
    p = sub.add_parser("clips"); p.add_argument("slug"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--scenes")
    p.set_defaults(fn=cmd_clips)
    p = sub.add_parser("motion-plan"); p.add_argument("slug"); p.set_defaults(fn=cmd_motion_plan)
    p = sub.add_parser("motion"); p.add_argument("slug"); p.add_argument("--draft", action="store_true"); p.add_argument("--snap")
    p.set_defaults(fn=cmd_motion)
    p = sub.add_parser("assemble"); p.add_argument("slug"); p.set_defaults(fn=cmd_assemble)
    p = sub.add_parser("pack"); p.add_argument("slug"); p.set_defaults(fn=cmd_pack)
    sub.add_parser("index").set_defaults(fn=cmd_index)
    sub.add_parser("styles").set_defaults(fn=cmd_styles)
    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)
