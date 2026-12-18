const frameStatusClasses = {
  idle: 'border-2 border-white/80',
  ready: 'border-2 border-[#3182F6] ring-4 ring-[#3182F6]/30',
  success: 'border-2 border-[#00C471]',
  error: 'border-2 border-[#F04452]',
};

const defaultStatusMessages = {
  idle: '신분증을 사각형 안에 맞춰 주세요',
  ready: '신분증이 감지됐어요. 잠시만 기다려 주세요',
  success: '신분증 인식이 완료됐어요',
  error: '신분증을 다시 인식해 주세요',
};

export function IdScanFrame({
  status = 'idle',
  statusMessage = '',
  children = null,
  className = '',
}) {
  const currentStatus = frameStatusClasses[status] ? status : 'idle';

  return (
    <div
      className={`relative w-full h-full flex flex-col items-center justify-center bg-black/55 px-6 ${className}`}
    >
      <div
        className={`w-full aspect-[1.586/1] rounded-[16px] bg-transparent transition-all flex items-center justify-center ${frameStatusClasses[currentStatus]}`}
      >
        {children}
      </div>
      <div
        role="status"
        aria-live="polite"
        className="mt-5 bg-black/70 text-white text-[16px] font-semibold px-4 py-2 rounded-full text-center"
      >
        {statusMessage || defaultStatusMessages[currentStatus]}
      </div>
    </div>
  );
}
