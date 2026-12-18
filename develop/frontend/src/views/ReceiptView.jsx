import DocumentPreview from './DocumentPreview.jsx';
import { useState } from 'react';
import { BellRing, CheckCircle2, ShieldCheck, FileText } from 'lucide-react';
import { PageContainer, TopHeader, InfoCard, BottomCTA } from '../components/ui/index.js';
import { createFallbackApplicationDocument } from '../services/welfareApi.js';
import { buildScenarioCopy } from '../utils/scenarioHelper.js';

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
  applicationDoc,
  onReturnToList,
  onReplayTts,
  isSpeaking = false,
}) {
  const [isDocModalOpen, setIsDocModalOpen] = useState(false);

  const activeReceipt = receipt || {};
  const activeDoc = applicationDoc || createFallbackApplicationDocument({ senior, benefit });
  const scenario = buildScenarioCopy({
    seniorName: activeReceipt.seniorName || senior?.name,
    benefit,
  });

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
        activeReceipt.recipientOrg ||
        activeReceipt.destinationAgency ||
        benefit?.agencyName ||
        senior?.communityCenter ||
        '-',
    },
    {
      label: '발송 완료 시각',
      value: formatKoreanDateTime(activeReceipt.transmittedAt || activeReceipt.sentAt),
    },
    {
      label: '팩스 전송 번호',
      value: activeReceipt.faxJobId || activeReceipt.receiptId || '-',
    },
    {
      label: '수신 번호',
      value: `${
        activeReceipt.recipientFaxNumber || activeReceipt.faxNumber || '02-000-0000'
      } · 시뮬레이션`,
    },
    {
      label: '전송 매수',
      value: `${activeReceipt.pageCount || 2}매`,
    },
    {
      label: '감사 해시',
      value: (activeReceipt.auditHash || activeDoc.auditHash || '-').slice(0, 12),
    },
  ];

  const guardianName = activeReceipt.guardianName || senior?.guardianName || '보호자';

  const closeDocModal = () => {
    setIsDocModalOpen(false);
  };

  return (
    <PageContainer centered className="pt-[54px] pb-44">
      <TopHeader onReplayTts={onReplayTts} isSpeaking={isSpeaking} showReplay={true} />
      <div className="anim-icon-pop mt-6 w-[76px] h-[76px] rounded-full bg-[#00C471]/15 text-[#00C471] flex items-center justify-center">
        <CheckCircle2 size={42} aria-hidden="true" />
      </div>
      <p className="mt-4 inline-flex items-center rounded-full bg-[#00C471]/12 px-3.5 py-1.5 text-[14px] font-bold text-[#00C471]">
        {scenario.complete.screenSub}
      </p>
      <h1 className="mt-3 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
        {scenario.complete.screenPrompt}
      </h1>
      <InfoCard
        title="모의 팩스 전송 내역"
        className="mt-6 w-full text-left anim-stagger"
        style={{ '--stagger-index': 0 }}
      >
        <div className="mt-1 w-full">
          {receiptRows.map((row, rowIndex) => (
            <div
              key={row.label}
              className="anim-stagger flex items-start justify-between gap-3 py-2.5 border-b border-[#191F28]/10 last:border-b-0"
              style={{ '--stagger-index': Math.min(rowIndex, 3) }}
            >
              <span className="shrink-0 text-[16px] font-medium text-[#8B95A1]">{row.label}</span>
              <span className="text-right text-[17px] font-semibold leading-[1.45] text-[#191F28]">
                {row.value}
              </span>
            </div>
          ))}
        </div>
      </InfoCard>
      <div className="mt-4 w-full flex flex-col gap-2.5">
        <div
          className="anim-stagger flex items-center gap-2.5 rounded-[16px] bg-[#00C471]/10 px-4 py-3.5"
          style={{ '--stagger-index': 1 }}
        >
          <BellRing size={20} className="shrink-0 text-[#00C471]" aria-hidden="true" />
          <p className="text-left text-[16px] font-semibold leading-[1.45] text-[#191F28]">
            보호자({guardianName} 님)에게 모의 문자 전송
          </p>
        </div>

        <div
          className="anim-stagger flex items-center gap-2.5 rounded-[16px] bg-[#E8F3FF] px-4 py-3.5"
          style={{ '--stagger-index': 2 }}
        >
          <ShieldCheck size={20} className="shrink-0 text-[#3182F6]" aria-hidden="true" />
          <p className="text-left text-[16px] font-semibold leading-[1.45] text-[#191F28]">
            실제 팩스와 문자는 전송되지 않았어요
          </p>
        </div>
      </div>
      <BottomCTA
        label="목록으로 돌아가기"
        onClick={onReturnToList}
        secondarySlot={
          <button
            type="button"
            onClick={() => {
              setIsDocModalOpen(true);
            }}
            className="btn-press-calm min-h-[54px] w-full rounded-[16px] bg-[#E8F3FF] active:bg-[#3182F6]/20 text-[#1B64DA] text-[17px] font-bold flex items-center justify-center gap-2"
          >
            <FileText size={20} aria-hidden="true" />
            신청서 PDF 보기
          </button>
        }
      />
      {isDocModalOpen && <DocumentPreview activeDoc={activeDoc} onClose={closeDocModal} />}{' '}
    </PageContainer>
  );
}
