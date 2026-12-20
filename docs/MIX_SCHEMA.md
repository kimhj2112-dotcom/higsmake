# mixes/<slug>/mix.json 형식 (믹스 스튜디오)

`python tools/mix.py new` 가 사이트 요청으로 뼈대를 만들고, 에이전트가 `scenes` 를 채우고, 도구가 시간·출력을 채운다.

```jsonc
{
  "slug": "2026-12-20-why-planes-fly",
  "title": "비행기는 어떻게 뜰까",
  "job_id": "20261220-181500-ab12",
  "status": "planning | assembled | done | failed",
  "format": "short | long",            // short = 9:16 숏폼, long = 16:9 롱폼
  "aspect": "9:16 | 16:9",
  "target_seconds": 40,
  "topic": "…", "script_input": "사용자가 붙여 넣은 대본(있으면)",
  "credit_mode": "motion_only | save | balance | immersive",
  "clip_budget": 4,                    // AI 컷 최대 개수 (사용자가 폼에서 승인한 한도)
  "model": "magi_2:1080p",             // 힉스필드 모델:화질 (data/higgs_models.json)
  "style": {"id": "lineicon", "name": "…", "colors": {"bg": "#0B0B0B", "line": "#F5F5F2", "text": "#F5F5F2", "accent": "#8A8A86", "accent2": "#B6F23C"},
            "palette": ["#0B0B0B", "…"], "fonts": "Noto Sans KR, IBM Plex Mono", "look": "화면 특징", "custom": "사용자 요청(있으면)"},
  "voice": {"preset": "calm_m", "engine": "edge | eleven | override", "file": "voice.mp3", "srt": "voice.srt"},
  "music": {"mode": "synth | none", "preset": "ambient"},   // music/bgm.mp3 가 있으면 그 파일이 우선
  "presenter": {"source": "cast | presenter | upload", "files": ["presenter.png"], "note": "…"} | null,
  "template": {"url": "…", "aspects": ["structure", "look"], "strength": "close | light", "note": "…"} | null,
  "refs": ["https://youtu.be/…"],
  "materials": [{"name": "파일명", "use": "auto | direct | style | content", "note": "…"}],
  "capcut": true,
  "scenes": [
    {"n": 1, "kind": "ai", "title": "후크", "text": "내레이션 문장", "visual": "화면 설명",
     "prompt": "English Higgsfield prompt…", "clip": "clips/scene1.mp4",
     "start": 0.0, "end": 4.21,                 // voice 가 채움
     "higgs": {"job_id": "…", "status": "ok", "credits": 12.5}},
    {"n": 2, "kind": "motion", "title": "원리", "text": "…", "visual": "…"},
    {"n": 3, "kind": "presenter", "title": "정리", "text": "…"},
    {"n": 4, "kind": "ai", "clip_from": 1, "clip_start": 2.5, "text": "…"}   // 1번 컷의 2.5초부터 다시 쓰기
  ],
  "motion": {"project": "motion", "duration": 18.4, "segments": [{"scene": 2, "at": 0.0, "dur": 6.1, "fallback": false}]},
  "credits": {"plan": "…", "per_clip": 12.5, "before": 35, "after": 10, "clips_made": 2},
  "outputs": {"final": "final.mp4", "final_sub": "final_sub.mp4", "thumb": "thumb.jpg", "seconds": 41.2,
              "capcut": "capcut/", "capcut_zip": "capcut.zip"},
  "capcut_url": "https://www.capcut.com/editor/…",
  "sources": [{"claim": "…", "url": "…"}],
  "notes": ["무엇을 왜 골랐는지 · 막힌 곳"]
}
```

## 폴더
```
mixes/<slug>/
  mix.json  voice.mp3  voice.srt  voice.ass  motion.mp4  final.mp4  final_sub.mp4  thumb.jpg  capcut.zip
  inputs/      사이트에서 올린 자료 (템플릿·사진·영상·문서)
  presenter/   makelong 강사 그림 · 움직이는 영상 · 올린 인물 사진
  research/    plan.md · ref_N.md · template.json
  clips/       힉스필드 컷 scene<n>.mp4
  motion/      HyperFrames 프로젝트 (index.html · assets/presenter/)
  stills/      확인 캡처
  capcut/      캡컷 편집 묶음 (01_ai_scene1.mp4 … · voice.mp3 · bgm · captions.srt · timeline.csv)
```

## 시간축
- 장면 시간(`start`·`end`)은 최종 영상 기준. `voice` 가 대사 길이로 정한다 (장면 사이 0.14초 숨, 끝 0.7초 여유).
- 모션 시간(`motion.segments[].at`)은 **모션 구간만 이어 붙인 시간축** — motion.mp4 의 그 시각부터 `dur` 만큼이 그 장면이 된다.
- `ai` 장면에 클립이 없으면 모션 대체 구간(`fallback: true`)이 된다.
