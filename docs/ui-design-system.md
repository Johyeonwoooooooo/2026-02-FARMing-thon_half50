# UI Design System (Toss-inspired Senior & Caregiver Accessible)

## 1. Core Principles
- **Human Interface (App -> Caregiver -> Senior):** 앱의 안내 문구와 TTS 음성은 어르신이 아니라 옆에서 조작하는 **60대 이상 요양보호사**를 대상으로 작성한다.
- **1-Screen 1-Action:** 한 화면에 목적 하나, 핵심 결정 버튼 하나만 배치한다.
- **Readability:** 기본 본문 최소 `18px`, 버튼 높이 최소 `56px`을 유지한다.
- **Thumb Zone:** 모든 주요 CTA 버튼은 화면 하단 고정(`Fixed Bottom`)으로 배치한다.
- **No Clutter:** 그림자 대신 배경색 대비(`#FFFFFF` vs `#F2F4F6`)와 넉넉한 여백으로 영역을 구분한다.

## 2. Layout & Alignment Rules
- **PageContainer (필수 래퍼):** 모든 일반 화면 본문은 `max-w-[430px] mx-auto min-h-screen bg-white px-6 pb-32` 안에서만 렌더링한다.
- **기본 화면 정렬:** 탐색·가이드·입력 화면(1, 2, 4, 6단계)은 좌측 정렬을 기본으로 한다.
- **완료·중단 화면 정렬:** 결과 피드백 화면(5-B 의사 확인 실패, 7 팩스 발송 완료)은 `PageContainer`의 `centered` 모드를 적용해 상단 `76px` 상태 아이콘과 헤드라인을 **중앙 정렬(`flex flex-col items-center text-center pt-10`)**한다.

## 3. Color Tokens (Tailwind)
- **Page Background:** `#FFFFFF`
- **Card / Surface:** `#F2F4F6`
- **Primary Blue:** `#3182F6`
- **Primary Blue Pressed:** `#1B64DA`
- **Primary Blue Light:** `#E8F3FF`
- **Text Primary:** `#191F28`
- **Text Secondary:** `#4E5968`
- **Text Muted:** `#8B95A1`
- **Success:** `#00C471`
- **Error:** `#F04452`

## 4. Typography & Radius
- **Font:** `Pretendard, -apple-system, sans-serif`
- **Screen Headline:** `text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight`
- **Card Title:** `text-[20px] font-bold text-[#191F28]`
- **Body:** `text-[18px] font-medium leading-[1.5] text-[#4E5968]`
- **Badge / Caption:** `text-[14px] font-semibold`
- **Card Radius:** `rounded-[20px]`
- **Button Radius:** `rounded-[16px]`

## 5. Standard Components (`src/components/ui/`에 우선 생성 후 재사용)
1. **PageContainer:** `max-w-[430px] mx-auto min-h-screen bg-white px-6 pb-32` (`centered` prop 시 `flex flex-col items-center text-center pt-10`).
2. **TopHeader:** 좌측 뒤로가기 버튼 + 우측 `[다시 듣기 🔊]` 알약형 버튼(`bg-[#F2F4F6] text-[#191F28] px-3.5 py-2 rounded-full text-[15px] font-semibold`).
3. **OntologyBadge:** `inline-flex items-center px-3 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[14px] font-bold`.
4. **InfoCard:** `bg-[#F2F4F6] rounded-[20px] p-5` 내부에 제목과 1~2줄 요약만 배치.
5. **SelectButton:** `min-h-[64px] w-full rounded-[16px] px-5 text-left text-[19px] font-bold` (미선택 `bg-[#F2F4F6] text-[#191F28]`, 선택됨 `bg-[#E8F3FF] text-[#1B64DA] ring-2 ring-[#3182F6]`).
6. **BottomCTA:** `fixed bottom-0 left-0 right-0 max-w-[430px] mx-auto px-6 py-5 bg-gradient-to-t from-white via-white to-transparent` 내부에 `w-full h-[60px] rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-white text-[19px] font-bold` (필요 시 보조 버튼/안내 문구 slot 지원).
7. **CaregiverGuideBanner:** 요양보호사 행동 지침 배너. `bg-[#E8F3FF] border border-[#3182F6]/20 rounded-[16px] p-4 flex items-center gap-3 text-[#1B64DA] text-[17px] font-bold` (좌측 가이드/스피커 아이콘 포함).
8. **SeniorListCard:** 담당 어르신 선택 카드. `bg-[#F2F4F6] active:bg-[#E8F3FF] rounded-[20px] p-5 flex items-center justify-between` (좌측: 성함 `20px` + 등급/연령 `15px`, 우측: `혜택 N건 >` 파란색 강조 텍스트).
9. **IdScanFrame:** 신분증 스캔 오버레이. 어두운 배경(`bg-black/55`) 중앙에 가로형 카드 비율(`aspect-[1.586/1] rounded-[16px]`)의 투명 프레임 배치. 기본 `border-2 border-white/80`, 인식 준비 `border-[#3182F6] ring-4 ring-[#3182F6]/30`, 인식 성공 `border-[#00C471]`. 프레임 하단에 상태 안내 알약(`bg-black/70 text-white text-[16px] font-semibold px-4 py-2 rounded-full`).
