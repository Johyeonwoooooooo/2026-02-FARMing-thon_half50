import { Volume2 } from 'lucide-react';

export function CaregiverGuideBanner({
  message,
  children = null,
  icon = null,
  className = '',
  style = undefined,
}) {
  return (
    <div
      role="note"
      style={{ '--stagger-index': 0, ...style }}
      className={`anim-stagger bg-[#E8F3FF] border border-[#3182F6]/20 rounded-[16px] p-4 flex items-center gap-3 text-[#1B64DA] text-[17px] font-bold leading-[1.45] ${className}`}
    >
      <span className="shrink-0" aria-hidden="true">
        {icon ?? (
          <Volume2 className="h-6 w-6 shrink-0" strokeWidth={2.2} />
        )}
      </span>
      <div className="min-w-0 flex-1">{children ?? message}</div>
    </div>
  );
}
