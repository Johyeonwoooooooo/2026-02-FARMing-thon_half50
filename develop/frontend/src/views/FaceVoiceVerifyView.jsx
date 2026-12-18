import { useEffect, useRef, useState } from 'react';
import { Mic, MicOff } from 'lucide-react';
import { PageContainer, TopHeader, InfoCard } from '../components/ui/index.js';
import { verifyFaceAndIntent } from '../services/welfareApi.js';

export default function FaceVoiceVerifyView({
  senior,
  benefit,
  onVerifySuccess,
  onVerifyFail,
  onBack,
  onReplayTts,
  isSpeaking = false,
}) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const recognitionRef = useRef(null);
  const [cameraReady, setCameraReady] = useState(false);
  const [matched, setMatched] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [recognizedText, setRecognizedText] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' } });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
        setCameraReady(true);
      } catch {
        setCameraReady(false);
      }
    })();
    return () => {
      cancelled = true;
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    };
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setMatched(true), 1400);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch {}
        recognitionRef.current = null;
      }
    };
  }, []);

  const toggleListening = () => {
    if (isListening) {
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch {}
      }
      setIsListening(false);
      return;
    }
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      try {
        const recognition = new SpeechRecognition();
        recognition.lang = 'ko-KR';
        recognition.onresult = (event) => {
          const transcript = event.results?.[0]?.[0]?.transcript || '';
          if (transcript) setRecognizedText(transcript);
        };
        recognition.onend = () => setIsListening(false);
        recognition.onerror = () => setIsListening(false);
        recognition.start();
        recognitionRef.current = recognition;
      } catch {
        recognitionRef.current = null;
      }
    }
    setIsListening(true);
  };

  const handleSuccess = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const result = await verifyFaceAndIntent({
        seniorId: senior.id,
        benefitId: benefit.id,
        simulateFailure: false,
      });
      onVerifySuccess(result);
    } finally {
      setBusy(false);
    }
  };

  const handleFail = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const result = await verifyFaceAndIntent({
        seniorId: senior.id,
        benefitId: benefit.id,
        simulateFailure: true,
      });
      onVerifyFail(result);
    } finally {
      setBusy(false);
    }
  };

  return (
    <PageContainer>
      <TopHeader
        onBack={onBack}
        onReplayTts={onReplayTts}
        isSpeaking={isSpeaking}
        title="본인 얼굴·음성 확인"
      />

      <div className="mt-4 relative w-full aspect-[4/3.6] rounded-[20px] overflow-hidden bg-[#191F28]">
        {cameraReady ? (
          <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover scale-x-[-1]" />
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center bg-gradient-to-b from-[#2B3038] to-[#191F28] text-[#8B95A1]">
            <span className="text-[16px] font-semibold text-white/75">전면 카메라 미리보기 (프로토타입)</span>
          </div>
        )}

        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div
            className={`w-[150px] h-[190px] rounded-full border-2 border-dashed transition-colors ${
              matched ? 'border-[#00C471]' : 'border-[#E8F3FF]'
            }`}
          />
        </div>

        <div
          className={`absolute top-3 left-3 px-3 py-2 rounded-[12px] text-[13px] font-bold text-white ${
            matched ? 'bg-[#00C471]' : 'bg-[#191F28]/80'
          }`}
        >
          {matched ? '신분증 사진과 얼굴 1:1 대조 완료' : '신분증 사진과 얼굴 대조 중...'}
        </div>
      </div>

      <div className="mt-4 bg-[#E8F3FF] border border-[#3182F6]/30 rounded-[20px] p-5">
        <p className="text-[15px] font-semibold text-[#4E5968]">어르신께서 아래 문장을 말씀해 주세요</p>
        <p className="mt-2 text-[21px] font-bold text-[#191F28]">
          “{senior.name}이고, {benefit.title}을 받고 싶어요”
        </p>
      </div>

      <InfoCard className="mt-4" title="음성 확인">
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={toggleListening}
            className={`min-h-[56px] px-5 rounded-[16px] font-bold flex items-center gap-2 transition-colors ${
              isListening ? 'bg-[#3182F6] text-white' : 'bg-white text-[#191F28]'
            }`}
          >
            {isListening ? <Mic size={20} /> : <MicOff size={20} />}
            {isListening ? '듣는 중' : '말씀 시작'}
          </button>

          <div className="flex items-end gap-1.5 h-[36px]">
            {[0, 1, 2, 3, 4].map((barIndex) => (
              <span
                key={barIndex}
                className={`voice-wave-bar w-[6px] rounded-full bg-[#3182F6] ${
                  isListening ? 'is-listening' : 'opacity-35'
                }`}
                style={{ height: `${12 + (barIndex % 3) * 8}px`, animationDelay: `${barIndex * 0.12}s` }}
              />
            ))}
          </div>
        </div>
        {recognizedText && (
          <p className="mt-3 text-[16px] font-semibold text-[#1B64DA]">
            인식된 음성: “{recognizedText}”
          </p>
        )}
      </InfoCard>

      <div className="mt-4 flex flex-col gap-3">
        <button
          type="button"
          onClick={handleSuccess}
          disabled={busy}
          className="bg-[#3182F6] active:bg-[#1B64DA] text-white h-[60px] rounded-[16px] text-[19px] font-bold disabled:opacity-60"
        >
          동의 확인 성공 → 서명
        </button>
        <button
          type="button"
          onClick={handleFail}
          disabled={busy}
          className="bg-[#F2F4F6] text-[#F04452] min-h-[56px] rounded-[16px] text-[17px] font-bold disabled:opacity-60"
        >
          의사 확인 실패(중단)
        </button>
      </div>
    </PageContainer>
  );
}
