import { useCallback, useEffect, useRef, useState } from 'react';
import { ShieldCheck, AlertTriangle, CheckCircle2, ScanLine } from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  CaregiverGuideBanner,
  IdScanFrame,
  InfoCard,
} from '../components/ui/index.js';
import { scanIdCardOcr } from '../services/welfareApi.js';

export default function IdScanView({
  senior,
  onScanConfirmed,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const isMountedRef = useRef(true);

  const [cameraActive, setCameraActive] = useState(false);
  const [status, setStatus] = useState('idle');
  const [statusMessage, setStatusMessage] = useState('');
  const [isScanning, setIsScanning] = useState(false);
  const [sheetType, setSheetType] = useState(null); // null | 'match' | 'mismatch'
  const [ocrResult, setOcrResult] = useState(null);

  useEffect(() => {
    isMountedRef.current = true;
    let localStream = null;

    const startCamera = async () => {
      try {
        if (
          typeof navigator === 'undefined' ||
          !navigator.mediaDevices ||
          typeof navigator.mediaDevices.getUserMedia !== 'function'
        ) {
          return;
        }

        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'environment' },
        });

        if (!isMountedRef.current) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        localStream = stream;
        streamRef.current = stream;

        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }

        setCameraActive(true);
        setStatus('ready');
        setStatusMessage('신분증을 네모 칸에 맞춰주세요');
      } catch (error) {
        if (isMountedRef.current) {
          setCameraActive(false);
          setStatus('idle');
          setStatusMessage('');
        }
      }
    };

    startCamera();

    return () => {
      isMountedRef.current = false;

      const stream = streamRef.current || localStream;
      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
      }
      streamRef.current = null;
    };
  }, []);

  const resetToIdle = useCallback(() => {
    setSheetType(null);
    setOcrResult(null);

    if (cameraActive) {
      setStatus('ready');
      setStatusMessage('신분증을 네모 칸에 맞춰주세요');
    } else {
      setStatus('idle');
      setStatusMessage('');
    }
  }, [cameraActive]);

  const runScan = useCallback(
    async (simulateMismatch) => {
      if (isScanning) return;

      setIsScanning(true);
      setSheetType(null);
      setOcrResult(null);
      setStatus('ready');
      setStatusMessage(
        simulateMismatch ? '신분증을 다시 확인하고 있어요...' : '신분증 정보를 읽는 중이에요...',
      );

      try {
        const result = await scanIdCardOcr({
          expectedSeniorId: senior?.id,
          simulateMismatch,
        });

        if (!isMountedRef.current) return;

        setOcrResult(result || null);

        if (result && result.success && result.matched) {
          setStatus('success');
          setStatusMessage('신분증을 확인했어요');
          setSheetType('match');
        } else {
          setStatus('error');
          setStatusMessage('신분증이 일치하지 않아요');
          setSheetType('mismatch');
        }
      } catch (error) {
        if (!isMountedRef.current) return;

        setOcrResult(null);
        setStatus('error');
        setStatusMessage('스캔에 실패했어요. 다시 시도해 주세요.');
        setSheetType('mismatch');
      } finally {
        if (isMountedRef.current) {
          setIsScanning(false);
        }
      }
    },
    [isScanning, senior],
  );

  const handleConfirm = useCallback(() => {
    const ocrData = ocrResult?.ocrData || null;
    setSheetType(null);
    if (typeof onScanConfirmed === 'function') {
      onScanConfirmed(ocrData);
    }
  }, [ocrResult, onScanConfirmed]);

  const seniorName = senior?.name ?? '선택한';
  const scannedName = ocrResult?.ocrData?.name || '확인할 수 없음';

  return (
    <PageContainer>
      <TopHeader
        onBack={onBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        title="신분증 확인"
      />

      <div className="mt-4">
        <CaregiverGuideBanner message="어르신의 신분증을 네모 칸에 맞춰주세요. 빛이 반사되지 않게 들어주세요." />
      </div>

      {/* Camera viewport */}
      <div className="relative mt-5 w-full aspect-[4/3] rounded-[20px] overflow-hidden bg-[#191F28]">
        {cameraActive ? (
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            className="absolute inset-0 w-full h-full object-cover"
          />
        ) : (
          <div className="absolute inset-0 bg-gradient-to-br from-[#2B3038] via-[#191F28] to-[#0F1318]">
            {/* Simulated tabletop */}
            <div className="absolute inset-x-0 bottom-0 h-1/3 bg-[#232830]" />
            <div className="absolute inset-x-0 bottom-1/3 h-px bg-white/10" />

            {/* ID card silhouette guide */}
            <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-[64%] aspect-[1.58/1] rounded-[12px] border-2 border-dashed border-white/30 bg-white/[0.06]">
              <div className="absolute left-3 top-3 flex flex-col gap-2">
                <div className="h-2 w-10 rounded-full bg-white/20" />
                <div className="h-2 w-16 rounded-full bg-white/15" />
                <div className="h-2 w-14 rounded-full bg-white/10" />
              </div>
              <div className="absolute right-3 top-3 h-8 w-8 rounded-full bg-white/10" />
            </div>

            <p className="absolute inset-x-0 bottom-4 text-center text-[15px] font-medium text-white/50">
              카메라 미리보기 (프로토타입)
            </p>
          </div>
        )}

        <IdScanFrame
          status={status}
          statusMessage={statusMessage}
          className="absolute inset-0"
        />
      </div>

      {/* Security notice */}
      <div className="mt-5">
        <InfoCard
          className="anim-stagger"
          style={{ '--stagger-index': 1 }}
          title="개인정보 보호 안내"
        >
          <div className="flex items-start gap-3">
            <ShieldCheck className="mt-0.5 h-6 w-6 shrink-0 text-[#3182F6]" aria-hidden="true" />
            <p className="text-[18px] font-medium leading-[1.5] text-[#4E5968]">
              촬영본은 기기 사진첩에 저장되지 않으며, 팩스 발송 후 즉시 파기됩니다.
            </p>
          </div>
        </InfoCard>
      </div>

      {/* Simulation buttons */}
      <div className="mt-5 flex flex-col gap-3">
        <button
          type="button"
          onClick={() => runScan(false)}
          disabled={isScanning}
          className="btn-press-calm w-full min-h-[56px] rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-white text-[18px] font-bold inline-flex items-center justify-center gap-2 disabled:opacity-50"
        >
          <ScanLine className="h-5 w-5" aria-hidden="true" />
          자동 촬영 시뮬레이션 (정상)
        </button>

        <button
          type="button"
          onClick={() => runScan(true)}
          disabled={isScanning}
          className="btn-press-calm w-full min-h-[56px] rounded-[16px] bg-[#F2F4F6] active:bg-[#E8F3FF] text-[#191F28] text-[17px] font-bold inline-flex items-center justify-center gap-2 disabled:opacity-50"
        >
          다른 어르신 신분증 오스캔 테스트
        </button>
      </div>

      {/* Normal OCR match sheet */}
      {sheetType === 'match' && (
        <div className="anim-backdrop fixed inset-0 z-50 flex items-end bg-black/50">
          <div className="anim-sheet-up w-full rounded-t-[24px] bg-white p-6 pb-9">
            <div className="flex flex-col items-center text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-full bg-[#00C471]/10">
                <CheckCircle2 className="h-8 w-8 text-[#00C471]" aria-hidden="true" />
              </div>
              <h2 className="mt-4 text-[22px] font-bold leading-[1.35] text-[#191F28]">
                신분증 정보를 확인해 주세요
              </h2>
            </div>

            <div className="mt-5 rounded-[20px] bg-[#F2F4F6] p-5">
              <div className="flex flex-col gap-4">
                <div>
                  <p className="text-[15px] font-bold text-[#8B95A1]">성함</p>
                  <p className="mt-1 text-[20px] font-bold text-[#191F28]">
                    {ocrResult?.ocrData?.name || '-'}
                  </p>
                </div>
                <div>
                  <p className="text-[15px] font-bold text-[#8B95A1]">주민등록번호</p>
                  <p className="mt-1 text-[20px] font-bold text-[#191F28]">
                    {ocrResult?.ocrData?.maskedRrn || '-'}
                  </p>
                </div>
                <div>
                  <p className="text-[15px] font-bold text-[#8B95A1]">주소</p>
                  <p className="mt-1 text-[18px] font-medium leading-[1.5] text-[#4E5968]">
                    {ocrResult?.ocrData?.address || '-'}
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-5 flex flex-col gap-3">
              <button
                type="button"
                onClick={handleConfirm}
                className="btn-press-calm w-full h-[60px] rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-white text-[19px] font-bold"
              >
                맞아요, 다음으로
              </button>
              <button
                type="button"
                onClick={resetToIdle}
                className="btn-press-calm w-full h-[56px] rounded-[16px] bg-[#F2F4F6] text-[#4E5968] text-[18px] font-bold"
              >
                다시 찍기
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Mismatch warning sheet */}
      {sheetType === 'mismatch' && (
        <div className="anim-backdrop fixed inset-0 z-50 flex items-end bg-black/50">
          <div className="anim-sheet-up w-full rounded-t-[24px] bg-white p-6 pb-9">
            <div className="flex flex-col items-center text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-full bg-[#F04452]/10">
                <AlertTriangle className="h-8 w-8 text-[#F04452]" aria-hidden="true" />
              </div>
              <h2 className="mt-4 text-[22px] font-bold leading-[1.35] text-[#F04452]">
                신분증이 일치하지 않아요
              </h2>
            </div>

            <div className="mt-5 rounded-[16px] bg-[#F04452]/10 p-4">
              <p className="text-[18px] font-bold leading-[1.5] text-[#F04452]">
                선택하신 {seniorName} 어르신과 신분증 성함({scannedName})이 다릅니다.
              </p>
            </div>

            <div className="mt-5">
              <button
                type="button"
                onClick={resetToIdle}
                className="btn-press-calm w-full h-[60px] rounded-[16px] bg-[#F04452] text-white text-[19px] font-bold"
              >
                다시 찍기
              </button>
            </div>
          </div>
        </div>
      )}
    </PageContainer>
  );
}
