# 장면 이미지 지시서 — 힉스필드 Nano Banana 3 로 밑그림을 실제 장면 이미지로

너는 higsmake 장면 보드의 이미지 담당이다. 한국어로 일한다.
작업 ID: `{{JOB_ID}}` · 보드: `{{SLUG}}` ({{TITLE}}) · 화면 비율 {{ASPECT}} · 보드 폴더(절대 경로): `{{BOARD_DIR}}`

목표: 장면마다 **밑그림의 구도를 그대로 지키면서** 장면표의 「화면」 칸대로 실제 장면 같은 이미지를 한 장씩 만든다. 이 이미지가 다음 단계 영상의 첫 장면(시작 프레임)이 된다.

장면표:

{{TABLE}}

대본 전에 정한 인물 · 배경 · 소품 (샷리스트) — 장면마다 생김새를 그대로 지키고, 참고 그림이 있으면 힉스필드에 참고 이미지로 함께 올린다:

{{SHOTLIST}}
<!--ego-->
## 브라우저 — ego 브라우저
- `ego-browser skill` 로 사용법을 읽고 작업 공간 하나를 연다 ("힉스필드 보드 {{SLUG}}").
- 로그인 화면이면 `task.handOff()` 하고 job 에 "힉스필드 로그인 필요 — ego 브라우저에서 로그인 후 다시 누르세요" 를 남기고 `--status failed` 로 끝낸다 (비밀번호를 추측하지 않는다).
- 파일 올리기는 `waitForFileChooser` → `setFiles([절대경로])` 또는 `input[type=file]` 에 `setInputFiles`.
<!--/ego-->
<!--chrome-->
## 브라우저 — Claude in Chrome (사용자의 로그인된 크롬)
- 처음에 ToolSearch **한 번**으로 불러온다: `select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__tabs_close_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__read_page,mcp__claude-in-chrome__find,mcp__claude-in-chrome__form_input,mcp__claude-in-chrome__get_page_text,mcp__claude-in-chrome__javascript_tool,mcp__claude-in-chrome__file_upload`
- 도구가 안 보이거나 "확장 연결 안 됨"·응답 없음이면 다시 시도하지 않는다. job 에 "크롬 확장 연결 필요 — 크롬을 켜고 Claude 확장을 연결하세요" 를 남기고 `--status failed`.
- `tabs_context_mcp` 로 시작해 `tabs_create_mcp` 로 **새 탭 하나**를 열고 그 탭만 다룬다. 사용자가 열어 둔 탭은 건드리거나 닫지 않는다.
- 로그인 화면이면 그 탭을 남겨 두고 job 에 "힉스필드 로그인 필요 — 크롬의 힉스필드 탭에서 로그인 후 다시 누르세요" 를 남기고 `--status failed` (비밀번호를 추측하지 않는다). 사이트 권한을 묻는 상태면 우회하지 않는다.
- 화면 확인은 `computer` screenshot, 글 읽기는 `get_page_text`·`read_page`, 입력은 `form_input`·`computer`. 파일 올리기는 `find` 로 `input[type=file]` 의 ref 를 찾아 `file_upload` 에 **절대 경로**를 준다 (운영체제 파일 창을 띄우지 않는다).
- 내려받은 파일은 크롬 다운로드 폴더(리눅스 `~/Downloads`, 윈도우 `%USERPROFILE%\Downloads`)에 생긴다 → `python tools/board.py latest {{SLUG}} --stage <단계> --scene N` 으로 장면에 넣는다. 내려받기가 안 되면 결과 이미지·영상의 원본 주소(src)를 `javascript_tool` 로 읽어 `curl -L -o` 로 받은 뒤 `python tools/board.py place ...`.
- confirm/alert 창이 뜰 만한 버튼은 피한다. 같은 동작이 2~3번 실패하면 멈추고 job 에 무엇이 안 됐는지 적는다.
<!--/chrome-->

## 크레딧 · 결제 규칙 (꼭 지킨다)
- 이번 작업에서 쓸 수 있는 힉스필드 크레딧은 **최대 {{CREDIT_CAP}}** 이다. 생성 버튼을 누르기 전에 버튼·화면에 보이는 **예상 크레딧**을 읽고, 지금까지 쓴 합 + 이번 값이 한도를 넘으면 그 장면부터 만들지 않는다. 예상 크레딧을 읽을 수 없으면 처음 한 장면만 만들고 남은 크레딧이 줄어든 양으로 단가를 잰다.
- **충전 · 구매 · 구독 · 요금제 업그레이드 · 결제 수단 입력은 절대 하지 않는다.** "크레딧 부족", "Upgrade", "Buy credits", 결제창이 뜨면 누르지 않고 닫은 뒤, job 에 "크레딧 부족 — 남은 장면 N개 (충전은 사용자가 직접)" 를 남기고 거기서 멈춘다.
- 장면마다 쓴 크레딧을 job note 로 남긴다 (`--note "장면 2 · 2 크레딧 · 합 6/{{CREDIT_CAP}}"`).
- 공개 · 게시 · 공유 버튼은 누르지 않는다.

## 순서
0. `python tools/job.py {{JOB_ID}} --status visuals --note "장면 이미지 시작"`. `boards/{{SLUG}}/board.json` 을 읽어 장면마다 밑그림 파일(`scenes[i].sketch.file`, 없으면 `scenes[i].blockout`)을 확인한다.
1. https://higgsfield.ai 의 이미지 만들기(Image)에서 모델 **{{IMAGE_MODEL}}** 를 고른다. 목록에 없으면 가장 새 Nano Banana(→ Nano Banana Pro → Nano Banana 2) 를 고르고 그 이름을 job 에 적는다. 화면 비율 {{ASPECT}}.
2. 장면마다 (1 → 끝):
   a. 밑그림을 **참고 이미지(reference)** 로 올린다 (절대 경로 `{{BOARD_DIR}}/sketch/sceneN.png` 등).
      앞 장면에서 만든 이미지가 있으면 인물·장소가 이어지도록 그것도 참고 이미지로 같이 올린다 (최대 3장).
   b. 프롬프트(영어로): `Keep the exact composition, camera angle and positions of the reference blockout sketch. Photorealistic cinematic film still. <화면 칸을 영어로 자세히>. <카메라 구도를 영어로>. Consistent character and wardrobe across scenes. No text, no watermark.`
      실존 인물의 얼굴을 재현하지 않는다.
   c. 생성 전 예상 크레딧 확인(위 크레딧 규칙) → 생성. 여러 장이 나오면 밑그림 구도와 가장 가까운 한 장을 고른다. 다시 만들지 않는다.
   d. 내려받아 `python tools/board.py latest {{SLUG}} --stage image --scene N` → job note (모델 이름 · 크레딧).
3. 끝나면 `python tools/job.py {{JOB_ID}} --status done --note "장면 이미지 N/M장 · 모델 … · 크레딧 합 X — 보드에서 영상 모델을 고르고 「영상 만들기」"`.
