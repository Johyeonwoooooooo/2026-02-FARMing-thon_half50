import { useEffect, useRef, useState } from 'react';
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
  sendFaxAndNotifyGuardian,
  downloadApplicationDocument,
  printApplicationDocument,
  createFallbackApplicationDocument,
} from '../services/welfareApi.js';

const faxSteps = [
  '신청서(1매) · 마스킹 신분증(1매) PDF 병합',
  '서명 · 음성 동의 감사로그 해시 삽입',
  '수신 기관 팩스 회선 연결',
  '페이지 전송 (1/2매)',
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
}) {
  const activeDoc = applicationDoc || createFallbackApplicationDocument({ senior, benefit });

  const [viewState, setViewState] = useState('ready');
  const [simulateBusy, setSimulateBusy] = useState(false);
  const [activeStepIndex, setActiveStepIndex] = useState(0);
  const [completedSteps, setCompletedSteps] = useState(0);
  const [pageSent, setPageSent] = useState(0);
  const [previewModalPage, setPreviewModalPage] = useState(null);

  const isMountedRef = useRef(true);
  const navTimerRef = useRef(null);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      if (navTimerRef.current) {
        clearTimeout(navTimerRef.current);
        navTimerRef.current = null;
      }
    };
  }, []);

  const startFaxTransmission = async (busyFlag) => {
    setActiveStepIndex(0);
    setCompletedSteps(0);
    setPageSent(0);
    setViewState('sending');

    let result = null;
    try {
      result = await sendFaxAndNotifyGuardian(activeDoc, {
        simulateBusy: busyFlag,
        onProgress: (stepIndex, sentCount) => {
          if (!isMountedRef.current) return;
          setActiveStepIndex(stepIndex);
          setCompletedSteps(stepIndex);
          setPageSent(sentCount || 0);
        },
      });
    } catch (err) {
      result = { success: false };
    }

    if (!isMountedRef.current) return;

    if (result?.success) {
      setCompletedSteps(4);
      setPageSent(2);
      navTimerRef.current = setTimeout(() => {
        if (!isMountedRef.current) return;
        onFaxComplete?.(result);
      }, 600);
    } else {
      setViewState('failed');
    }
  };

  const progressPercent =
    viewState !== 'sending'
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
      {/* ───────────────────── State A : ready ───────────────────── */}
      {viewState === 'ready' && (
        <PageContainer className="pb-36">
          <TopHeader
            onBack={onBack}
            onReplayTts={onReplayTts}
            isSpeaking={isSpeaking}
            title="문서 확인 · 팩스 발송"
          />

          <CaregiverGuideBanner
            className="mt-4"
            message="서류가 완성되었어요. 내용을 확인한 뒤 팩스를 보내주세요."
          />

          <div className="mt-4 grid grid-cols-2 gap-3">
            {/* 썸네일 1 : 신청서 */}
            <button
              type="button"
              onClick={() => setPreviewModalPage(1)}
              className="bg-[#F2F4F6] rounded-[20px] p-4 text-left border border-[#191F28]/5 active:bg-[#E8F3FF]"
            >
              <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[13px] font-bold">
                1/2 신청서 (서명 포함)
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

            {/* 썸네일 2 : 신분증 사본 */}
            <button
              type="button"
              onClick={() => setPreviewModalPage(2)}
              className="bg-[#F2F4F6] rounded-[20px] p-4 text-left border border-[#191F28]/5 active:bg-[#E8F3FF]"
            >
              <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-[#E8F3FF] text-[#1B64DA] text-[13px] font-bold">
                2/2 신분증 사본 (뒷자리 마스킹)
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
              <p className="mt-3 text-[15px] font-bold text-[#3182F6]">탭해서 크게 보기</p>
            </button>
          </div>

          <InfoCard title="팩스 수신 정보" className="mt-4">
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
                <span className="text-[18px] font-bold text-[#191F28]">2매</span>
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
            <span className="text-[17px] font-bold text-[#4E5968]">
              발송 실패(통화 중) 시뮬레이션
            </span>
          </label>

          <BottomCTA
            label="이 서류로 팩스 보내기"
            onClick={() => startFaxTransmission(simulateBusy)}
          />
        </PageContainer>
      )}

      {/* ───────────────────── State B : sending ───────────────────── */}
      {viewState === 'sending' && (
        <PageContainer centered className="pt-[54px]">
          <TopHeader
            onReplayTts={onReplayTts}
            isSpeaking={isSpeaking}
            showReplay={true}
          />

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
            주민센터로 팩스를 보내고 있어요
          </h2>

          <div className="mt-5 w-full h-3 rounded-full bg-[#F2F4F6] overflow-hidden">
            <div
              className="h-full rounded-full bg-[#3182F6] transition-all duration-500"
              style={{ width: `${progressPercent}%` }}
            />
          </div>

          <InfoCard className="mt-5 w-full text-left">
            <ul className="space-y-4">
              {faxSteps.map((stepLabel, index) => {
                const isDone = index < completedSteps;
                const isActive = index === activeStepIndex && index >= completedSteps;
                const label =
                  index === 3
                    ? `페이지 전송 (${Math.max(1, pageSent)}/2매)`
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

      {/* ───────────────────── State C : failed ───────────────────── */}
      {viewState === 'failed' && (
        <PageContainer centered className="pt-[54px] pb-44">
          <TopHeader
            onBack={() => setViewState('ready')}
            onReplayTts={onReplayTts}
            isSpeaking={isSpeaking}
          />

          <div className="mt-8 w-[76px] h-[76px] rounded-full bg-[#F04452]/15 text-[#F04452] flex items-center justify-center">
            <AlertCircle size={40} />
          </div>

          <h2 className="mt-5 text-[26px] font-bold leading-[1.35] text-[#191F28]">
            팩스 회선이 통화 중이에요
          </h2>

          <InfoCard
            title="서류는 안전하게 임시 보관 중이에요"
            summary="주민센터 팩스 회선이 잠시 혼잡합니다. 잠시 후 다시 보내시거나, 완성된 서류를 내려받아 직접 제출하실 수 있어요."
            className="mt-6 w-full text-left"
          />

          <BottomCTA
            label="다시 보내기"
            onClick={() => {
              setSimulateBusy(false);
              startFaxTransmission(false);
            }}
            secondarySlot={
              <button
                type="button"
                onClick={() => downloadApplicationDocument(activeDoc)}
                className="w-full min-h-[54px] rounded-[16px] bg-[#F2F4F6] active:bg-[#E8F3FF] text-[#191F28] text-[17px] font-bold flex items-center justify-center gap-2"
              >
                <Download size={18} />
                완성된 서류 내려받기
              </button>
            }
          />
        </PageContainer>
      )}

      {/* ───────────────────── A4 2-Page Preview Modal ───────────────────── */}
      {previewModalPage !== null && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-[#FFFFFF] rounded-[20px] p-5 max-h-[85%] overflow-y-auto w-full max-w-[520px] text-left">
            <div className="flex items-center justify-between gap-3">
              <h3 className="text-[20px] font-bold text-[#191F28]">
                완성된 서류 원본 (총 2매)
              </h3>
              <button
                type="button"
                onClick={() => setPreviewModalPage(null)}
                className="w-[44px] h-[44px] rounded-full bg-[#F2F4F6] active:bg-[#E8F3FF] flex items-center justify-center text-[#4E5968]"
                aria-label="닫기"
              >
                <X size={22} />
              </button>
            </div>

            <div className="mt-4 flex gap-2">
              <button
                type="button"
                onClick={() => setPreviewModalPage(1)}
                className={
                  previewModalPage === 1
                    ? 'flex-1 min-h-[48px] rounded-[14px] bg-[#E8F3FF] text-[#1B64DA] text-[16px] font-bold'
                    : 'flex-1 min-h-[48px] rounded-[14px] bg-[#F2F4F6] text-[#4E5968] text-[16px] font-bold'
                }
              >
                1매 신청서
              </button>
              <button
                type="button"
                onClick={() => setPreviewModalPage(2)}
                className={
                  previewModalPage === 2
                    ? 'flex-1 min-h-[48px] rounded-[14px] bg-[#E8F3FF] text-[#1B64DA] text-[16px] font-bold'
                    : 'flex-1 min-h-[48px] rounded-[14px] bg-[#F2F4F6] text-[#4E5968] text-[16px] font-bold'
                }
              >
                2매 신분증 사본
              </button>
            </div>

            {previewModalPage === 1 && (
              <div className="mt-4 bg-[#FFFFFF] border border-[#191F28]/10 rounded-[14px] p-5">
                <p className="text-[20px] font-bold text-[#191F28] text-center leading-snug">
                  사회보장급여(복지) 본인 직접 신청서
                </p>

                <div className="mt-4 divide-y divide-[#191F28]/10">
                  <div className="flex items-start justify-between gap-3 py-3">
                    <span className="text-[16px] font-bold text-[#4E5968]">신청인 성명</span>
                    <span className="text-[17px] font-bold text-[#191F28] text-right">
                      {activeDoc?.applicantName || senior?.name || '-'}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-3 py-3">
                    <span className="text-[16px] font-bold text-[#4E5968]">주민등록번호</span>
                    <span className="text-[17px] font-bold text-[#191F28] text-right">
                      {activeDoc?.maskedRrn || '-'}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-3 py-3">
                    <span className="text-[16px] font-bold text-[#4E5968]">주소</span>
                    <span className="text-[17px] font-bold text-[#191F28] text-right">
                      {activeDoc?.address || senior?.address || '-'}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-3 py-3">
                    <span className="text-[16px] font-bold text-[#4E5968]">신청 혜택</span>
                    <span className="text-[17px] font-bold text-[#191F28] text-right">
                      {activeDoc?.benefitTitle || benefit?.title || '-'}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-3 py-3">
                    <span className="text-[16px] font-bold text-[#4E5968]">수신 기관</span>
                    <span className="text-[17px] font-bold text-[#191F28] text-right">
                      {activeDoc?.recipientOrg || '주민센터'}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-3 py-3">
                    <span className="text-[16px] font-bold text-[#4E5968]">음성 동의 일시</span>
                    <span className="text-[17px] font-bold text-[#191F28] text-right">
                      {consentTime}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-3 py-3">
                    <span className="text-[16px] font-bold text-[#4E5968]">감사 해시</span>
                    <span className="text-[15px] font-bold text-[#8B95A1] text-right break-all">
                      {auditHashShort || '-'}
                    </span>
                  </div>
                </div>

                <div className="mt-4 pt-4 border-t border-[#191F28]/10">
                  <p className="text-[16px] font-bold text-[#4E5968]">본인 서명</p>
                  <div className="mt-2 h-[96px] rounded-[14px] bg-[#F2F4F6] flex items-center justify-center overflow-hidden">
                    {signatureImage ? (
                      <img
                        src={signatureImage}
                        alt="자필 서명"
                        className="max-h-[84px] max-w-full object-contain"
                      />
                    ) : (
                      <span className="text-[16px] text-[#8B95A1]">자필 서명 포함</span>
                    )}
                  </div>
                </div>
              </div>
            )}

            {previewModalPage === 2 && (
              <div className="mt-4 bg-[#FFFFFF] border border-[#191F28]/10 rounded-[14px] p-5">
                <p className="text-[20px] font-bold text-[#191F28] text-center leading-snug">
                  신분증 사본 (뒷자리 마스킹)
                </p>

                <div className="mt-4 rounded-[16px] bg-[#F2F4F6] p-5">
                  <div className="flex items-center justify-between gap-3">
                    <span className="inline-flex items-center gap-2 text-[17px] font-bold text-[#191F28]">
                      <FileText size={20} className="text-[#3182F6]" />
                      {activeDoc?.documentType || '주민등록증'}
                    </span>
                    <span className="bg-[#E8F3FF] text-[#1B64DA] text-[12px] font-bold px-2 py-0.5 rounded-full">
                      마스킹 완료
                    </span>
                  </div>

                  <div className="mt-4 space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <span className="text-[16px] font-bold text-[#4E5968]">성명</span>
                      <span className="text-[17px] font-bold text-[#191F28] text-right">
                        {activeDoc?.applicantName || senior?.name || '-'}
                      </span>
                    </div>
                    <div className="flex items-start justify-between gap-3">
                      <span className="text-[16px] font-bold text-[#4E5968]">주민등록번호</span>
                      <span className="text-[17px] font-bold text-[#191F28] text-right">
                        {activeDoc?.maskedRrn || '-'}
                      </span>
                    </div>
                    <div className="flex items-start justify-between gap-3">
                      <span className="text-[16px] font-bold text-[#4E5968]">주소</span>
                      <span className="text-[17px] font-bold text-[#191F28] text-right">
                        {activeDoc?.address || senior?.address || '-'}
                      </span>
                    </div>
                  </div>
                </div>

                <p className="mt-4 inline-flex items-center gap-2 text-[16px] font-bold text-[#00C471]">
                  <ShieldCheck size={18} />
                  뒷자리는 가려서 안전하게 전송됩니다
                </p>
              </div>
            )}

            <div className="mt-5 flex gap-2">
              <button
                type="button"
                onClick={() => printApplicationDocument(activeDoc)}
                className="flex-1 min-h-[56px] rounded-[16px] bg-[#F2F4F6] active:bg-[#E8F3FF] text-[#191F28] text-[17px] font-bold flex items-center justify-center gap-2"
              >
                <Printer size={20} />
                인쇄
              </button>
              <button
                type="button"
                onClick={() => downloadApplicationDocument(activeDoc)}
                className="flex-1 min-h-[56px] rounded-[16px] bg-[#F2F4F6] active:bg-[#E8F3FF] text-[#191F28] text-[17px] font-bold flex items-center justify-center gap-2"
              >
                <Download size={20} />
                저장
              </button>
              <button
                type="button"
                onClick={() => setPreviewModalPage(null)}
                className="flex-1 min-h-[56px] rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-[#FFFFFF] text-[17px] font-bold flex items-center justify-center"
              >
                닫기
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
