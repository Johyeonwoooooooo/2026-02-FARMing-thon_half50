# 한국 복지·요양 신청서 자동 작성 도구

## 개요

3종의 한국 법정 서식 PDF를 신청 데이터(JSON)로 자동 작성합니다.

| form key | 서식 |
| --- | --- |
| `welfareEquipment` | 복지용구 지급(추가) 신청서 |
| `integratedCare` | 통합돌봄 서비스 신청서 |
| `longtermCare` | 장기요양등급(변경) 신청서 |

- 모든 입력/출력 키는 `camelCase` 이며 `schemas.py` 의 Pydantic 모델과 일치합니다.
- `signatureImage` 는 `null` 로 두면 서명 없이 생성되며, PNG 파일 경로 또는 base64 data URL(`data:image/png;base64,...`)을 전달하면 이미지가 삽입됩니다.
- 실거주지 미입력 시 `actualResidence` 는 `null` 입니다.

## 가상환경 설정

```bash
uv venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
```

## FastAPI와 신청 화면 실행

Windows에서 한글 글꼴을 설치한 뒤 저장소 루트에서 터미널 두 개를 여세요. 합성 데이터만 사용하세요. 신분증 확인, 팩스와 문자 전송은 시연용입니다.

### 생성기 서버 (터미널 1)
```bat
cd develop/document-generator
python -m pip install -r requirements.txt
python -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

### 프론트엔드 (터미널 2)
```bat
cd develop/frontend
npm ci
npm run dev
npm run build
```

서버가 실행 중일 때 별도 터미널에서 이 모듈 폴더로 이동해 `python test_api.py`를 실행하면 추천과 PDF 렌더링을 확인합니다.

`GET /api/benefits`는 저장소 루트의 welfare_ontology_v3.ttl(HUJ 9ca2db4)에서 ELIGIBLE_FOR와 등급 제한을 읽어 후보를 반환합니다. 최종 자격 심사는 지원하지 않습니다. 2등급 어르신을 선택하고 복합 돌봄 공백 확인을 체크하면 복지용구 신체기능 변화, 통합지원 본인 신청, 장기요양등급 변경을 각각 시연할 수 있습니다.

`POST /api/pdf/{formType}`에는 아래 CLI와 달리 파일 경로를 보낼 수 없습니다. 최상위 signatureImage에 캔버스의 전체 PNG 데이터 URL을 넣습니다. 서버는 PDF를 메모리에서 생성해 application/pdf로 반환합니다. 저장 버튼을 누르면 브라우저가 파일을 내려받습니다.

### 복수 신청 시연

`POST /api/plan`에 `{"formTypes":["welfareEquipment","integratedCare","longtermCare"]}`처럼 중복 없는 목록을 보내면 공통 확인 단계(`commonSteps`)와 서식별 절차(`forms`)가 위 순서로 돌아옵니다.

1. 2등급 어르신의 복합 돌봄 공백을 확인하고 신청할 서류를 모두 선택합니다.
2. 이름과 주소를 확인하고 연락처를 한 번 입력합니다. 서식별 신청 의사와 민감정보 처리 동의를 확인한 뒤 모의 신분증 촬영과 음성 확인을 한 번 진행합니다.
3. 각 신청서에 따로 서명합니다. 통합지원은 본인 신청만 지원하며 이 데모에서는 정보 제공과 행정정보 이용에 모두 동의해야 합니다. 두 동의의 별도 PNG 데이터 URL은 `consentSignatures.personalInfoAgree`, `consentSignatures.adminInfoAgree`에 담습니다. 대리 지원을 명시적으로 선택한 경우에만 `consentSignatures.proxySupportAgree`가 추가됩니다. 주 서명은 항상 `signatureImage`입니다.
4. 서명 포함 신청서를 눌러 미리보기를 열고 각 PDF를 **저장**한 뒤 **다음**으로 이동합니다. 실제 자격·대리권 검증과 증빙 첨부, 실제 제출은 지원하지 않습니다.

프론트엔드 폴더에서 타입을 검사하려면 다음 명령을 실행합니다.

```bash
npx -p typescript@5 tsc --allowJs --checkJs --noEmit --jsx react-jsx --moduleResolution bundler --module esnext --target es2022 --skipLibCheck src/main.jsx src/env.d.ts
```

## CLI 사용 예시

```bash
# 지원 서식 목록 확인
python cli.py --list-forms

# 복지용구 신청서 생성
python cli.py --form welfareEquipment \
  --input-json sampleData/welfareEquipment.json \
  --output out/welfareEquipment.pdf

# 통합돌봄 신청서 생성
python cli.py --form integratedCare \
  --input-json sampleData/integratedCare.json \
  --output out/integratedCare.pdf

# 장기요양등급 변경 신청서 생성 (미리보기 렌더링 포함)
python cli.py --form longtermCare \
  --input-json sampleData/longtermCare.json \
  --output out/longtermCare.pdf \
  --render-preview

# 서명 이미지 지정
python cli.py --form longtermCare \
  --input-json sampleData/longtermCare.json \
  --signature-image signature.png \
  --output out/longtermCare.pdf
```

| 옵션 | 설명 |
| --- | --- |
| `--list-forms` | 지원하는 form key 목록 출력 |
| `--form` | 생성할 서식 key |
| `--input-json` | 신청 데이터 JSON 경로 |
| `--output` | 생성될 PDF 경로 |
| `--render-preview` | 생성 후 이미지 미리보기 렌더링 |
| `--signature-image` | 서명 이미지(PNG 경로 또는 base64 data URL) |

## Python 연동

```python
from app.schemas import WelfareEquipmentPayload
from app.generator import generatePdf

payloadData = WelfareEquipmentPayload.model_validate_json(
    open("sampleData/welfareEquipment.json", encoding="utf-8").read()
)
generatePdf(formKey="welfareEquipment", payloadData=payloadData, outputPath="out/welfareEquipment.pdf")
```

## FastAPI 엔드포인트 연동

```python
from fastapi import FastAPI, HTTPException
from app.schemas import WelfareEquipmentPayload, IntegratedCarePayload, LongtermCarePayload
from app.generator import generatePdf

app = FastAPI()

payloadModels = {
    "welfareEquipment": WelfareEquipmentPayload,
    "integratedCare": IntegratedCarePayload,
    "longtermCare": LongtermCarePayload,
}

@app.post("/api/forms/{formKey}/generate")
def generateFormPdf(formKey: str, payloadData: dict):
    payloadModel = payloadModels.get(formKey)
    if payloadModel is None:
        raise HTTPException(status_code=404, detail="지원하지 않는 서식입니다.")
    validatedPayload = payloadModel.model_validate(payloadData)
    outputPath = generatePdf(formKey=formKey, payloadData=validatedPayload, outputPath=f"out/{formKey}.pdf")
    return {"formKey": formKey, "outputPath": outputPath}
```

> 주의: 실제 개인정보는 저장소에 커밋하지 마세요. `sampleData/` 의 값은 예시(가상) 데이터입니다.
