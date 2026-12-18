import { useEffect, useMemo, useState } from 'react';
import {
  PageContainer,
  TopHeader,
  CaregiverGuideBanner,
  OntologyBadge,
  SelectButton,
  InfoCard,
  BottomCTA,
} from '../components/ui/index.js';
import { fetchBenefits } from '../services/welfareApi.js';

export default function BenefitDetailView({
  senior,
  selectedBenefit,
  onSelectBenefit,
  onStartApplication,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  const fallbackBenefits = useMemo(
    () => (senior && Array.isArray(senior.recommendedBenefits) ? senior.recommendedBenefits : []),
    [senior],
  );

  const [benefits, setBenefits] = useState(fallbackBenefits);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;

    const loadBenefits = async () => {
      if (!senior || !senior.id) {
        if (isMounted) setIsLoading(false);
        return;
      }

      setIsLoading(true);

      try {
        const result = await fetchBenefits(senior.id);

        if (!isMounted) return;

        if (result && result.success && Array.isArray(result.benefits)) {
          setBenefits(result.benefits);
        }
      } catch (error) {
        // 초기 fallback(senior.recommendedBenefits)을 그대로 유지한다.
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    loadBenefits();

    return () => {
      isMounted = false;
    };
  }, [senior]);

  useEffect(() => {
    if (!selectedBenefit && benefits.length > 0 && typeof onSelectBenefit === 'function') {
      onSelectBenefit(benefits[0]);
    }
  }, [selectedBenefit, benefits, onSelectBenefit]);

  const activeBenefit = selectedBenefit || benefits[0] || null;

  return (
    <PageContainer>
      <TopHeader
        onBack={onBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        title={`${senior?.name ?? ''} 어르신`}
      />

      <div className="mt-4">
        <CaregiverGuideBanner message="어르신께 이 혜택을 신청할지 먼저 여쭤봐 주세요" />
      </div>

      <h1 className="mt-6 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
        신청 가능한 맞춤 복지 혜택이에요
      </h1>

      {isLoading && benefits.length === 0 && (
        <div className="mt-5 flex flex-col gap-3" aria-live="polite" aria-busy="true">
          {[0, 1].map((skeletonIndex) => (
            <div key={skeletonIndex} className="rounded-[20px] bg-[#F2F4F6] p-5 animate-pulse">
              <div className="h-6 w-32 rounded-full bg-[#E5E8EB]" />
              <div className="mt-3 h-4 w-48 rounded-full bg-[#E5E8EB]" />
              <div className="mt-3 flex gap-2" />
            </div>
          ))}
        </div>
      )}

      {benefits.length > 0 && (
        <div className="mt-5 flex flex-col gap-3">
          {benefits.map((benefit, benefitIndex) => {
            const isActive = activeBenefit?.id === benefit.id;
            const reasons = Array.isArray(benefit.ontologyReasons)
              ? benefit.ontologyReasons
              : [];

            return (
              <SelectButton
                key={benefit.id ?? `benefit-${benefitIndex}`}
                selected={isActive}
                className="anim-stagger"
                style={{ '--stagger-index': Math.min(benefitIndex, 3) }}
                onClick={() => onSelectBenefit(benefit)}
              >
                <div className="text-left">
                  <p className="text-[20px] font-bold text-[#191F28]">{benefit.title}</p>
                  <p className="text-[16px] font-medium text-[#4E5968] mt-1">
                    {benefit.summary}
                  </p>
                  {reasons.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-2.5">
                      {reasons.map((reason, reasonIndex) => (
                        <OntologyBadge
                          key={`${benefit.id ?? benefitIndex}-reason-${reasonIndex}`}
                          label={reason}
                        >
                          {reason}
                        </OntologyBadge>
                      ))}
                    </div>
                  )}
                </div>
              </SelectButton>
            );
          })}
        </div>
      )}

      {!isLoading && benefits.length === 0 && (
        <div className="mt-5 rounded-[20px] bg-[#F2F4F6] p-6 text-center">
          <p className="text-[20px] font-bold text-[#191F28]">
            신청 가능한 혜택이 없어요
          </p>
          <p className="mt-2 text-[18px] font-medium leading-[1.5] text-[#4E5968]">
            다른 어르신을 선택해 주세요
          </p>
        </div>
      )}

      {activeBenefit && (
        <div className="mt-5">
          <InfoCard
            className="anim-stagger"
            style={{ '--stagger-index': Math.min(benefits.length, 3) }}
            title="선택한 혜택 안내"
            summary={activeBenefit.supportDetail}
          >
            <p className="mt-2 text-[16px] font-medium text-[#8B95A1]">
              수신 기관: {activeBenefit.agencyName}
            </p>
          </InfoCard>
        </div>
      )}

      <BottomCTA
        label="혜택 신청 시작"
        disabled={!activeBenefit}
        onClick={() => onStartApplication(activeBenefit)}
      />
    </PageContainer>
  );
}
