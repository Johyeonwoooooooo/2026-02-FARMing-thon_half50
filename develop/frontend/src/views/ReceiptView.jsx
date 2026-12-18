import { useState } from 'react';
import {
  BellRing,
  CheckCircle2,
  ShieldCheck,
  FileText,
  Printer,
  Download,
  X,
} from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  InfoCard,
  BottomCTA,
} from '../components/ui/index.js';
import {
  createFallbackApplicationDocument,
  downloadApplicationDocument,
  printApplicationDocument,
} from '../services/welfareApi.js';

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
  const [activeDocPage, setActiveDocPage] = useState(1);

  const activeReceipt = receipt || {};
  const activeDoc =
    applicationDoc || createFallbackApplicationDocument({ senior, benefit });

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
      value: formatKoreanDateTime(
        activeReceipt.transmittedAt || activeReceipt.sentAt,
      ),
    },
    {
      label: '팩스 전송 번호',
      value: activeReceipt.faxJobId || activeReceipt.receiptId || '-',
    },
    {
      label: '수신 번호',
      value: `${
        activeReceipt.recipientFaxNumber ||
        activeReceipt.faxNumber ||
        '02-000-0000'
      } · 시뮬레이션`,
    },
    {
      label: '전송 매수',
      value: `${activeReceipt.pageCount || 2}매`,
    },
    {
      label: '감사 해시',
      value: (activeReceipt.auditHash || activeDoc.auditHash || '-').slice(
        0,
        12,
      ),
    },
  ];

  const guardianName =
    activeReceipt.guardianName || senior?.guardianName || '보호자';

  const auditHash = activeReceipt.auditHash || activeDoc.auditHash || '-';
  const signatureImage =
    activeDoc.signatureImage ||
    activeDoc.signatureDataUrl ||
    activeDoc.signature ||
    null;
  const maskedIdImage =
    activeDoc.maskedIdImage ||
    activeDoc.idCardMaskedImage ||
    activeDoc.idCardImage ||
    activeDoc.maskedIdCardImage ||
    null;

  const documentRows = [
    {
      label: '신청 혜택',
      value: activeDoc.benefitTitle || benefit?.title || '-',
    },
    {
      label: '신청인',
      value: activeDoc.applicantName || activeDoc.seniorName || senior?.name || '-',
    },
    {
      label: '주민등록번호',
      value: activeDoc.maskedRrn || senior?.maskedRrn || '-',
    },
    {
      label: '수신 기관',
      value:
        activeDoc.recipientOrg ||
        activeDoc.destinationAgency ||
        benefit?.agencyName ||
        senior?.communityCenter ||
        '-',
    },
    {
      label: '음성 동의 일시',
      value: formatKoreanDateTime(
        activeDoc.voiceConsentAt ||
          activeDoc.createdAt ||
          activeReceipt.transmittedAt ||
          activeReceipt.sentAt,
      ),
    },
  ];

  const closeDocModal = () => {
    setIsDocModalOpen(false);
    setActiveDocPage(1);
  };

  return (
    <PageContainer centered className="pt-[54px] pb-44">
      <TopHeader
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        showReplay={true}
      />

      <div className="anim-icon-pop mt-6 w-[76px] h-[76px] rounded-full bg-[#00C471]/15 text-[#00C471] flex items-center justify-center">
        <CheckCircle2 size={42} aria-hidden="true" />
      </div>

      <h1 className="mt-5 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
        팩스 신청이 완료되었어요
      </h1>

      <InfoCard
        title="팩스 접수 영수증"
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
        <div
          className="anim-stagger flex items-center gap-2.5 rounded-[16px] bg-[#00C471]/10 px-4 py-3.5"
          style={{ '--stagger-index': 1 }}
        >
          <BellRing
            size={20}
            className="shrink-0 text-[#00C471]"
            aria-hidden="true"
          />
          <p className="text-left text-[16px] font-semibold leading-[1.45] text-[#191F28]">
            보호자({guardianName} 님)에게 완료 알림 발송됨
          </p>
        </div>

        <div
          className="anim-stagger flex items-center gap-2.5 rounded-[16px] bg-[#E8F3FF] px-4 py-3.5"
          style={{ '--stagger-index': 2 }}
        >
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

      <BottomCTA
        label="목록으로 돌아가기"
        onClick={onReturnToList}
        secondarySlot={
          <button
            type="button"
            onClick={() => {
              setActiveDocPage(1);
              setIsDocModalOpen(true);
            }}
            className="btn-press-calm min-h-[54px] w-full rounded-[16px] bg-[#E8F3FF] active:bg-[#3182F6]/20 text-[#1B64DA] text-[17px] font-bold flex items-center justify-center gap-2"
          >
            <FileText size={20} aria-hidden="true" />
            발송된 서류 보기 / 저장
          </button>
        }
      />

      {isDocModalOpen && (
        <div className="anim-backdrop fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="anim-sheet-up w-full max-w-[520px] max-h-[85%] flex flex-col overflow-hidden rounded-[24px] bg-white">
            <div className="flex items-center justify-between gap-3 px-5 pt-5 pb-3">
              <h2 className="text-left text-[20px] font-bold leading-[1.4] text-[#191F28]">
                발송된 서류
              </h2>
              <button
                type="button"
                onClick={closeDocModal}
                aria-label="닫기"
                className="btn-press-calm shrink-0 w-9 h-9 rounded-full bg-[#F2F4F6] text-[#4E5968] flex items-center justify-center active:bg-[#191F28]/10"
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>

            <div className="px-5 pb-3 flex items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveDocPage(1)}
                className={`btn-press-calm flex-1 min-h-[44px] rounded-[14px] text-[15px] font-bold ${
                  activeDocPage === 1
                    ? 'bg-[#3182F6] text-white'
                    : 'bg-[#F2F4F6] text-[#4E5968]'
                }`}
              >
                1매 신청서
              </button>
              <button
                type="button"
                onClick={() => setActiveDocPage(2)}
                className={`btn-press-calm flex-1 min-h-[44px] rounded-[14px] text-[15px] font-bold ${
                  activeDocPage === 2
                    ? 'bg-[#3182F6] text-white'
                    : 'bg-[#F2F4F6] text-[#4E5968]'
                }`}
              >
                2매 신분증 사본
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 pb-4">
              <div className="w-full aspect-[210/297] rounded-[16px] border border-[#191F28]/10 bg-white p-4 flex flex-col">
                {activeDocPage === 1 ? (
                  <div className="flex-1 flex flex-col">
                    <p className="text-left text-[12px] font-semibold text-[#8B95A1]">
                      별지 제1호 서식
                    </p>
                    <h3 className="mt-1 text-left text-[19px] font-bold leading-[1.4] text-[#191F28]">
                      {activeDoc.documentTitle || '복지 신청서'}
                    </h3>

                    <div className="mt-3 w-full">
                      {documentRows.map((row) => (
                        <div
                          key={row.label}
                          className="flex items-start justify-between gap-3 py-2 border-b border-[#191F28]/10 last:border-b-0"
                        >
                          <span className="shrink-0 text-[13px] font-medium text-[#8B95A1]">
                            {row.label}
                          </span>
                          <span className="text-right text-[13px] font-semibold leading-[1.45] text-[#191F28]">
                            {row.value}
                          </span>
                        </div>
                      ))}
                    </div>

                    <div className="mt-4 w-full rounded-[12px] border border-[#191F28]/10 bg-[#F9FAFB] px-3 py-3">
                      <p className="text-left text-[12px] font-medium text-[#8B95A1]">
                        신청인 서명
                      </p>
                      <div className="mt-2 flex h-[64px] items-center justify-center rounded-[10px] bg-white border border-[#191F28]/10">
                        {signatureImage ? (
                          <img
                            src={signatureImage}
                            alt="신청인 서명"
                            className="max-h-[56px] object-contain"
                          />
                        ) : (
                          <span className="text-[13px] font-medium text-[#8B95A1]">
                            서명 이미지
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="mt-auto pt-4 w-full">
                      <p className="text-left text-[11px] font-medium leading-[1.5] text-[#8B95A1] break-all">
                        감사 해시 {auditHash}
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="flex-1 flex flex-col">
                    <p className="text-left text-[12px] font-semibold text-[#8B95A1]">
                      별지 제2호 서식
                    </p>
                    <h3 className="mt-1 text-left text-[19px] font-bold leading-[1.4] text-[#191F28]">
                      마스킹 신분증 사본
                    </h3>

                    <div className="mt-3 flex-1 rounded-[12px] border border-[#191F28]/10 bg-[#F2F4F6] p-4 flex flex-col justify-center">
                      {maskedIdImage ? (
                        <img
                          src={maskedIdImage}
                          alt="마스킹 신분증 사본"
                          className="max-h-full w-auto max-w-full rounded-[10px] object-contain mx-auto"
                        />
                      ) : (
                        <div className="w-full text-left space-y-2.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[15px] font-bold text-[#191F28]">
                              {activeDoc.documentType || '주민등록증'}
                            </span>
                            <span className="rounded-full bg-[#E8F3FF] px-2.5 py-0.5 text-[12px] font-bold text-[#1B64DA]">
                              마스킹 완료
                            </span>
                          </div>
                          <div className="flex items-center justify-between gap-2 pt-1 border-t border-[#191F28]/10">
                            <span className="text-[13px] font-medium text-[#8B95A1]">성명</span>
                            <span className="text-[14px] font-bold text-[#191F28]">
                              {activeDoc.applicantName || senior?.name || '-'}
                            </span>
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[13px] font-medium text-[#8B95A1]">주민등록번호</span>
                            <span className="text-[14px] font-bold text-[#191F28]">
                              {activeDoc.maskedRrn || senior?.maskedRrn || '-'}
                            </span>
                          </div>
                          <div className="flex items-start justify-between gap-2">
                            <span className="shrink-0 text-[13px] font-medium text-[#8B95A1]">주소</span>
                            <span className="text-right text-[13px] font-semibold text-[#191F28]">
                              {activeDoc.address || senior?.address || '-'}
                            </span>
                          </div>
                        </div>
                      )}
                    </div>

                    <p className="mt-3 text-left text-[12px] font-medium leading-[1.5] text-[#8B95A1]">
                      주민등록번호 뒷자리 등 민감 정보는 마스킹 처리되어
                      전송됩니다.
                    </p>
                  </div>
                )}
              </div>

              <p className="mt-3 text-left text-[12px] font-medium leading-[1.5] text-[#8B95A1]">
                실제 발송 문서와 동일한 내용이며, 인쇄하거나 파일로 저장할 수
                있어요.
              </p>
            </div>

            <div className="border-t border-[#191F28]/10 px-5 py-4 flex flex-col gap-2.5">
              <button
                type="button"
                onClick={() => printApplicationDocument(activeDoc)}
                className="btn-press-calm min-h-[54px] w-full rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-white text-[17px] font-bold flex items-center justify-center gap-2"
              >
                <Printer size={20} aria-hidden="true" />
                인쇄하기
              </button>

              <button
                type="button"
                onClick={() => downloadApplicationDocument(activeDoc)}
                className="btn-press-calm min-h-[54px] w-full rounded-[16px] bg-[#E8F3FF] active:bg-[#3182F6]/20 text-[#1B64DA] text-[17px] font-bold flex items-center justify-center gap-2"
              >
                <Download size={20} aria-hidden="true" />
                서류 저장
              </button>

              <button
                type="button"
                onClick={closeDocModal}
                className="btn-press-calm min-h-[54px] w-full rounded-[16px] bg-[#F2F4F6] active:bg-[#191F28]/10 text-[#4E5968] text-[17px] font-bold flex items-center justify-center"
              >
                닫기
              </button>
            </div>
          </div>
        </div>
      )}
    </PageContainer>
  );
}
