import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Mic,
  MicOff,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import {
  PageContainer,
  TopHeader,
  OntologyBadge,
  InfoCard,
  SelectButton,
  BottomCTA,
  CaregiverGuideBanner,
} from '../components/ui/index.js';
import { buildScenarioCopy, detectUtteranceRisk } from '../utils/scenarioHelper.js';
import { verifyFaceAndIntent } from '../services/welfareApi.js';

const progressSteps = ['1/4 본인 확인', '2/4 필요 대화', '3/4 의사 확정', '4/4 서명 대기'];

export default function FaceVoiceVerifyView({
  senior,
  benefit,
  onVerifySuccess,
  onVerifyFail,
  onBack,
  onSpeakDynamicTts,
  onReplayTts,
  isSpeaking = false,
}) {
  const scenario = useMemo(
    () => buildScenarioCopy({ seniorName: senior?.name, benefit }),
    [senior?.name, benefit],
  );

  const [subStep, setSubStep] = useState(1);
  const [cameraReady, setCameraReady] = useState(false);
  const [matched, setMatched] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [recognizedText, setRecognizedText] = useState('');
  const [step2Status, setStep2Status] = useState('idle');
  const [step2Log, setStep2Log] = useState(null);
  const [step3Confirmed, setStep3Confirmed] = useState(false);
  const [step3Log, setStep3Log] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [errorText, setErrorText] = useState('');

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const recognitionRef = useRef(null);
  const activeTtsTextRef = useRef(scenario.step1.ttsText);
  const speakRef = useRef(onSpeakDynamicTts);

  useEffect(() => {
    speakRef.current = onSpeakDynamicTts;
  }, [onSpeakDynamicTts]);

  useEffect(() => {
    const ttsText =
      subStep === 1
        ? scenario.step1.ttsText
        : subStep === 2
          ? scenario.step2.ttsText
          : scenario.step3.ttsText;
    activeTtsTextRef.current = ttsText;
    speakRef.current?.(ttsText);
  }, [subStep, scenario]);

  useEffect(() => {
    const timer = setTimeout(() => setMatched(true), 1400);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    let cancelled = false;

    const startCamera = async () => {
      try {
        if (!navigator?.mediaDevices?.getUserMedia) {
          throw new Error('camera-unsupported');
        }
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'user' },
        });
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          const played = videoRef.current.play();
          if (played && typeof played.catch === 'function') {
            played.catch(() => {});
          }
        }
        setCameraReady(true);
      } catch (error) {
        if (!cancelled) setCameraReady(false);
      }
    };

    startCamera();

    return () => {
      cancelled = true;
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
    };
  }, []);

  const stopListening = useCallback(() => {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    if (recognition) {
      try {
        recognition.onresult = null;
        recognition.onend = null;
        recognition.onerror = null;
        recognition.stop();
      } catch (error) {
        /* noop */
      }
    }
    setIsListening(false);
  }, []);

  const startListening = useCallback(
    (onTranscript) => {
      const speechRecognitionCtor =
        typeof window !== 'undefined'
          ? window.SpeechRecognition || window.webkitSpeechRecognition
          : null;
      if (!speechRecognitionCtor) return false;

      stopListening();

      const recognition = new speechRecognitionCtor();
      recognition.lang = 'ko-KR';
      recognition.continuous = false;
      recognition.interimResults = true;

      recognition.onresult = (event) => {
        let transcript = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          transcript += event.results[i][0].transcript;
        }
        const trimmed = transcript.trim();
        if (trimmed) {
          setRecognizedText(trimmed);
          if (typeof onTranscript === 'function') onTranscript(trimmed);
        }
      };
      recognition.onerror = () => {
        setIsListening(false);
      };
      recognition.onend = () => {
        setIsListening(false);
      };

      recognitionRef.current = recognition;
      try {
        recognition.start();
        setIsListening(true);
        return true;
      } catch (error) {
        recognitionRef.current = null;
        setIsListening(false);
        return false;
      }
    },
    [stopListening],
  );

  const toggleMic = useCallback(
    (onTranscript) => {
      if (isListening) {
        stopListening();
        return;
      }
      setNotice('');
      const started = startListening(onTranscript);
      if (!started) {
        setNotice(
          '이 브라우저에서는 음성 인식을 사용할 수 없습니다. 아래 버튼으로 시나리오를 진행해 주세요.',
        );
      }
    },
    [isListening, startListening, stopListening],
  );

  useEffect(
    () => () => {
      const recognition = recognitionRef.current;
      recognitionRef.current = null;
      if (recognition) {
        try {
          recognition.onresult = null;
          recognition.onend = null;
          recognition.onerror = null;
          recognition.stop();
        } catch (error) {
          /* noop */
        }
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
    },
    [],
  );

  const triggerStep2Pass = (transcript) => {
    setStep2Status('pass');
    setStep2Log({
      caregiver: scenario.step2.scripts.normal.caregiver,
      senior: transcript || scenario.step2.scripts.normal.senior,
      reason: '어르신이 불편 사항과 지원 필요성을 자발적으로 진술함',
    });
  };

  const triggerCoachWarning = (transcript) => {
    setStep2Status('coach');
    setStep2Log({
      caregiver: transcript || scenario.step2.scripts.coach.caregiver,
      senior: scenario.step2.scripts.coach.senior,
      reason: '유도성 표현이 감지되어 쉬운 말로 재질문이 필요합니다.',
    });
    activeTtsTextRef.current = scenario.coach.ttsText;
    speakRef.current?.(scenario.coach.ttsText);
  };

  const triggerUnconfirmedBlock = (transcript) => {
    setBusy(true);
    stopListening();
    onVerifyFail?.({
      blockType: 'unconfirmed',
      judgmentLabel: 'LLM 판정: BLOCK (자발적 신청 의사 확인 불가)',
      message: '어르신의 자발적 신청 의사가 확인되지 않았습니다.',
      transcript: transcript || scenario.step2.scripts.unconfirmed.senior,
      caregiverUtterance: scenario.step2.scripts.unconfirmed.caregiver,
      checkedAt: new Date().toISOString(),
    });
  };

  const triggerCoercionBlock = (transcript) => {
    setBusy(true);
    stopListening();
    onVerifyFail?.({
      blockType: 'coercion',
      judgmentLabel: 'LLM 판정: BLOCK (강압 · 재촉 감지)',
      message: '신청 과정에서 강압적 유도 및 재촉 정황이 감지되었습니다.',
      transcript: transcript || scenario.step2.scripts.coercion.senior,
      caregiverUtterance: scenario.step2.scripts.coercion.caregiver,
      checkedAt: new Date().toISOString(),
    });
  };

  const handleStep2Transcript = (transcript) => {
    const risk = detectUtteranceRisk(transcript);
    if (risk === 'coercion') {
      triggerCoercionBlock(transcript);
      return;
    }
    if (risk === 'coach') {
      triggerCoachWarning(transcript);
      return;
    }
    if (risk === 'unconfirmed') {
      triggerUnconfirmedBlock(transcript);
      return;
    }
    if (risk === 'pass') {
      triggerStep2Pass(transcript);
    }
  };

  const handleStep3Transcript = (transcript) => {
    const risk = detectUtteranceRisk(transcript);
    if (risk === 'coercion') {
      triggerCoercionBlock(transcript);
      return;
    }
    if (risk === 'unconfirmed') {
      triggerUnconfirmedBlock(transcript);
      return;
    }
    if (risk === 'pass') {
      setStep3Confirmed(true);
      setStep3Log({
        caregiver: scenario.step3.scripts.caregiver,
        senior: transcript || scenario.step3.scripts.senior,
      });
    }
  };

  const handleStep3Confirm = () => {
    setStep3Confirmed(true);
    setStep3Log(scenario.step3.scripts);
  };

  const handleFinalVerify = async () => {
    if (busy) return;
    setBusy(true);
    setErrorText('');
    stopListening();
    try {
      const result = await verifyFaceAndIntent({
        seniorId: senior?.id,
        benefitId: benefit?.id,
        simulateFailure: false,
      });
      onVerifySuccess?.(result);
    } catch (error) {
      setBusy(false);
      setErrorText(error?.message || '최종 확인 중 오류가 발생했습니다. 다시 시도해 주세요.');
    }
  };

  const handleBack = () => {
    if (subStep > 1) {
      stopListening();
      setSubStep((prev) => prev - 1);
      return;
    }
    onBack?.();
  };

  const handleReplayTts = () => {
    onReplayTts?.(activeTtsTextRef.current);
  };

  const screenPrompt =
    subStep === 1
      ? scenario.step1.screenPrompt
      : subStep === 2
        ? scenario.step2.screenPrompt
        : scenario.step3.screenPrompt;

  const renderVoiceWave = () => (
    <div className="mt-4 flex h-10 items-end justify-center gap-1.5">
      {Array.from({ length: 7 }).map((_, index) => (
        <span
          key={index}
          className={`voice-wave-bar w-1.5 rounded-full bg-[#3182F6] ${
            isListening ? 'is-listening' : 'opacity-35'
          }`}
          style={{
            height: `${12 + (index % 4) * 7}px`,
            animationDelay: `${index * 0.1}s`,
          }}
        />
      ))}
    </div>
  );

  const renderMicButton = (onTranscript, idleLabel, listeningLabel) => (
    <button
      type="button"
      onClick={() => toggleMic(onTranscript)}
      className="btn-press-calm flex min-h-[56px] w-full items-center justify-center gap-2 rounded-[16px] text-[18px] font-bold"
      style={{
        backgroundColor: isListening ? '#F04452' : '#E8F3FF',
        color: isListening ? '#FFFFFF' : '#1B64DA',
      }}
    >
      {isListening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
      {isListening ? listeningLabel : idleLabel}
    </button>
  );

  return (
    <PageContainer className="pb-44">
      <TopHeader
        title="본인 확인 · 의사 대화"
        onBack={handleBack}
        onReplayTts={handleReplayTts}
        isSpeaking={isSpeaking}
      />

      <div
        className="anim-stagger mt-4 flex gap-2 overflow-x-auto pb-1"
        style={{ '--stagger-index': 0 }}
      >
        {progressSteps.map((label, index) => {
          const stepNumber = index + 1;
          const isCurrent = stepNumber === subStep;
          const isDone = stepNumber < subStep;
          return (
            <span
              key={label}
              className="shrink-0 rounded-full px-3.5 py-2 text-[15px] font-bold"
              style={{
                backgroundColor: isCurrent ? '#3182F6' : isDone ? '#E8F3FF' : '#F2F4F6',
                color: isCurrent ? '#FFFFFF' : isDone ? '#1B64DA' : '#8B95A1',
              }}
            >
              {label}
            </span>
          );
        })}
      </div>

      <div className="anim-stagger mt-4" style={{ '--stagger-index': 1 }}>
        <CaregiverGuideBanner message={screenPrompt} />
      </div>

      <div
        className="anim-stagger relative mt-4 overflow-hidden rounded-[20px] bg-[#191F28]"
        style={{ '--stagger-index': 2, aspectRatio: '4 / 3.4' }}
      >
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted
          className="h-full w-full object-cover scale-x-[-1]"
          style={{ opacity: cameraReady ? 1 : 0 }}
        />

        {!cameraReady && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-[#191F28] px-6 text-center">
            <Camera className="h-8 w-8 text-[#8B95A1]" />
            <p className="text-[18px] font-semibold text-white">전면 카메라 미리보기 (프로토타입)</p>
            <p className="text-[15px] text-[#8B95A1]">안면 확인 및 대화 시나리오를 바로 진행할 수 있습니다.</p>
          </div>
        )}

        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div
            className="rounded-full border-2 border-dashed"
            style={{
              width: '140px',
              height: '175px',
              borderColor: matched ? '#00C471' : '#E8F3FF',
            }}
          />
        </div>

        <div className="absolute left-3 top-3 flex flex-col items-start gap-1.5">
          <span className="rounded-full bg-[#00C471] px-3 py-1 text-[14px] font-bold text-white">
            라이브니스 ✓
          </span>
          <span
            className="rounded-full px-3 py-1 text-[14px] font-bold text-white"
            style={{
              backgroundColor: matched ? '#00C471' : 'rgba(25,31,40,0.8)',
            }}
          >
            안면 일치 {matched ? '✓' : '확인 중'}
          </span>
        </div>

        <div className="absolute bottom-3 right-3 flex items-center gap-2">
          {matched ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-[#00C471] px-3 py-1.5 text-[14px] font-bold text-white">
              <ShieldCheck className="h-4 w-4" />
              본인 확인 완료
            </span>
          ) : (
            <button
              type="button"
              onClick={() => setMatched(true)}
              className="btn-press-calm rounded-full bg-[#191F28]/80 px-3.5 py-1.5 text-[14px] font-bold text-white"
            >
              즉시 확인
            </button>
          )}
        </div>
      </div>

      {subStep === 1 && (
        <div className="anim-stagger mt-5 flex flex-col gap-4" style={{ '--stagger-index': 3 }}>
          <InfoCard title="종사자 추천 질문 · 어르신 응답 예시">
            <div className="flex flex-col gap-4">
              <div>
                <p className="text-[16px] font-bold text-[#1B64DA]">종사자</p>
                <p className="mt-1 text-[18px] leading-[1.5] text-[#191F28]">
                  {scenario.step1.scripts.caregiver}
                </p>
              </div>
              <div>
                <p className="text-[16px] font-bold text-[#00C471]">어르신 예시 응답</p>
                <p className="mt-1 text-[18px] leading-[1.5] text-[#191F28]">
                  {scenario.step1.scripts.senior}
                </p>
              </div>
            </div>
          </InfoCard>

          <InfoCard title="마이크 STT 테스트" summary="어르신 성함 응답을 마이크로 테스트할 수 있습니다.">
            <div>{renderMicButton(null, '마이크로 응답 확인', '마이크 중지')}</div>

            {isListening && renderVoiceWave()}

            {recognizedText && (
              <div className="mt-4 rounded-[16px] bg-white p-4">
                <p className="text-[15px] font-bold text-[#8B95A1]">인식된 문구</p>
                <p className="mt-1 text-[18px] font-semibold leading-[1.5] text-[#191F28]">
                  “{recognizedText}”
                </p>
              </div>
            )}

            {notice && <p className="mt-3 text-[16px] leading-[1.5] text-[#8B95A1]">{notice}</p>}
          </InfoCard>

          <BottomCTA
            label="본인 확인 완료 · 2/4로 이동"
            onClick={() => {
              stopListening();
              setMatched(true);
              setSubStep(2);
            }}
          />
        </div>
      )}

      {subStep === 2 && (
        <div className="anim-stagger mt-5 flex flex-col gap-4" style={{ '--stagger-index': 3 }}>
          <div>
            <OntologyBadge>{scenario.step2.screenSub}</OntologyBadge>
          </div>

          {step2Status === 'coach' && (
            <div
              role="alert"
              className="rounded-[20px] border p-5"
              style={{
                backgroundColor: '#FFF4E5',
                borderColor: 'rgba(245,158,11,0.4)',
                color: '#B45309',
              }}
            >
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-1 h-6 w-6 shrink-0" aria-hidden="true" />
                <div>
                  <p className="text-[18px] font-bold leading-[1.5]">
                    {scenario.coach.screenPrompt}
                  </p>
                  <p className="mt-2 text-[18px] font-medium leading-[1.5]">
                    절차는 중단되지 않았습니다. 어르신께 쉬운 말로 다시 여쭤보고 재선택할 수 있습니다.
                  </p>
                </div>
              </div>
            </div>
          )}

          {step2Status === 'pass' && (
            <div className="rounded-[20px] border border-[#00C471]/30 bg-[#00C471]/10 p-5">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-6 w-6 shrink-0 text-[#00C471]" aria-hidden="true" />
                <p className="text-[18px] font-bold text-[#191F28]">
                  LLM 판정: PASS (자발적 필요 확인 · 강압 없음)
                </p>
              </div>
              <p className="mt-2 text-[18px] font-medium leading-[1.5] text-[#4E5968]">
                사유 자동 기록: {step2Log?.reason || '어르신이 불편 사항과 지원 필요성을 자발적으로 진술함'}
              </p>
            </div>
          )}

          <InfoCard title="쉬운 설명 질문 · 어르신 대화 로그">
            <div className="flex flex-col gap-4">
              <div>
                <p className="text-[16px] font-bold text-[#1B64DA]">종사자 질문</p>
                <p className="mt-1 text-[18px] leading-[1.5] text-[#191F28]">
                  {step2Log?.caregiver || scenario.step2.scripts.normal.caregiver}
                </p>
              </div>
              <div>
                <p className="text-[16px] font-bold text-[#00C471]">어르신 응답</p>
                <p className="mt-1 text-[18px] leading-[1.5] text-[#191F28]">
                  {step2Log?.senior !== undefined
                    ? step2Log.senior || '(유도성 표현 감지 — 어르신 재응답 대기 중)'
                    : scenario.step2.scripts.normal.senior}
                </p>
              </div>
            </div>
          </InfoCard>

          <InfoCard
            title="실시간 마이크 대화 분석"
            summary="마이크 발화를 분석해 자발성·유도·강압 여부를 즉시 판정합니다."
          >
            <div>{renderMicButton(handleStep2Transcript, '마이크로 대화 확인', '마이크 중지')}</div>

            {isListening && renderVoiceWave()}

            {recognizedText && (
              <div className="mt-4 rounded-[16px] bg-white p-4">
                <p className="text-[15px] font-bold text-[#8B95A1]">인식된 문구</p>
                <p className="mt-1 text-[18px] font-semibold leading-[1.5] text-[#191F28]">
                  “{recognizedText}”
                </p>
              </div>
            )}

            {notice && <p className="mt-3 text-[16px] leading-[1.5] text-[#8B95A1]">{notice}</p>}
          </InfoCard>

          <div className="flex flex-col gap-3">
            <p className="text-[18px] font-bold text-[#4E5968]">시연 · 녹화용 시나리오 분기</p>

            <SelectButton
              selected={step2Status === 'pass'}
              onClick={() => triggerStep2Pass()}
              className="min-h-[56px] text-[18px]"
            >
              🟢 A · 정상 통과 (자발적 필요 확인)
            </SelectButton>

            <SelectButton
              selected={step2Status === 'coach'}
              onClick={() => triggerCoachWarning()}
              className="min-h-[56px] text-[18px]"
            >
              🟠 C-1 · 1차 유도 감지 (경고 코칭)
            </SelectButton>

            <SelectButton
              selected={false}
              onClick={() => triggerUnconfirmedBlock()}
              className="min-h-[56px] text-[18px]"
            >
              🔴 B · 어르신 회피·의사 미확인 (BLOCK)
            </SelectButton>

            <SelectButton
              selected={false}
              onClick={() => triggerCoercionBlock()}
              className="min-h-[56px] text-[18px]"
            >
              🚨 C-2 · 강압·재촉 감지 (BLOCK 즉시 차단)
            </SelectButton>
          </div>

          <BottomCTA
            label="3/4 최종 신청 의사 확인으로"
            disabled={step2Status !== 'pass' || busy}
            onClick={() => {
              stopListening();
              setSubStep(3);
            }}
          />
        </div>
      )}

      {subStep === 3 && (
        <div className="anim-stagger mt-5 flex flex-col gap-4" style={{ '--stagger-index': 3 }}>
          <InfoCard title="거부권 안내 및 최종 의사 확인 대사">
            <div className="flex flex-col gap-4">
              <div>
                <p className="text-[16px] font-bold text-[#1B64DA]">종사자</p>
                <p className="mt-1 text-[18px] leading-[1.5] text-[#191F28]">
                  {step3Log?.caregiver || scenario.step3.scripts.caregiver}
                </p>
              </div>
              <div>
                <p className="text-[16px] font-bold text-[#00C471]">어르신 응답</p>
                <p className="mt-1 text-[18px] leading-[1.5] text-[#191F28]">
                  {step3Log?.senior || scenario.step3.scripts.senior}
                </p>
              </div>
            </div>
          </InfoCard>

          <InfoCard title="실시간 최종 의사 확인">
            <div>
              {renderMicButton(handleStep3Transcript, '마이크로 최종 의사 확인', '마이크 중지')}
            </div>

            {isListening && renderVoiceWave()}

            {recognizedText && (
              <div className="mt-4 rounded-[16px] bg-white p-4">
                <p className="text-[15px] font-bold text-[#8B95A1]">인식된 문구</p>
                <p className="mt-1 text-[18px] font-semibold leading-[1.5] text-[#191F28]">
                  “{recognizedText}”
                </p>
              </div>
            )}

            {notice && <p className="mt-3 text-[16px] leading-[1.5] text-[#8B95A1]">{notice}</p>}
          </InfoCard>

          <div className="flex flex-col gap-3">
            <SelectButton
              selected={step3Confirmed}
              onClick={handleStep3Confirm}
              className="min-h-[56px] text-[18px]"
            >
              <span className="flex items-center gap-2">
                {step3Confirmed && (
                  <CheckCircle2 className="h-5 w-5 shrink-0 text-[#00C471]" aria-hidden="true" />
                )}
                <span>LLM 판정: PASS (자발적 신청 의사 확정)</span>
              </span>
            </SelectButton>

            <button
              type="button"
              onClick={() => triggerUnconfirmedBlock()}
              className="btn-press-calm flex min-h-[56px] w-full items-center justify-center rounded-[16px] bg-[#F2F4F6] px-4 text-[18px] font-bold text-[#4E5968]"
            >
              의사 미확인 중단 (B)
            </button>

            <button
              type="button"
              onClick={() => triggerCoercionBlock()}
              className="btn-press-calm flex min-h-[56px] w-full items-center justify-center rounded-[16px] bg-[#F04452]/10 px-4 text-[18px] font-bold text-[#F04452]"
            >
              강압 감지 즉시 차단 (C-2)
            </button>
          </div>

          {errorText && (
            <div className="flex items-start gap-2 rounded-[16px] bg-[#F04452]/10 p-4">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#F04452]" aria-hidden="true" />
              <p className="text-[18px] font-semibold leading-[1.5] text-[#F04452]">{errorText}</p>
            </div>
          )}

          <BottomCTA
            label="4/4 서명 및 신청서 작성으로"
            onClick={handleFinalVerify}
            disabled={busy}
            loading={busy}
          />
        </div>
      )}
    </PageContainer>
  );
}
