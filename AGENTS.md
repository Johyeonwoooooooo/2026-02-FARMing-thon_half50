# AGENTS.md — Repository Rules for Workers & Agents

이 저장소(`2026-02-FARMing-thon_half50`)에서 작업하는 모든 워커(worker)와 에이전트(agent)는 아래 규칙을 반드시 준수합니다.

## 0. 프롬프트 원문 기록 필수 규칙 (최우선 · 절대 생략 금지 · 컨텍스트 압축 후에도 유지)

- **매 사용자 메시지마다 예외 없이, 해당 턴의 첫 번째 작업(도구 호출)으로** 저장소 루트의 `prompt_history.txt` 끝에 사용자 프롬프트 원문을 추가한다. 코드 수정·파일 읽기·계획보다 이 기록이 먼저다.
- **저장 형식(기존 파일과 동일):**
  - 프롬프트 블록 사이에 빈 줄 1개를 둔다.
  - 헤더는 `[prompt n]` 한 줄(예: `[prompt 12]`), 바로 다음 줄부터 사용자 원문을 그대로 적는다.
  - 원문은 **한 글자도 바꾸지 않고 그대로** 기록한다(오타·띄어쓰기·줄바꿈·이모지·중복 표현 포함, 번역·요약·교정·트림 금지).
  - `n`은 파일에 이미 있는 마지막 `[prompt n]`의 다음 번호로 한다. 기존 번호를 다시 매기거나 기존 원문을 수정·삭제하지 않는다.
  - 같은 프롬프트가 이미 같은 번호로 기록되어 있으면 중복 추가하지 않는다.
  - 인코딩은 UTF-8(파일의 기존 줄바꿈 방식 유지). 기록 후 `[prompt n]` 개수와 파일 끝부분을 확인한다.
- **컨텍스트 압축·세션 재개·요약 후에도 이 규칙은 항상 유효하다.** 이 규칙은 `AGENTS.md`(상시 지시 파일)에 있으므로 요약에서 빠져도 매 요청마다 다시 적용된다.
  - 압축/요약 이후에는 `prompt_history.txt`를 먼저 읽어 마지막 번호를 확인하고, 현재 대화·요약에 남아 있는데 파일에 빠진 사용자 프롬프트가 있으면 시간순으로 즉시 백필(추가)한다.
  - 이 규칙을 삭제·약화하거나, "나중에 기록" 또는 생략하지 않는다.
- `prompt_history.txt`는 로컬 전용이며 `.gitignore`에 의해 Git/GitHub에서 제외된다. 어떤 경우에도 커밋·푸시하지 않는다.

## 1. 프론트엔드 UI 디자인 시스템 필수 준수 (v2)
- 모든 프론트엔드 화면·컴포넌트 작업 전 반드시 [`docs/ui-design-system.md`](docs/ui-design-system.md)(디자인 시스템 기준 문서, `DESIGN_SYSTEM.md` 규격 동기화 대상)를 먼저 읽습니다.
- **핵심 원칙 5가지**를 반드시 지킵니다:
  - **Human Interface (App -> Caregiver -> Senior):** 앱의 안내 문구와 TTS 음성은 어르신이 아니라 옆에서 조작하는 **60대 이상 요양보호사**를 대상으로 작성합니다.
  - **1-Screen 1-Action:** 한 화면에 목적 하나, 핵심 결정 버튼 하나만 배치합니다.
  - **Readability:** 기본 본문 최소 `18px`, 버튼 최소 높이 `56px`을 유지합니다.
  - **Thumb Zone:** 모든 주요 결정 버튼(CTA)은 화면 하단 고정(`Fixed Bottom`)으로 배치합니다.
  - **No Clutter:** 그림자(`shadow`) 대신 배경색 대비(`#FFFFFF` vs `#F2F4F6`)와 넉넉한 여백(`p-5`, `gap-4`)으로 영역을 구분합니다.
- **토큰 준수:** `docs/ui-design-system.md`에 정의된 색상(`#FFFFFF`, `#F2F4F6`, `#3182F6`, `#1B64DA`, `#E8F3FF`, `#191F28`, `#4E5968`, `#8B95A1`, `#00C471`, `#F04452`), 타이포그래피(`Pretendard, -apple-system, sans-serif`), 반경(`rounded-[20px]`, `rounded-[16px]`) 토큰을 그대로 사용합니다.
- **정렬 규칙:**
  - 탐색·가이드·입력 화면(1, 2, 4, 6단계): 좌측 정렬을 기본으로 합니다.
  - 완료·중단 결과 피드백 화면(5-B 의사 확인 실패, 7 팩스 발송 완료): `PageContainer`의 `centered` 모드(`flex flex-col items-center text-center pt-10`)를 적용해 상단 `76px` 상태 아이콘과 헤드라인을 중앙 정렬합니다.

## 2. 표준 컴포넌트 우선 생성 및 재사용 (9종)
- `develop/frontend/src/components/ui/` 경로에 아래 9종 표준 컴포넌트를 우선 구현하고, 이후 모든 화면에서 반드시 재사용합니다(임의 인라인 스타일·중복 컴포넌트 구현 금지):
  1. `PageContainer` (`max-w-[430px] mx-auto min-h-screen bg-white px-6 pb-32`, 완료·중단 화면용 `centered` prop 지원)
  2. `TopHeader` (좌측 뒤로가기 아이콘 + 우측 `[다시 듣기 🔊]` 알약형 버튼)
  3. `OntologyBadge` (추론 근거 배지)
  4. `InfoCard` (`bg-[#F2F4F6] rounded-[20px] p-5`, 제목 + 1~2줄 요약)
  5. `SelectButton` (`min-h-[64px]`, 미선택/선택 상태 토큰 적용)
  6. `BottomCTA` (하단 고정 주요 결정 버튼, 보조 버튼/안내 문구 slot 지원)
  7. `CaregiverGuideBanner` (요양보호사 행동 지침 배너, 좌측 가이드/스피커 아이콘 포함)
  8. `SeniorListCard` (담당 어르신 선택 카드, 성함 `20px` + 등급/연령 `15px` + 우측 `혜택 N건 >`)
  9. `IdScanFrame` (신분증 스캔 오버레이, `aspect-[1.586/1]` 투명 프레임 + 상태별 테두리 + 하단 상태 안내 알약)
- `393×852` iPhone 프레임(`.iphone-screen`) 내부 렌더링 시에는 `.iphone-screen`의 `transform: translateZ(0)` 기준을 유지해 `BottomCTA`, 바텀시트, 모달, `IdScanFrame` 오버레이 등 `position: fixed` 요소가 전체 브라우저 뷰포트(viewport)가 아닌 iPhone 화면 컨테이너 내부에 정확히 고정되도록 합니다.

## 3. OpenRouter API 개발 원칙(A안) & 프롬프트 규칙
- 모든 코드 구현은 `develop/openrouter/openrouterRunner.py`를 통해 수행합니다:
  - 일반 작업: `--mode worker` (`deepseek/deepseek-v4.1-flash`)
  - 고난도 작업: `--mode orchestrate` (`moonshotai/kimi-k3.1-pro` 오케스트레이터 + `deepseek/deepseek-v4.1-flash` 워커)
- 프론트엔드 코드 생성 프롬프트에는 `docs/ui-design-system.md`의 핵심 토큰과 `develop/frontend/src/components/ui/` 9종 표준 컴포넌트 재사용 규칙을 반드시 포함해 UI 일관성을 유지하며, 불필요한 호출과 컨텍스트를 줄여 토큰 절약을 최우선으로 합니다.
- OpenRouter에 입력한 프롬프트는 `.openrouter-logs/prompts.log`(Git 제외)에 무과금으로 자동 기록됩니다.
- 음성 API 등 외부 API는 소유자의 사전 승인 없이 도입하지 않습니다.

## 4. 저장소 구조·코딩·Git 규칙
- **폴더 구조:** 저장소 루트는 `develop/`(모듈별 협업 폴더)와 `docs/`(에이전트가 읽을 필수 `.md` 문서) 2개 폴더 구조를 유지합니다.
- **네이밍 규칙:** 변수명과 함수명은 영문 `camelCase`로 작성합니다(React 컴포넌트명만 `PascalCase` 허용).
- **Git 브랜치 및 커밋:**
  - 모든 작업은 `ksj` 브랜치에서만 수행합니다(`main` 직접 작업 금지).
  - 로컬 커밋 메시지는 최소한의 필수 정보만 간결하게 작성합니다.
  - `.env`, `.openrouter-logs/`, `node_modules/`, `dist/`는 절대 커밋하지 않습니다.
  - `git push`, PR 생성, 브랜치 병합은 소유자 승인 전 절대 금지합니다.

## 5. Motion System (`A-2 + B-2 + C-2 + S-3 Slow`, `docs/ui-design-system.md` 6절)
- 60대 이상 요양보호사와 와상 어르신이 화면 변화를 놓치지 않고 따라올 수 있도록 `cubic-bezier(0.25, 0.8, 0.25, 1)` 기반의 완만한 감속 템포와 `:root` CSS 속도 토큰(`--motion-press`, `--motion-page`, `--motion-feedback`, `--motion-stagger`, `--motion-icon`, `--motion-sheet`, `--motion-backdrop`)을 일괄 적용합니다.
- 모든 인터랙션·전환 모션은 `develop/frontend/src/index.css`에 정의된 CSS 변수 기반 유틸리티 클래스만 사용합니다:
  - `.btn-press-calm`: 버튼·선택 카드 눌림(`scale(0.96)` + Pressed 컬러 전환 + `-webkit-tap-highlight-color: transparent`, 비활성 버튼 제외)
  - `.anim-page-enter`: `PageContainer` 화면 전환(페이드 + `14px` 상향 슬라이드, 부모 `key` 변경 시 재실행)
  - `.anim-stagger`: 배너·카드·목록 순차 페이드업(`--stagger-index`는 `0~3` 최대 4단계 제한)
  - `.anim-icon-pop`: 완료·중단·실패 화면(`5-B`, `7 failed`, `8`) 상단 `76px` 원형 상태 아이콘 부드러운 안착
  - `.anim-sheet-up` / `.anim-backdrop`: 바텀시트 및 A4 원본 모달 열림과 배경 딤 페이드인
- 하드코딩된 Tailwind 고정 duration 클래스(`duration-150`, `duration-200`, `duration-300`, `duration-500` 등)는 신규 도입 및 잔존을 금지하며, 반드시 `:root` CSS 변수 기반 스타일/유틸리티로 연결합니다.
- `@media (prefers-reduced-motion: reduce)` 환경에서는 이동·확대 애니메이션을 비활성화하고 최소 색상 전환만 유지합니다.
