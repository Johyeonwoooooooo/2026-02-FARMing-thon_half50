# 얼굴 동일인 판정 (OpenCV YuNet + SFace)

사진(등록)과 웹캠 영상(실시간)을 비교해 **같은 사람인지** 판정하는 기능입니다.
모델 두 개(합쳐서 38MB)만 쓰고, GPU 없이 CPU에서 프레임당 수십 ms로 돕니다.
추가 설치는 없습니다 (`develop/faceid/requirements.txt` 참고).

## 빠른 시작

모든 명령은 저장소 루트(`2026-02-FARMing-thon_half50/`)에서 실행합니다.

```bash
# 0) 웹캠 vs 사진 테스트 (성능 통계까지 출력)  ★ 먼저 이걸로 확인
#    develop/faceid/photos/me.jpg 를 비교할 사진으로 사용:
python develop/faceid/scripts/webcam_test.py
#    다른 경로/이름이면:  python develop/faceid/scripts/webcam_test.py --photo develop/faceid/photos/me.jpg
#    카메라가 여러 개면:  python develop/faceid/scripts/webcam_test.py --camera 1

# 1) 사진으로 사람 등록 (여러 장 넣을수록 정확해짐)
python develop/faceid/scripts/enroll.py --person kim --photo kim1.jpg kim2.jpg

# 2) 웹캠으로 실시간 확인 (OpenCV 창)
python develop/faceid/scripts/live_demo.py

# 또는 웹 데모 (브라우저에서 카메라 + 사진 등록 UI)
python develop/faceid/app/server.py
# → http://localhost:8000

# 카메라 없이 사진 두 장만 비교
python develop/faceid/scripts/verify_photo.py a.jpg b.jpg

# 등록 현황 / 삭제
python develop/faceid/scripts/enroll.py --list
python develop/faceid/scripts/enroll.py --delete kim
```

처음 실행하면 `develop/faceid/models/` 에 YuNet·SFace ONNX 파일을 자동으로 내려받습니다. (git에는 올리지 않음)

## 구조

```
develop/faceid/
  faceid/
    models.py   모델 경로 + 자동 다운로드
    core.py     FaceEngine(검출·임베딩·유사도), Gallery(등록 DB)
    video.py    VideoMatcher — 최근 15프레임을 모아 판정
  app/
    server.py        Flask API + 웹 데모
    templates/index.html
  scripts/
    enroll.py        사진 등록 CLI
    live_demo.py     웹캠 데모 창
    verify_photo.py  사진 두 장 비교
    webcam_test.py   웹캠 vs 사진 테스트
  benchmark/
    README.md            LFW 성능 평가 실행 방법
    run_all.py           전체 평가 파이프라인
    results/             성능 평가 결과·보고서
    figures/             성능 평가 그래프
    data/ · cache/       LFW 데이터·임베딩 캐시 (git 제외)
  models/         ONNX 모델 (자동 다운로드, git 제외)
  photos/         로컬 테스트 사진 (git 제외)
  db/gallery.json 임베딩 저장소 (원본 사진은 저장 안 함, git 제외)
  FACE_ID.md      이 문서
  README.md       폴더 전체 안내
```

## 동작 원리

1. **YuNet** 이 얼굴 위치와 눈·코·입 5개 점을 찾는다.
2. **SFace** 가 그 5개 점으로 얼굴을 정렬한 뒤 **128개 숫자(임베딩)** 로 바꾼다.
3. 두 임베딩의 **코사인 유사도**를 잰다. 1.0에 가까울수록 같은 사람.
   - 같은 사람: 보통 0.7 ~ 1.0
   - 다른 사람: 보통 0.0 ~ 0.25
   - **판정 기준 0.43** (SFace 기본값 0.363보다 엄격, LFW 전체 데이터에서 NIST 1:1 목표 FMR ≤ 0.01%·FNMR ≤ 1% 동시 충족)

### 영상 판정 규칙 (`VideoMatcher`)

- 프레임을 0.2초마다(5fps) 받아서 최근 **15프레임**을 모은다.
- 최소 **8프레임**이 쌓여야 판정을 시작한다.
- 15프레임 중 **70% 이상**이 같은 사람으로 0.43을 넘으면 "본인".
- 결과 점수는 기준을 넘은 프레임들의 **중앙값** (튀는 값 방지).
- 얼굴이 3프레임 연속 안 보이면 기록을 비운다 (다른 사람으로 바뀌는 상황 대응).

## 실제 측정값 (테스트 이미지 기준)

| 비교 | 유사도 | 판정 |
|---|---|---|
| 같은 사진 | 1.000 | 동일인 |
| 같은 사람 · 좌우 반전 | 0.914 | 동일인 |
| 같은 사람 · 어둡게 (×0.6) | 0.970 | 동일인 |
| 같은 사람 · 절반 크기 | 0.962 | 동일인 |
| 다른 사람 (lena vs messi) | 0.130 | 다른 사람 |

LFW 공개 데이터셋 기반 정량 평가(A~F) 결과는 `benchmark/results/benchmark_report.md`,
통합 요약은 `benchmark/results/summary.json`에 있습니다.
서비스 기본 임계값은 0.43이며, LFW 전체 데이터에서 A-1 FMR 0.004763%·A-2 FMR 0.009497%·FNMR 0.8454%로 두 목표를 동시에 충족합니다.
기존 0.40 기준 측정 결과도 보고서에 남아 있습니다.
LFW 결과는 한국 고령층 실서비스 성능이나 NIST 인증이 아닙니다.

## API (app/server.py)

| 메서드 | 경로 | 본문 | 응답 |
|---|---|---|---|
| GET | `/` | – | 웹 데모 페이지 |
| POST | `/api/enroll` | `{"person_id":"kim","images":["data:image/jpeg;base64,..."]}` | `{"ok":true,"added":1}` |
| POST | `/api/verify` | `{"image":"data:image/jpeg;base64,..."}` | `{"status":"match","matched":true,"person_id":"kim","score":0.82,"samples":9}` |
| POST | `/api/reset` | – | `{"ok":true}` |
| GET | `/api/people` | – | 등록된 사람 목록 |
| DELETE | `/api/people/kim` | – | 삭제 |

`status` 값: `match`(본인) / `no_match`(타인) / `no_face`(얼굴 없음) / `collecting`(프레임 모으는 중)

웹 데모는 0.2초마다 `/api/verify` 를 호출하므로, 서버는 요청 간 상태(최근 15프레임)를 유지합니다.
그래서 한 번에 한 사람만 판정하는 구조입니다 (해커톤 데모에는 충분).

## 임계값 조정

```bash
python develop/faceid/scripts/live_demo.py --threshold 0.43     # 기본
python develop/faceid/scripts/live_demo.py --photo me.jpg       # DB 없이 사진 한 장과 비교
FACEID_THRESHOLD=0.45 python develop/faceid/app/server.py
```

- **높이면** 타인을 잘못 통과시키는 일은 줄고, 본인도 안 맞는 경우가 늘어남 → 기본값 0.43은 LFW 전체 데이터에서 두 목표를 충족하는 값.
- **낮추면** 본인 인식은 쉬워지고, 닮은 사람이 통과할 위험이 커짐.

## 한계와 주의

- **사진을 들이대면 통과됩니다.** 라이브니스(눈 깜빡임·고개 돌림) 검사는 아직 없습니다.
  MediaPipe Face Mesh로 눈 깜빡임(EAR)을 보는 기능을 다음 단계로 추가하면 됩니다. (약 30분)
  얼굴 검출 지점 `face.box` 를 이미 주므로, 그 영역에 UI 안내를 띄우기도 쉽습니다.
- **마스크·심한 역광·옆모습**에는 약합니다. 시연은 조명 좋은 정면에서 하세요.
- **원본 사진은 저장하지 않습니다.** `develop/faceid/db/gallery.json` 에는 128개 숫자와 사람 ID만 들어갑니다.
  얼굴은 민감정보(생체정보)이므로 시연 화면과 발표 자료에 "동의 받은 정보만 등록·임베딩만 저장" 문구를 넣으세요.
- **실패 시 폴백**: "관리자 확인" 버튼을 둬서 인식이 안 되면 수동으로 넘어가게 하세요.

## 적용 예시 (복지 서비스 흐름)

1. 복지 신청 시 신분증/얼굴 사진 등록 → `POST /api/enroll`
2. 서비스 이용할 때 웹캠으로 본인 확인 → `POST /api/verify` (200ms 간격)
3. `matched:true` 면 다음 단계(온톨로지 상담·서류 자동 생성)로 진행
4. `matched:false` 또는 `collecting` 이 오래 지속되면 "관리자 확인"으로 전환
