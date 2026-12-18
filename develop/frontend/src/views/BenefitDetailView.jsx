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

const createInitialSelectedIds = (selectedBenefit) => {
  if (Array.isArray(selectedBenefit?.selectedIds)) return selectedBenefit.selectedIds;
  if (selectedBenefit?.id) return [selectedBenefit.id];
  return [];
};

export default function BenefitDetailView({
  senior,
  selectedBenefit,
  onSelectBenefit,
  onStartApplication,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  const [benefits, setBenefits] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [retryKey, setRetryKey] = useState(0);
  const [complexCare, setComplexCare] = useState(() => Boolean(selectedBenefit?.complexCare));
  const [selectedIds, setSelectedIds] = useState(() => createInitialSelectedIds(selectedBenefit));
  const [view, setView] = useState('selection');
  const [plan, setPlan] = useState(null);
  const [isPlanLoading, setIsPlanLoading] = useState(false);
  const [planError, setPlanError] = useState('');
  const [consents, setConsents] = useState({});
  const [phone, setPhone] = useState('');

  useEffect(() => {
    if (!senior) {
      setBenefits([]);
      setSelectedIds([]);
      setIsLoading(false);
      return undefined;
    }

    let cancelled = false;
    setIsLoading(true);
    setError('');
    setBenefits([]);

    fetchBenefits(senior, complexCare)
      .then((list) => {
        if (cancelled) return;
        const nextBenefits = Array.isArray(list) ? list : [];
        setBenefits(nextBenefits);
        setSelectedIds((prev) =>
          prev.filter((id) => nextBenefits.some((benefit) => benefit.id === id)),
        );
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err?.message || '신청 가능한 서류를 불러오지 못했어요.');
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [senior, complexCare, retryKey]);

  const selectedBenefits = useMemo(
    () => benefits.filter((benefit) => selectedIds.includes(benefit.id)),
    [benefits, selectedIds],
  );

  const allFormsConsented = useMemo(() => {
    const forms = Array.isArray(plan?.forms) ? plan.forms : [];
    if (forms.length === 0) return false;

    return forms.every((form, index) => {
      const formKey = form.id ?? `form-${index}`;
      const formConsent = consents[formKey] || {};
      return formConsent.intent === true && formConsent.sensitive === true;
    });
  }, [plan, consents]);

  const handleToggleBenefit = (benefitId) => {
    if (!benefitId) return;
    setPlanError('');
    setSelectedIds((prev) =>
      prev.includes(benefitId) ? prev.filter((id) => id !== benefitId) : [...prev, benefitId],
    );
  };

  const handleBack = () => {
    if (view === 'plan') {
      setView('selection');
      setPlan(null);
      setPlanError('');
      setConsents({});
      setPhone('');
      return;
    }
    onBack?.();
  };

  const handlePlan = async () => {
    if (selectedBenefits.length === 0 || isPlanLoading) return;

    setIsPlanLoading(true);
    setPlanError('');

    try {
      const formTypes = Array.from(
        new Set(selectedBenefits.map((benefit) => benefit.formType).filter(Boolean)),
      );

      const response = await fetch('/api/plan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ formTypes }),
      });

      if (!response.ok) {
        throw new Error('신청 계획을 불러오지 못했어요.');
      }

      const data = await response.json();
      if (
        !Array.isArray(data?.forms) ||
        data.forms.length !== formTypes.length ||
        !data.forms.every(
          (form, i) => form.formType === formTypes[i] && form.steps?.[1]?.id === 'signature',
        )
      )
        throw new Error('신청 계획을 확인해 주세요.');
      setPlan(data);
      setConsents({});
      setView('plan');
    } catch (err) {
      setPlanError(err?.message || '신청 계획을 불러오지 못했어요.');
    } finally {
      setIsPlanLoading(false);
    }
  };

  const handleConsentChange = (formKey, key, checked) => {
    setConsents((prev) => ({
      ...prev,
      [formKey]: {
        ...(prev[formKey] || {}),
        [key]: checked,
      },
    }));
  };

  const handleStart = () => {
    if (!plan || !allFormsConsented) return;

    const first = selectedBenefits[0] || {};
    onStartApplication?.({
      ...first,
      title: selectedBenefits.map((benefit) => benefit.title).join(', '),
      selectedIds,
      complexCare,
      plan,
      phone,
      selectedBenefits,
    });
  };

  const isSelectionView = view === 'selection';

  return (
    <PageContainer>
      <TopHeader
        onBack={handleBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        title={isSelectionView ? `${senior?.name ?? ''} 어르신` : '신청 정보 확인'}
      />

      {isSelectionView ? (
        <>
          <div className="mt-4">
            <CaregiverGuideBanner message="어르신께 이 혜택을 신청할지 먼저 여쭤봐 주세요" />
          </div>

          <h1 className="mt-6 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
            신청할 서류를 모두 선택해 주세요
          </h1>
          <label className="mt-3 inline-flex items-center gap-2 text-[18px] text-[#4E5968]">
            <input
              type="checkbox"
              className="h-5 w-5 rounded-[6px] accent-[#3182F6]"
              disabled={isPlanLoading}
              checked={complexCare}
              onChange={(e) => setComplexCare(e.target.checked)}
            />
            복합 돌봄 공백 확인
          </label>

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
                const isActive = selectedIds.includes(benefit.id);
                const reasons = Array.isArray(benefit.ontologyReasons)
                  ? benefit.ontologyReasons
                  : [];

                return (
                  <SelectButton
                    key={benefit.id ?? `benefit-${benefitIndex}`}
                    selected={isActive}
                    disabled={isPlanLoading}
                    className="anim-stagger"
                    style={{ '--stagger-index': Math.min(benefitIndex, 3) }}
                    onClick={() => handleToggleBenefit(benefit.id)}
                  >
                    <div className="text-left">
                      <p className="text-[20px] font-bold text-[#191F28]">{benefit.title}</p>
                      <p className="text-[16px] font-medium text-[#4E5968] mt-1">
                        {benefit.summary} {benefit.supportDetail}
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

          {error ? (
            <InfoCard className="rounded-[20px] bg-[#FFFFFF] p-4">
              <p className="text-[18px] text-[#4E5968]">혜택 정보를 불러오지 못했어요.</p>
              <SelectButton
                className="btn-press-calm mt-4 min-h-[56px] rounded-[16px] bg-[#3182F6] text-[18px] text-[#FFFFFF]"
                onClick={() => setRetryKey((key) => key + 1)}
              >
                다시 시도
              </SelectButton>
            </InfoCard>
          ) : null}
          {!error && !isLoading && benefits.length === 0 && (
            <div className="mt-5 rounded-[20px] bg-[#F2F4F6] p-6 text-center">
              <p className="text-[20px] font-bold text-[#191F28]">신청 가능한 혜택이 없어요</p>
              <p className="mt-2 text-[18px] font-medium leading-[1.5] text-[#4E5968]">
                다른 어르신을 선택해 주세요
              </p>
            </div>
          )}

          {planError && (
            <p role="alert" className="text-[18px] text-[#F04452]">
              신청 계획을 불러오지 못했어요. 다시 시도해 주세요.
            </p>
          )}
          <BottomCTA
            label="혜택 신청 시작"
            onClick={handlePlan}
            disabled={selectedBenefits.length === 0 || isPlanLoading}
          />
        </>
      ) : (
        <>
          <CaregiverGuideBanner message="각 신청에 동의하시는지 따로 확인해 주세요." />
          <InfoCard className="mt-4" title={senior.name} summary={senior.address} />
          <InfoCard className="mt-4">
            <label className="block text-[18px] text-[#4E5968]">
              연락처
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="휴대폰 번호"
                className="mt-2 w-full rounded-[16px] border border-[#E8F3FF] bg-white px-4 py-3 text-[18px] text-[#191F28] outline-none"
              />
            </label>
          </InfoCard>
          <InfoCard className="mt-4">
            <div className="text-[18px] font-semibold text-[#191F28]">공통 절차</div>
            {plan?.commonSteps?.map((step, index) => (
              <div key={step.id ?? index} className="mt-2 text-[18px] text-[#4E5968]">
                {step.label ?? step.title ?? step}
              </div>
            ))}
          </InfoCard>
          {plan?.forms?.map((form, index) => {
            const formKey = form.id ?? `form-${index}`;
            const formConsent = consents[formKey] || {};
            return (
              <InfoCard className="mt-4" key={formKey}>
                <div className="text-[18px] font-semibold text-[#191F28]">
                  {form.title ?? form.label ?? `신청 ${index + 1}`}
                </div>
                <label className="mt-4 flex items-center gap-3 text-[18px] text-[#4E5968]">
                  <input
                    className="w-6 h-6"
                    type="checkbox"
                    checked={formConsent.intent === true}
                    onChange={(e) => handleConsentChange(formKey, 'intent', e.target.checked)}
                  />
                  {form.intentLabel ?? '이 서식 신청 의사 확인'}
                </label>
                <label className="mt-3 flex items-center gap-3 text-[18px] text-[#4E5968]">
                  <input
                    className="w-6 h-6"
                    type="checkbox"
                    checked={formConsent.sensitive === true}
                    onChange={(e) => handleConsentChange(formKey, 'sensitive', e.target.checked)}
                  />
                  {form.sensitiveLabel ?? '민감정보·생체정보 처리 동의'}
                </label>
              </InfoCard>
            );
          })}
          {planError ? (
            <InfoCard className="mt-4">
              <div className="text-[18px] text-[#F04452]">{planError}</div>
            </InfoCard>
          ) : null}

          <BottomCTA label="신분증 확인 시작" onClick={handleStart} disabled={!allFormsConsented} />
        </>
      )}
    </PageContainer>
  );
}
