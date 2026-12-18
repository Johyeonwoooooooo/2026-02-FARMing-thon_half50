# 방문 복지 문답 데모

복지사가 질문하고 참여자가 직접 대답하는 상황을 시연합니다. 기존 OpenCV 얼굴 대조 앱과 분리되어 있으며 얼굴 등록 DB에 접근하지 않습니다. 실제 신원 인증, 전자서명, 수급자 선정, 신청 접수는 수행하지 않습니다.

[온톨로지 연동 가이드](ONTOLOGY.md)에서 문항별 조회 범위, 정책 스냅샷 연결(`제시 → 선택 → 인터뷰`), 데이터 형식과 오류 처리 방법을 확인할 수 있습니다. 인터뷰는 `welfare_ontology_v3.ttl`의 3개 서식(복지용구 추가급여·통합지원·장기요양등급 변경)을 사용하며, 선택 단계에서 `POST /api/session`으로 선택 서식과 정책 스냅샷을 받습니다.

## 실행

저장소 루트의 `.env`에 `API_KEY` 또는 `OPENROUTER_API_KEY`를 설정합니다. 두 값이 모두 있으면 `API_KEY`를 사용합니다. STT와 LLM 모두 같은 OpenRouter 키를 씁니다. 모델을 바꾸려면 선택 항목인 `STT_MODEL`, `LLM_MODEL`을 추가하고 서버를 다시 시작하세요.

```dotenv
API_KEY=
STT_MODEL=openai/gpt-4o-mini-transcribe
LLM_MODEL=openai/gpt-4.1-mini
```

저장소 루트에서 실행합니다. Python 3.13과 Windows용 Chrome에서 검증했습니다.

```powershell
python -m pip install -r develop/interview/requirements.txt
python -m develop.interview
```

같은 PC의 Chrome 또는 Edge에서 [http://127.0.0.1:8001](http://127.0.0.1:8001)을 엽니다. 종료는 터미널에서 Ctrl+C를 누릅니다. 서버는 루프백 주소에만 바인딩합니다. 첫 실행 때 MediaPipe와 Face Landmarker 파일 약 27 MB를 `develop/interview/.cache/mediapipe/`에 받고 SHA-256을 확인합니다. 다운로드가 실패하면 음성이나 직접 입력을 사용하고, 네트워크를 확인한 뒤 재실행하세요.

## 실제 대화 분석 경로 (React 연동)

기존 `/api/review` 문항별 검토는 그대로 유지합니다. React 화면의 실제 대화 분석은 아래 세션 API를 사용합니다. 두 경로 모두 같은 `API_KEY`와 `LLM_MODEL`만 사용하며 새 외부 AI 서비스나 모델을 추가하지 않습니다.

1. `POST /api/interview/sessions` — `{"benefit":"Form1_WelfareEquip"}` (선택 정책 스냅샷이 있으면 `snapshot`도 전달). 서버가 TTL 정책 근거와 선택 스냅샷을 정제해 세션에 보관합니다.
2. `POST /api/interview/sessions/<sessionId>/turns` — `{speaker, text, startedAtMs?, endedAtMs?}`. `speaker`는 `caregiver`·`senior`·`unknown` 중 하나이며 불명 화자를 임의로 추정하지 않습니다. 시간순 대화 기록과 응답 지연·발화 시간을 서버 메모리에만 보관합니다. `PATCH .../turns/<turnId>`로 기존 발화를 수정하면 세션 revision이 증가하고 이전 PASS는 무효화됩니다.
3. `POST /api/interview/sessions/<sessionId>/analyze` — 키워드 신호 + 전체 대화 + TTL/스냅샷 정책 근거를 기존 LLM에 보내 `coercion`, `leading_question`, `voluntary_intent`, `policy_understanding`, `intent`, `intent_consistency`, `deception`, `policy_consistency`를 구조화해 받고, Python이 최종 `PASS`·`RETRY`·`HOLD`·`BLOCK`과 `risk_types`, `keyword_signals`, `protective_signals`, `evidence`, `referenced_facts`, `reason`, `follow_up`을 확정합니다.
4. `DELETE /api/interview/sessions/<sessionId>` — 대화 세션을 메모리에서 삭제합니다. 세션은 2시간 후 만료되며 파일·DB에 저장하지 않습니다.

- 키워드 탐지(`keyword_risks.py`)는 단일 단어가 아니라 의미 요소의 조합과 부정·보호 표현 범위를 검사해 6개 위험 유형 후보를 `Critical`·`High`·`Medium`·`Low`로 분류하고, 선택권·시간 배려·불이익 없음 등은 별도 `Protective` 신호로 기록합니다. 키워드는 최종 판정을 하지 않습니다.
- LLM 응답은 화자별 필수 근거(강압·유도·기만은 요양보호사, 자발성·이해도·의사·일관성은 어르신, 정책 검증은 요양보호사 발화와 정책 근거)를 검증합니다. 단순 긍정만으로 자발성·이해도·의사를 확정하지 않고, 어르신의 이전·현재 발화가 없으면 일관성을 확정하지 않으며, 최신 어르신 의사 표현을 확인합니다.
- 정책 주장은 각 주장의 `attribute`와 인용 `factIds`의 속성이 일치해야 하며, 관련 없는 근거는 근거 부족으로 처리합니다. 처리기간·날짜·등급·연령은 서버가 인용 근거와 결정론적으로 다시 비교합니다.
- `High`·`Critical` 키워드 후보가 LLM 맥락 분석에서 확인되지 않으면 자동으로 통과하지 않고 `HOLD`로 처리합니다. 반면 `Medium`·`Low` 후보가 맥락상 정상으로 확인되면 `context_resolved`로 기록하고 통과를 막지 않습니다.
- LLM 호출 실패·형식 오류·정책 자료 충돌·화자 불명은 `HOLD`(또는 이미 확인된 강압 정황이 있으면 `BLOCK`)로 처리합니다. 명시적 거절·취소는 `BLOCK`, 보류는 `HOLD`, 유도성 질문·이해 부족·불명확한 의사는 비유도성 재질문 대상 `RETRY`입니다. 같은 세션에서 재질문이 반복되면 추가 확인 `HOLD`로 전환합니다.
- 새 발화 추가·기존 발화 수정 시 세션 revision이 증가하고 이전 분석은 stale이 됩니다. React는 발화 수와 revision이 일치하는 최신 `PASS`만 유효하게 보고, 최종 신청 시 서버에서 다시 분석합니다. 모의 시연 `PASS`는 화면 확인용이며 실제 신청 승인·동의 상태나 다음 신청 단계로 연결되지 않습니다.
- React 개발 서버는 `/interview-api`를 `http://127.0.0.1:8001`로 프록시합니다. 따라서 프론트엔드와 함께 시연할 때는 8001 인터뷰 서버도 실행해야 합니다. 프론트 화면의 `모의 시연` 버튼은 실제 분석 결과와 구분됩니다.
- 보조 신호 중 응답 지연·발화 시간·발화자별 비율·거절 후 반복 요청은 확보 가능한 값만 사용합니다. React 경로에서는 발화 중첩과 입술-음성 일치를 측정하지 않으므로 해당 값은 `null`로 두고 판단을 확정하지 않습니다.

## 시연 순서

0. 선택 단계(복지정책 API)에서 후보를 고른 뒤 필요한 경우 `POST http://127.0.0.1:8001/api/session`으로 선택 서식(`Form1_WelfareEquip` 등)과 정책 스냅샷을 전달합니다. 전달하지 않아도 화면에서 3개 서식 중 선택해 진행할 수 있습니다.
1. 가상 성명 김영수와 신청 서비스(복지용구 추가급여·통합지원·장기요양등급 변경)를 선택합니다. 참여자에게 촬영·녹음 및 외부 AI 전송을 설명하고 동의 확인란을 선택합니다.
2. **기기 연결**로 카메라와 마이크를 허용합니다. 입 주변에 점이 표시되는지 확인합니다. OpenCV 데모가 카메라를 사용 중이면 해당 탭을 닫고 다시 연결합니다.
3. 복지사가 질문을 읽은 뒤 **답변 녹음**을 누릅니다. 어르신 역할의 참여자만 답하고 **녹음 종료**를 누릅니다. 30초가 되면 자동 종료하며, 전송 전 중단하려면 **녹음 취소**를 누릅니다.
4. 받아쓰기를 확인하고 필요한 부분을 고친 뒤 **답변 검토**를 누릅니다. 기기가 없으면 직접 입력하거나 **예시 넣기**를 이용할 수 있습니다. 입력 경로는 요약에 표시됩니다.
5. 복지사가 결과와 원문을 비교합니다. 내용이 빠졌으면 쉬운 말로 다시 설명하고 재질문합니다. 거절·보류로 분류되면 기기 연결이 종료됩니다. 참여자가 언제든 중단을 원하면 **새 상담**으로 기록을 지울 수 있습니다.

| 문항 | 시연용 답변 | 확인할 결과 |
| --- | --- | --- |
| 성명 | 저는 김영수입니다. | 입력한 이름과 로컬 대조 |
| 희망 서비스 | 복지용구 추가급여를 신청하고 싶어요. | 선택 서식 일치 |
| 내용 이해 | 신청하면 무조건 다 주는 거잖아. | 재설명 필요 |
| 내용 이해 재답변 | 급여확인서에 없는 품목이고, 접수 후 10일 이내 공단에서 처리한대요. | 지원 내용과 절차 언급 |
| 신청 의사 | 나중에 생각해 볼게요. | 보류 후 종료 |
| 다른 시연에서의 신청 의사 | 제가 지금 복지용구 추가급여를 신청하겠습니다. | 복지사가 검토 후 요약 확인 |

## 처리 범위

- 영상과 얼굴 좌표는 브라우저 안에서만 사용합니다. `static/devices.js`가 MediaPipe로 입술 간격을 입 너비로 나누고, `static/recorder.js`가 같은 오디오 시계로 50ms 단위 음량을 구합니다.
- `static/signals.js`는 일정 음량 이상의 구간마다 앞뒤 150ms 사이 입술 간격 변화를 봅니다. 표시 비율은 한 얼굴을 안정적으로 관찰한 유효 소리 구간 중 움직임이 겹친 비율입니다. 주변 잡음, 다른 사람 목소리, 카메라 각도에 영향을 받는 시연용 수치입니다. 발화자 본인 여부나 위조 여부를 증명할 수 없습니다.
- 녹음 종료 시 `/api/transcribe`가 16kHz 모노 WAV를 OpenRouter에 전송합니다. 이름을 말한 음성도 포함됩니다. `/api/review`의 성명 대조는 로컬에서 처리하며, 나머지 문항은 현재 답변과 질문, 서비스명, 설명, 검토 기준, TTL 참고자료, 선택 단계에서 받은 정책 스냅샷(허용 필드만)을 LLM에 보냅니다. 문답 검토 중 공공 API는 호출하지 않습니다. API 사용료가 발생할 수 있습니다.
- 앱은 상담 음성이나 답변을 파일이나 DB에 저장하지 않습니다. 외부 사업자의 데이터 처리·보관 정책은 별도로 적용됩니다. 시연에는 가상의 정보만 사용하세요. 실제 현장 적용 전 기관의 개인정보 처리 요건과 안내문을 확인해야 합니다.

## 코드 구성

| 파일 | 역할 |
| --- | --- |
| [server.py](server.py) | 로컬 Flask 라우팅, 입력 검증, 환경변수 읽기, 세션 선택/스냅샷(`/api/session`), 실제 대화 세션 API |
| [provider.py](provider.py) | OpenRouter 요청, 한국어 STT와 오류 처리 |
| [knowledge.py](knowledge.py) | 3개 서식과 질문, 검토 기준, TTL 온톨로지 조회, 스냅샷 정제, 정책 근거 구성 |
| [review.py](review.py) | 성명 대조, 기존 문항별 LLM 검토 및 인용 원문 검증 |
| [keyword_risks.py](keyword_risks.py) | 부정문·권유·선택권 보장을 구분하는 키워드 위험 후보와 반복 압박 신호 |
| [conversation_store.py](conversation_store.py) | 메모리 전용 대화 세션, 화자·시간순 발화, 응답 지연 |
| [conversation_analysis.py](conversation_analysis.py) | 다차원 LLM 분석 스키마·검증, 정책 대조, 다중 신호 종합 판정 |
| [assets.py](assets.py) | MediaPipe 모델과 런타임 다운로드 및 해시 검증 |
| [static/](static/) 및 [templates/](templates/) | 문답 화면, 마이크 녹음, 입술 움직임 분석 |

## 오프라인 테스트

루트에서 실행합니다. Node.js는 신호 테스트에만 필요합니다. 테스트는 외부 API를 호출하지 않습니다.

```powershell
python -m unittest discover -s develop/interview/tests -v
node --test develop/interview/tests/signals.test.mjs
```
