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
import { buildScenarioCopy } from '../utils/scenarioHelper.js';
import {
  addInterviewTurn,
  analyzeInterviewSession,
  clearInterviewSession,
  createInterviewSession,
  decisionLabels,
  resolveInterviewBenefit,
  riskTypeLabels,
} from '../services/interviewApi.js';

const progressSteps = ['1/4 본인 확인', '2/4 필요 대화', '3/4 의사 확정', '4/4 서명 대기'];
const speakerOptions = [
  { value: 'caregiver', label: '요양보호사' },
  { value: 'senior', label: '어르신' },
  { value: 'unknown', label: '화자 불명' },
];
const speakerNames = {
  caregiver: '요양보호사',
  senior: '어르신',
  unknown: '화자 불명',
};
const dimensionRows = [
  { key: 'coercion', label: '강압성' },
  { key: 'leading_question', label: '유도성' },
  { key: 'voluntary_intent', label: '자발성' },
  { key: 'policy_understanding', label: '정책 이해도' },
  { key: 'intent', label: '신청 의사' },
  { key: 'intent_consistency', label: '의사 일관성' },
  { key: 'deception', label: '기만성' },
  { key: 'policy_consistency', label: '정책 설명 일치' },
];
const dimensionStatusLabels = {
  coercion: { not_observed: '관찰되지 않음', observed: '관찰됨', uncertain: '불확실' },
  leading_question: { not_observed: '관찰되지 않음', observed: '관찰됨', uncertain: '불확실' },
  voluntary_intent: { confirmed: '자발적 확인', not_confirmed: '미확인', uncertain: '불확실' },
  policy_understanding: {
    understood: '이해 확인',
    misunderstood: '오해',
    unclear: '불명확',
    insufficient: '근거 부족',
  },
  intent: { apply: '신청 희망', refuse: '신청 거부', defer: '보류', unclear: '불명확' },
  intent_consistency: {
    consistent: '일관됨',
    changed: '변화 있음',
    unclear: '불명확',
    insufficient: '근거 부족',
  },
  deception: { not_observed: '관찰되지 않음', observed: '관찰됨', uncertain: '불확실' },
  policy_consistency: {
    consistent: '일치',
    contradictory: '모순',
    insufficient_evidence: '근거 부족',
    not_applicable: '검토 불필요',
  },
};
const severeRiskTypes = new Set([
  'direct_coercion',
  'indirect_coercion',
  'deceptive',
  'repeated_pressure',
]);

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
  const interviewBenefit = useMemo(() => resolveInterviewBenefit(benefit), [benefit]);

  const [subStep, setSubStep] = useState(1);
  const [cameraReady, setCameraReady] = useState(false);
  const [matched, setMatched] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [recognizedText, setRecognizedText] = useState('');
  const [speaker, setSpeaker] = useState('');
  const [draftText, setDraftText] = useState('');
  const [turns, setTurns] = useState([]);
  const [sessionRevision, setSessionRevision] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [mockScenario, setMockScenario] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [errorText, setErrorText] = useState('');

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const recognitionRef = useRef(null);
  const activeTtsTextRef = useRef(scenario.step1.ttsText);
  const speakRef = useRef(onSpeakDynamicTts);
  const mountedRef = useRef(true);
  const sessionIdRef = useRef(null);
  const turnTimeRef = useRef({ startedAtMs: null, endedAtMs: null });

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
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      const sessionId = sessionIdRef.current;
      sessionIdRef.current = null;
      if (sessionId) clearInterviewSession(sessionId);
    };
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
    if (
      turnTimeRef.current.startedAtMs != null &&
      turnTimeRef.current.endedAtMs == null
    ) {
      turnTimeRef.current.endedAtMs = Date.now();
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
          setDraftText(trimmed);
          if (typeof onTranscript === 'function') onTranscript(trimmed);
        }
      };
      recognition.onerror = () => {
        if (
          turnTimeRef.current.startedAtMs != null &&
          turnTimeRef.current.endedAtMs == null
        ) {
          turnTimeRef.current.endedAtMs = Date.now();
        }
        setIsListening(false);
      };
      recognition.onend = () => {
        if (
          turnTimeRef.current.startedAtMs != null &&
          turnTimeRef.current.endedAtMs == null
        ) {
          turnTimeRef.current.endedAtMs = Date.now();
        }
        setIsListening(false);
      };

      recognitionRef.current = recognition;
      try {
        recognition.start();
        turnTimeRef.current = { startedAtMs: Date.now(), endedAtMs: null };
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
          '이 브라우저에서는 음성 인식을 사용할 수 없습니다. 아래 입력란에 직접 입력해 주세요.',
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

  const resetDraft = useCallback(() => {
    setDraftText('');
    setRecognizedText('');
    turnTimeRef.current = { startedAtMs: null, endedAtMs: null };
  }, []);

  const clearForMock = useCallback(() => {
    setAnalysis(null);
    setErrorText('');
    setNotice('');
    resetDraft();
  }, [resetDraft]);

  const routeAnalysisBlock = useCallback(
    (result) => {
      const hasSevereRisk = (result?.risk_types || []).some((type) => severeRiskTypes.has(type));
      onVerifyFail?.({
        blockType: hasSevereRisk ? 'coercion' : 'unconfirmed',
        analysis: result,
        mock: false,
        judgmentLabel: '대화 분석: BLOCK (절차 중단)',
        message: result?.reason || '대화 분석 결과 신청 절차를 중단합니다.',
        checkedAt: new Date().toISOString(),
      });
    },
    [onVerifyFail],
  );

  const benefitTitle = benefit?.title || benefit?.name || '선택한 복지 서비스';
  const benefitDescription = benefit?.description || benefit?.summary || '';
  const benefitAgency = benefit?.agencyName || benefit?.agency || '';
  const benefitProcessing = benefit?.processingDays || '';

  const exampleText = useMemo(() => {
    if (!speaker) return '';
    if (subStep === 2) {
      if (speaker === 'caregiver') {
        const parts = [];
        if (benefitDescription) parts.push(`${benefitTitle}는 ${benefitDescription}`);
        if (benefitProcessing || benefitAgency) {
          parts.push(
            `처리기간은 ${benefitProcessing || '안내된 기간'}, 처리기관은 ${benefitAgency || '담당 기관'}이에요`,
          );
        }
        if (!parts.length) return '';
        return `${parts.join('. ')}. 어르신께서 어떻게 생각하시는지 편하게 말씀해 주세요.`;
      }
      if (speaker === 'senior') {
        const parts = [];
        if (benefitDescription) parts.push(`${benefitDescription}라고 들었어요`);
        if (benefitProcessing || benefitAgency) {
          parts.push(
            `${benefitAgency || '담당 기관'}에서 ${benefitProcessing || '안내된 기간'} 안에 처리한다고 이해했어요`,
          );
        }
        if (!parts.length) return '';
        return `${parts.join('. ')}. 제가 직접 ${benefitTitle} 신청을 진행하고 싶어요.`;
      }
      return '';
    }
    if (subStep === 3) {
      if (speaker === 'caregiver') {
        return `${benefitTitle}에 대해 지금 어떻게 생각하고 계세요? 원하시는 대로 편하게 말씀해 주세요.`;
      }
      if (speaker === 'senior') {
        return `제가 직접 ${benefitTitle} 신청을 진행하고 싶어요.`;
      }
    }
    return '';
  }, [benefitAgency, benefitDescription, benefitProcessing, benefitTitle, speaker, subStep]);

  const submitTurn = async () => {
    if (analysisLoading || busy || isListening) return;
    const text = draftText.trim();
    if (!text) {
      setNotice('발화 내용을 입력하거나 마이크로 녹음해 주세요.');
      return;
    }
    if (!speaker) {
      setNotice('말한 사람을 먼저 선택해 주세요.');
      return;
    }
    if (!interviewBenefit) {
      setNotice('이 화면에서는 선택한 복지 서식이 확인되지 않아 실제 분석을 시작할 수 없습니다.');
      return;
    }

    setAnalysisLoading(true);
    setNotice('');
    setErrorText('');
    setMockScenario(null);
    let sessionId = sessionIdRef.current;
    try {
      if (!sessionId) {
        const created = await createInterviewSession({
          benefit: interviewBenefit,
          snapshot: benefit?.policySnapshot || benefit?.snapshot || null,
        });
        if (!mountedRef.current) {
          clearInterviewSession(created?.sessionId);
          return;
        }
        sessionId = created.sessionId;
        sessionIdRef.current = sessionId;
      }

      const startedAtMs = turnTimeRef.current.startedAtMs;
      const endedAtMs =
        turnTimeRef.current.endedAtMs ?? (startedAtMs != null ? Date.now() : null);
      const payload = { speaker, text };
      if (startedAtMs != null && endedAtMs != null && endedAtMs >= startedAtMs) {
        payload.startedAtMs = startedAtMs;
        payload.endedAtMs = endedAtMs;
      }
      const added = await addInterviewTurn(sessionId, payload);
      if (!mountedRef.current) return;
      setTurns((prev) => [...prev, added.turn]);
      if (typeof added.sessionRevision === 'number') {
        setSessionRevision(added.sessionRevision);
      }
      resetDraft();
      setSpeaker('');

      const result = await analyzeInterviewSession(sessionId);
      if (!mountedRef.current) return;
      if (typeof result?.sessionRevision === 'number') {
        setSessionRevision(result.sessionRevision);
      }
      setAnalysis(result);
      if (result?.decision === 'BLOCK') {
        routeAnalysisBlock(result);
      }
    } catch (error) {
      if (mountedRef.current) {
        setAnalysis(null);
        setErrorText(error?.message || '대화 분석 중 오류가 발생했습니다.');
      }
    } finally {
      if (mountedRef.current) setAnalysisLoading(false);
    }
  };

  const triggerStep2Pass = () => {
    clearForMock();
    setMockScenario('pass');
  };

  const triggerCoachWarning = () => {
    clearForMock();
    setMockScenario('coach');
    activeTtsTextRef.current = scenario.coach.ttsText;
    speakRef.current?.(scenario.coach.ttsText);
  };

  const triggerUnconfirmedBlock = () => {
    clearForMock();
    setMockScenario('unconfirmed');
    onVerifyFail?.({
      blockType: 'unconfirmed',
      mock: true,
      judgmentLabel: '모의 시연: BLOCK (실제 대화 분석 아님)',
      message: '어르신의 자발적 신청 의사가 확인되지 않은 시연 장면입니다.',
      transcript: scenario.step2.scripts.unconfirmed.senior,
      caregiverUtterance: scenario.step2.scripts.unconfirmed.caregiver,
      checkedAt: new Date().toISOString(),
    });
  };

  const triggerCoercionBlock = () => {
    clearForMock();
    setMockScenario('coercion');
    onVerifyFail?.({
      blockType: 'coercion',
      mock: true,
      judgmentLabel: '모의 시연: BLOCK (실제 대화 분석 아님)',
      message: '강압적 유도 장면을 보여 주기 위한 모의 시연입니다.',
      transcript: scenario.step2.scripts.coercion.senior,
      caregiverUtterance: scenario.step2.scripts.coercion.caregiver,
      checkedAt: new Date().toISOString(),
    });
  };

  const handleStep3MockPass = () => {
    clearForMock();
    setMockScenario('pass');
  };

  const handleFinalVerify = async () => {
    if (busy || analysisLoading) return;
    if (mockScenario === 'pass' && !latestPass) {
      setErrorText('모의 시연 PASS는 화면 확인용이며 실제 신청 단계로 진행되지 않습니다. 실제 대화 분석에서 PASS를 확인해 주세요.');
      return;
    }
    setBusy(true);
    setErrorText('');
    stopListening();
    try {
      if (!sessionIdRef.current) {
        setErrorText('실제 대화 분석 기록이 없어 신청 단계로 진행할 수 없습니다. 대화를 추가하고 분석해 주세요.');
        setBusy(false);
        return;
      }
      const latest = await analyzeInterviewSession(sessionIdRef.current);
      if (!mountedRef.current) return;
      if (typeof latest?.sessionRevision === 'number') {
        setSessionRevision(latest.sessionRevision);
      }
      setAnalysis(latest);
      const latestFresh =
        latest?.analysisAvailable !== false &&
        latest?.decision === 'PASS' &&
        latest?.turnCount === turns.length &&
        (latest?.sessionRevision == null ||
          sessionRevision == null ||
          latest.sessionRevision === sessionRevision);
      if (!latestFresh) {
        setErrorText('최신 대화 분석이 PASS가 아니거나 분석되지 않은 발화가 남아 있어 신청 단계로 진행할 수 없습니다. 안내에 따라 다시 확인해 주세요.');
        if (latest?.decision === 'BLOCK') routeAnalysisBlock(latest);
        setBusy(false);
        return;
      }
      onVerifySuccess?.({
        success: true,
        verified: matched,
        livenessPassed: matched,
        intentConfirmed: true,
        analysis: latest,
        checkedAt: new Date().toISOString(),
        mock: false,
      });
    } catch (error) {
      if (mountedRef.current) {
        setBusy(false);
        setErrorText(error?.message || '최종 확인 중 오류가 발생했습니다. 다시 시도해 주세요.');
      }
    }
  };

  const handleBack = () => {
    if (subStep > 1) {
      stopListening();
      resetDraft();
      setSpeaker('');
      setSubStep((prev) => prev - 1);
      return;
    }
    onBack?.();
  };

  const handleReplayTts = () => {
    onReplayTts?.(activeTtsTextRef.current);
  };

  const analysisFresh = Boolean(analysis) &&
    analysis.turnCount === turns.length &&
    (analysis.sessionRevision == null ||
      sessionRevision == null ||
      analysis.sessionRevision === sessionRevision);
  const latestPass =
    analysis?.analysisAvailable !== false &&
    analysis?.decision === 'PASS' &&
    analysisFresh;
  const canAdvance =
    !busy &&
    !analysisLoading &&
    (latestPass || mockScenario === 'pass');
  const canFinalVerify = !busy && !analysisLoading && latestPass;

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
      disabled={analysisLoading || busy}
      className="btn-press-calm flex min-h-[56px] w-full items-center justify-center gap-2 rounded-[16px] text-[18px] font-bold disabled:opacity-40"
      style={{
        backgroundColor: isListening ? '#F04452' : '#E8F3FF',
        color: isListening ? '#FFFFFF' : '#1B64DA',
      }}
    >
      {isListening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
      {isListening ? listeningLabel : idleLabel}
    </button>
  );

  const renderAnalysisResult = () => {
    if (analysisLoading) {
      return (
        <InfoCard
          title="실제 대화 분석 중"
          summary="대화 기록과 정책 근거를 바탕으로 항목별 분석 결과를 확인하고 있습니다."
        />
      );
    }
    const stale = Boolean(analysis) && !analysisFresh;
    if (!analysis || stale) {
      if (stale) {
        return (
          <InfoCard
            title="대화 내용이 변경되었습니다"
            summary="새 발화가 추가되어 이전 분석 결과는 더 이상 유효하지 않습니다. 현재 대화를 다시 분석해야 다음 단계로 진행할 수 있습니다."
          />
        );
      }
      if (!errorText) return null;
      return (
        <div role="alert" className="flex items-start gap-2 rounded-[16px] bg-[#F04452]/10 p-4">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#F04452]" aria-hidden="true" />
          <p className="text-[18px] font-semibold leading-[1.5] text-[#F04452]">{errorText}</p>
        </div>
      );
    }

    const decision = analysis.decision;
    const available = analysis.analysisAvailable !== false;
    const decisionTone = {
      PASS: { bg: '#00C47114', border: '#00C4714D', color: '#008A52' },
      RETRY: { bg: '#3182F614', border: '#3182F64D', color: '#1B64DA' },
      HOLD: { bg: '#F59E0B14', border: '#F59E0B4D', color: '#B45309' },
      BLOCK: { bg: '#F0445214', border: '#F044524D', color: '#F04452' },
    }[decision] || { bg: '#F2F4F6', border: '#E5E8EB', color: '#4E5968' };

    return (
      <div className="flex flex-col gap-4">
        {!available && (
          <div role="alert" className="rounded-[16px] bg-[#F04452]/10 p-4 text-[18px] font-semibold leading-[1.5] text-[#F04452]">
            AI 분석을 완료하지 못했습니다. 자동으로 통과하지 않으며 추가 확인이 필요합니다.
          </div>
        )}
        <div
          className="rounded-[20px] border p-5"
          style={{ backgroundColor: decisionTone.bg, borderColor: decisionTone.border }}
        >
          <p className="text-[15px] font-bold text-[#4E5968]">실제 대화 분석 결과</p>
          <p className="mt-1 text-[22px] font-bold" style={{ color: decisionTone.color }}>
            {decision} · {decisionLabels[decision] || decision}
          </p>
          <p className="mt-2 text-[18px] font-medium leading-[1.5] text-[#191F28]">
            {analysis.reason}
          </p>
          {analysis.risk_types?.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              {analysis.risk_types.map((type) => (
                <span
                  key={type}
                  className="rounded-full bg-white px-3 py-1.5 text-[15px] font-bold text-[#F04452]"
                >
                  {riskTypeLabels[type] || type}
                </span>
              ))}
            </div>
          )}
        </div>

        {analysis.follow_up && (
          <CaregiverGuideBanner message={analysis.follow_up} />
        )}

        {available && (
          <InfoCard title="항목별 분석">
            <dl className="flex flex-col gap-2.5">
              {dimensionRows.map(({ key, label }) => {
                const item = analysis[key];
                if (!item) return null;
                let statusText = dimensionStatusLabels[key]?.[item.status] || item.status;
                if (key === 'policy_consistency' && item.source_conflict) {
                  statusText = '정책 자료 충돌 · 재확인 필요';
                }
                return (
                  <div key={key} className="flex items-start justify-between gap-3">
                    <dt className="text-[18px] font-semibold text-[#4E5968]">{label}</dt>
                    <dd className="text-right text-[18px] font-bold text-[#191F28]">{statusText}</dd>
                  </div>
                );
              })}
            </dl>
            {analysis.coercion?.reason || analysis.policy_consistency?.reason ? (
              <div className="mt-4 rounded-[16px] bg-white p-4 text-[17px] leading-[1.5] text-[#4E5968]">
                {analysis.coercion?.reason && <p>강압성: {analysis.coercion.reason}</p>}
                {analysis.policy_consistency?.reason && (
                  <p className={analysis.coercion?.reason ? 'mt-2' : ''}>
                    정책 설명: {analysis.policy_consistency.reason}
                  </p>
                )}
              </div>
            ) : null}
          </InfoCard>
        )}

        {analysis.evidence?.length > 0 && (
          <InfoCard title="판단 근거 발화" summary="실제 대화에서 확인된 발췌 내용입니다.">
            <ul className="flex flex-col gap-3">
              {analysis.evidence.slice(0, 8).map((item, index) => (
                <li key={`${item.turnId}-${item.source}-${index}`} className="rounded-[16px] bg-white p-4">
                  <p className="text-[15px] font-bold text-[#4E5968]">
                    {item.speakerLabel || speakerNames[item.speaker] || '화자 불명'}
                    {item.source === 'keyword' ? ' · 키워드 신호' : ''}
                  </p>
                  <p className="mt-1 text-[18px] font-semibold leading-[1.5] text-[#191F28]">
                    “{item.quote}”
                  </p>
                </li>
              ))}
            </ul>
          </InfoCard>
        )}
      </div>
    );
  };

  const renderConversationCollector = () => (
    <div className="anim-stagger mt-5 flex flex-col gap-4" style={{ '--stagger-index': 3 }}>
      <InfoCard
        title="이번 상담 대화 기록"
        summary={
          turns.length
            ? `총 ${turns.length}개 발화가 시간순으로 기록되었습니다.`
            : '아직 기록된 대화가 없습니다. 요양보호사와 어르신의 발화를 순서대로 추가해 주세요.'
        }
      >
        {turns.length > 0 && (
          <ol className="flex flex-col gap-3">
            {turns.map((turn) => (
              <li key={turn.turnId} className="rounded-[16px] bg-white p-4">
                <p className="text-[15px] font-bold text-[#1B64DA]">
                  {speakerNames[turn.speaker] || '화자 불명'}
                </p>
                <p className="mt-1 text-[18px] leading-[1.5] text-[#191F28]">{turn.text}</p>
              </li>
            ))}
          </ol>
        )}
      </InfoCard>

      <InfoCard
        title="대화 발화 추가"
        summary="말하는 사람을 고른 뒤 마이크로 녹음하거나 직접 입력해 주세요. 입력한 대화는 실제 AI 분석에 사용됩니다."
      >
        <div className="flex flex-col gap-2">
          <p className="text-[18px] font-bold text-[#191F28]">말하는 사람</p>
          {speakerOptions.map((option) => (
            <SelectButton
              key={option.value}
              selected={speaker === option.value}
              onClick={() => {
                setSpeaker(option.value);
                setNotice('');
              }}
              disabled={analysisLoading || busy}
              className="min-h-[56px] py-3 text-[18px]"
            >
              {option.label}
            </SelectButton>
          ))}
        </div>

        <div className="mt-4">
          {renderMicButton((text) => setDraftText(text), '마이크로 발화 녹음', '마이크 중지')}
        </div>
        {isListening && renderVoiceWave()}

        <label className="mt-4 block text-[18px] font-bold text-[#191F28]">
          발화 내용
          <textarea
            value={draftText}
            onChange={(event) => setDraftText(event.target.value)}
            rows={3}
            maxLength={600}
            placeholder="인식된 발화를 확인하거나 직접 입력해 주세요."
            className="mt-2 w-full rounded-[16px] bg-white p-4 text-[18px] font-medium leading-[1.5] text-[#191F28] outline-none focus:ring-2 focus:ring-[#3182F6]"
          />
        </label>

        <div className="mt-3 flex flex-col gap-3">
          <button
            type="button"
            onClick={() => {
              if (exampleText) {
                setDraftText(exampleText);
                setNotice('');
              }
            }}
            disabled={!speaker || !exampleText || analysisLoading || busy}
            className="btn-press-calm flex min-h-[56px] w-full items-center justify-center rounded-[16px] bg-[#F2F4F6] px-4 text-[18px] font-bold text-[#4E5968] disabled:opacity-40"
          >
            예시 문장 넣기 (확인 후 추가)
          </button>
          <button
            type="button"
            onClick={submitTurn}
            disabled={analysisLoading || busy || isListening || !draftText.trim() || !speaker}
            className="btn-press-calm flex min-h-[60px] w-full items-center justify-center rounded-[16px] bg-[#3182F6] px-4 text-[19px] font-bold text-white active:bg-[#1B64DA] disabled:opacity-40"
          >
            {analysisLoading ? '대화 분석 중…' : '발화 추가하고 실제 분석'}
          </button>
        </div>
        {notice && <p className="mt-3 text-[17px] leading-[1.5] text-[#8B95A1]">{notice}</p>}
      </InfoCard>

      {errorText && analysis && (
        <div role="alert" className="flex items-start gap-2 rounded-[16px] bg-[#F04452]/10 p-4">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#F04452]" aria-hidden="true" />
          <p className="text-[18px] font-semibold leading-[1.5] text-[#F04452]">{errorText}</p>
        </div>
      )}
      {renderAnalysisResult()}
    </div>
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
              resetDraft();
              setSpeaker('');
              setMatched(true);
              setSubStep(2);
            }}
          />
        </div>
      )}

      {subStep === 2 && (
        <div className="mt-5 flex flex-col gap-4">
          <div>
            <OntologyBadge>{scenario.step2.screenSub}</OntologyBadge>
          </div>

          {mockScenario === 'coach' && (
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
                    모의 시연 · 유도성 표현 장면 (실제 분석 아님)
                  </p>
                  <p className="mt-2 text-[18px] font-medium leading-[1.5]">
                    실제 분석에서는 아래 대화 발화 추가 영역에서 확인된 결과만 표시합니다.
                  </p>
                </div>
              </div>
            </div>
          )}

          {mockScenario === 'pass' && !analysis && (
            <div className="rounded-[20px] border border-[#00C471]/30 bg-[#00C471]/10 p-5">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-6 w-6 shrink-0 text-[#00C471]" aria-hidden="true" />
                <p className="text-[18px] font-bold text-[#191F28]">
                  모의 시연 · PASS 장면 (실제 대화 분석 아님)
                </p>
              </div>
              <p className="mt-2 text-[18px] font-medium leading-[1.5] text-[#4E5968]">
                이 결과는 실제 LLM 분석 결과가 아닙니다. 실제 분석은 발화를 추가하면 표시됩니다.
              </p>
            </div>
          )}

          {renderConversationCollector()}

          <div className="flex flex-col gap-3">
            <p className="text-[18px] font-bold text-[#4E5968]">모의 시연 · 실제 분석 아님</p>

            <SelectButton
              selected={mockScenario === 'pass'}
              onClick={triggerStep2Pass}
              disabled={analysisLoading || busy}
              className="min-h-[56px] text-[18px]"
            >
              🟢 모의 A · 통과 장면
            </SelectButton>

            <SelectButton
              selected={mockScenario === 'coach'}
              onClick={triggerCoachWarning}
              disabled={analysisLoading || busy}
              className="min-h-[56px] text-[18px]"
            >
              🟠 모의 C-1 · 유도 감지 장면
            </SelectButton>

            <SelectButton
              selected={false}
              onClick={triggerUnconfirmedBlock}
              disabled={analysisLoading || busy}
              className="min-h-[56px] text-[18px]"
            >
              🔴 모의 B · 의사 미확인 장면
            </SelectButton>

            <SelectButton
              selected={false}
              onClick={triggerCoercionBlock}
              disabled={analysisLoading || busy}
              className="min-h-[56px] text-[18px]"
            >
              🚨 모의 C-2 · 강압·재촉 장면
            </SelectButton>
          </div>

          <BottomCTA
            label="3/4 최종 신청 의사 확인으로"
            disabled={!canAdvance}
            onClick={() => {
              stopListening();
              resetDraft();
              setSpeaker('');
              setSubStep(3);
            }}
          />
        </div>
      )}

      {subStep === 3 && (
        <div className="mt-5 flex flex-col gap-4">
          <div>
            <OntologyBadge>{scenario.step3.screenSub}</OntologyBadge>
          </div>

          {renderConversationCollector()}

          <div className="flex flex-col gap-3">
            <p className="text-[18px] font-bold text-[#4E5968]">모의 시연 · 실제 분석 아님</p>

            <SelectButton
              selected={mockScenario === 'pass'}
              onClick={handleStep3MockPass}
              disabled={analysisLoading || busy}
              className="min-h-[56px] text-[18px]"
            >
              <span className="flex items-center gap-2">
                {mockScenario === 'pass' && (
                  <CheckCircle2 className="h-5 w-5 shrink-0 text-[#00C471]" aria-hidden="true" />
                )}
                <span>모의 PASS로 표시 (실제 분석 아님)</span>
              </span>
            </SelectButton>

            <button
              type="button"
              onClick={triggerUnconfirmedBlock}
              disabled={analysisLoading || busy}
              className="btn-press-calm flex min-h-[56px] w-full items-center justify-center rounded-[16px] bg-[#F2F4F6] px-4 text-[18px] font-bold text-[#4E5968] disabled:opacity-40"
            >
              모의 B · 의사 미확인 장면
            </button>

            <button
              type="button"
              onClick={triggerCoercionBlock}
              disabled={analysisLoading || busy}
              className="btn-press-calm flex min-h-[56px] w-full items-center justify-center rounded-[16px] bg-[#F04452]/10 px-4 text-[18px] font-bold text-[#F04452] disabled:opacity-40"
            >
              모의 C-2 · 강압 감지 장면
            </button>
          </div>

          {mockScenario === 'pass' && !latestPass && (
            <div
              role="note"
              className="rounded-[16px] bg-[#F2F4F6] p-4 text-[17px] font-semibold leading-[1.5] text-[#4E5968]"
            >
              모의 시연 PASS는 화면 확인용이며 실제 신청 승인이나 다음 신청 단계로 이어지지 않습니다. 실제 대화 분석에서 PASS가 확인되어야 최종 신청을 진행할 수 있습니다.
            </div>
          )}

          <BottomCTA
            label="4/4 서명 및 신청서 작성으로"
            onClick={handleFinalVerify}
            disabled={!canFinalVerify}
            loading={busy}
          />
        </div>
      )}
    </PageContainer>
  );
}
