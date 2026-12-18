import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Users } from 'lucide-react';
import { PageContainer, TopHeader, SeniorListCard } from '../components/ui/index.js';
import { fetchSeniors } from '../services/welfareApi.js';

export default function SeniorListView({
  onSelectSenior,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  const [seniors, setSeniors] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    let isMounted = true;

    const loadSeniors = async () => {
      setIsLoading(true);
      setHasError(false);

      try {
        const result = await fetchSeniors();

        if (!isMounted) return;

        if (result && result.success && Array.isArray(result.seniors)) {
          setSeniors(result.seniors);
        } else {
          setHasError(true);
        }
      } catch (error) {
        if (!isMounted) return;
        setHasError(true);
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    loadSeniors();

    return () => {
      isMounted = false;
    };
  }, [retryKey]);

  const handleRetry = useCallback(() => {
    setRetryKey((key) => key + 1);
  }, []);

  return (
    <PageContainer>
      <TopHeader
        onBack={onBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        title="어르신 선택"
      />

      <h1 className="mt-6 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
        오늘 신청을 도울 어르신을 선택해 주세요
      </h1>

      {isLoading && (
        <div className="mt-6 flex flex-col gap-3" aria-live="polite" aria-busy="true">
          {[0, 1, 2].map((skeletonIndex) => (
            <div
              key={skeletonIndex}
              className="rounded-[20px] bg-[#F2F4F6] p-5 animate-pulse"
            >
              <div className="flex items-center justify-between">
                <div className="h-6 w-24 rounded-full bg-[#E5E8EB]" />
                <div className="h-6 w-16 rounded-full bg-[#E5E8EB]" />
              </div>
              <div className="mt-4 h-4 w-40 rounded-full bg-[#E5E8EB]" />
              <div className="mt-2 h-4 w-28 rounded-full bg-[#E5E8EB]" />
            </div>
          ))}
          <p className="mt-1 text-center text-[18px] font-medium text-[#8B95A1]">
            어르신 목록을 불러오고 있어요
          </p>
        </div>
      )}

      {!isLoading && hasError && (
        <div className="mt-6 rounded-[20px] bg-[#F2F4F6] p-6 flex flex-col items-center text-center">
          <div className="w-12 h-12 rounded-full bg-white flex items-center justify-center">
            <RefreshCw className="w-6 h-6 text-[#8B95A1]" aria-hidden="true" />
          </div>
          <p className="mt-4 text-[20px] font-bold text-[#191F28]">
            목록을 불러오지 못했어요
          </p>
          <p className="mt-2 text-[18px] font-medium leading-[1.5] text-[#4E5968]">
            잠시 후 다시 시도해 주세요
          </p>
          <button
            type="button"
            onClick={handleRetry}
            className="btn-press-calm mt-5 min-h-[56px] w-full rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-white text-[18px] font-bold"
          >
            다시 불러오기
          </button>
        </div>
      )}

      {!isLoading && !hasError && seniors.length === 0 && (
        <div className="mt-6 rounded-[20px] bg-[#F2F4F6] p-6 flex flex-col items-center text-center">
          <div className="w-12 h-12 rounded-full bg-white flex items-center justify-center">
            <Users className="w-6 h-6 text-[#8B95A1]" aria-hidden="true" />
          </div>
          <p className="mt-4 text-[20px] font-bold text-[#191F28]">
            등록된 어르신이 없어요
          </p>
          <p className="mt-2 text-[18px] font-medium leading-[1.5] text-[#4E5968]">
            담당 어르신을 먼저 등록해 주세요
          </p>
        </div>
      )}

      {!isLoading && !hasError && seniors.length > 0 && (
        <div className="mt-6 flex flex-col gap-3">
          {seniors.map((senior, seniorIndex) => (
            <SeniorListCard
              key={senior.id}
              name={senior.name}
              careGrade={senior.careGrade}
              age={senior.age}
              benefitCount={
                Array.isArray(senior.recommendedBenefits)
                  ? senior.recommendedBenefits.length
                  : 0
              }
              className="anim-stagger"
              style={{ '--stagger-index': Math.min(seniorIndex, 3) }}
              onClick={() => onSelectSenior(senior)}
            />
          ))}
        </div>
      )}
    </PageContainer>
  );
}
