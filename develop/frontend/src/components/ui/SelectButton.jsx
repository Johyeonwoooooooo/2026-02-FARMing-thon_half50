export function SelectButton({
  selected = false,
  onClick,
  children,
  badge = null,
  disabled = false,
  className = '',
  style = undefined,
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-pressed={selected}
      style={style}
      className={`btn-press-calm min-h-[64px] w-full rounded-[16px] px-5 py-4 text-left text-[19px] font-bold flex items-center justify-between gap-3 ${
        selected
          ? 'bg-[#E8F3FF] text-[#1B64DA] ring-2 ring-[#3182F6]'
          : 'bg-[#F2F4F6] text-[#191F28] active:bg-[#E8F3FF]'
      } disabled:cursor-not-allowed disabled:opacity-40 ${className}`}
    >
      <span className="min-w-0 flex-1">{children}</span>
      {badge != null && <span className="shrink-0">{badge}</span>}
    </button>
  );
}
