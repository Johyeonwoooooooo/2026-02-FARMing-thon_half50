# UI Design System (Toss-inspired Senior Accessible)

## 1. Core Principles
- **1-Screen 1-Action:** 한 화면에 질문 하나, 핵심 액션 하나만 배치한다.
- **Senior Readability:** 와상 어르신 기준으로 기본 본문 최소 18px, 버튼 높이 최소 56px을 유지한다.
- **Thumb Zone:** 모든 주요 결정 버튼(CTA)은 화면 하단 고정(Fixed Bottom)으로 배치한다.
- **No Clutter:** 그림자(shadow) 대신 배경색 대비(#FFFFFF vs #F2F4F6)와 넉넉한 여백(p-5, gap-4)으로 영역을 구분한다.

## 2. Layout & Alignment Rules
- **PageContainer (필수 래퍼):** 모든 화면의 본문은 반드시 공통 `PageContainer` 컴포넌트 안에서 렌더링하며, 좌우 여백 `px-6` (24px)과 하단 고정 CTA를 가리지 않는 하단 여백 `pb-32`를 기본 적용한다.
- **기본 화면 정렬:** 탐색·질문·입력 화면(1~4단계)은 좌측 정렬을 기본으로 한다.
- **완료·결과 화면 정렬:** 팩스 발송 완료·영수증 등 피드백 화면(5단계)은 상단 아이콘과 헤드라인을 **중앙 정렬(`flex flex-col items-center text-center`)**하고, 충분한 상단 여백(`pt-10`)을 둔다.

## 3. Color Tokens (Tailwind)
- **Page Background:** `#FFFFFF` (Pure White)
- **Card / Surface:** `#F2F4F6` (Soft Gray - 정보 카드, 입력창 배경)
- **Primary Blue:** `#3182F6` (메인 CTA 버튼, 활성 상태, 강조 아이콘)
- **Primary Blue Pressed:** `#1B64DA` (버튼 클릭/호버 상태)
- **Primary Blue Light:** `#E8F3FF` (온톨로지 추천 배지, 선택된 카드 배경)
- **Text Primary:** `#191F28` (제목, 핵심 본문)
- **Text Secondary:** `#4E5968` (보조 설명, 라벨)
- **Text Muted:** `#8B95A1` (부가 안내, 비활성)
- **Success:** `#00C471` (라이브니스 인증 성공, 팩스 발송 완료)
- **Error:** `#F04452` (오류, 재시도 안내)

## 4. Typography & Radius
- **Font:** `Pretendard, -apple-system, sans-serif`
- **Screen Headline:** `text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight`
- **Card Title:** `text-[20px] font-bold text-[#191F28]`
- **Body:** `text-[18px] font-medium leading-[1.5] text-[#4E5968]`
- **Badge / Caption:** `text-[14px] font-semibold`
- **Card Radius:** `rounded-[20px]`
- **Button Radius:** `rounded-[16px]`

## 5. Standard Components (`components/ui/`에 우선 생성 후 재사용)
1. **PageContainer:** `max-w-[430px] mx-auto min-h-screen bg-white px-6 pb-32` (완료 화면용 `centered` prop 지원).
2. **TopHeader:** 좌측 뒤로가기 아이콘 + 우측 `[다시 듣기 🔊]` 알약형 버튼(`bg-[#F2F4F6] text-[#191F28] px-3.5 py-2 rounded-full text-[15px] font-semibold`).
3. **OntologyBadge:** 추론 근거 배지. `inline-flex items-center px-3 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[14px] font-bold`.
4. **InfoCard:** `bg-[#F2F4F6] rounded-[20px] p-5` 내부에 제목과 1~2줄 요약만 배치.
5. **SelectButton:** 높이 `min-h-[64px] w-full rounded-[16px] px-5 text-left text-[19px] font-bold`.
   - 미선택: `bg-[#F2F4F6] text-[#191F28]`
   - 선택됨: `bg-[#E8F3FF] text-[#1B64DA] ring-2 ring-[#3182F6]`
6. **BottomCTA:** `fixed bottom-0 left-0 right-0 max-w-[430px] mx-auto px-6 py-5 bg-gradient-to-t from-white via-white to-transparent` 내부에 `w-full h-[60px] rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-white text-[19px] font-bold`.
