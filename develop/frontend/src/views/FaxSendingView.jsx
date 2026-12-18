import DocumentPreview from './DocumentPreview.jsx';
import { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  Printer,
  ShieldCheck,
  X,
} from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  InfoCard,
  BottomCTA,
  CaregiverGuideBanner,
} from '../components/ui/index.js';
import {
  downloadApplicationDocument,
  printApplicationDocument,
  createFallbackApplicationDocument,
} from '../services/welfareApi.js';

const faxSteps = [
  '신청서 PDF 확인',
  '서명 · 동의 확인',
  '수신 기관 팩스 회선 연결',
  '페이지 전송 진행',
];

const progressByStep = [15, 40, 65, 82, 100];

export default function FaxSendingView({
  senior,
  benefit,
  applicationDoc,
  onFaxComplete,
  onBack,
  onReplayTts,
  isSpeaking = false,
  faxSubState = 'ready',
  faxProgress = { activeStepIndex: 0, completedSteps: 0, pageSent: 0 },
  onStartFax,
  onChangeFaxSubState,
}) {
  const activeDoc = applicationDoc || createFallbackApplicationDocument({ senior, benefit });

  const [simulateBusy, setSimulateBusy] = useState(false);
  const [previewModalPage, setPreviewModalPage] = useState(null);

  const activeStepIndex = faxProgress?.activeStepIndex || 0;
  const completedSteps = faxProgress?.completedSteps || 0;
  const pageSent = faxProgress?.pageSent || 0;

  const progressPercent =
    faxSubState !== 'sending'
      ? 0
      : completedSteps >= 4
        ? 100
        : activeStepIndex === 3 && pageSent >= 2
          ? 94
          : progressByStep[Math.min(completedSteps, 4)];

  const signatureImage = activeDoc?.signatureDataUrl || null;
  const auditHashShort = (activeDoc?.auditHash || '').slice(0, 12);
  const consentTime = activeDoc?.voiceConsentAt || activeDoc?.consentAt || '2024-01-01 10:00';

  return (
    <div className="min-h-screen bg-[#FFFFFF]">
      {faxSubState === 'ready' && (
        <PageContainer key="7-ready" className="pb-36">
          <TopHeader
            onBack={onBack}
            onReplayTts={onReplayTts}
            isSpeaking={isSpeaking}
            title="문서 확인 · 모의 팩스"
          />

          <CaregiverGuideBanner
            className="mt-4"
            message="서류가 완성되었어요. 내용을 확인한 뒤 모의 팩스 전송을 진행해 주세요."
          />

          <div className="mt-4 grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => setPreviewModalPage(1)}
              className="bg-[#F2F4F6] rounded-[20px] p-4 text-left border border-[#191F28]/5 active:bg-[#E8F3FF] btn-press-calm anim-stagger"
              style={{ '--stagger-index': 0 }}
            >
              <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[13px] font-bold">
                {activeDoc?.pageCount ?? 2}매 신청서 (서명 포함)
              </span>
              <p className="mt-3 text-[18px] font-bold text-[#191F28] leading-snug">
                {activeDoc?.applicantName || senior?.name || '-'}
              </p>
              <p className="mt-1 text-[16px] text-[#4E5968] leading-snug">
                {activeDoc?.benefitTitle || benefit?.title || '-'}
              </p>
              <div className="mt-3 h-[64px] rounded-[14px] bg-[#FFFFFF] border border-[#191F28]/5 flex items-center justify-center overflow-hidden">
                {signatureImage ? (
                  <img
                    src={signatureImage}
                    alt="자필 서명"
                    className="max-h-[56px] max-w-full object-contain"
                  />
                ) : (
                  <span className="text-[15px] text-[#8B95A1]">자필 서명 포함</span>
                )}
              </div>
              <p className="mt-3 text-[15px] font-bold text-[#3182F6]">탭해서 크게 보기</p>
            </button>

            <div className="bg-[#F2F4F6] rounded-[20px] p-4 text-left anim-stagger">
              <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[13px] font-bold">
                신분증 확인 정보
              </span>
              <p className="mt-3 text-[18px] font-bold text-[#191F28] leading-snug">
                {activeDoc?.documentType || '주민등록증'}
              </p>
              <p className="mt-1 text-[16px] text-[#4E5968] leading-snug">
                {activeDoc?.applicantName || senior?.name || '-'}
              </p>
              <p className="mt-1 text-[16px] font-bold text-[#191F28]">
                {activeDoc?.maskedRrn || '-'}
              </p>
              <p className="mt-3 inline-flex items-center gap-1.5 text-[15px] font-bold text-[#00C471]">
                <ShieldCheck size={16} /> 개인정보 뒷자리 보호
              </p>
            </div>
          </div>

          <InfoCard
            title="팩스 수신 정보"
            className="mt-4 anim-stagger"
            style={{ '--stagger-index': 2 }}
          >
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-3">
                <span className="text-[17px] font-bold text-[#4E5968]">수신 기관명</span>
                <span className="text-[18px] font-bold text-[#191F28] text-right">
                  {activeDoc?.recipientOrg || '주민센터'}
                </span>
              </div>
              <div className="flex items-start justify-between gap-3">
                <span className="text-[17px] font-bold text-[#4E5968]">팩스 번호</span>
                <span className="flex items-center gap-2">
                  <span className="text-[18px] font-bold text-[#191F28]">02-000-0000</span>
                  <span className="bg-[#E8F3FF] text-[#1B64DA] text-[12px] font-bold px-2 py-0.5 rounded-full">
                    시뮬레이션
                  </span>
                </span>
              </div>
              <div className="flex items-start justify-between gap-3">
                <span className="text-[17px] font-bold text-[#4E5968]">총 매수</span>
                <span className="text-[18px] font-bold text-[#191F28]">
                  {activeDoc?.pageCount ?? 2}매
                </span>
              </div>
              <div className="flex items-start justify-between gap-3">
                <span className="text-[17px] font-bold text-[#4E5968]">문서 해시</span>
                <span className="text-[16px] font-bold text-[#8B95A1] text-right break-all">
                  {auditHashShort || '-'}
                </span>
              </div>
            </div>
          </InfoCard>

          <label className="mt-4 flex items-center gap-2.5 px-1 cursor-pointer">
            <input
              type="checkbox"
              checked={simulateBusy}
              onChange={(e) => setSimulateBusy(e.target.checked)}
              className="w-6 h-6 accent-[#3182F6]"
            />
            <span className="text-[17px] font-bold text-[#4E5968]">통화 중 실패 · 시뮬레이션</span>
          </label>

          <BottomCTA label="모의 팩스 전송" onClick={() => onStartFax?.(simulateBusy)} />
        </PageContainer>
      )}

      {faxSubState === 'sending' && (
        <PageContainer key="7-sending" centered className="pt-[54px]">
          <TopHeader onReplayTts={onReplayTts} isSpeaking={isSpeaking} showReplay={true} />

          <span className="mt-4 inline-flex items-center px-3 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[13px] font-bold">
            모의 송신(시뮬레이션)
          </span>

          <div className="mt-8 w-[132px] h-[132px] rounded-[36px] bg-[#E8F3FF] flex items-center justify-center">
            <div className="fax-doc-fly">
              <svg
                width="64"
                height="64"
                viewBox="0 0 24 24"
                fill="none"
                stroke="#3182F6"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <polyline points="14 2 14 8 20 8" />
                <line x1="9" y1="13" x2="15" y2="13" />
                <line x1="9" y1="17" x2="13" y2="17" />
              </svg>
            </div>
          </div>

          <h2 className="mt-5 text-[26px] font-bold leading-[1.35] text-[#191F28]">
            모의 팩스 전송 중이에요
          </h2>

          <div className="mt-5 w-full h-3 rounded-full bg-[#F2F4F6] overflow-hidden">
            <div
              className="h-full rounded-full bg-[#3182F6] progress-fill-calm"
              style={{ width: `${progressPercent}%` }}
            />
          </div>

          <InfoCard className="mt-5 w-full text-left anim-stagger" style={{ '--stagger-index': 1 }}>
            <ul className="space-y-4">
              {faxSteps.map((stepLabel, index) => {
                const isDone = index < completedSteps;
                const isActive = index === activeStepIndex && index >= completedSteps;
                const label =
                  index === 3
                    ? `페이지 전송 (${Math.max(1, pageSent)}/${activeDoc?.pageCount ?? 2}매)`
                    : stepLabel;
                return (
                  <li key={stepLabel} className="flex items-center gap-3">
                    {isDone ? (
                      <CheckCircle2 size={24} className="text-[#00C471] shrink-0" />
                    ) : isActive ? (
                      <Loader2 size={24} className="text-[#3182F6] animate-spin shrink-0" />
                    ) : (
                      <span className="w-[24px] h-[24px] flex items-center justify-center shrink-0">
                        <span className="w-2.5 h-2.5 rounded-full bg-[#8B95A1]/50" />
                      </span>
                    )}
                    <span
                      className={
                        isDone || isActive
                          ? 'text-[18px] font-bold text-[#191F28] leading-snug'
                          : 'text-[18px] font-medium text-[#8B95A1] leading-snug'
                      }
                    >
                      {label}
                    </span>
                  </li>
                );
              })}
            </ul>
          </InfoCard>
        </PageContainer>
      )}

      {faxSubState === 'failed' && (
        <PageContainer key="7-failed" centered className="pt-[54px] pb-44">
          <TopHeader
            onBack={() => onChangeFaxSubState?.('ready')}
            onReplayTts={onReplayTts}
            isSpeaking={isSpeaking}
          />

          <div className="mt-8 w-[76px] h-[76px] rounded-full bg-[#F04452]/15 text-[#F04452] flex items-center justify-center anim-icon-pop">
            <AlertCircle size={40} />
          </div>

          <h2 className="mt-5 text-[26px] font-bold leading-[1.35] text-[#191F28]">
            모의 팩스 전송 실패
          </h2>

          <InfoCard
            title="서류는 안전하게 임시 보관 중이에요"
            summary="주민센터 팩스 회선이 잠시 혼잡합니다. 잠시 후 다시 보내시거나, 완성된 서류를 내려받아 직접 제출하실 수 있어요."
            className="mt-6 w-full text-left anim-stagger"
            style={{ '--stagger-index': 1 }}
          />

          <BottomCTA
            label="다시 보내기"
            onClick={() => {
              setSimulateBusy(false);
              onStartFax?.(false);
            }}
            secondarySlot={
              <button
                type="button"
                onClick={() => setPreviewModalPage(1)}
                className="w-full min-h-[54px] rounded-[16px] bg-[#F2F4F6] active:bg-[#E8F3FF] text-[#191F28] text-[17px] font-bold flex items-center justify-center gap-2 btn-press-calm"
              >
                <Download size={18} />
                완성된 서류 내려받기
              </button>
            }
          />
        </PageContainer>
      )}

      {previewModalPage !== null && (
        <DocumentPreview activeDoc={activeDoc} onClose={() => setPreviewModalPage(null)} />
      )}
    </div>
  );
}
