export function OntologyBadge({ children, label, className = '' }) {
  return (
    <span
      className={`inline-flex items-center px-3 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[14px] font-bold ${className}`}
    >
      {children ?? label}
    </span>
  );
}
