import { useRef, useState } from 'react';
import { FileText, RotateCcw, X } from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  InfoCard,
  BottomCTA,
  CaregiverGuideBanner,
} from '../components/ui/index.js';
import { generateApplicationPdf } from '../services/welfareApi.js';

const canvasWidth = 640;
const canvasHeight = 360;

function formatKoreanDate(date) {
  return new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(date);
}

export default function SignatureView({
  senior,
  benefit,
  ocrData,
  voiceConsentAt,
  onDocumentReady,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  const canvasRef = useRef(null);
  const isDrawingRef = useRef(false);
  const lastPointRef = useRef(null);

  const [hasSignature, setHasSignature] = useState(false);
  const [signaturePreviewUrl, setSignaturePreviewUrl] = useState('');
  const [isDocumentOpen, setIsDocumentOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');

  const applicantName = ocrData?.name || senior?.name || '';
  const destinationAgency =
    benefit?.agencyName || senior?.communityCenter || '';

  const getCanvasPoint = (clientX, clientY) => {
    const canvas = canvasRef.current;
    if (!canvas) return { x: 0, y: 0 };

    const rect = canvas.getBoundingClientRect();
    const x = (clientX - rect.left) * (canvas.width / rect.width);
    const y = (clientY - rect.top) * (canvas.height / rect.height);

    return { x, y };
  };

  const getDrawingContext = () => {
    const canvas = canvasRef.current;
    if (!canvas) return null;

    const context = canvas.getContext('2d');
    if (!context) return null;

    context.strokeStyle = '#191F28';
    context.fillStyle = '#191F28';
    context.lineWidth = 6;
    context.lineCap = 'round';
    context.lineJoin = 'round';

    return context;
  };

  const drawPoint = (point) => {
    const context = getDrawingContext();
    if (!context) return;

    context.beginPath();
    context.arc(point.x, point.y, 3, 0, Math.PI * 2);
    context.fill();
  };

  const drawLine = (startPoint, endPoint) => {
    const context = getDrawingContext();
    if (!context) return;

    context.beginPath();
    context.moveTo(startPoint.x, startPoint.y);
    context.lineTo(endPoint.x, endPoint.y);
    context.stroke();
  };

  const updateSignaturePreview = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    setSignaturePreviewUrl(canvas.toDataURL('image/png'));
  };

  const handlePointerDown = (event) => {
    if (isSubmitting) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;

    event.preventDefault();
    const point = getCanvasPoint(event.clientX, event.clientY);

    isDrawingRef.current = true;
    lastPointRef.current = point;
    drawPoint(point);
    setHasSignature(true);
    setSubmitError('');
  };

  const handlePointerMove = (event) => {
    if (!isDrawingRef.current) return;

    event.preventDefault();
    const point = getCanvasPoint(event.clientX, event.clientY);
    drawLine(lastPointRef.current || point, point);
    lastPointRef.current = point;
  };

  const finishDrawing = (event) => {
    if (!isDrawingRef.current) return;

    event?.preventDefault?.();
    isDrawingRef.current = false;
    lastPointRef.current = null;
    updateSignaturePreview();
  };

  const clearSignature = () => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext('2d');

    if (canvas && context) {
      context.clearRect(0, 0, canvas.width, canvas.height);
    }

    isDrawingRef.current = false;
    lastPointRef.current = null;
    setHasSignature(false);
    setSignaturePreviewUrl('');
    setSubmitError('');
  };

  const openDocument = () => {
    if (hasSignature) updateSignaturePreview();
    setIsDocumentOpen(true);
  };

  const closeDocument = () => {
    setIsDocumentOpen(false);
  };

  const handleCreateDocument = async () => {
    if (!hasSignature || isSubmitting || !canvasRef.current) return;

    setIsSubmitting(true);
    setSubmitError('');

    try {
      const signatureDataUrl = canvasRef.current.toDataURL('image/png');
      setSignaturePreviewUrl(signatureDataUrl);

      const generatedDoc = await generateApplicationPdf({
        senior,
        benefit,
        ocrData,
        signatureDataUrl,
        voiceConsentAt,
        maskedRrn: ocrData?.maskedRrn || senior?.maskedRrn,
      });

      if (!generatedDoc) {
        throw new Error('Document generation failed');
      }

      onDocumentReady?.(generatedDoc, signatureDataUrl);
    } catch (error) {
      console.error('Failed to create welfare application document:', error);
      setSubmitError('서류를 만드는 중 문제가 생겼어요. 다시 눌러 주세요.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const documentRows = [
    { label: '신청인 성함', value: applicantName },
    {
      label: '주민등록번호',
      value: ocrData?.maskedRrn || senior?.maskedRrn || '-',
    },
    { label: '주소', value: ocrData?.address || senior?.address || '-' },
    { label: '신청 혜택', value: benefit?.title || '-' },
    { label: '수신 기관', value: destinationAgency || '-' },
    {
      label: '본인 확인',
      value: '신분증 OCR + 안면 1:1 대조 + 음성 의사 확인 완료',
    },
    { label: '신청일자', value: formatKoreanDate(new Date()) },
  ];

  return (
    <PageContainer className="bg-white pb-28">
      <TopHeader
        onBack={onBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        title="어르신 직접 서명"
      />

      <h1 className="mt-5 text-[26px] font-bold leading-[1.35] text-[#191F28] tracking-tight">
        어르신 서명으로
        <br />
        신청을 마무리해 주세요
      </h1>

      <CaregiverGuideBanner
        className="mt-4"
        message="어르신 손가락으로 아래 네모 칸에 서명하실 수 있게 폰을 대주세요."
      />

      <InfoCard
        title="팩스로 신청할 내용이에요"
        className="mt-4 anim-stagger"
        style={{ '--stagger-index': 1 }}
      >
        <div className="mt-1 flex flex-col gap-3">
          <div className="flex items-start justify-between gap-4">
            <span className="shrink-0 text-[16px] font-medium text-[#8B95A1]">
              신청 정책명
            </span>
            <span className="text-right text-[17px] font-semibold leading-[1.45] text-[#191F28]">
              {benefit?.title}
            </span>
          </div>
          <div className="flex items-center justify-between gap-4">
            <span className="text-[16px] font-medium text-[#8B95A1]">
              신청인 성함
            </span>
            <span className="text-right text-[17px] font-semibold text-[#191F28]">
              {applicantName}
            </span>
          </div>
          <div className="flex items-start justify-between gap-4">
            <span className="shrink-0 text-[16px] font-medium text-[#8B95A1]">
              수신 주민센터
            </span>
            <span className="text-right text-[17px] font-semibold leading-[1.45] text-[#191F28]">
              {destinationAgency}
            </span>
          </div>
        </div>

        <button
          type="button"
          onClick={openDocument}
          className="btn-press-calm mt-5 min-h-[52px] w-full rounded-[14px] bg-white border border-[#3182F6]/30 text-[#1B64DA] text-[17px] font-bold flex items-center justify-center gap-2 active:bg-[#E8F3FF]"
        >
          <FileText size={20} aria-hidden="true" />
          완성된 서류 원본 보기
        </button>
      </InfoCard>

      <section className="mt-6" aria-labelledby="signature-pad-title">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2
            id="signature-pad-title"
            className="text-[20px] font-bold text-[#191F28]"
          >
            여기에 어르신 성함을 써 주세요
          </h2>
          <button
            type="button"
            onClick={clearSignature}
            disabled={isSubmitting}
            className="btn-press-calm flex min-h-[44px] shrink-0 items-center gap-1.5 px-3.5 rounded-full bg-[#F2F4F6] text-[#4E5968] text-[15px] font-semibold disabled:opacity-50"
          >
            <RotateCcw size={17} aria-hidden="true" />
            다시 쓰기
          </button>
        </div>

        <div className="relative">
          <canvas
            ref={canvasRef}
            width={canvasWidth}
            height={canvasHeight}
            aria-label="어르신 자필 서명 입력란"
            className="block w-full h-[210px] rounded-[16px] border-2 border-dashed border-[#3182F6]/50 bg-[#F2F4F6]/60"
            style={{ touchAction: 'none' }}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={finishDrawing}
            onPointerLeave={finishDrawing}
            onPointerCancel={finishDrawing}
          />

          {!hasSignature && (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-5">
              <p className="text-center text-[17px] font-medium leading-[1.5] text-[#8B95A1]">
                어르신 손가락으로 여기에 서명해 주세요
              </p>
            </div>
          )}
        </div>

        <p className="mt-3 text-[16px] font-medium leading-[1.5] text-[#4E5968]">
          서명은 신청서에만 삽입되며, 팩스 발송 후 안전하게 처리됩니다.
        </p>
      </section>

      {submitError && (
        <p
          role="alert"
          className="mt-4 rounded-[14px] bg-[#F04452]/10 px-4 py-3 text-[16px] font-semibold leading-[1.5] text-[#F04452]"
        >
          {submitError}
        </p>
      )}

      <BottomCTA
        label="서명 완료 · 서류 만들기"
        onClick={handleCreateDocument}
        disabled={!hasSignature}
        loading={isSubmitting}
      />

      {isDocumentOpen && (
        <div
          className="anim-backdrop fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="완성된 신청서 원본"
        >
          <div className="anim-sheet-up w-full max-h-[85%] overflow-y-auto bg-white rounded-[20px] p-5 text-[#191F28]">
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-[20px] font-bold leading-[1.35] text-[#191F28]">
                사회보장급여(복지)
                <br />
                본인 직접 신청서
              </h2>
              <button
                type="button"
                onClick={closeDocument}
                aria-label="서류 닫기"
                className="btn-press-calm flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-[#F2F4F6] text-[#4E5968]"
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>

            <div className="mt-4 rounded-[16px] border border-[#191F28]/10">
              {documentRows.map((row) => (
                <div
                  key={row.label}
                  className="flex items-start justify-between gap-3 px-3.5 py-3 border-b border-[#191F28]/10 last:border-b-0"
                >
                  <span className="shrink-0 text-[15px] font-semibold text-[#8B95A1]">
                    {row.label}
                  </span>
                  <span className="text-right text-[16px] font-semibold leading-[1.5] text-[#191F28]">
                    {row.value}
                  </span>
                </div>
              ))}
            </div>

            <div className="mt-4">
              <p className="text-[15px] font-semibold text-[#8B95A1]">
                신청인 자필 서명
              </p>
              <div className="mt-2 flex h-[110px] items-center justify-center rounded-[16px] border border-dashed border-[#3182F6]/50 bg-[#F2F4F6]/60 p-2">
                {signaturePreviewUrl ? (
                  <img
                    src={signaturePreviewUrl}
                    alt="어르신 자필 서명"
                    className="h-full w-auto object-contain"
                  />
                ) : (
                  <p className="text-center text-[15px] font-medium leading-[1.5] text-[#8B95A1]">
                    서명 전입니다. 서명란에 작성하시면 자동 삽입됩니다.
                  </p>
                )}
              </div>
            </div>

            <button
              type="button"
              onClick={closeDocument}
              className="btn-press-calm mt-5 min-h-[56px] w-full rounded-[16px] bg-[#3182F6] text-white text-[18px] font-bold active:bg-[#1B64DA]"
            >
              서류 확인 완료
            </button>
          </div>
        </div>
      )}
    </PageContainer>
  );
}
