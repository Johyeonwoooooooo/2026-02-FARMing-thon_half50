# 복지정책 수집·추천 API

FastAPI에서 노년층 대상 복지정책을 조회하고, 저장소 루트의 `welfare_ontology_v3.ttl`과 신청자 상태를 대조해 신청 후보를 반환합니다. 추천은 기존 온톨로지의 사전 판정이며, 지급 결정이나 신청 접수는 포함하지 않습니다.

## 실행

저장소 루트에서 Python 3.11 이상으로 실행합니다.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r develop/welfare/requirements.txt
python -m uvicorn develop.welfare.server:app --host 127.0.0.1 --port 8000
```

실제 조회를 하려면 저장소 루트의 `.env`에 활용신청이 완료된 공공데이터포털 일반 인증키(Decoding)를 설정합니다.

```dotenv
DATA_GO_KR_SERVICE_KEY='여기에_일반_인증키'
```

서버는 시작할 때 `.env`를 읽습니다. 실행 환경에 같은 변수가 이미 설정돼 있으면 그 값을 우선 사용합니다. 키를 바꾼 뒤에는 서버를 재시작하세요. `.env`는 Git에서 제외되고 `.env.example`에는 변수명만 들어 있습니다. `demo` 모드는 키 없이 실행되며 가상 정책을 사용합니다. API 문서는 `http://127.0.0.1:8000/docs`에 있습니다.

## 정책 목록

`GET /api/welfare/policies`는 요청한 공급자의 한 페이지를 정규화된 JSON으로 반환합니다. `source`에 `central`, `local`, `private`을 선택합니다. 기본값은 `central`입니다. `page`와 `pageSize`로 페이지를 지정하고, 상세 내용이 필요하면 `includeDetails=true`를 설정합니다. 상세 조회를 요청하는 페이지는 최대 20건입니다. 민간 데이터는 목록에 상세 항목도 포함합니다.

```sh
curl 'http://127.0.0.1:8000/api/welfare/policies?source=central&mode=demo'
curl 'http://127.0.0.1:8000/api/welfare/policies?source=local&includeDetails=true&pageSize=10'
```

응답의 `upstreamTotal`은 공급자 페이지의 전체 모집단 건수입니다. 민간 원본에는 전 연령 정책이 섞여 있어 한 페이지에서 노년층 정책만 추린 `items`의 길이와 다를 수 있습니다. 중앙·지자체는 조회 시 노년 코드 `006`을 사용합니다. 일부 상세 요청만 실패하면 목록과 `issues`를 함께 반환합니다.

- 중앙부처는 XML 목록·상세 조회를 사용합니다. [공공데이터포털 명세](https://www.data.go.kr/data/15090532/openapi.do)
- 지자체는 XML 목록·상세 조회를 사용합니다. [공공데이터포털 명세](https://www.data.go.kr/data/15108347/openapi.do)
- 민간은 2025년 11월 5일 스냅샷의 JSON 목록 조회를 사용합니다. [공식 Swagger](https://infuser.odcloud.kr/oas/docs?namespace=15116392/v1)

### API 키·ID 사용 방법 (구현 기준)

| 항목 | 사용 위치·방식 |
| --- | --- |
| `DATA_GO_KR_SERVICE_KEY` | 저장소 루트 `.env`(또는 동일 이름의 환경변수, 환경변수 우선). 공공데이터포털 **일반 인증키(Decoding)** 값을 쓰며 `catalog.py`에서 `unquote` 후 모든 공급자 요청의 `serviceKey` 쿼리 파라미터로 전달합니다. 응답·로그·LLM에 키를 넣지 않습니다. |
| `source=central` 정책 ID (`serviceId`) | 중앙부처 목록의 `servId`. 상세 조회 시 `servId=<serviceId>`(목록은 `callTp=L`, `srchKeyCode=001`, `lifeArray=006`, `pageNo`, `numOfRows`; 상세는 `callTp=D`, `servId`). URL: `https://apis.data.go.kr/B554287/NationalWelfareInformationsV001/NationalWelfarelistV001` / `NationalWelfaredetailedV001` |
| `source=local` 정책 ID (`serviceId`) | 지자체 목록의 `servId`. 상세 조회 시 `servId=<serviceId>` (목록은 `lifeArray=006`, `pageNo`, `numOfRows`). URL: `https://apis.data.go.kr/B554287/LocalGovernmentWelfareInformations/LcgvWelfarelist` / `LcgvWelfaredetailed` |
| `source=private` 정책 ID (`serviceId`) | 민간 JSON(`https://api.odcloud.kr/api/15116392/v1/uddi:e42c15c4-d478-4210-922f-fb32233dc8f6`, `page`, `perPage`)의 행에서 `sha256(기관명 + "\\0" + 사업명 + "\\0" + 사업시작일)[:24]`으로 생성하는 로컬 ID입니다. 원본 API의 ID가 아니므로 상세 단건 조회가 없으며, 스냅샷 생성 시 선택 응답의 `policy` 객체를 함께 보내야 합니다. |
| `formId` / `ontologyForm` | 온톨로지 3개 서식: `Form1_WelfareEquip`(복지용구 추가급여), `Form2_IntegratedCare`(통합지원), `Form3_GradeChange`(장기요양등급 변경). 정책 제목 정규화 매칭 또는 아래 `WELFARE_POLICY_BINDINGS`로 결정됩니다. |
| `WELFARE_POLICY_BINDINGS` | 서버 환경변수(JSON 객체, `.env.example`에 빈 객체로 제공). 키는 `"{source}:{serviceId}"`, 값은 위 3개 `formId` 중 하나입니다. 예: `{"central:C1":"Form3_GradeChange","local:L1":"Form2_IntegratedCare"}`. 공공 API 실제 목록에서 확인된 예: `central:WLF00000103`("노인장기요양보험 복지용구 급여") → `Form1_WelfareEquip`. 요청 본문에서는 받지 않습니다. |

### 선택 → 인터뷰 스냅샷 (`POST /api/welfare/snapshot`)

선택 단계에서 고른 정책 1건을 인터뷰용으로 고정합니다. **목록 전체 조회나 추천 전체 스캔은 하지 않습니다.**

```json
{
  "source": "central",
  "serviceId": "C1",
  "formId": "Form3_GradeChange",
  "mode": "live",
  "policy": { "source": "central", "serviceId": "C1", "title": "장기요양등급 변경신청" }
}
```

- `policy`(제시 응답의 `policy` 객체)를 함께 보내면 **추가 공공 API 호출 0회**로 스냅샷을 만듭니다. 민간 정책은 이 방식만 지원합니다.
- `mode=demo`는 `demo.json`에서 선택한 1건을 찾아 **호출 0회**로 만듭니다.
- `policy` 없이 `mode=live` + `central`/`local`이면 `serviceId`를 `servId`로 상세 API를 **정확히 1회** 호출합니다.
- `formId`를 생략하면 제목/바인딩으로 추론하며, 매핑된 서식이 3종 밖이거나 요청한 `formId`와 다르면 HTTP 422(`unsupportedOntologyForm` / `formMismatch`)입니다.
- 응답(`PolicySnapshot`)에는 `snapshotVersion`(내용 SHA-256), `fetchedAt`, `source`, `serviceId`, `ontologyForm`, `formLabel`, `title`, `provider`, `summary`, `supportTarget`, `selectionCriteria`, `supportDetails`, `applicationMethod`, `requiredDocuments`, `ruleSummary`, `references` 등이 들어갑니다.
- 다음 단계: 응답 JSON을 그대로 인터뷰 서버 `POST http://127.0.0.1:8001/api/session`의 `snapshot`에 넣고 `benefit`에 `ontologyForm`(또는 화면 표시명)을 보냅니다. 연결 순서는 [`develop/interview/ONTOLOGY.md`](../interview/ONTOLOGY.md)를 참고하세요.

```sh
# 1) 제시된 정책 선택 결과를 스냅샷으로 고정 (예: central·C1, 상세 API 1회 호출)
curl -X POST 'http://127.0.0.1:8000/api/welfare/snapshot' \
  -H 'Content-Type: application/json' \
  -d '{"source":"central","serviceId":"C1","mode":"live"}'

# 2) 인터뷰 서버에 선택 서식과 스냅샷 전달 (서버: 127.0.0.1:8001)
curl -X POST 'http://127.0.0.1:8001/api/session' \
  -H 'X-Interview: 1' -H 'Content-Type: application/json' \
  -d '{"benefit":"Form3_GradeChange","snapshot":{...1의 응답...}}'
```

## 공공데이터 조회 점검

`GET /api/welfare/policies/test`는 서버에 설정된 `DATA_GO_KR_SERVICE_KEY`로 중앙부처·지자체·민간 정책 목록의 첫 페이지(공급자당 최대 20건)를 각각 조회합니다.

```sh
curl -i 'http://127.0.0.1:8000/api/welfare/policies/test'
```

공급자마다 `ok`(노년층 정책 있음), `empty`(조회 성공, 첫 페이지에 노년층 정책 없음), `error`(실패)와 건수 또는 오류 코드를 반환합니다. 일부 공급자만 실패하면 HTTP 200과 `partial`, 모두 실패하면 키 미설정 시 HTTP 503, 그 외에는 HTTP 502를 반환합니다.

## 신청 가능 후보 추천

`POST /api/welfare/recommendations`에 신청자 상태를 JSON으로 보냅니다. `sources`를 생략하면 세 공급자를 모두 조회합니다. 생략된 자격 항목은 미확인으로 취급합니다. `ltcGrade`는 1~5등급과 인지지원등급 `6`을 사용합니다. 거주 시도·시군구는 지역 정책을 평가할 때 사용합니다. 신청자 상태는 FastAPI에서만 처리합니다.

```sh
curl -X POST 'http://127.0.0.1:8000/api/welfare/recommendations' \
  -H 'Content-Type: application/json' \
  -d '{
    "mode": "demo",
    "profile": {
      "age": 80,
      "province": "서울",
      "district": "중구",
      "validLtcGrade": true,
      "ltcGrade": 4,
      "conditionChanged": true,
      "complexCareNeed": true,
      "localServiceAvailable": true,
      "applicationConsent": true
    }
  }'
```

위 요청은 가상 장기요양등급 변경과 통합돌봄 정책을 반환합니다. 각 후보에는 온톨로지 서식, 충족한 조건, 근거 표기가 포함됩니다.

기존 온톨로지가 판정하는 신청 경로는 **복지용구 추가급여, 의료·요양 통합돌봄, 장기요양등급 변경** 세 가지입니다. 공식 API의 정책명은 서식명과 다를 수 있습니다. 기본 매핑은 중앙·지자체의 사전 정의된 정책명에만 적용합니다. 실제 정책 ID의 연결이 검토되면 서버 설정에 `WELFARE_POLICY_BINDINGS='{"local:검토한서비스ID":"Form2_IntegratedCare"}'`처럼 추가할 수 있습니다. 이 설정은 요청 본문에서 받지 않습니다. 정책의 오픈 API 자유서술을 자격 조건으로 자동 해석하지 않으므로, 별도 요건이 있는 정책은 매핑 전에 검토해야 합니다.

추천 조회는 공급자당 최대 10페이지까지 조회합니다. `WELFARE_CATALOG_MAX_PAGES`로 1~50페이지 사이에서 조정할 수 있습니다. 일부 공급자나 상세 요청에 실패하거나 한도에 도달하면 `catalogComplete: false`와 `issues`를 반환합니다. 전체 공급자 조회 실패와 입력 조건에 맞는 정책이 없는 경우는 상태 코드로 구별됩니다.

## 테스트

```sh
python -m unittest discover -s develop/welfare/tests -v
```

테스트는 공개 API 호출을 모의 처리하고 저장소의 실제 Turtle 온톨로지를 읽습니다.
