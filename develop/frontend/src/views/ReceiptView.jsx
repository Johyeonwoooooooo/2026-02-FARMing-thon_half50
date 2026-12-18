import { BellRing, CheckCircle2, ShieldCheck } from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  InfoCard,
  BottomCTA,
} from '../components/ui/index.js';

function formatKoreanDateTime(value) {
  const date = value ? new Date(value) : new Date();
  if (Number.isNaN(date.getTime())) return '-';

  return new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export default function ReceiptView({
  senior,
  benefit,
  receipt,
  onReturnToList,
  onReplayTts,
  isSpeaking = false,
}) {
  const activeReceipt = receipt || {};

  const receiptRows = [
    {
      label: '신청 혜택',
      value: activeReceipt.benefitTitle || benefit?.title || '-',
    },
    {
      label: '신청인',
      value: activeReceipt.seniorName || senior?.name || '-',
    },
    {
      label: '수신 기관명',
      value:
        activeReceipt.destinationAgency ||
        benefit?.agencyName ||
        senior?.communityCenter ||
        '-',
    },
    {
      label: '발송 완료 시각',
      value: formatKoreanDateTime(activeReceipt.sentAt),
    },
    {
      label: '접수 번호',
      value: activeReceipt.receiptId || '-',
    },
  ];

  const guardianName =
    activeReceipt.guardianName || senior?.guardianName || '보호자';

  return (
    <PageContainer centered className="pt-[54px]">
      <TopHeader
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        showReplay={true}
      />

      <div className="mt-6 w-[76px] h-[76px] rounded-full bg-[#00C471]/15 text-[#00C471] flex items-center justify-center">
        <CheckCircle2 size={42} aria-hidden="true" />
      </div>

      <h1 className="mt-5 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
        팩스 신청이 완료되었어요
      </h1>

      <InfoCard title="팩스 접수 영수증" className="mt-6 w-full text-left">
        <div className="mt-1 w-full">
          {receiptRows.map((row) => (
            <div
              key={row.label}
              className="flex items-start justify-between gap-3 py-2.5 border-b border-[#191F28]/10 last:border-b-0"
            >
              <span className="shrink-0 text-[16px] font-medium text-[#8B95A1]">
                {row.label}
              </span>
              <span className="text-right text-[17px] font-semibold leading-[1.45] text-[#191F28]">
                {row.value}
              </span>
            </div>
          ))}
        </div>
      </InfoCard>

      <div className="mt-4 w-full flex flex-col gap-2.5">
        <div className="flex items-center gap-2.5 rounded-[16px] bg-[#00C471]/10 px-4 py-3.5">
          <BellRing
            size={20}
            className="shrink-0 text-[#00C471]"
            aria-hidden="true"
          />
          <p className="text-left text-[16px] font-semibold leading-[1.45] text-[#191F28]">
            보호자({guardianName} 님)에게 완료 알림 발송됨
          </p>
        </div>

        <div className="flex items-center gap-2.5 rounded-[16px] bg-[#E8F3FF] px-4 py-3.5">
          <ShieldCheck
            size={20}
            className="shrink-0 text-[#3182F6]"
            aria-hidden="true"
          />
          <p className="text-left text-[16px] font-semibold leading-[1.45] text-[#191F28]">
            신분증 임시 파일 즉시 파기 완료
          </p>
        </div>
      </div>

      <BottomCTA label="목록으로 돌아가기" onClick={onReturnToList} />
    </PageContainer>
  );
}
