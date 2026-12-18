import { PageContainer, TopHeader, InfoCard, BottomCTA, CaregiverGuideBanner } from '../components/ui/index.js';

export default function CameraGuideView({ senior, onReady, onBack, onReplayTts, isSpeaking = false }) {
  return (
    <PageContainer>
      <TopHeader
        onBack={onBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        title="카메라 위치 안내"
      />

      <div className="mt-4">
        <CaregiverGuideBanner message="휴대폰을 누운 어르신 눈앞 약 30cm에 들어주세요." />
      </div>

      <h1 className="mt-5 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
        어르신 얼굴이 잘 보이게 휴대폰을 들어주세요
      </h1>

      <div className="mt-5 bg-[#F2F4F6] rounded-[20px] p-5 flex flex-col items-center">
        <svg viewBox="0 0 280 200" className="w-full max-w-[320px]">
          <rect x="20" y="140" width="240" height="34" rx="10" fill="#FFFFFF" />
          <rect x="30" y="118" width="70" height="26" rx="10" fill="#E8F3FF" />
          <circle cx="118" cy="126" r="17" fill="#4E5968" />
          <rect x="132" y="132" width="104" height="20" rx="10" fill="#4E5968" />
          <line x1="140" y1="20" x2="140" y2="112" stroke="#8B95A1" strokeWidth="2" strokeDasharray="6 6" />
          <g className="camera-guide-phone-float">
            <rect x="112" y="6" width="56" height="44" rx="10" fill="#3182F6" />
            <rect x="120" y="14" width="40" height="28" rx="6" fill="#E8F3FF" />
          </g>
          <rect x="112" y="72" width="56" height="22" rx="11" fill="#3182F6" />
          <text x="140" y="88" textAnchor="middle" fontSize="12" fontWeight="700" fill="#FFFFFF">약 30cm</text>
        </svg>
      </div>

      <InfoCard
        className="mt-5"
        title="이렇게 맞춰 주세요"
        summary="어르신이 고개를 무리하게 들지 않으셔도 괜찮아요. 천장을 보신 상태에서 화면을 비춰주세요."
      />

      <BottomCTA label="준비됐어요, 카메라 켜기" onClick={onReady} />
    </PageContainer>
  );
}
