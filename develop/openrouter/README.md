# OpenRouter API 러너(Runner) & 로컬 프롬프트 로거(Logger)

외부 패키지 설치 없이 Python 표준 라이브러리(Standard Library)만으로 동작하는 OpenRouter API 실행 도구와 무과금 로컬 입력 프롬프트 로거입니다.

## 사전 준비

1. 저장소 루트의 `.env` 파일에 `OPENROUTER_API_KEY` 값을 입력합니다(`.env`는 Git 추적 제외 대상입니다).
2. 이미 설정된 프로세스 환경 변수(Environment Variable)가 있으면 `.env` 값보다 우선 적용됩니다.

기본 환경 변수(`.env.example` 참고):
- `OPENROUTER_API_KEY`: OpenRouter API 키
- `OPENROUTER_BASE_URL`: `https://openrouter.ai/api/v1`
- `OPENROUTER_WORKER_MODEL`: `deepseek/deepseek-v4.1-flash`
- `OPENROUTER_ORCHESTRATOR_MODEL`: `moonshotai/kimi-k3.1-pro`
- `OPENROUTER_PROMPT_LOG_PATH`: `.openrouter-logs/prompts.log`

## 실행 모드

- `--mode worker` (기본값): `OPENROUTER_WORKER_MODEL`로 단일 호출합니다.
- `--mode orchestrate`: 1단계로 `OPENROUTER_ORCHESTRATOR_MODEL`에 간결한 구현 계획/스펙을 요청한 뒤, 2단계로 해당 계획과 원 작업을 `OPENROUTER_WORKER_MODEL`에 전달해 구현을 생성합니다.

## 주요 옵션

- `--mode worker|orchestrate`: 실행 모드 선택
- `--prompt "<text>"`: 인라인 프롬프트 입력
- `--prompt-file <path>`: UTF-8 프롬프트 파일 입력
- `--system "<text>"`: 워커(worker) 단계 시스템 프롬프트 지정
- `--model <model-id>`: 단일 모델 오버라이드(worker 모델 재정의)
- `--max-tokens <int>`: 호출당 최대 출력 토큰 수(기본값: `2048`)
- `--out <path>`: 최종 결과를 UTF-8 파일로 저장
- `--log-path <path>`: 로컬 입력 프롬프트 로그 파일 경로 재정의
- `--dry-run`: 네트워크 호출 0회로 `.env` 로드, 모델 라우팅, 페이로드 구성, 로컬 로거 동작 검증
- `--check-usage`: 프롬프트 없이 단독 실행해 `GET <OPENROUTER_BASE_URL>/key`로 무과금 키 사용량(USD) 및 잔여 한도 조회

## 사용 예시

```powershell
# 도움말 확인
python develop/openrouter/openrouterRunner.py --help

# 무과금 드라이런(dry-run) 검증 - worker 모드
python develop/openrouter/openrouterRunner.py --dry-run --mode worker --prompt "간단한 헬퍼 함수를 작성해 주세요."

# 무과금 드라이런(dry-run) 검증 - orchestrate 모드
python develop/openrouter/openrouterRunner.py --dry-run --mode orchestrate --prompt "인증 미들웨어 구조를 설계하고 구현해 주세요."

# 실제 호출(API 키 설정 후) 및 결과 저장
python develop/openrouter/openrouterRunner.py --mode worker --prompt-file prompt.txt --out result.md

# 무과금 키 사용량 및 잔여 한도 조회 (LLM 토큰 과금 0회)
python develop/openrouter/openrouterRunner.py --check-usage
```

## 사용량 출력 정책

- 매 라이브 API 호출 직후 응답 JSON의 `usage` 객체를 읽어 `stderr`에 1줄 요약을 출력합니다(추가 토큰 사용 0).
  예: `[usage] role=worker model=deepseek/deepseek-v4.1-flash prompt=12 completion=2 total=14 cost=$0.000012` (`cost` 미제공 시 `n/a`).
- `stdout` 및 `--out` 출력 파일에는 응답 본문만 기록되어 사용량 로그로 오염되지 않습니다.
- `--check-usage`는 `GET <OPENROUTER_BASE_URL>/key`를 호출해 `name`, `usage`, `usage_daily`, `usage_weekly`, `usage_monthly`, `limit`, `limit_remaining`, `effective_budget`(USD 기준)를 `stdout`에 출력하며 API 키 값은 출력하지 않습니다.

## 로컬 프롬프트 로깅 정책

- 추가 LLM/API 호출 없이 순수 로컬 파일 추가(append, UTF-8)만 수행합니다.
- 기본 로그 파일 경로는 `.openrouter-logs/prompts.log`이며, `.env`의 `OPENROUTER_PROMPT_LOG_PATH` 또는 `--log-path` 옵션으로 변경할 수 있습니다.
- 로그 파일에는 1줄 헤더(`[시각] model=<모델> role=<역할>`)와 전송하는 **입력 프롬프트**만 기록됩니다.
- 응답 본문과 `OPENROUTER_API_KEY`는 절대 기록하거나 출력하지 않습니다.
