import { HandHeart } from 'lucide-react';
import smartCareHomeImg from '../assets/smartCareHome.png';

export default function LegacyAppView({ onStartAssistant }) {
  return (
    <div className="relative h-full w-full bg-white">
      <section className="home-screen">
        <img
          className="home-screen-image"
          src={smartCareHomeImg}
          alt="스마트 장기요양 앱 메인 화면"
          draggable={false}
        />
      </section>

      <button
        type="button"
        onClick={onStartAssistant}
        aria-label="복지 신청 도우미 시작하기"
        className="fixed right-4 bottom-9 z-[9999] min-h-[56px] px-5 rounded-full bg-[#3182F6] active:bg-[#1B64DA] text-white text-[17px] font-bold inline-flex items-center gap-2 transition-transform active:scale-[0.98]"
      >
        <HandHeart className="w-5 h-5" aria-hidden="true" />
        <span>복지 신청 도우미</span>
      </button>
    </div>
  );
}
