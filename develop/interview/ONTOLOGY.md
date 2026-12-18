# 문답 검토에 온톨로지 연결하기

연결 지점은 [knowledge.py](knowledge.py)의 `lookupFacts(benefitId, step)`입니다. 이 함수는 현재 `None`을 반환하므로 데모는 기존 안내문과 문항별 기준으로 LLM을 호출합니다. 온톨로지 저장소나 조회 서버는 아직 연결하지 않았습니다.

## 어떤 정보를 조회할까

| 문항 | 온톨로지에서 가져올 정보 | 검토 방법 |
| --- | --- | --- |
| `name` 성명 | 조회하지 않음 | 로컬에서 입력한 성명과 대조 |
| `benefit` 희망 서비스 | 제도명, 별칭, 비슷한 제도와 구별되는 지원 내용 | 답변이 선택한 제도를 가리키는지 검토 |
| `understanding` 설명 이해 | 안내한 지원 내용과 신청 후 절차 | 본인이 설명한 내용에 누락이나 오해가 있는지 검토 |
| `intent` 신청 의사 | 조회하지 않음 | 현재 발화에서 진행·보류·거절을 구분 |

예를 들어 “매달 돈을 받는 거죠”만으로 여러 서비스를 구별하기 어렵다면 `unclear`로 재질문합니다. 지식에 심사 절차가 있어도 참여자가 이를 말한 것으로 간주하면 안 됩니다. 복지사가 설명하지 않은 조건도 새 평가 기준에 넣지 마세요.

## 1. 서비스 ID 매핑

`POST /api/review`는 기존처럼 `benefit`에 화면 표시명을 받습니다. [server.py](server.py)가 등록된 표시명과 문항을 검증하고, `buildReviewContext()`가 `benefits[benefit]["benefitId"]`를 찾아 조회합니다.

| 문답 화면 표시명 | 조회용 ID | 매핑 기준 |
| --- | --- | --- |
| 기초연금 | `benefit-basic-pension` | [프론트엔드 예시 데이터](../frontend/src/data/mockWelfareData.js)의 기초연금 신청과 동일 |
| 노인맞춤돌봄서비스 | `benefit-senior-care` | 문답 데모에서만 쓰는 임시 ID. 실제 자료와 연결할 때 확인 필요 |

팀의 온톨로지가 별도 URI를 쓴다면 조회 함수 안에서 ID를 URI로 변환하세요. 조회에는 ID와 문항 종류만 사용합니다. 성명, 답변 원문, 음성, 얼굴 데이터는 조회 인자가 아닙니다.

## 2. 조회 함수 구현

아래는 저장소가 준비되기 전에 `knowledge.py`의 같은 이름의 함수를 교체해 볼 수 있는 예시입니다. 실제 서비스 데이터로 쓰기 전에 담당 기관 자료와 버전을 확인하세요.

```python
def lookupFacts(benefitId, step):
    if benefitId != "benefit-basic-pension":
        return None
    byStep = {
        "benefit": ["기초연금은 어르신에게 매월 생활비를 지원한다."],
        "understanding": [
            "지원 대상에게 매월 생활비를 지급한다.",
            "신청 후 소득과 재산 등을 확인해 지급 여부를 결정한다.",
        ],
    }
    return {
        "benefitId": benefitId,
        "step": step,
        "version": "demo-v1",
        "facts": byStep[step],
    }
```

실제 연동 시 위 함수의 예시 데이터를 조회 결과로 교체합니다. 그래프에서 서비스 ID로 노드를 찾고, 문항에 필요한 관계만 따라가서 근거 문장을 만드세요. 조회 결과의 서비스 ID와 문항을 그대로 반환해야 잘못 조회한 자료를 검출할 수 있습니다.

- `benefitId`와 `step`은 요청과 일치해야 합니다. `version`은 최대 64자의 비어 있지 않은 문자열입니다.
- `facts`는 비어 있지 않은 문자열 1~8개이며 각 문장은 최대 240자입니다. 원본 그래프, 내부 메모, 개인정보를 포함하지 마세요.
- 미연동 또는 의도적으로 지원하지 않는 항목만 `None`으로 반환합니다. 이때 기존 안내문을 사용합니다.
- 연결한 저장소가 응답하지 않거나 해당 자료가 모순되면 어댑터에서 `KnowledgeError`를 발생시키세요. 네트워크 조회에는 타임아웃을 설정하고 통신 예외를 `KnowledgeError`로 변환합니다. 조회 실패나 잘못된 반환 형식은 HTTP 503으로 처리하고 LLM을 호출하지 않습니다.

## 3. LLM 입력과 출력 확인

`buildReviewContext()`는 검증한 `version`과 `facts`만 `참고자료`에 추가합니다. 이 두 필드는 기존 질문, 설명, 답변과 함께 OpenRouter에 전송됩니다. [review.py](review.py)의 `reviewAnswer()`는 다음 응답 형식을 유지합니다.

```json
{
  "state": "unclear",
  "reason": "생활비 지원을 설명했지만 신청 후 절차는 언급하지 않았습니다.",
  "evidence": "생활비 지원이요",
  "follow_up": "신청하고 나면 어떤 절차가 있다고 들으셨어요?"
}
```

상태는 `clear` 일치, `unclear` 추가 확인, `mistaken` 재설명, `defer` 보류, `decline` 거절 중 하나입니다. `evidence`는 참여자 답변에 실제로 있는 연속된 문자열이어야 합니다. 온톨로지 문장만 인용하면 서버가 HTTP 502로 거절합니다. 근거의 출처와 참여자의 발화를 구분하고, 검토 결과를 본인 인증이나 전자서명으로 사용하지 않습니다.

## 4. 연동 테스트

저장소 루트에서 실행합니다. 첫 명령은 외부 호출 없이 [조회 경계와 응답 검증 테스트](tests/test_interview.py)를 실행합니다. 두 번째 명령은 위 예시 적용 후 LLM에 전달될 문맥만 출력합니다.

```powershell
python -m unittest discover -s develop/interview/tests -v
python -c "from develop.interview.knowledge import buildReviewContext; print(buildReviewContext('기초연금', 'understanding', '생활비 지원이요.'))"
```

기본 상태에서는 `참고자료`가 없습니다. 예시를 연결하면 `demo-v1`과 두 문장이 표시됩니다. 현재 테스트는 조회 결과를 모의 처리합니다. 실제 저장소로 전환할 때는 새 어댑터의 ID 매핑과 장애 사례도 별도로 검증하세요.
