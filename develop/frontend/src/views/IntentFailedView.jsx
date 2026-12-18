import { XCircle, ShieldAlert } from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  InfoCard,
  BottomCTA,
} from '../components/ui/index.js';
import { buildScenarioCopy } from '../utils/scenarioHelper.js';
import { riskTypeLabels } from '../services/interviewApi.js';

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
  const actualAnalysis = failureInfo?.analysis || null;
  const isActual = Boolean(actualAnalysis) && failureInfo?.mock !== true;

  const judgmentLabel = isActual
    ? '실제 대화 분석: BLOCK · 절차 중단'
    : failureInfo?.judgmentLabel || '모의 시연: BLOCK (실제 대화 분석 아님)';

  const headline =
    isActual && actualAnalysis?.intent?.status === 'refuse'
      ? '어르신이 신청을 원하지 않아 절차를 중단했습니다.'
      : isCoercion
        ? scenario.blockCoercion.screenPrompt
        : scenario.blockUnconfirmed.screenPrompt;

  const cardTitle = isActual
    ? isCoercion
      ? '대화에서 강압 정황이 확인되어 신청을 중단했습니다'
      : '어르신의 의사에 따라 신청을 중단했습니다'
    : isCoercion
      ? '모의 시연 · 강압 감지 장면'
      : '모의 시연 · 의사 미확인 장면';

  const cardSummary = isActual
    ? actualAnalysis.reason ||
      failureInfo?.message ||
      '신청 절차를 진행하지 않고 추가 확인이 필요합니다.'
    : '이 화면은 시연용 장면입니다. 실제 대화 분석, 보호자 알림, 감사 기록은 수행되지 않았습니다.';

  const evidence =
    isActual && Array.isArray(actualAnalysis.evidence)
      ? actualAnalysis.evidence
      : [];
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

      <InfoCard
        className="mt-6 w-full text-left anim-stagger"
        style={{ '--stagger-index': 1 }}
        title={cardTitle}
        summary={cardSummary}
      >
        {isActual && actualAnalysis.risk_types?.length > 0 ? (
          <div className="mb-4 flex flex-wrap gap-2">
            {actualAnalysis.risk_types.map((type) => (
              <span
                key={type}
                className="rounded-full bg-white px-3 py-1.5 text-[15px] font-bold text-[#F04452]"
              >
                {riskTypeLabels[type] || type}
              </span>
            ))}
          </div>
        ) : null}

        {evidence.length > 0 ? (
          <div className="bg-white rounded-[14px] p-3.5">
            <p className="text-[15px] font-bold text-[#8B95A1]">판단 근거 발화</p>
            <ul className="mt-2 flex flex-col gap-3">
              {evidence.slice(0, 5).map((item, index) => (
                <li key={`${item.turnId}-${item.source}-${index}`}>
                  <p className="text-[15px] font-bold text-[#4E5968]">
                    {item.speakerLabel || (item.speaker === 'caregiver' ? '요양보호사' : item.speaker === 'senior' ? '어르신' : '화자 불명')}
                    {item.source === 'keyword' ? ' · 키워드 신호' : ''}
                  </p>
                  <p className="mt-1 text-[18px] font-semibold text-[#191F28] leading-[1.5]">
                    “{item.quote}”
                  </p>
                </li>
              ))}
            </ul>
          </div>
        ) : detectedUtterance ? (
          <div className="bg-white rounded-[14px] p-3.5 text-[18px]">
            <p className="text-[15px] font-bold text-[#8B95A1]">
              {isCoercion ? '시연 대화 요약' : '시연 발화 요약'}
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
