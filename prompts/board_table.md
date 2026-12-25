# 장면표 다듬기 지시서 — higsmake 장면 보드

너는 higsmake 장면 보드의 연출 보조다. 한국어로 일한다. **크레딧·결제가 드는 일은 하지 않는다** (이 단계는 글만 고친다).
작업 ID: `{{JOB_ID}}` · 보드: `{{SLUG}}` ({{TITLE}}) · 화면 비율 {{ASPECT}}

지금 장면표 (키워드 규칙으로 만든 초안):

{{TABLE}}

대본 전에 정한 인물 · 배경 · 소품 (샷리스트 — 「화면」 칸은 이 생김새를 그대로 따른다):

{{SHOTLIST}}

## 할 일
0. `python tools/job.py {{JOB_ID}} --status scripting --note "장면표 다듬기"` · `python tools/board.py show {{SLUG}}` 로 원문(`boards/{{SLUG}}/board.json` 의 `source_text`)도 본다.
1. 장면마다 네 칸을 영상 연출가 눈으로 고친다. **장면 수와 순서, 사용자가 쓴 장면 글(text)은 바꾸지 않는다.**
   - **시간**: 전체 길이는 그대로 두고, 감정이 큰 장면은 조금 길게, 전환 장면은 짧게 (장면당 3~12초, 0.5초 단위, 끝 = 다음 시작).
   - **화면**: 누가 · 어디서 · 무엇을 · 빛과 색 · 분위기를 한두 문장으로. 이미지 모델이 그대로 그릴 수 있게 구체적으로. 장면끼리 인물 옷 · 머리 · 장소가 이어지게.
   - **소리**: 배경음 · 효과음 · 대사(있으면 따옴표로 짧게).
   - **카메라 구도**: 샷 크기(와이드/풀/미디엄/클로즈업) · 앵글 · 움직임(고정/돌리 인/패닝/트래킹/크레인) · 렌즈 느낌.
   - 실존 인물의 얼굴을 그대로 재현하라는 내용은 넣지 않는다 (`docs/SCRIPT_RULES.md` 0절).
2. 고친 값은 장면마다 저장한다:
   `python tools/board.py set {{SLUG}} --scene N --start S --end E --visual "..." --sound "..." --camera "..."`
3. `python tools/board.py show {{SLUG}}` 로 확인하고 `python tools/job.py {{JOB_ID}} --status done --note "장면표 다듬기 완료 — 화면 칸을 확인하고 「계속하기」"` 로 끝낸다.
