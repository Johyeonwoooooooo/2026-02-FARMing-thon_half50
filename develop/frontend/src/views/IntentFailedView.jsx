import { XCircle } from 'lucide-react';
import { PageContainer, TopHeader, InfoCard, BottomCTA } from '../components/ui/index.js';

export default function IntentFailedView({
  senior,
  failureInfo = null,
  onReturnToList,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  return (
    <PageContainer centered className="pt-[54px]">
      <TopHeader onBack={onBack} onReplayTts={onReplayTts} isSpeaking={isSpeaking} />

      <div className="anim-icon-pop mt-8 w-[76px] h-[76px] rounded-full bg-[#F04452]/15 text-[#F04452] flex items-center justify-center">
        <XCircle size={40} />
      </div>

      <h1 className="mt-6 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight text-center">
        본인 신청 의사가 확인되지 않아 신청을 중단했어요.
      </h1>

      <InfoCard
        className="mt-6 w-full text-left anim-stagger"
        style={{ '--stagger-index': 1 }}
        title="보호자 알림 시연"
        summary={`본인 동의가 확인되지 않아 서류는 전송되지 않았습니다. 보호자(${senior.guardianName} 님)에게 신청 시도 및 중단 알림 발송 완료(시뮬레이션).`}
      />

      <BottomCTA label="어르신 목록으로 돌아가기" onClick={onReturnToList} />
    </PageContainer>
  );
}
