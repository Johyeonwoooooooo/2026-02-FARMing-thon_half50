export function InfoCard({ title = '', summary = '', children = null, className = '', style = undefined }) {
  return (
    <div style={style} className={`bg-[#F2F4F6] rounded-[20px] p-5 ${className}`}>
      {title && (
        <h2 className="text-[20px] font-bold text-[#191F28]">{title}</h2>
      )}
      {summary && (
        <p
          className={`${
            title ? 'mt-2' : ''
          } text-[18px] font-medium leading-[1.5] text-[#4E5968]`}
        >
          {summary}
        </p>
      )}
      {children != null && (
        <div className={title || summary ? 'mt-4' : ''}>{children}</div>
      )}
    </div>
  );
}
