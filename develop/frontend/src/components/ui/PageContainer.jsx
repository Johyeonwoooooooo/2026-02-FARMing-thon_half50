export function PageContainer({
  children,
  centered = false,
  className = '',
  style = undefined,
}) {
  return (
    <div
      style={style}
      className={`anim-page-enter max-w-[430px] mx-auto min-h-full bg-white px-6 pb-32 ${
        centered
          ? 'flex flex-col items-center text-center pt-10'
          : 'pt-[54px]'
      } ${className}`}
    >
      {children}
    </div>
  );
}
