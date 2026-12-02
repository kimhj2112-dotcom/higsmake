# higsmake · 힉스필드 영상 쇼츠 작업실

**쇼츠 만들기** 버튼 한 번 → Paseo가 Claude 에이전트를 실행 →

1. **메타AI** (ego 브라우저) — 인스타그램 · 스레드에서 뜨는 한국 연예인 소식 7개 + 추천 1개
2. **제미나이** — 그 주제를 다룬 **조회수 100만 이상 유튜브 쇼츠의 구성**과 장면별 AI 영상 프롬프트 (Gemini CLI `tools/gemini_cli.py` → 안 되면 ego 브라우저)
3. **Claude** — 기사 원문으로 사실 확인 → **30초 대본** 작성 → 제미나이 프롬프트를 장면·룩에 맞게 **힉스필드용으로 수정**
4. **힉스필드 magi-2** — 공식 CLI(`tools/higgs_cli.py`)로 장면마다 9:16 클립 생성 → `clips/sceneN.mp4` (CLI 가 안 되면 ego 브라우저로)
5. **AI 음악** — 메타AI · 제미나이 음악 생성 → `music/bgm.mp3` (시작 지점 · 페이드 · 말할 때 볼륨 낮춤은 렌더러가 편집)
6. **렌더** — 힉스필드 클립을 화면 가득 이어 붙이고 제목 · 자막 · 내레이션 · 음악 → **30초 세로 영상(1080×1920)**

완성된 영상은 상세 화면의 **올리기**로 유튜브 · 틱톡 · 인스타그램 · 페이스북에 올린다.
`C:\Users\T470\makeshort` 를 바탕으로 만들었고, 모션그래픽 대신 **힉스필드 영상이 주인공**이 되게 바꿨다.

## 실행
`start.bat` 더블클릭 (또는 `python server.py`) → http://localhost:8772  (makeshort 8771 과 같이 켜 둘 수 있다)

필요한 것: Python 3.10+ (`pip install pillow numpy edge-tts imageio-ffmpeg`), Node + Paseo CLI(데몬 실행 중),
ego 브라우저에 **메타AI · 제미나이 · 힉스필드(크레딧 있는 계정)** · (일레븐랩스) · 유튜브/틱톡/인스타/페이스북 로그인.

| 환경변수 | 기본값 | 설명 |
|---|---|---|
| `HIGSMAKE_PORT` | 8772 | |
| `HIGSMAKE_HOST` | 127.0.0.1 | `0.0.0.0` 이면 다른 기기에서 접속. 버튼이 에이전트를 실행하므로 신뢰하는 망에서만 |
| `HIGSMAKE_PROVIDER` | claude | Paseo provider |
| `HIGSMAKE_MODE` | auto | `default` 면 에이전트가 명령마다 Paseo 앱에서 허가를 묻는다 |
| `HIGSMAKE_SECONDS` | 30 | 영상 길이 |

## 힉스필드 CLI (한 번만 설정)
```
npm install -g @higgsfield/cli
higgsfield auth login                 # 브라우저에서 「계속」 승인 (웹과 같은 계정 · 같은 크레딧)
higgsfield workspace list             # → higgsfield workspace set <id>
python tools/higgs_cli.py status      # 남은 크레딧 · MAGI-2 클립 비용 (9:16 · 5초 · 1080p = 12.5)
python tools/higgs_cli.py make <slug> --dry-run   # 만들 장면·크레딧 계획만
python tools/higgs_cli.py make <slug>             # 클립 없는 장면을 한도 안에서 생성 → clips/
```
로그인이 풀리면(토큰 만료) `higgsfield auth login` 을 다시 한다. 그동안 에이전트는 ego 브라우저로 만든다.

## Gemini CLI
`@google/gemini-cli` 가 환경변수 `GEMINI_API_KEY`(AI Studio **무료** 키)로 붙어 있다. 무료 한도(모델별 하루 20회 · 분당 5회)가
끝나면 웹검색이 막혀 flash-lite 가 **검색 없이** 답한다 → 예시 영상 링크·조회수는 믿지 말 것 (결과 머리말에 표시).
웹검색까지 쓰려면 AI Studio 키에 결제를 켜거나, `gemini` 를 대화형으로 열어 `/auth` → Google 로그인으로 바꾼다.
```
python tools/gemini_cli.py check                                         # 로그인·할당량 빠른 확인
python tools/gemini_cli.py ask --search --prompt-file q.txt --out a.md   # 2단계 질문
```
배경음악 만들기는 Gemini CLI 에 없어서 지금처럼 ego 브라우저 제미나이로 만든다.

## 크레딧 · 안전
- 힉스필드 **충전·요금제 변경은 하지 않는다.** 편마다 생성 한도(`variant.clip_budget`, 기본 6 · 사이트의 「힉스필드 클립」에서 4 · 3 으로 줄일 수 있음) 안에서, 남은 크레딧으로 가능한 만큼만 만든다. 쓴 크레딧은 `short.json` 의 `higgs_budget` 에 남는다.
- **실존 연예인의 얼굴을 AI 영상으로 만들지 않는다** — 실루엣 · 뒷모습 · 무대 · 소품으로 표현 (`docs/SCRIPT_RULES.md` 0절). 사망·범죄 의혹·열애설 같은 주제는 고르지 않는다.
- 영상에 "AI 생성 영상 · 실제 장면 아님" 표시가 들어가고, 올릴 때 플랫폼의 AI 생성 표시를 켠다.

## 힉스필드를 손으로 돌릴 때
에이전트가 힉스필드에서 막히면(로그인 · magi-2 없음 · 크레딧 부족) 클립 없는 장면은 모션그래픽으로 채워진다. 직접 만들어 넣으려면:
1. 상세 화면 **📝 힉스필드 프롬프트표** → 장면별 프롬프트(룩 꼬리 포함)를 복사해 힉스필드 magi-2 에서 9:16 으로 생성
2. 장면의 **⬆ 클립 넣기** 로 mp4 선택 (또는 `python tools/clips.py latest <slug> --scene N` — 내려받기 폴더의 최신 mp4)
3. **🔁 다시 렌더**

## 손으로 렌더만 하기
```
python tools/clips.py sheet <slug>          # higgs_prompts.md
python tools/clips.py check <slug>          # 장면별 클립 · 길이 · 해상도
python tools/render.py <slug> --still 3.2   # 3.2초 장면 확인용 PNG
python tools/render.py <slug>               # final.mp4 · captions.srt · thumb.jpg
python tools/build_index.py
```
- 장면이 클립보다 길면 최대 1.35배 슬로모션, 그래도 모자라면 반복. `scenes[i].clip` + `clip_start` 로 긴 클립 하나를 여러 장면에 나눠 쓸 수 있다.
- 내레이션: 일레븐랩스(`tools/eleven.py`, 키는 환경변수 `ELEVENLABS_API_KEY`) → 없으면 edge-tts. 직접 만든 mp3 는 `narration_override.mp3`.
- 배경음: `music/bgm.mp3`(+`variant.music_start`) → 없으면 같은 분위기로 직접 합성(저작권 없음).

## 구조
```
index.html / short.html    메인(쇼츠 만들기·진행 상황·목록) / 상세(영상·장면별 힉스필드 프롬프트·클립 넣기·올리기)
assets/                    style.css, common.js, app.js, short.js
server.py                  정적 서버(+영상 Range) + API (/api/make · /api/render · /api/sheet · /api/clip · /api/upload)
prompts/make_short.md      제작 에이전트 지시서 ← 흐름을 바꾸려면 여기를 고친다
prompts/upload_short.md    업로드 에이전트 지시서
docs/SCRIPT_RULES.md       대본·안전·힉스필드 프롬프트 규칙
docs/SHORT_SCHEMA.md       short.json 형식
tools/render.py            클립 편집 · TTS · 음악 · 자막 · mp4
tools/clips.py             힉스필드 프롬프트표 · 클립 넣기 · 검사
tools/higgs_cli.py         힉스필드 CLI 로 MAGI-2 클립 생성 · 내려받기 (크레딧·한도 확인)
tools/gemini_cli.py        Gemini CLI 로 2단계 질문 (모델 자동 대체 · 일일 할당량 끝나면 검색 없이 flash-lite)
tools/variant.py           생성 버전 (주제 형식 · 영상 룩 · 자막 · 음악 · 목소리 · 클립 경로)
shorts/<slug>/             short.json, higgs_prompts.md, clips/, music/, final.mp4, thumb.jpg, research/
```
