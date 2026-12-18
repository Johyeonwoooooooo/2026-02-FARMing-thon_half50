import { ChevronLeft, Volume2 } from 'lucide-react';

export function TopHeader({
  onBack = undefined,
  onReplayTts,
  isSpeaking = false,
  title = '',
  showReplay = true,
  className = '',
}) {
  return (
    <header className={`flex min-h-[48px] w-full items-center gap-2 ${className}`}>
      {onBack ? (
        <button
          type="button"
          onClick={onBack}
          aria-label="뒤로 가기"
          className="btn-press-calm -ml-3 flex min-w-[44px] min-h-[44px] shrink-0 items-center justify-center rounded-full text-[#191F28] active:bg-[#F2F4F6]"
        >
          <ChevronLeft className="h-7 w-7" strokeWidth={2.2} aria-hidden="true" />
        </button>
      ) : (
        <span className="min-h-[44px] min-w-[44px] shrink-0" aria-hidden="true" />
      )}

      {title ? (
        <h1 className="min-w-0 flex-1 truncate text-left text-[18px] font-bold text-[#191F28]">
          {title}
        </h1>
      ) : (
        <span className="flex-1" aria-hidden="true" />
      )}

      {showReplay && (
        <button
          type="button"
          onClick={onReplayTts}
          aria-label="안내 음성 다시 듣기"
          aria-pressed={isSpeaking}
          className={`btn-press-calm inline-flex min-h-[44px] shrink-0 items-center gap-1.5 px-3.5 py-2 rounded-full text-[15px] font-semibold ${
            isSpeaking
              ? 'bg-[#E8F3FF] text-[#1B64DA]'
              : 'bg-[#F2F4F6] text-[#191F28] active:bg-[#E8F3FF]'
          }`}
        >
          <Volume2
            className={`h-[18px] w-[18px] ${isSpeaking ? 'animate-pulse' : ''}`}
            aria-hidden="true"
          />
          <span>다시 듣기</span>
        </button>
      )}
    </header>
  );
}
