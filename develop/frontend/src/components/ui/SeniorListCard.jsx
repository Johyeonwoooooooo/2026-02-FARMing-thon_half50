import { ChevronRight } from 'lucide-react';

export function SeniorListCard({
  name,
  careGrade,
  age,
  benefitCount = 0,
  onClick,
  className = '',
  style,
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      style={style}
      className={`btn-press-calm bg-[#F2F4F6] active:bg-[#E8F3FF] rounded-[20px] p-5 flex items-center justify-between w-full text-left ${className}`}
    >
      <span className="min-w-0">
        <span className="block text-[20px] font-bold text-[#191F28]">
          {name}
        </span>
        <span className="mt-1 block text-[15px] font-medium text-[#4E5968]">
          {careGrade} · {age}세
        </span>
      </span>
      <span className="ml-3 text-[#3182F6] text-[16px] font-bold inline-flex items-center gap-1 shrink-0">
        <span>혜택 {benefitCount}건</span>
        <ChevronRight className="h-5 w-5" aria-hidden="true" />
      </span>
    </button>
  );
}
