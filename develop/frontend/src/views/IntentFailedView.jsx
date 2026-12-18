import { XCircle, ShieldAlert } from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  InfoCard,
  BottomCTA,
} from '../components/ui/index.js';
import { buildScenarioCopy } from '../utils/scenarioHelper.js';

export default function IntentFailedView({
  senior,
  benefit,
  failureInfo = null,
  onReturnToList,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  const isCoercion = failureInfo?.blockType === 'coercion';
  const scenario = buildScenarioCopy({ seniorName: senior?.name, benefit });
  const guardianName = senior?.guardianName || '보호자';

  const judgmentLabel = isCoercion
    ? failureInfo?.judgmentLabel || 'LLM 판정: BLOCK (강압 · 재촉 감지)'
    : failureInfo?.judgmentLabel || 'LLM 판정: BLOCK (자발적 신청 의사 확인 불가)';

  const headline = isCoercion
    ? scenario.blockCoercion.screenPrompt
    : scenario.blockUnconfirmed.screenPrompt;

  const subText = isCoercion
    ? scenario.blockCoercion.screenSub
    : scenario.blockUnconfirmed.screenSub;

  const cardTitle = isCoercion
    ? '강압 감지 즉시 차단 및 보호 조치'
    : '신청 중단 및 보호자 안내';

  const cardSummary = isCoercion
    ? `우회 승인이 원천 차단되었으며 감사 로그가 기록되었습니다. 보호자(${guardianName} 님)에게 확인 알림 발송을 완료했습니다.`
    : `제출 버튼이 잠금 처리되었으며 작성 내용은 임시 보존되었습니다. 보호자(${guardianName} 님)에게 중단 알림 발송을 완료했습니다.`;

  const detectedUtterance =
    failureInfo?.caregiverUtterance || failureInfo?.transcript;

  return (
    <PageContainer centered className="pt-[54px] pb-36">
      <TopHeader
        onBack={onBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
      />

      <div className="anim-icon-pop mt-8 w-[76px] h-[76px] rounded-full bg-[#F04452]/15 text-[#F04452] flex items-center justify-center">
        {isCoercion ? (
          <ShieldAlert size={40} aria-hidden="true" />
        ) : (
          <XCircle size={40} aria-hidden="true" />
        )}
      </div>

      <div className="mt-5 inline-flex items-center px-3.5 py-1.5 rounded-full bg-[#F04452]/12 text-[#F04452] text-[15px] font-bold">
        {judgmentLabel}
      </div>

      <h1 className="mt-4 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight text-center">
        {headline}
      </h1>

      <p className="mt-2 text-[18px] font-semibold text-[#4E5968] text-center">
        {subText}
      </p>

      <InfoCard
        className="mt-6 w-full text-left anim-stagger"
        style={{ '--stagger-index': 1 }}
        title={cardTitle}
        summary={cardSummary}
      >
        {detectedUtterance ? (
          <div className="bg-white rounded-[14px] p-3.5 text-[18px]">
            <p className="text-[15px] font-bold text-[#8B95A1]">
              {isCoercion ? '감지된 대화 요약' : '감지된 발화 요약'}
            </p>
            <p className="mt-2 text-[18px] font-semibold text-[#191F28] leading-[1.5]">
              {detectedUtterance}
            </p>
          </div>
        ) : null}
      </InfoCard>

      <BottomCTA label="어르신 목록으로 돌아가기" onClick={onReturnToList} />
    </PageContainer>
  );
}
