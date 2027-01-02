# higsmake · 힉스필드 영상 쇼츠 작업실

**쇼츠 만들기** 버튼 한 번 → Paseo가 Claude 에이전트를 실행 →

1. **메타AI** (ego 브라우저) — 인스타그램 · 스레드에서 뜨는 한국 연예인 소식 7개 + 추천 1개
2. **제미나이** — 그 주제를 다룬 **조회수 100만 이상 유튜브 쇼츠의 구성**과 장면별 AI 영상 프롬프트 (Gemini CLI `tools/gemini_cli.py` → 안 되면 ego 브라우저)
3. **Claude** — 기사 원문으로 사실 확인 → **30초 대본** 작성 → 제미나이 프롬프트를 장면·룩에 맞게 **힉스필드용으로 수정**
4. **힉스필드 magi-2** — 공식 CLI(`tools/higgs_cli.py`)로 장면마다 9:16 클립 생성 → `clips/sceneN.mp4` (CLI 가 안 되면 ego 브라우저로)
5. **AI 음악** — 제미나이 음악 생성 (makemusic 과 같은 키) → `music/bgm.mp3` (시작 지점 · 페이드 · 말할 때 볼륨 낮춤은 렌더러가 편집)
6. **렌더** — 힉스필드 클립을 화면 가득 이어 붙이고 제목 · 자막 · 내레이션 · 음악 → **30초 세로 영상(1080×1920)**

완성된 영상은 상세 화면의 **올리기**로 유튜브 · 틱톡 · 인스타그램 · 페이스북에 올린다.
`C:\Users\T470\makeshort` 를 바탕으로 만들었고, 모션그래픽 대신 **힉스필드 영상이 주인공**이 되게 바꿨다.

## 🎛 믹스 스튜디오 (studio.html) — 힉스필드 AI 실사 + HyperFrames 모션그래픽 · 숏폼/롱폼 · 캡컷
**그코 AI 영상 믹스** 스킬(`.claude/skills/gko-ai-video-mix`, greenkokki.com/ai-motion-skill 배포본)의 흐름을 이 PC 에 맞게 옮겼다.
장면(감정·스케일)은 힉스필드 AI 컷(크레딧), 원리·숫자는 **HyperFrames** 모션그래픽(무료, `.claude/skills/hyperframes*`) 으로 만든다.

폼에서 고르는 것: 숏폼 9:16 / 롱폼 16:9 · 길이 · 주제 또는 내 대본 · AI 실사 비중(모션만/절약/균형/몰입)과 **AI 컷 최대 개수**(크레딧 승인) ·
힉스필드 모델 · 모션 스타일 59개(또는 자동) · **makelong 강사**(AI 강사 보관함 `%LOCALAPPDATA%\makelong\cast` · 영상별 사진 강사 · 인물 사진 올리기) ·
**템플릿**(링크·파일 · 따라 할 항목 · 강도) · **참고 유튜브 링크** · 참고 자료(쓰임·메모) · 목소리·배경음 · **캡컷 연결**.

**믹스 만들기** → Paseo 로 Claude 실행 (`prompts/make_mix.md`) → `mixes/<slug>/`:
자료 보기(makelong `materials.py`·`gemini.py watch/template`) → 대본·장면 → `voice` → 힉스필드 `clips` → HyperFrames `motion` → `assemble`
(자막 없음 `final.mp4` · 자막 `final_sub.mp4`) → `pack`(캡컷 묶음 `capcut/` + `capcut.zip`) → (켜 두면) ego 브라우저로 **캡컷 웹 편집기**에 올려 순서대로 배치 (`prompts/capcut_mix.md`).
완성된 믹스의 **🎬 캡컷으로 편집**으로 언제든 다시 연다 (캡컷 로그인 필요 · 결제·내보내기·게시는 안 함).

```
python tools/mix.py env                     # HyperFrames · FFmpeg/ffprobe · 힉스필드 CLI · 글꼴 · 스킬 확인
python tools/mix.py voice <slug>            # 장면 대사 → voice.mp3 · voice.srt · 장면 시간
python tools/mix.py clips <slug> --dry-run  # AI 컷 계획·크레딧 (빼면 생성)
python tools/mix.py motion-plan <slug>      # 모션 구간 표 + motion/ HyperFrames 프로젝트
python tools/mix.py motion <slug> --snap 2,5  # 확인 캡처 (빼면 motion.mp4 렌더, --draft 빠르게)
python tools/mix.py assemble <slug>         # final.mp4 · final_sub.mp4 · thumb.jpg
python tools/mix.py pack <slug>             # 캡컷 묶음
```
필요한 것 (설치함): `npm i -g hyperframes` (+ `hyperframes browser ensure`), `winget install Gyan.FFmpeg` (ffprobe 포함), 자막 글꼴 Pretendard(자동으로 `data/fonts/`).
HyperFrames 텔레메트리는 꺼 두었다 (`hyperframes telemetry disable`). mix.json 형식: `docs/MIX_SCHEMA.md`.

## 📸 샷리스트 (board.html ⓪ 탭) — 대본 쓰기 전에 인물 · 배경 · 소품
위 메뉴 **📸 샷리스트** (또는 장면 보드 ⓪ 탭). 아이콘 버튼을 누르면 기본 샷이 붙은 칸이 생긴다 — 👤 인물(얼굴 · 정면 · 뒷면) · 🏞 배경(전경 · 눈높이 · 디테일) · 🧸 소품(정면 · 45도 · 디테일). ＋ 샷 추가로 옆모습 같은 샷을 더 넣는다.
샷마다 이미지 모델에 넣을 프롬프트가 이름 · 생김새 · 공통 스타일로 저절로 만들어지고(직접 고치면 그대로 둠 · ↺ 자동으로 되돌림), 만든 참고 그림을 ⬆ 그림으로 넣는다. ✨ Claude로 채우기는 「이야기」를 읽고 항목을 채운다(Paseo · 크레딧 안 씀 · `prompts/shotlist_fill.md`).
「계속하기 → ① 장면 입력」으로 장면표를 만들면 그 보드에 샷리스트가 이어지고, 장면표 다듬기 · 장면 이미지 · 영상 지시서에 생김새가 들어간다.
저장 `shotlists/<slug>/shotlist.json` (참고 그림 `ref/` 은 PC에만) · `tools/shotlist.py` (`new` · `show` · `add` · `set` · `shot` · `place` · `rm`).

## 🎬 장면 보드 (board.html) — 장면 글 → 장면표 → 밑그림 → 장면 이미지 → 영상
메인 위 메뉴 **🎬 장면 보드**. 탭 다섯 개를 차례로 간다 (`boards/<slug>/board.json` · `tools/board.py` · 지시서 `prompts/board_*.md`).

1. **장면 입력 · 장면표** — 한 줄에 한 장면(번호 있어도 됨) · 전체 길이 · 비율 · 공통 분위기 → 장면 수에 맞춰 **시간 · 화면 · 소리 · 카메라 구도** 표. 키워드 규칙으로 바로 만들고, **✨ Claude로 다듬기**(Paseo · 크레딧 안 씀)로 연출가 눈높이로 고친다.
2. **화면 고치기** — 표의 칸을 바로 고치고 저장. 화면 칸이 다음 단계의 그림 설명이 된다.
3. **덩어리 모션 (무료 · 여기까지 직접)** — 🎞 덩어리 모션 만들기: 이 PC 에서 회색 덩어리가 장면표 시간대로 움직이는 `animatic.mp4`. 보드 폴더에 `animatic.py`(장면 맞춤 3D 덩어리)가 있으면 그것으로, 없으면 덩어리 그림을 장면 시간만큼 이어 만든다 (⚡ 빠른 확인용 = 작은 화면). 확인한 뒤 **🎬 최종 영상 만들기** 아이콘 하나로 아래 3-b~5 와 이어 붙이기까지 에이전트가 한 번에 한다(`prompts/board_final.md` · 크레딧 한도는 세 단계 합 · 「크레딧 사용 허락」은 처음 한 번 체크하면 그 보드에서 기억).
   3-b. **덩어리 밑그림** — 에이전트가 힉스필드 밑그림(그리기) 도구로 장면마다 블록아웃 그림 (「단계별로 직접 하기」에서 따로도).
4. **장면 이미지** — 힉스필드 **Nano Banana 3**(없으면 가장 새 Nano Banana)로 밑그림 구도를 지킨 실사 장면 이미지.
5. **영상** — 모델을 골라(기본 **Muse Video 2** · Kling · Seedance · Veo · Wan · Hailuo · MAGI-2) 장면 이미지를 영상으로 → **이어 붙이기**로 `final.mp4`.

- **🆓 무료 크레딧으로 만들기** (③ · ⑤ 탭의 「영상을 만들 앱」 카드) — 힉스필드 · 구글 Flow(하루 50 · Veo 3.1 Lite) · Dreamina(120 · **Dreamina Video 1.0** — Seedance 2.0 · 2.0 Mini 는 구독이 필요해 안 씀) · Leonardo AI(150 토큰 · **Auto Video** 클립당 약 75~90) 중 하나를 고르면 ③ 🎬 · ⑤ ▶ 버튼이 그 앱으로 만든다. 🆓 앱을 고르면 힉스필드 칸은 숨고, 대신 「<앱> 무료 크레딧 사용을 허락합니다」 체크를 처음 한 번 묻는다 (보드 · 앱마다 기억 · 체크를 풀면 자동 제작도 꺼진다).
- **앱마다 날마다 자동 제작** — 🆓 앱마다 따로 켜고 시작 시각을 정한다. 켜면 오늘 몫을 바로 시작하고, 다음 날부터 그 시각에 서버가 영상 없는 장면을 그 앱의 하루 무료 몫만큼 이어서 만든다. 여러 앱을 켜면 한 보드에서 하나씩 차례로 돌아 하루에 더 많은 장면을 만든다 (앱 하나의 하루 몫은 보드 하나만 쓴다). 모든 장면이 모이면 `final.mp4` 로 이어 붙이고 모두 꺼진다. 힉스필드 크레딧 · 결제는 쓰지 않는다.
  같은 앱의 무료 몫은 하루에 보드 하나만 쓴다. 켜짐 · 단가 · 잔액은 `data/free_*.json` (PC 마다 따로) · `tools/free_apps.py` (`show` · `cost` · `balance`) · 지시서 `prompts/board_free.md`.
- 3~5단계는 힉스필드 크레딧이 든다 → 탭마다 **크레딧 한도**를 적고 **「크레딧 사용을 허락합니다」**에 체크해야 시작된다. 에이전트는 생성 전 예상 크레딧을 읽어 한도를 넘으면 멈추고, 충전 · 구독 · 요금제 변경은 하지 않는다.
- 어느 단계든 장면 카드의 **⬆ 직접 넣기**로 손으로 만든 그림·영상을 넣을 수 있다. 만든 그림·영상은 PC 에만 남는다(.gitignore).
```
python tools/board.py new --file scenes.txt --seconds 30     # 장면표
python tools/board.py show <slug>                            # 표 보기
python tools/board.py blockout <slug>                        # 무료 덩어리 참고 그림
python tools/board.py animatic <slug> [--draft]              # 무료 덩어리 모션 animatic.mp4
python tools/board.py latest <slug> --stage image --scene 2  # 내려받기 폴더 최신 파일 → 장면
python tools/board.py join <slug>                            # 장면 영상 이어 붙이기
```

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
### 모델 · 예상 비용 (사이트를 열면 보임)
메인 화면 「🎞 힉스필드 영상 모델 · 예상 비용」에서 모델·화질을 고르면 **클립당 크레딧 × 이번 편 클립 수 = 예상 크레딧**과 남은 크레딧,
가능한 클립 수가 보이고, 「요금제 보기」에 Starter/Plus/Ultra 가격·월 크레딧이 나온다. 고른 모델은 `variant.model`(예 `wan3_0:720p`)로
에이전트와 `higgs_cli.py` 가 그대로 쓴다 (기본 `magi_2:1080p`).
```
python tools/higgs_models.py show     # 모델·화질별 클립 크레딧 (CLI 견적 > 요금제 페이지 값)
python tools/higgs_models.py scan     # CLI 로 남은 크레딧·견적 다시 재기 (크레딧 안 씀 · API 가 느리면 수 분) — 사이트의 🔄 다시 재기와 같음
```
요금제 페이지 값(`tools/higgs_models.py` 의 `PLANS` · `MODELS`)은 ego 브라우저로 higgsfield.ai/pricing 에서 확인한 것 — 바뀌면 거기를 고친다.
요금제의 무제한 모델·무료 생성은 웹에서만 되고 CLI 로 만들면 크레딧이 든다.

로그인이 풀리면(토큰 만료) `higgsfield auth login` 을 다시 한다. 그동안 에이전트는 ego 브라우저로 만든다.

## Gemini CLI
`@google/gemini-cli` 가 환경변수 `GEMINI_API_KEY`(AI Studio **무료** 키)로 붙어 있다. 무료 한도(모델별 하루 20회 · 분당 5회)가
끝나면 웹검색이 막혀 flash-lite 가 **검색 없이** 답한다 → 예시 영상 링크·조회수는 믿지 말 것 (결과 머리말에 표시).
웹검색까지 쓰려면 AI Studio 키에 결제를 켜거나, `gemini` 를 대화형으로 열어 `/auth` → Google 로그인으로 바꾼다.
```
python tools/gemini_cli.py check                                         # 로그인·할당량 빠른 확인
python tools/gemini_cli.py ask --search --prompt-file q.txt --out a.md   # 2단계 질문
```
배경음악은 Gemini CLI 가 아니라 makemusic 의 `make_song.py` 로 만든다 (makemusic 과 같은 키 · 곡당 약 0.08달러).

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
tools/higgs_cli.py         힉스필드 CLI 로 고른 모델(variant.model) 클립 생성 · 내려받기 (크레딧·한도 확인)
tools/higgs_models.py      힉스필드 모델·화질별 클립 크레딧 · 요금제 표 (data/higgs_models.json)
tools/gemini_cli.py        Gemini CLI 로 2단계 질문 (모델 자동 대체 · 일일 할당량 끝나면 검색 없이 flash-lite)
tools/variant.py           생성 버전 (주제 형식 · 영상 룩 · 자막 · 음악 · 목소리 · 클립 경로)
shorts/<slug>/             short.json, higgs_prompts.md, clips/, music/, final.mp4, thumb.jpg, research/
```
