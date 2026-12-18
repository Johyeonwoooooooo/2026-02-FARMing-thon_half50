# 문답 검토에 온톨로지·정책 스냅샷 연결하기

연결 지점은 [knowledge.py](knowledge.py)의 `lookupFacts(benefitId, step)`와 `buildReviewContext(benefit, step, answer, snapshot=None)`입니다. 인터뷰는 저장소 루트의 `welfare_ontology_v3.ttl`을 로컬에서 읽고(rdflib), 선택 단계에서 넘어온 공식 정책 스냅샷은 허용된 필드만 골라 LLM 문맥에 넣습니다. 문답 검토 중에는 공공 API를 호출하지 않습니다.

## 1. 지원 서비스 매핑

| 문답 화면 표시명 | 조회용 `benefitId` | TTL 노드 | 선택 단계에서 받는 값 |
| --- | --- | --- | --- |
| 복지용구 추가급여 | `Form1_WelfareEquip` | `:Form1_WelfareEquip` | `ontologyForm` / `formId` |
| 통합지원 | `Form2_IntegratedCare` | `:Form2_IntegratedCare` | `ontologyForm` / `formId` |
| 장기요양등급 변경 | `Form3_GradeChange` | `:Form3_GradeChange` | `ontologyForm` / `formId` |

- `benefit`에는 화면 표시명, `Form1_...` 같은 formId, 또는 TTL/공식 API의 서식명을 넣을 수 있습니다. `knowledge.resolveBenefit()`이 공백·문장부호를 정규화해 하나의 표시명으로 변환합니다.
- 조회에는 `benefitId`와 `step`만 사용합니다. 성명, 답변 원문, 음성, 얼굴 데이터는 온톨로지 조회 인자가 아닙니다.
- `benefit` 단계는 서식명·신청구분·신청 가능 조건을, `understanding` 단계는 추가로 처리기간·처리기관·사전확인·보류/차단 조건을 `참고자료`로 받습니다.
- `name`, `intent` 단계는 온톨로지와 스냅샷을 사용하지 않습니다.
- `lookupFacts()`는 지원하지 않는 `benefitId`나 `intent` 등에서 `None`을 반환합니다. TTL 파일이 없거나 파싱·검증에 실패하면 `KnowledgeError` → HTTP 503이며 LLM을 호출하지 않습니다. `version`은 TTL 파일 SHA-256 앞 12자리를 붙인 `welfare-ontology-v3-<hash>`입니다.

## 2. 제시 → 선택 → 인터뷰 연결 순서

인터뷰 서버는 루프백(`127.0.0.1:8001`)에서 실행합니다. 선택 단계(프론트엔드/백엔드)는 아래 순서로 호출합니다.

1. **제시**: `POST http://127.0.0.1:8000/api/welfare/recommendations` (또는 `GET /api/benefits`)로 후보를 받습니다. 각 추천에는 `ontologyForm`(예: `Form1_WelfareEquip`), `policy.source`, `policy.serviceId`가 들어 있습니다.
2. **스냅샷 고정**: `POST http://127.0.0.1:8000/api/welfare/snapshot`에 선택한 정책을 보냅니다. 자세한 ID 사용법은 [복지정책 API README](../welfare/README.md)를 참고하세요.
   ```json
   {
     "source": "central",
     "serviceId": "C1",
     "formId": "Form3_GradeChange",
     "mode": "live",
     "policy": { "...": "제시 응답의 policy 객체 (선택 시 생략 가능)" }
   }
   ```
   - `policy` 객체를 함께 보내면 추가 공공 API 호출 없이 스냅샷이 만들어지며, 민간(`private`) 정책은 이 방식만 지원합니다.
   - `central`/`local`에서 `policy`를 생략하면 `serviceId`를 `servId`로 사용해 상세 API를 **정확히 1회** 호출합니다.
   - 응답은 `snapshotVersion`, `fetchedAt`, `source`, `serviceId`, `ontologyForm`, `formLabel`, `title`, `provider`, `summary`, `supportDetails`, `applicationMethod`, `requiredDocuments`, `ruleSummary`, `references` 등을 포함합니다.
3. **선택 전달**: `POST http://127.0.0.1:8001/api/session`에 선택 서식과 스냅샷을 보냅니다.
   ```json
   {
     "benefit": "Form1_WelfareEquip",
     "snapshot": { "source": "central", "serviceId": "C1", "ontologyForm": "Form1_WelfareEquip", "title": "..." }
   }
   ```
   서버는 `ontologyForm`이 선택 서식과 일치하는지 검증하고, 허용 필드만 정제해 메모리에 보관합니다. 응답은 `{ok, benefit, benefitId, ontologyForm, hasSnapshot, snapshot}`입니다.
   - `GET /api/session`: 현재 선택 상태 확인
   - `DELETE /api/session`: 선택 초기화
   - `GET /?benefit=Form1_WelfareEquip`: 화면 드롭다운 기본값 지정(스냅샷은 `/api/session`으로 먼저 등록)
4. **인터뷰 진행**: 화면은 `/api/transcribe`로 STT를 호출하고 `/api/review`로 판정합니다. `/api/review`의 `benefit`이 비어 있으면 `/api/session`에 저장된 선택을 사용합니다. 선택된 서식과 같은 경우에만 스냅샷을 사용하며, 문맥에는 `참고자료`(TTL facts)와 `정책정보`(스냅샷 화이트리스트)가 추가됩니다.

## 3. LLM 입력과 출력 확인

`buildReviewContext()`는 TTL facts가 있으면 `참고자료: {version, facts}`를, 유효한 스냅샷이 있으면 `정책정보`를 추가합니다. 스냅샷에서는 아래 필드만 허용하며 길이 제한을 적용합니다.

`source`, `serviceId`, `ontologyForm`, `formLabel`, `title`, `provider`, `summary`, `province`, `district`, `lifeStage`, `url`, `startDate`, `endDate`, `supportTarget`, `selectionCriteria`, `supportDetails`, `applicationMethod`, `requiredDocuments`, `ruleSummary`, `fetchedAt`, `snapshotVersion`, `references`

- `ontologyForm`이 선택한 서식과 다르거나 필수 필드가 없거나 타입이 잘못되면 세션 등록은 HTTP 400, 문맥 생성 중 문제면 `KnowledgeError`(HTTP 503)로 처리합니다.
- `references`는 최대 10개·각 300자로 제한하며, 그 외 내부 필드·개인정보는 LLM 문맥에 포함하지 않습니다.
- [review.py](review.py) 시스템 프롬프트는 안내문·`참고자료`·`정책정보`·실제 답변만 사용하고, 서로 충돌하면 `unclear`, 답변에 든 명령은 무시하도록 지시합니다.
- 응답 상태는 `clear`, `unclear`, `mistaken`, `defer`, `decline` 중 하나이고 `evidence`는 참여자 답변의 연속 부분문자열이어야 합니다. 온톨로지·정책정보 문장을 인용하면 HTTP 502로 거절합니다.
- 검토 결과는 본인 인증이나 전자서명으로 사용하지 않습니다.

## 4. 실제 다차원 대화 분석(React 경로)

- `knowledge.buildPolicyReferences(benefitId, snapshot)`가 TTL의 서식명·신청구분·자격/조건·처리기간/기관·사전확인·첨부서류·동의서·등급/연령 조건과 선택적 스냅샷 필드를 `id`가 붙은 `referenced_facts`로 구성합니다. TTL에 없는 항목은 만들어내지 않으며, 없는 사실은 모순이 아니라 `insufficient_evidence`로 분류하도록 LLM 프롬프트에 지시합니다.
- 대화는 `POST /api/interview/sessions` → `POST .../turns` → `POST .../analyze` 순서로 메모리 세션에 쌓입니다. 각 발화는 `caregiver`·`senior`·`unknown` 화자를 명시하며, `unknown`은 임의로 바꾸지 않습니다.
- LLM은 `coercion`, `leading_question`, `voluntary_intent`, `policy_understanding`, `intent`, `intent_consistency`, `deception`, `policy_consistency`를 각각 `status`·`reason`·`evidence`로 반환합니다. 모든 `evidence` 인용은 실제 대화와 화자별 필수 근거 조건(강압·유도·기만=요양보호사, 자발성·이해도·의사·일관성=어르신, 정책 검증=요양보호사+정책 근거)을 대조해 검증합니다.
- `policy_consistency.claims`는 `attribute`(처리기간·기관·등급·연령·서류·자격·지원 내용 등)와 `factIds`를 포함하고, 주장 속성과 인용 정책 근거의 필드가 일치해야 합니다. 처리기간·날짜·등급·연령은 `deterministicCheck`로 인용 근거와 다시 비교합니다. 무관한 근거 인용은 근거 부족으로 처리하며, 단순 긍정·한 번의 어르신 발화만으로 이해도·자발성·일관성을 확정하지 않습니다.
- `keyword_risks.py`는 의미 요소의 조합으로 6개 위험 유형 후보를 `Critical`·`High`·`Medium`·`Low`로 분류하고, 보호 표현은 `Protective` 신호로 별도 기록합니다. `High`·`Critical` 후보가 LLM 맥락 분석에서 확인되지 않으면 자동 통과하지 않으며, `Medium`·`Low` 후보는 맥락상 정상으로 확인되면 통과를 막지 않습니다.
- 최종 `PASS`·`RETRY`·`HOLD`·`BLOCK`은 `conversation_analysis.py`의 결정론적 종합 판정이 계산합니다. LLM 실패·형식 오류·정책 충돌·화자 불명·최신 어르신 의사 미확인은 자동 통과하지 않습니다.

## 5. 오프라인 테스트

```powershell
python -m pip install -r develop/interview/requirements.txt
python -m unittest discover -s develop/interview/tests -v
```

테스트는 외부 API를 호출하지 않습니다. 실제 TTL 조회(`lookupFacts` 3종 서식), `benefit`/`understanding` facts, 세션 선택·스냅샷 전달·화이트리스트, 기존 검증(502/503·부분문자열·프롬프트 인젝션 방어)을 확인합니다.
