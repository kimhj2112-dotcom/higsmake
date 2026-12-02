# short.json 형식 (higsmake)

`shorts/<slug>/short.json` (UTF-8). 렌더러가 `render` · `files` · `tts_rate` 를, `tools/clips.py` 가 `scenes[i].higgs` 일부를 채운다.

```json
{
  "slug": "2026-12-02-comeback-teaser",
  "date": "2026-12-02",
  "topic": "주제 한 줄",
  "category": "연예 뉴스",
  "accent": "#ff3d6e", "accent2": "#7c5cff",
  "badge": "방금 뜬 연예 소식",        // 첫 장면 깜빡이는 배지
  "channel_label": "연예 뉴스 30초",    // 왼쪽 위 라벨
  "why_selected": "고른 이유 2문장 (피한 주제가 있으면 그 이유도)",
  "title": "유튜브 제목 40자 이내",
  "hook": "첫 문장",
  "scenes": [
    {
      "narration": "읽을 문장 (30~40자)",
      "onscreen": "클립 위쪽 큰 글자 12자 안팎",
      "keyword": "강조 단어",
      "higgs_prompt": "영어 장면 프롬프트 (룩 꼬리는 clips.py 가 붙임)",
      "negative_prompt": "text, watermark, logo, distorted face, extra fingers, celebrity likeness",
      "camera": "slow dolly in",
      "clip_seconds": 5,
      "clip": "clips/scene1.mp4 (선택 · 없으면 clips/scene{N}.mp4 자동)",
      "clip_start": 0,                 // 선택 · 긴 클립을 나눠 쓸 때 시작 초
      "higgs": { "model": "magi-2", "status": "ok", "credits": 0, "file": "clips/scene1.mp4", "duration": 5.0, "size": "720x1280" },
      "motif": "클립이 없을 때만 쓰는 모션그래픽 (hook | ring | nodes | bars | chat | wave | counter | versus | subscribe)",
      "big": "모션그래픽 가운데 큰 글자 (선택)",
      "source_label": "화면 아래 작은 출처 (선택)"
    }
  ],
  "cta": "마지막 문장",
  "description": "설명문 2~3줄",
  "hashtags": ["#shorts", "#연예뉴스"],
  "sources": [{ "title": "", "url": "" }],
  "research": {
    "topic_from": ["meta_ai"], "prompts_from": "gemini", "script_from": "claude",
    "viral_pattern": ["100만 쇼츠 공통 구성 한 줄씩"],
    "viral_refs": [{ "title": "", "url": "", "views": "" }]
  },
  "higgs_budget": { "credits_before": 0, "cost_per_clip": 0, "credits_after": 0 },
  "review": [{ "item": "훅", "score": 4, "why": "" }],
  "uploads": { "youtube": { "status": "uploaded", "url": "", "at": "", "privacy": "private" } },
  "notes": []
}
```

## 생성 버전 (variant)

```json
"variant": { "version": 1, "angle": "breaking", "look": "stage_glow", "motion": "neon", "music": "house",
             "voice": "bright_f", "route": "magi_all", "clip_budget": 6, "accent": "#ff3d6e", "accent2": "#7c5cff", "seed": 42,
             "music_file": "music/bgm.mp3", "music_start": 0, "music_from": "gemini | meta_ai | synth",
             "voice_used": { "engine": "elevenlabs", "name": "Yeonhee" } }
```

- 사이트(`tools/variant.py`)가 최근 쇼츠와 겹치지 않게 뽑는다. 목록: `python tools/variant.py --list`
- `angle` 주제 형식 · `look` 힉스필드 영상 룩(모든 장면 프롬프트 꼬리) · `motion` 자막·전환 스타일(클립 없는 장면은 모션그래픽)
- `route` 힉스필드 클립 경로 · `clip_budget` 이번 편 최대 생성 횟수(재생성 포함)
- `music` AI 음악 분위기 — `music/bgm.mp3` 가 없으면 같은 분위기로 직접 합성 · `music_start` 곡의 몇 초부터 쓸지
- `voice` 일레븐랩스(`tools/eleven.py`) → 없으면 edge-tts. `narration_override.mp3` 가 있으면 그 파일이 우선

## 폴더

```
shorts/<slug>/
  short.json  higgs_prompts.md  final.mp4  thumb.jpg  captions.srt
  clips/scene1.mp4 … scene6.mp4     힉스필드 magi-2 클립 (git 제외)
  music/bgm.mp3                      AI 배경음악 (git 제외)
  narration_override.mp3             일레븐랩스 내레이션 (선택)
  research/meta_raw.md  gemini_prompts.md  factcheck.md
```
