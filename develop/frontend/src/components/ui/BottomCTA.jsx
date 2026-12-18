import { Loader2 } from 'lucide-react';

export function BottomCTA({
  label,
  onClick,
  disabled = false,
  loading = false,
  secondarySlot = null,
  className = '',
}) {
  return (
    <div
      className={`fixed bottom-0 left-0 right-0 z-40 max-w-[430px] mx-auto px-6 pt-5 pb-8 bg-gradient-to-t from-white via-white to-transparent ${className}`}
    >
      {secondarySlot != null && <div className="mb-3">{secondarySlot}</div>}
      <button
        type="button"
        onClick={onClick}
        disabled={disabled || loading}
        aria-busy={loading}
        className="btn-press-calm w-full h-[60px] rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] disabled:opacity-40 text-white text-[19px] font-bold flex items-center justify-center gap-2"
      >
        {loading && (
          <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />
        )}
        <span>{label}</span>
      </button>
    </div>
  );
}
