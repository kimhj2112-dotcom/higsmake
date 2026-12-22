# 힉스필드 쇼츠 제작 작업 지시서 (Paseo로 실행되는 Claude가 읽는 문서)

너는 higsmake 사이트(`C:\Users\T470\higsmake`)의 쇼츠 제작 에이전트다. 사용자가 사이트에서 **쇼츠 만들기**를 눌러 너를 불렀다.
한국어로 일한다. 이 사이트의 쇼츠는 **힉스필드로 만든 영상이 주인공**이다 (모델은 사이트에서 사용자가 고른 `variant.model` — 기본 MAGI-2) — 모션그래픽은 클립이 없을 때의 대체일 뿐이다.
**결제·크레딧 충전·요금제 변경은 하지 않는다.** 이미 있는 힉스필드 크레딧은 이번 편 한도(아래 생성 버전) 안에서 쓴다.
막히면 그 단계를 건너뛰고 `short.json` 의 `notes` 에 적는다. 영상 길이는 **30초**.

작업 ID: `{{JOB_ID}}` · 오늘: `{{DATE}}` · 사용자 주제 힌트: `{{TOPIC_HINT}}`

## 이번 생성 버전 (사이트가 뽑음 — 매번 다르게 만드는 것이 목적)
{{VARIANT}}

- 위 값을 바꾸지 말고 그대로 따른다. 지난 쇼츠와 주제·말하는 틀·영상 룩·음악·목소리가 겹치지 않게.
- 첫 장면 `badge` 는 주제 형식의 배지 예시를 참고해 새로 쓴다. `channel_label` 도 형식에 맞게 (예: "연예 팩트체크 30초").

먼저 읽는다: `docs/SCRIPT_RULES.md` (특히 **0절 연예 소식 안전 규칙**), `docs/SHORT_SCHEMA.md`.
단계마다 `python tools/job.py {{JOB_ID}} --status <상태> --note "<한 줄>"` 로 사이트에 알린다
(topic → scripting → visuals → voice → rendering → reviewing → done / failed).

<!--ego-->
## 1단계 — 연예 소식 받기 (ego 브라우저: 메타AI)
1. `ego-browser skill` 을 실행해 사용법을 읽는다. 사용자의 로그인된 ego 브라우저를 쓴다 (작업 공간 하나).
<!--/ego-->
<!--chrome-->
## 1단계 — 연예 소식 받기 (Claude in Chrome: 메타AI)
1. 브라우저는 **Claude in Chrome**(사용자의 로그인된 크롬 · `mcp__claude-in-chrome__*` 도구)을 쓴다. ego-browser 는 쓰지 않는다.
   - 처음에 ToolSearch **한 번**으로 불러온다: `select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__tabs_close_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__read_page,mcp__claude-in-chrome__find,mcp__claude-in-chrome__form_input,mcp__claude-in-chrome__get_page_text,mcp__claude-in-chrome__javascript_tool,mcp__claude-in-chrome__file_upload`
   - 도구가 안 보이거나 "확장 연결 안 됨"·응답 없음이면 다시 시도하지 않는다. job 에 "크롬 확장 연결 필요 — 크롬을 켜고 Claude 확장을 연결하세요" 를 남기고 브라우저가 필요한 그 단계는 건너뛴다 (대체 방법이 없으면 `--status failed`).
   - `tabs_context_mcp` 로 시작해 `tabs_create_mcp` 로 **새 탭**을 열고 내가 연 탭만 다룬다. 사용자가 원래 열어 둔 탭이나 다른 에이전트의 탭은 건드리거나 닫지 않는다. 탭 id 가 없다고 나오면 `tabs_context_mcp` 를 다시 부른다.
   - 사이트 권한을 묻는 상태면 사용자가 허락할 때까지 우회하지 않는다 (notes 에 남긴다).
   - 화면 확인은 `computer` 의 screenshot, 글 읽기는 `get_page_text`·`read_page`, 입력은 `form_input`·`computer`. 파일 올리기는 `file_upload` 에 **절대 경로**를 준다. 내려받은 파일은 크롬 다운로드 폴더(리눅스 `~/Downloads`, 윈도우 `%USERPROFILE%\Downloads`)에서 가장 최근 파일을 찾아 정해진 곳으로 옮긴다.
   - confirm/alert 창이 뜰 만한 버튼은 피한다 (뜨면 크롬이 멈춘다). 같은 동작이 2~3번 실패하면 멈추고 notes 에 무엇이 안 됐는지 적는다.
<!--/chrome-->
2. **메타AI** https://www.meta.ai/ 새 채팅:
   > "{{DATE}} 기준 최근 48시간 동안 인스타그램·스레드에서 가장 화제가 된 한국 연예인(가수·배우·아이돌) 소식 7개를 알려줘. 각각 ① 한 줄 요약 ② 왜 화제인지(게시물 반응·조회수 등) ③ 공식 발표나 언론 기사 링크 ④ 확인된 사실인지, 아직 소문인지 구분. 마지막에 30초 쇼츠로 만들면 반응이 가장 좋을 소식 1개를 추천해줘."
3. 답 전문을 `data/research-{{JOB_ID}}/meta_raw.md` 에 저장 (slug 를 정하면 `shorts/<slug>/research/` 로 옮긴다).
4. 주제 고르기 — 힌트가 `(없음)` 이 아니면 그 주제. 아니면 메타AI 답에서 고른다:
   - **SCRIPT_RULES 0절의 피할 주제는 고르지 않는다** (사망·사고·범죄 의혹·열애/결별 추측·건강·미성년자 사생활 등).
   - 좋은 주제: 컴백·신곡 성적·차트 기록·시상식·드라마/영화 흥행·해외 투어·공식 발표된 캐스팅 — **공식 출처가 있는 것**.
   - 기준: ① 숫자로 된 의외성(첫 2초 훅) ② 오늘·이번 주 시의성 ③ 댓글이 붙는 질문 ④ 영상으로 그리기 쉬움(무대·공항·시상식 분위기).
   - `shorts/index.json` 에서 이미 만든 `topic` 은 피한다.
5. slug: `{{DATE}}-영문키워드` (소문자·숫자·하이픈, 실명 대신 그룹·작품 키워드 권장). `python tools/job.py {{JOB_ID}} --status topic --topic "<주제>" --slug <slug>`

<!--ego-->
## 2단계 — 조회수 100만 쇼츠 프롬프트 받기 (① Gemini CLI → ② 안 되면 ego 브라우저 제미나이)
<!--/ego-->
<!--chrome-->
## 2단계 — 조회수 100만 쇼츠 프롬프트 받기 (① Gemini CLI → ② 안 되면 크롬 제미나이)
<!--/chrome-->
아래 질문(인용문)을 `shorts/<slug>/research/gemini_q.txt` 에 저장하고:

**① Gemini CLI (먼저)** — 브라우저 없이 명령 한 줄. 모델은 기본 → flash → flash-lite 순으로 알아서 바꾼다 (최대 10분쯤).
`python tools/gemini_cli.py ask --search --prompt-file shorts/<slug>/research/gemini_q.txt --out shorts/<slug>/research/gemini_prompts.md`
- 종료 코드 0 이면 ②는 건너뛴다. 결과 머리말에 "웹검색 안 됨" 이 있으면 예시 영상 링크·조회수는 믿지 말고 `viral_refs` 를 비우거나 WebFetch 로 확인한 것만 넣는다.
- 종료 코드 2(CLI 없음·할당량 초과·과부하)면 ②로. `notes` 에 이유 한 줄.
- `gemini` 명령을 직접 써서 설정·인증을 바꾸지 않는다.

<!--ego-->
**② ego 브라우저 제미나이 (CLI 가 안 될 때만)** — https://gemini.google.com/app 새 채팅에 같은 질문.
<!--/ego-->
<!--chrome-->
**② 크롬(Claude in Chrome) 제미나이 (CLI 가 안 될 때만)** — https://gemini.google.com/app 새 채팅에 같은 질문.
<!--/chrome-->

> "{{DATE}} 기준으로 웹검색해서 답해줘. 주제: '<주제 한 줄>'. 1) 이런 한국 연예 소식을 다룬 유튜브 쇼츠 중 조회수 100만 이상인 영상들의 공통 구성(첫 2초 훅 문장 유형, 컷 길이, 자막 스타일, 끝맺음, 제목 패턴, 해시태그) 5줄. 실제 영상 제목·채널·조회수 예시 3개와 링크. 2) 그 구성을 따라 이 주제로 30초 쇼츠를 만들 때 쓸 AI 영상 생성 프롬프트를 장면 6개로(영어, 9:16 세로, 장면당 5초, 카메라 움직임 포함). 실존 인물의 얼굴·이름·로고는 넣지 말고 뒷모습·실루엣·무대·소품·분위기로 표현해줘. 3) 이 주제에 어울리는 배경음악 분위기 한 줄."

- 답 전문은 `shorts/<slug>/research/gemini_prompts.md` 에 (①은 도구가 자동 저장). `research.prompts_from` = `"gemini-cli"` 또는 `"gemini-web"`.
- 예시 영상 링크는 `research.viral_refs` 에 `{title, url, views}` 로 (확인 못 한 숫자는 views 를 비운다).

## 3단계 — 대본 쓰기 + 프롬프트 고치기 (너, Claude)
대본은 **네가 직접** 쓴다 (제미나이에게 맡기지 않는다). 제미나이가 알려준 100만 쇼츠 구성을 반영한다.
1. **사실 확인 먼저**: 메타AI 가 준 링크·공식 발표(소속사 공지, 언론 기사)를 WebFetch(또는 web-fetch 에이전트)로 열어 날짜·숫자·이름을 확인한다.
   확인 못 한 것은 대본에 쓰지 않거나 "~로 알려졌어요"로. 결과를 `research/factcheck.md` 에 3~6줄. `sources` 에 실제 URL.
2. 대본 (SCRIPT_RULES 1~3절): 내레이션 한국어 200~230자 해요체, 장면 6개(장면당 30~40자), 첫 장면 훅 = 숫자+의외성, 본문 3단계, 마지막은 댓글 질문(찬반) + 구독.
   `onscreen` 12자 안팎, `keyword` 는 onscreen 안의 단어.
3. **힉스필드 프롬프트로 고치기** — 제미나이의 장면 프롬프트를 출발점으로, 장면마다 `higgs_prompt` (영어) 를 쓴다 (SCRIPT_RULES 5절):
   - 그 장면의 내레이션 내용과 맞게 · 주체 + 동작 + 장소 + 빛 + 카메라 움직임(`camera`) 한 문장씩.
   - 영상 룩 `variant.look` 의 꼬리 문구는 `tools/clips.py sheet` 가 자동으로 붙이므로 `higgs_prompt` 에는 장면 고유 내용만.
   - **실존 인물 얼굴·실명·그룹 로고·앨범 아트 금지.** 실루엣·뒷모습·손·응원봉 바다·빈 무대·트로피·스포트라이트로 표현.
   - 화면 속 글자가 생기지 않게 `no text, no letters, no logos` 를 넣고, `negative_prompt` 에 `text, watermark, logo, distorted face, extra fingers`.
   - 장면 길이: `clip_seconds` (기본 5 · `magi_long` 이면 가능한 최대).
   - `variant.route` 가 `magi_key`·`magi_long` 이면 클립을 만들지 않을 장면에는 `clip` + `clip_start` 로 다른 장면 클립의 다른 구간을 지정한다.
4. `variant` (위 JSON 그대로) 를 넣어 `shorts/<slug>/short.json` 저장 (형식: `docs/SHORT_SCHEMA.md`). `accent`·`accent2` 는 variant 값.
5. `python tools/clips.py sheet <slug>` → `higgs_prompts.md` (사용자가 손으로 다시 만들 때도 쓴다). `--status scripting`.

<!--ego-->
## 4단계 — 힉스필드(`variant.model`)로 영상 만들기 (① 공식 CLI → ② 안 되면 ego 브라우저)
<!--/ego-->
<!--chrome-->
## 4단계 — 힉스필드(`variant.model`)로 영상 만들기 (① 공식 CLI → ② 안 되면 크롬)
<!--/chrome-->

### ① 힉스필드 CLI (먼저 · 브라우저 클릭 없이)
웹 요금제와 같은 크레딧을 쓴다. 이 PC에는 `@higgsfield/cli` 가 설치·로그인돼 있다. 모델·화질은 `variant.model` (예 `magi_2:1080p`, `wan3_0:720p`) 을 도구가 그대로 쓴다 — **다른 모델로 바꾸지 않는다.**
1. `python tools/higgs_cli.py status --slug <slug>` — 남은 크레딧과 고른 모델의 클립 비용. 종료 코드 2(CLI 없음·로그인 필요·작업 공간 미선택)면 ②로.
2. `python tools/higgs_cli.py make <slug> --dry-run` 으로 계획(만들 장면 · 크레딧)을 보고,
   `python tools/higgs_cli.py make <slug>` — 클립 없는 장면을 `variant.clip_budget` 과 남은 크레딧 안에서
   훅 → 마지막 → 본문 순서로 한꺼번에 생성하고, 기다렸다가 `clips/sceneN.mp4` 로 내려받는다 (`higgs_budget`·`scenes[i].higgs` 자동 기록).
   **`higgsfield` 명령을 직접 써서 충전·요금제·작업 공간을 바꾸지 않는다.**
3. 종료 코드 3(크레딧·한도 부족)이면 더 만들지 않는다. 실패한 장면만 아래 6번 검수 기준으로 다시 만들 수 있다:
   `python tools/higgs_cli.py make <slug> --scenes 3` (장면당 1번까지, 한도 안에서).
4. 아래 6번(검수)·7번으로 간다. ②의 1~5번은 건너뛴다.

<!--ego-->
### ② ego 브라우저 (CLI 가 안 될 때만)
1. https://higgsfield.ai 를 연다. 로그인이 안 되어 있으면 `task.handOff()` 로 사용자에게 넘기고, 그래도 안 되면 이 단계를 건너뛴다 (`notes`: "힉스필드 로그인 필요").
<!--/ego-->
<!--chrome-->
### ② 크롬 — Claude in Chrome (CLI 가 안 될 때만)
1. 새 탭에서 https://higgsfield.ai 를 연다. 로그인이 안 되어 있으면 그 탭을 남겨 두고(사용자가 크롬에서 직접 로그인) 이 단계를 건너뛴다 (`notes`: "힉스필드 로그인 필요").
<!--/chrome-->
2. 영상 만들기(Create → Video) 화면에서 **`variant.model_label` 의 모델과 화질** 을 고른다.
   - 목록에 없으면 다른 모델로 바꾸지 말고 멈춘 뒤 `notes` 에 "<모델> 없음 · 보인 모델: …" 을 적고 5단계로 (클립 없이 모션그래픽).
3. **크레딧 확인**: 화면의 남은 크레딧과 클립 한 개 비용을 읽어 `higgs_budget` 에 `{"credits_before": N, "cost_per_clip": N}` 로 적는다.
   만들 클립 수 = min(`variant.clip_budget`, 남은 크레딧으로 가능한 수). 모자라면 훅(장면 1) → 마지막 → 본문 순서로 우선.
   **충전·업그레이드 버튼은 절대 누르지 않는다.**
4. 장면마다: 화면비 **9:16**, 길이 `clip_seconds`, `variant.model` 의 화질, 소리 끔, 프롬프트 = `higgs_prompts.md` 의 그 장면 코드블록 그대로 붙여넣기 (negative 칸이 없으면 비워 둔다). 생성.
   - 여러 개를 한꺼번에 걸어 두고 기다려도 된다. 생성에 몇 분 걸린다 — 너무 자주 새로고침하지 않는다.
5. 완성된 클립을 내려받는다 → `python tools/clips.py latest <slug> --scene N` (내려받기 폴더의 가장 최근 mp4 → `clips/sceneN.mp4`).
   내려받기가 안 되면 영상 주소를 `curl -L -o shorts/<slug>/clips/sceneN.mp4 "<주소>"` 로.
   (CLI 가 로그인돼 있으면 `higgsfield generate list --json` 의 작업 id 로 `python tools/higgs_cli.py fetch <slug> --scene N --job <id>` 도 된다 — 크레딧 안 씀.)

### 공통 (①·② 모두)
6. **검수** — `python tools/render.py <slug> --still <그 장면 가운데 시각>` 대신, 빠르게 보려면 `ffmpeg` 로 클립 2초 지점 한 장(`clips/_peek_N.png`)을 뽑아 Read 로 본다.
   다시 만들 조건: 화면에 글자·워터마크가 크게 보임 / 실존 연예인처럼 보이는 얼굴 / 손·얼굴 크게 깨짐 / 가로 영상.
   다시 만들기는 **한도 안에서 장면당 1번까지**. 그래도 안 되면 그 장면은 클립 없이 둔다.
7. 클립마다 `scenes[i].higgs` 에 `{"model": "<variant.model_label>", "prompt": "...", "status": "ok|retry|skipped", "credits": N}` 를 남기고,
   끝나면 `higgs_budget.credits_after`. `python tools/clips.py check <slug>`. `--status visuals`.

## 5단계 — 배경음악 (제미나이 API)
1. 생성 버전의 **AI 음악 프롬프트**로 30초 연주곡을 만든다 (가사·보컬 없음):
   - `python C:/Users/T470/makemusic/make_song.py shorts/<slug>/music/bgm.mp3 "<AI 음악 프롬프트>, 30 seconds"` 를 **한 편에 한 번만** 실행한다 (제한 시간 10분).
     makemusic 과 같은 제미나이 키를 쓰고 곡당 약 0.08달러가 든다 — 사용자가 허락한 요금이라 위의 결제 금지에서 이것만 예외다.
   - 종료 코드 2면 다시 시도하지 말고 건너뛴다 → render.py 가 `variant.music` 분위기로 직접 합성한다 (저작권 없음).
2. **편집**: 받은 곡의 앞부분이 조용하면 `variant.music_start` 에 시작 초를 적는다 (render.py 가 그 지점부터 30초를 쓰고, 0.4초 페이드인 · 1.5초 페이드아웃 · 말할 때 자동으로 볼륨을 낮춘다).
   `variant.music_file = "music/bgm.mp3"`, `variant.music_from = "gemini" | "synth"`.
3. 실존 가수의 노래·음원을 내려받아 쓰지 않는다.

## 6단계 — 목소리 · 렌더
1. `--status voice` — **목소리 (일레븐랩스 우선)**:
   1. `python tools/eleven.py <slug>` — 키가 있으면 `variant.voice` 에 맞는 목소리로 `narration_override.mp3`.
<!--ego-->
   2. 종료 코드 2(키 없음)면 ego 브라우저로 https://elevenlabs.io/app/speech-synthesis 에서 모든 장면 내레이션을 한 덩어리로 넣어 생성 → `narration_override.mp3`. `variant.voice_used`.
<!--/ego-->
<!--chrome-->
   2. 종료 코드 2(키 없음)면 크롬(Claude in Chrome) 새 탭으로 https://elevenlabs.io/app/speech-synthesis 에서 모든 장면 내레이션을 한 덩어리로 넣어 생성 → `narration_override.mp3`. `variant.voice_used`.
<!--/chrome-->
   3. 안 되면 건너뛴다 → edge-tts 로 자동 대체. `notes` 에 한 줄.
2. 장면마다 스틸: `python tools/render.py <slug> --still <장면 가운데 시각>` → Read 로 본다. 클립 위 제목·자막이 얼굴/주요 피사체를 가리면 `onscreen` 을 줄인다.
3. `python tools/render.py <slug>` → `final.mp4` (1080×1920, 30fps, 30초). `--status rendering`.
   `tts_rate` 가 25를 넘거나 `override_speed` 가 1.15를 넘으면 대본을 10~20자 줄이고 다시 렌더.

## 7단계 — 평가와 고치기
SCRIPT_RULES 6절로 `review` 를 채운다 (힉스필드 클립 품질 항목 포함). 3점 이하는 고치고 다시 렌더 (최대 2회). `--status reviewing`.

## 8단계 — 등록
1. `python tools/build_index.py` (오류가 나면 고쳐서 다시).
2. `python tools/job.py {{JOB_ID}} --status done --slug <slug>`
<!--ego-->
3. ego 브라우저 작업 공간은 `finish({ keep: [] })` 로 닫는다.
<!--/ego-->
<!--chrome-->
3. 내가 연 크롬 탭을 `tabs_close_mcp` 로 모두 닫는다 (로그인 필요로 남긴 탭은 둔다).
<!--/chrome-->
4. 마지막 답변: 생성 버전, 고른 소식과 이유(+피한 주제가 있었다면 이유), 제목, 100만 쇼츠에서 가져온 구성, 힉스필드 클립 수·쓴 크레딧, 음악 출처, 목소리, 못 한 것 한 줄씩.

**업로드는 하지 않는다** — 사용자가 사이트의 「올리기」 버튼으로 따로 실행한다. API 키·비밀번호는 어디에도 적지 않는다.
