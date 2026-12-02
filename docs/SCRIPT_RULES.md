# 쇼츠 대본·제작 규칙 (higsmake · 힉스필드 영상 중심 연예 쇼츠)

쇼츠 제작 에이전트가 매번 읽는 규칙집. makeshort 의 `docs/SCRIPT_RULES.md` 를 바탕으로, 연예 소식 + 힉스필드 magi-2 영상에 맞게 고쳤다.
**지시가 서로 부딪히면 가장 최근에 내린 지시를 따른다.** 단, 0절(안전 규칙)은 항상 지킨다.

## 0. 연예 소식 안전 규칙 (가장 먼저)
실존 연예인을 다루므로 초상권·명예훼손·딥페이크 문제가 생기지 않게 한다.

| 하지 않는다 | 대신 |
|---|---|
| 실존 연예인의 얼굴·몸을 AI 영상으로 만들기 (닮게 만들기 포함) | 실루엣·뒷모습·손·응원봉·빈 무대·소품·분위기 |
| 영상 프롬프트에 실명·그룹명·로고·앨범 아트 | `a K-pop idol silhouette`, `a famous actress seen from behind` 처럼 익명 |
| 기사·인스타 사진·뮤직비디오 화면을 내려받아 쓰기 | 힉스필드로 새로 만든 영상만 |
| 실존 가수 음원 사용 | AI 연주곡 또는 직접 합성 음악 |
| 확인 안 된 소문을 사실처럼 말하기 | 공식 발표·기사 원문에서 확인한 것만, 나머지는 "~로 알려졌어요" 또는 빼기 |

**피할 주제**: 사망·사고·자살·투병 등 건강 문제, 수사·재판 중인 범죄 의혹, 열애·결별·이혼 추측, 가족사, 미성년 연예인의 사생활, 악플·혐오를 부추기는 비교.
이런 소식뿐이면 그다음으로 화제인 긍정·중립 소식을 고른다. 제목·썸네일 문구도 사실과 다른 낚시는 쓰지 않는다.
영상 안에 "AI 생성 영상 · 실제 장면 아님" 표시가 자동으로 들어가고, 업로드 때 플랫폼의 AI 생성 표시를 켠다.

## 1. 길이와 분량 — **30초**
- 영상 길이 정확히 30초 (렌더러가 맞춘다).
- 내레이션 한국어 **200~230자**, 장면 **6개** (장면당 30~40자 · 4~5초 → 힉스필드 5초 클립 하나와 맞는다).
- 길면 렌더러가 말 속도를 올린다(최대 +40%). 그래도 길면 대본을 줄인다.

## 2. 구성 (대본규칙 + 조회수 100만 쇼츠 구성)
1. **첫 2초 안에 궁금증 한 문장.** 숫자 하나 + 의외성 하나. (예: "공개 하루 만에 1천만?")
2. **영상 하나에 메시지 하나.**
3. **본문 3단계** — 무슨 일이 → 왜 화제인가 → 그래서 앞으로 (장면 2~5).
4. **마지막은 댓글 질문**(찬반으로 답할 수 있게) + 구독 유도.
5. 제미나이가 찾은 100만 쇼츠의 공통 구성(훅 유형·컷 길이·끝맺음·제목 패턴)을 `research.viral_pattern` 에 적고 따른다.

## 3. 화면
- 힉스필드 클립이 화면 가득 나오고, 위쪽에 제목(`onscreen`, **12자 안팎**), 아래 1/3 에 자막이 얹힌다 — 클립의 주요 피사체는 **화면 가운데(위 560px · 아래 740px 를 뺀 곳)** 에 오게 프롬프트를 쓴다.
- 핵심 단어(`keyword`)는 노란색 강조. 해시태그 `#shorts` 포함 3~5개 (실명 해시태그는 공식 활동 소식일 때만).

## 4. 사실
- 수치·날짜·인물은 **공식 발표·기사 원문을 직접 열어 확인한 것만** (WebFetch). 메타AI·제미나이 답만으로 단정하지 않는다.
- `sources` 에 실제 URL. 장면에 숫자가 나오면 `source_label` 에 출처 이름.

## 5. 힉스필드 magi-2 프롬프트 쓰는 법
한 장면 = 한 클립 = 5초. 프롬프트는 영어 한두 문장:

`[주체] + [동작] + [장소] + [빛·색] + [카메라 움직임] + no text, no letters, no logos`

- 주체는 익명으로: `a silhouetted performer`, `a crowd of fans waving light sticks`, `an empty award-show stage`, `hands holding a ringing smartphone`.
- 동작은 하나만, 5초 안에 끝나는 것: `turns around slowly`, `confetti bursts`, `spotlight sweeps across`.
- 카메라(`camera`): `slow dolly in`, `orbit`, `crane up`, `handheld tracking`, `rack focus` — 장면마다 다르게.
- 주요 피사체는 화면 가운데 (`centered subject, vertical composition`).
- 영상 룩(`variant.look`)의 공통 꼬리는 `tools/clips.py sheet` 가 자동으로 붙인다 → 6장면이 한 영상처럼 이어진다.
- `negative_prompt`: `text, watermark, logo, distorted face, extra fingers, celebrity likeness`.

예 (컴백 소식 · stage_glow):
| 장면 | higgs_prompt |
|---|---|
| 1 훅 | `a sea of glowing light sticks in a dark arena suddenly turning bright pink, centered, slow crane up, no text` |
| 2 | `a silhouetted performer walking onto a foggy stage, back to camera, spotlight snaps on, slow dolly in, no text` |
| 6 | `an empty stage after the show, confetti falling slowly in a single spotlight, gentle pull out, no text` |

클립 검수 — 다시 만들 조건: 글자·워터마크 / 실존 인물처럼 보이는 얼굴 / 손·얼굴 크게 깨짐 / 가로 영상. 장면당 1번까지.

## 6. 평가 (AI 제작 4원칙 · Evaluation → Hill climbing)
`review` 에 1~5점 + 한 줄 근거. 3점 이하는 고쳐서 다시 렌더 (최대 2회).
1. 훅 — 첫 2초가 궁금한가
2. 정확성 — 사실마다 원문 확인했나 · 0절 위반 없나
3. 메시지 하나 — 곁가지가 없나
4. 힉스필드 클립 — 장면 내용과 맞나 · 6장면 룩이 이어지나 · 깨짐/글자 없나
5. 화면 — 스틸에서 제목·자막이 피사체를 가리지 않나 (Read 로 직접 본다)
6. 길이·소리 — 30초, 말 속도(`tts_rate` 25 이하), 음악이 말을 덮지 않나
