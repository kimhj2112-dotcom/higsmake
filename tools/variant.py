"""생성 버전(variant) — 쇼츠마다 주제 형식 · 힉스필드 영상 룩 · 자막 스타일 · 음악 · 목소리 · 클립 경로를 바꾼다.

  python tools/variant.py            다음 버전 하나 뽑아서 출력 (최근 쇼츠와 겹치지 않게)
  python tools/variant.py --list     고를 수 있는 프리셋 목록

server.py 가 쇼츠 만들기를 누를 때마다 pick() 으로 뽑아 프롬프트에 넣고,
에이전트는 그 값을 short.json 의 "variant" 에 그대로 저장한다 → render.py 가 읽어서 그대로 렌더.
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import JOBS_FILE, SHORTS, read_json  # noqa: E402
import higgs_models  # noqa: E402

# 주제 형식 — 같은 연예 소식이라도 말하는 틀을 바꾼다
ANGLES = {
    "breaking": {"label": "속보 브리핑", "guide": "오늘 뜬 소식 하나를 '무슨 일 → 왜 화제 → 앞으로' 순서로", "badge": "방금 뜬 연예 소식"},
    "timeline": {"label": "타임라인 정리", "guide": "이번 일이 오기까지의 흐름을 날짜 3개로 짚고 지금 상황으로 마무리", "badge": "30초 타임라인"},
    "numbers": {"label": "숫자로 보는", "guide": "조회수·차트·판매량 같은 확인된 숫자 3개로 화제성을 보여주기", "badge": "숫자로 보는 이슈"},
    "factcheck": {"label": "루머 vs 사실", "guide": "SNS에 도는 말 하나를 짚고 공식 발표·기사 원문으로 확인된 것만 정리", "badge": "팩트체크"},
    "fanreact": {"label": "팬 반응 모음", "guide": "소식 → 팬들이 가장 많이 한 말 3갈래(인용 아님, 요약) → 시청자 의견 묻기", "badge": "지금 팬들 반응"},
    "top3": {"label": "TOP 3 순간", "guide": "이번 소식과 관련된 화제의 순간 3개를 3위→1위로, 1위에 가장 의외인 것", "badge": "화제의 순간 TOP 3"},
}

# 힉스필드 magi-2 영상 룩 — 모든 장면 프롬프트 끝에 붙는 공통 분위기 (장면 간 일관성)
LOOKS = {
    "stage_glow": {"label": "콘서트 무대 조명", "prompt": "concert stage atmosphere, volumetric spotlights, haze, lens flares, deep magenta and cyan lighting",
                   "camera": "slow dolly in, crane up, light sweeps"},
    "editorial": {"label": "매거진 화보", "prompt": "high-fashion editorial look, clean studio backdrop, soft key light, glossy film tone, shallow depth of field",
                  "camera": "smooth orbit, slow push in"},
    "neon_city": {"label": "서울 네온 시티", "prompt": "night Seoul streets, neon signs reflections on wet asphalt, cinematic teal-orange grade, bokeh",
                  "camera": "tracking shot, handheld float"},
    "dreamy": {"label": "몽환 파스텔", "prompt": "dreamy pastel palette, soft bloom, floating petals and light particles, gentle haze",
               "camera": "slow motion drift, gentle pull out"},
    "documentary": {"label": "다큐 핸드헬드", "prompt": "documentary realism, natural light, subtle film grain, muted colors, backstage feel",
                    "camera": "handheld, rack focus"},
    "luxury": {"label": "럭셔리 블랙골드", "prompt": "luxury black and gold palette, glossy reflections, slow sparkling particles, premium commercial look",
               "camera": "macro slider, slow reveal"},
}

# 자막·오버레이 스타일 — render.py 의 STYLES 와 짝 (클립 위에 얹는 글자·전환 · 클립이 없을 때의 모션그래픽)
MOTIONS = {
    "neon": {"label": "네온 팝", "desc": "둥근 자막 상자 · 대각선 와이프 · 팝 등장"},
    "glitch": {"label": "글리치", "desc": "스캔라인 · RGB 분리 컷 · 타자 등장"},
    "kinetic": {"label": "키네틱 타이포", "desc": "색 블록 자막 · 줌 펀치 + 플래시"},
    "cinema": {"label": "시네마", "desc": "레터박스 · 필름 그레인 · 검정 디졸브 · 페이드업"},
    "blueprint": {"label": "뉴스 패널", "desc": "패널 슬라이드 · 왼쪽에서 밀려 등장"},
}

# 배경음악 — 메타AI·제미나이로 AI 음악을 만든다 (ai = 생성 프롬프트). 못 만들면 render.py 가 같은 분위기로 직접 합성
MUSICS = {
    "house": {"label": "K-팝 댄스 124bpm", "desc": "4비트 킥 · 오프비트 하이햇 · 신스 스탭",
              "ai": "upbeat K-pop dance instrumental, 124 bpm, punchy four-on-the-floor kick, bright synth stabs, no vocals"},
    "ambient": {"label": "감성 발라드 패드 72bpm", "desc": "긴 패드 · 피아노 느낌 · 드럼 없음",
                "ai": "emotional K-ballad instrumental, 72 bpm, soft piano and warm strings pad, no drums, no vocals"},
    "synthwave": {"label": "레트로 신스 116bpm", "desc": "톱니 베이스 · 아르페지오 · 스네어",
                  "ai": "retro synthwave instrumental, 116 bpm, driving bass, shimmering arpeggios, no vocals"},
    "lofi": {"label": "로파이 칠 100bpm", "desc": "부드러운 킥 · 아르페지오 · 따뜻한 패드",
             "ai": "chill lofi hip hop instrumental, 100 bpm, warm keys, soft vinyl texture, no vocals"},
    "trap": {"label": "힙합 트랩 140bpm", "desc": "808 서브 · 하이햇 롤 · 하프타임",
             "ai": "dark K-hiphop trap instrumental, 140 bpm, heavy 808, rolling hi-hats, no vocals"},
}

# 목소리 — 일레븐랩스 우선 (ELEVENLABS_API_KEY 또는 ego 브라우저 로그인), 안 되면 edge-tts 로 대신
VOICES = {
    "bright_f": {"label": "밝은 20대 여성", "eleven": {"hint": "young bright female, energetic", "names": ["Yeonhee", "Jessica", "Laura"]},
                 "edge": {"name": "ko-KR-SunHiNeural", "pitch": "+3Hz"}, "speed": 1.08},
    "calm_m": {"label": "차분한 남성 내레이터", "eleven": {"hint": "calm deep male narrator", "names": ["Brian", "Daniel", "George"]},
               "edge": {"name": "ko-KR-InJoonNeural", "pitch": "-2Hz"}, "speed": 1.0},
    "news_m": {"label": "또렷한 연예뉴스 앵커(남)", "eleven": {"hint": "clear confident male news anchor", "names": ["Eric", "Chris", "Liam"]},
               "edge": {"name": "ko-KR-HyunsuMultilingualNeural", "pitch": "+0Hz"}, "speed": 1.05},
    "warm_f": {"label": "따뜻한 여성 진행자", "eleven": {"hint": "warm friendly female host", "names": ["Sarah", "Matilda", "Alice"]},
               "edge": {"name": "ko-KR-SunHiNeural", "pitch": "-3Hz"}, "speed": 1.0},
    "hype_m": {"label": "텐션 높은 유튜버(남)", "eleven": {"hint": "energetic hyped young male youtuber", "names": ["Will", "Charlie", "Callum"]},
               "edge": {"name": "ko-KR-InJoonNeural", "pitch": "+4Hz"}, "speed": 1.12},
}

# 힉스필드 클립 경로 — 크레딧을 얼마나 쓰는지 (clips = 이번 편에서 생성할 최대 클립 수)
ROUTES = {
    "magi_all": {"label": "전 장면 클립 (6클립)", "clips": 6,
                 "plan": "장면 6개 모두 고른 힉스필드 모델로 클립을 만든다 → clips/scene1.mp4 … scene6.mp4"},
    "magi_key": {"label": "핵심 장면만 (4클립)", "clips": 4,
                 "plan": "훅(1) · 본문 핵심 2장면 · 마지막(6) 만 힉스필드로. 나머지 장면은 앞뒤 클립의 다른 구간을 다시 쓰거나(clip_start) 모션그래픽"},
    "magi_long": {"label": "긴 클립 이어 쓰기 (3클립)", "clips": 3,
                  "plan": "힉스필드로 길게(가능한 최대 길이) 3개를 만들고 장면 2개씩 나눠 쓴다 (scenes[i].clip + clip_start)"},
}

# 스타일마다 어울리는 강조색 쌍
PALETTES = {
    "neon": [("#ff3d6e", "#7c5cff"), ("#00c2ff", "#a64dff"), ("#ff5a36", "#7c5cff")],
    "glitch": [("#00ff9c", "#ff2bd6"), ("#39ff14", "#00e5ff"), ("#ff3b3b", "#00e5ff")],
    "kinetic": [("#ffd400", "#ff3d00"), ("#00e0b8", "#ff2e63"), ("#ff8a00", "#3a86ff")],
    "cinema": [("#ffb347", "#c0392b"), ("#e8c07d", "#8e44ad"), ("#f4a261", "#2a9d8f")],
    "blueprint": [("#4fc3f7", "#ffca28"), ("#80deea", "#ff7043"), ("#90caf9", "#ffee58")],
}

KINDS = {"angle": ANGLES, "look": LOOKS, "motion": MOTIONS, "music": MUSICS, "voice": VOICES, "route": ROUTES}
KIND_LABELS = {"angle": "주제 형식", "look": "영상 룩", "motion": "자막 스타일", "music": "배경음악", "voice": "목소리", "route": "힉스필드 클립"}


def _history():
    """(시각, variant) — 완성된 쇼츠 + 실패하지 않은 제작 작업(아직 만드는 중인 것 포함)."""
    seen, out = set(), []
    for j in read_json(JOBS_FILE, []):
        v = j.get("variant")
        if j.get("kind", "make") == "make" and isinstance(v, dict) and j.get("status") != "failed":
            out.append((j.get("created", ""), v))
            seen.add(v.get("version"))
    for sj in SHORTS.glob("*/short.json"):
        s = read_json(sj, {}) or {}
        v = s.get("variant")
        if isinstance(v, dict) and v.get("version") not in seen:
            out.append((s.get("date", "") + "T99", v))
    return sorted(out, key=lambda x: x[0], reverse=True)


def recent(n=4):
    """최근 variant (최신 순)."""
    return [v for _, v in _history()[:n]]


def next_version():
    best = max([int(v.get("version") or 0) for _, v in _history()] or [0])
    return best + 1 if best else len(list(SHORTS.glob("*/short.json"))) + 1


def pick(overrides=None, seed=None):
    """최근 2~3편에 쓴 값은 피해서 하나씩 고른다. overrides 로 특정 값 고정 가능."""
    rng = random.Random(seed)
    model = (overrides or {}).get("model")
    overrides = {k: v for k, v in (overrides or {}).items() if k in KINDS and v in KINDS[k]}
    hist = recent()
    v = {"version": next_version()}
    avoid_n = {"angle": 3, "look": 3, "motion": 3, "music": 3, "voice": 2, "route": 0}
    for kind, table in KINDS.items():
        if kind in overrides:
            v[kind] = overrides[kind]
            continue
        if kind == "route":  # 크레딧 경로는 기본값 고정 (사이트에서 바꿀 수 있음)
            v[kind] = "magi_all"
            continue
        used = {h.get(kind) for h in hist[:avoid_n[kind]]}
        pool = [k for k in table if k not in used] or list(table)
        v[kind] = rng.choice(pool)
    acc, acc2 = rng.choice(PALETTES[v["motion"]])
    v["accent"], v["accent2"] = acc, acc2
    v["clip_budget"] = ROUTES[v["route"]]["clips"]
    opt = higgs_models.find(model) if model else higgs_models.find(higgs_models.DEFAULT_MODEL)
    if model and not opt:
        jt, _, q = model.partition(":")
        if jt not in higgs_models.MODELS:  # 모르는 모델 — 기본 모델로 바꾸지 않고 거절
            raise ValueError(f"고른 힉스필드 모델 '{model}' 을 찾을 수 없어요")
        m = higgs_models.MODELS[jt]  # 견적 목록엔 없지만 아는 모델 — 고른 그대로 쓴다
        opt = {"id": model, "label": f"{m['label']}{' · ' + q if q else ''}",
               "credits": m.get("web", {}).get(q, 0)}
    if opt:  # 힉스필드 영상 모델 (사이트에서 고름) · 클립당 예상 크레딧
        v["model"], v["model_label"], v["clip_credits"] = opt["id"], opt["label"], opt["credits"]
        v["est_credits"] = round(opt["credits"] * v["clip_budget"], 2)
    v["seed"] = rng.randint(1, 9999)
    return v


def describe(v):
    """사람이 읽는 요약 (사이트 · 프롬프트용). 예전 버전(look 없음)도 견딘다."""
    out = {}
    for k, table in KINDS.items():
        if v.get(k) in table:
            out[k] = table[v[k]]["label"]
    if v.get("model_label"):
        out["model"] = v["model_label"]
    return out


def prompt_block(v):
    """make_short.md 의 {{VARIANT}} 자리에 들어갈 설명."""
    a, vo, lk, mu = ANGLES[v["angle"]], VOICES[v["voice"]], LOOKS[v["look"]], MUSICS[v["music"]]
    lines = [
        f"- 생성 버전: **v{v['version']}**",
        f"- 주제 형식 `{v['angle']}` — {a['label']}: {a['guide']} (첫 장면 배지 예: '{a['badge']}')",
        f"- 힉스필드 영상 룩 `{v['look']}` — {lk['label']}: 모든 장면 프롬프트 끝에 `{lk['prompt']}` 를 붙이고, 카메라는 `{lk['camera']}` 중에서 장면마다 다르게",
        f"- 자막 스타일 `{v['motion']}` — {MOTIONS[v['motion']]['label']}: {MOTIONS[v['motion']]['desc']} · 강조색 {v['accent']} / {v['accent2']}",
        f"- 배경음악 `{v['music']}` — {mu['label']} · AI 음악 프롬프트: \"{mu['ai']}, 30 seconds\"",
        f"- 목소리 `{v['voice']}` — {vo['label']} · 일레븐랩스 후보 {', '.join(vo['eleven']['names'])} ({vo['eleven']['hint']}) · 대체 edge-tts {vo['edge']['name']}",
        f"- 힉스필드 클립 `{v['route']}` — {ROUTES[v['route']]['plan']} · **이번 편 생성 한도 {v['clip_budget']}회** (실패·재생성 포함)",
        f"- 힉스필드 영상 모델 `{v.get('model', higgs_models.DEFAULT_MODEL)}` — {v.get('model_label', 'MAGI-2 · 1080p')} · 클립당 약 {v.get('clip_credits', '?')} 크레딧"
        f" · 이번 편 예상 최대 {v.get('est_credits', '?')} 크레딧 (사용자가 사이트에서 고른 모델 — 다른 모델로 바꾸지 않는다)",
        "",
        "short.json 에 아래 JSON 을 **그대로** `\"variant\"` 로 넣는다 (render.py 가 읽는다):",
        "```json",
        json.dumps(v, ensure_ascii=False),
        "```",
    ]
    return "\n".join(lines)


def catalog():
    return {k: {kk: {"label": vv["label"], **({"desc": vv["desc"]} if "desc" in vv else {})} for kk, vv in t.items()}
            for k, t in KINDS.items()}


if __name__ == "__main__":
    if "--list" in sys.argv:
        print(json.dumps(catalog(), ensure_ascii=False, indent=2))
    else:
        v = pick()
        print(json.dumps({**v, "labels": describe(v)}, ensure_ascii=False, indent=2))
