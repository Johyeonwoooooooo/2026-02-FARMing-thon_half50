# LFW Face Verification Benchmark

기존 서비스의 얼굴인식 파이프라인(`faceid/` — YuNet 검출 + SFace 128-d 임베딩 + 코사인 유사도)을
**변경하지 않고 그대로 재사용**하여 LFW(Labeled Faces in the Wild) 공개 데이터셋에서 성능을 측정한다.

> 서비스 코드(`faceid/`, `app/`, `scripts/`)와 데이터베이스(`db/`)는 건드리지 않는다.
> 모든 실험 산출물은 `develop/faceid/benchmark/` 아래에만 생성된다.
> LFW 결과는 한국 고령층 실서비스 성능이나 NIST 인증이 아니다.

## 한 번에 실행 (저장소 루트에서)

```cmd
python develop\faceid\benchmark\run_all.py
python develop\faceid\benchmark\run_all.py --skip-download
```

개별 실행:

```cmd
python develop\faceid\benchmark\download_dataset.py      :: LFW 다운로드 + SHA256 검증 + 압축 해제 + 인덱스
python develop\faceid\benchmark\extract_embeddings.py    :: 전체 임베딩 추출 (재개 가능, 기본 13,233장)
python develop\faceid\benchmark\evaluate.py              :: 실험 A(현재 임계값) / B(임계값 스윕) / D(어려운 사례)
python develop\faceid\benchmark\analyze_thresholds.py    :: 실험 C(임계값 보정 + 독립 Test + 통계적 신뢰도)
python develop\faceid\benchmark\robustness.py            :: 실험 E(강건성 + 단일/다중 템플릿)
python develop\faceid\benchmark\generate_report.py       :: 그래프 5종 + benchmark_report.md
```

## 데이터셋

- LFW, `https://ndownloader.figshare.com/files/5976018` (scikit-learn `fetch_lfw_people` 미러)
- SHA256 `055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0` (scikit-learn `_lfw.py`의 `ARCHIVE` 값)
- 5,749명 / 13,233장, 사람별 폴더 `lfw/lfw/<Name>/<Name>_0001.jpg`
- 결과 파일에는 익명 ID(`P0001`…)만 사용. 원본 이름 매핑은 `benchmark/data/person_map.csv` (git 제외)
- 다운로드 파일·임베딩 캐시·로컬 웹캠 테스트 데이터는 `.gitignore`로 제외됨 (`benchmark/data/`, `benchmark/cache/`, `benchmark/webcam_data/`)

## 실험 요약

| 실험 | 내용 | 산출물 |
|---|---|---|
| A | 현재 임계값 0.40에서 FMR / FNMR 측정. 동일인 전체 쌍, 타인 대표 1장 쌍(A-1), 타인 전체 이미지 쌍(A-2) | `results/summary_eval.json`, `threshold_metrics.csv` |
| B | 임계값 0.20~0.80 스윕 + 0.001 단위 세밀 탐색. TP/TN/FP/FN, FMR, FNMR, TAR, AUC, EER, TAR@FMR | `results/threshold_metrics.csv` |
| C | 인물 단위 30% Calibration / 70% Test 분리(seed 42). 보정 임계값 고정 후 Test 검증 + 통계적 신뢰도 | `results/summary_thresholds.json`, `calibration_test_metrics.csv` |
| D | 어려운 타인 쌍 상위 100, 어려운 동일인 쌍 하위 100, percentile, 집중도 | `results/hard_negative_pairs.csv` |
| E | 해상도·JPEG·밝기·블러·반전·웹캠 유사 열화 + 단일(1장)/다중(최대 3장) 템플릿 | `results/robustness_results.csv` |
| F | 실제 웹캠 검증 도구 (참여자 등록 → 세션 검증 → 타인 비교 → CSV) | `benchmark/webcam_test.py` |

## 실제 웹캠 검증 도구 (실험 F)

```cmd
python develop\faceid\benchmark\webcam_test.py
:: 브라우저에서 http://localhost:8010 접속
```

1. 동의 체크 → 카메라 켜기 → 참여자별 사진 1~3장 촬영 → **참여자 등록** (익명 ID `B001`…)
2. 검증할 참여자를 고르고 조건(일반 조명/어두운 환경/안경/측면/거리/앉은/누운 자세) 선택 → **세션 시작**
   - 5초 동안 25프레임을 보내고, 마지막 15개 얼굴 프레임에 기존 `VideoMatcher` 규칙(최소 8프레임, 70% 이상)을 적용
   - 본인(genuine)과 **다른 모든 참여자(impostor)를 각각 독립된 버퍼로** 비교
   - 품질 게이트 미달 프레임은 점수 버퍼에 넣지 않으며, 미검출·품질불충족·판단유보·관리자확인을 별도 상태로 기록
3. 결과는 세션 단위로 기록 → **CSV 다운로드** / **전체 테스트 데이터 삭제** 가능
4. 원본 영상·사진은 저장하지 않고 임베딩과 세션 점수만 저장 (`benchmark/webcam_data/`, git 제외)

> 참고: LFW 실험은 공개 얼굴 데이터셋에 대한 오프라인 평가다. 실제 고령 사용자·조명·카메라 환경에서의
> 성능은 위 웹캠 도구로 직접 측정해야 하며, LFW 결과를 실서비스 성능으로 일반화하지 않는다.

## 핵심 결과 요약 (LFW 오프라인 측정, NIST 인증 아님)

- 데이터: 5,749명 / 13,233장, 유효 임베딩 13,233 (검출 실패 0, 오류 0, 다중 얼굴 1,988장은 가장 큰 얼굴 사용)
- 기준 임계값 **0.40** (실험 A~F 측정 기준): 동일인 FNMR **0.5853%** (1,418/242,257), 타인 FMR **0.018102%** (A-1, 2,991/16,522,626) /
  **0.027896%** (A-2, 24,355/87,307,271). FNMR 목표(≤1%)는 충족, FMR 목표(≤0.01%)는 초과.
- 실험 C 인물 단위 30% Calibration / 70% Test(seed 42): Calibration에는 두 목표를 동시에 만족하는 임계값이 없었음.
  Calibration에서 고른 **0.4201**을 Test에 그대로 적용하면 FMR **0.007190%**, FNMR **0.5869%**로 두 목표 동시 충족.
  단, A-2 전체 이미지 쌍 기준 FMR은 0.013444%로 0.01%를 초과.
- **적용·권장 임계값 0.43** (LFW 전체 데이터 기준): A-1 FMR 0.004763%, A-2 FMR 0.009497%, FNMR 0.8454%로 두 목표 동시 충족.
  서비스 기본값 `SIM_THRESHOLD = 0.43`으로 적용했다. 실제 참여자 웹캠 검증은 별도로 필요하다.
- 실험 F 실제 참여자 웹캠 검증 결과는 아직 없음(도구·로직만 구현·헤드리스 확인).

전체 보고서: [`results/benchmark_report.md`](results/benchmark_report.md) · 통합 요약: [`results/summary.json`](results/summary.json)
그래프 5종(300 DPI PNG + SVG): [`figures/`](figures/) (`similarity_distribution`, `roc_curve`, `threshold_analysis`, `threshold_comparison`, `robustness`)
