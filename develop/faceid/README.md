# 얼굴 인식·성능 평가 (OpenCV YuNet + SFace)

복지 서비스의 얼굴 동일인 확인 기능과 LFW 공개 데이터셋 성능 평가를 한 폴더에 모은 모듈입니다.
기존 서비스 파이프라인(`faceid` 패키지)을 그대로 사용하며, LFW 결과는 한국 고령층 실서비스 성능이나 NIST 인증이 아닙니다.

## 설치

```powershell
python -m pip install -r develop/faceid/requirements.txt
```

처음 실행 시 `develop/faceid/models/`에 YuNet·SFace ONNX 모델(약 38MB)이 자동으로 내려받아집니다. (git 제외)

## 폴더 구성

```
develop/faceid/
  faceid/       핵심 패키지 — FaceEngine(검출·임베딩·유사도), Gallery(등록 DB), VideoMatcher(다중 프레임)
  app/          Flask 웹 데모 (server.py, templates/index.html)
  scripts/      CLI 도구 — enroll.py, live_demo.py, verify_photo.py, webcam_test.py
  benchmark/    LFW 성능 평가(A~F) 스크립트·결과·그래프
    README.md   평가 실행 방법과 산출물 안내
    results/    summary.json, benchmark_report.md, CSV/NPY 결과
    figures/    그래프 5종 (300 DPI PNG + SVG)
  models/       자동 다운로드 모델 (git 제외)
  photos/       로컬 테스트 사진 (git 제외)
  db/           등록 임베딩 저장소 (자동 생성, git 제외)
  FACE_ID.md    얼굴 판정 기능 상세 문서
  README.md     이 문서
```

## 빠른 실행 (저장소 루트에서)

```powershell
# 웹 데모 (사진 등록 + 웹캠 확인)  → http://localhost:8000
python develop/faceid/app/server.py

# 웹캠 vs 사진 테스트 (성능 통계 출력)
python develop/faceid/scripts/webcam_test.py

# 사진 등록 / 확인
python develop/faceid/scripts/enroll.py --person kim --photo kim1.jpg kim2.jpg
python develop/faceid/scripts/verify_photo.py a.jpg b.jpg

# OpenCV 창 실시간 데모
python develop/faceid/scripts/live_demo.py
```

상세 동작 원리·API·임계값 조정·한계는 [`FACE_ID.md`](FACE_ID.md)를 참고하세요.

## LFW 성능 평가 (실험 A~F)

```powershell
# 전체 파이프라인 (다운로드 생략, 기존 data/cache 재사용)
python develop/faceid/benchmark/run_all.py --skip-download

# 또는 개별 실행
python develop/faceid/benchmark/download_dataset.py
python develop/faceid/benchmark/extract_embeddings.py
python develop/faceid/benchmark/evaluate.py
python develop/faceid/benchmark/analyze_thresholds.py
python develop/faceid/benchmark/robustness.py
python develop/faceid/benchmark/generate_report.py

# 실험 F: 실제 참여자 웹캠 검증 도구 → http://localhost:8010
python develop/faceid/benchmark/webcam_test.py
```

- LFW 데이터·임베딩 캐시: `develop/faceid/benchmark/data/`, `develop/faceid/benchmark/cache/` (git 제외)
- 최종 보고서: [`benchmark/results/benchmark_report.md`](benchmark/results/benchmark_report.md)
- 통합 요약: [`benchmark/results/summary.json`](benchmark/results/summary.json)
- 그래프 5종: [`benchmark/figures/`](benchmark/figures/)
- 평가 상세: [`benchmark/README.md`](benchmark/README.md)

### 핵심 결과 요약 (LFW 오프라인 측정, NIST 인증 아님)

- 데이터: 5,749명 / 13,233장, 유효 임베딩 13,233 (검출 실패 0, 오류 0, 다중 얼굴 1,988장은 가장 큰 얼굴 사용)
- 기존 임계값 **0.40** (실험 A~F 측정 기준): 동일인 FNMR **0.5853%** (1,418/242,257), 타인 FMR **0.018102%** (A-1, 2,991/16,522,626) /
  **0.027896%** (A-2, 24,355/87,307,271). FNMR 목표(≤1%)는 충족, FMR 목표(≤0.01%)는 초과.
- 실험 C 인물 단위 30% Calibration / 70% Test(seed 42): Calibration에는 두 목표를 동시에 만족하는 임계값이 없었음.
  Calibration에서 고른 **0.4201**을 Test에 그대로 적용하면 FMR **0.007190%**, FNMR **0.5869%**로 두 목표 동시 충족.
  단, A-2 전체 이미지 쌍 기준 FMR은 0.013444%로 0.01%를 초과.
- **적용 임계값 0.43** (LFW 전체 데이터 기준): A-1 FMR 0.004763%, A-2 FMR 0.009497%, FNMR 0.8454%로 두 목표 동시 충족.
  `faceid/core.py`의 `SIM_THRESHOLD` 기본값을 0.43으로 적용했다. LFW는 오프라인 공개 데이터셋 결과이므로 실제 참여자 웹캠 검증은 별도로 필요하다.
- 실험 F 실제 참여자 웹캠 검증 결과는 아직 없음(도구·로직만 구현·헤드리스 확인).

> LFW 실험은 공개 얼굴 데이터셋에 대한 오프라인 평가다. 실제 고령 사용자·조명·카메라 환경에서의 성능은
> `benchmark/webcam_test.py`로 직접 측정해야 하며, LFW 결과를 한국 고령층 실서비스 성능으로 일반화하지 않는다.
