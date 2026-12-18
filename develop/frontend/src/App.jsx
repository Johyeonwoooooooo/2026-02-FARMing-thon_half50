import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import LegacyAppView from './views/LegacyAppView.jsx';
import SeniorListView from './views/SeniorListView.jsx';
import BenefitDetailView from './views/BenefitDetailView.jsx';
import IdScanView from './views/IdScanView.jsx';
import CameraGuideView from './views/CameraGuideView.jsx';
import FaceVoiceVerifyView from './views/FaceVoiceVerifyView.jsx';
import IntentFailedView from './views/IntentFailedView.jsx';
import SignatureView from './views/SignatureView.jsx';
import FaxSendingView from './views/FaxSendingView.jsx';
import ReceiptView from './views/ReceiptView.jsx';

import { mockSeniors } from './data/mockWelfareData.js';
import {
  createFallbackApplicationDocument,
  sendFaxAndNotifyGuardian,
} from './services/welfareApi.js';
import {
  guideTexts,
  playGuideMessage,
  playStepGuideAudio,
  stopGuideAudio,
} from './utils/guideAudio.js';
import { buildScenarioCopy } from './utils/scenarioHelper.js';

const demoSteps = [
  { key: '0', label: '0 기존앱' },
  { key: '1', label: '1 목록' },
  { key: '2', label: '2 혜택' },
  { key: '3', label: '3 신분증' },
  { key: '4', label: '4 가이드' },
  { key: '5', label: '5 안면·음성' },
  { key: '5-B', label: '5-B 의사중단' },
  { key: '5-C', label: '5-C 강압차단' },
  { key: '6', label: '6 서명' },
  { key: '7', label: '7 팩스 발송' },
  { key: '8', label: '8 완료' },
];

const deviceOuterWidth = 421;
const deviceOuterHeight = 880;
const jumpBarReservedHeight = 56;
const defaultDemoTimestamp = '2026-02-18T10:30:00+09:00';

export default function App() {
  const [currentStep, setCurrentStep] = useState('0');
  const [selectedSenior, setSelectedSenior] = useState(null);
  const [selectedBenefit, setSelectedBenefit] = useState(null);
  const [ocrData, setOcrData] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const [failureInfo, setFailureInfo] = useState(null);
  const [voiceConsentAt, setVoiceConsentAt] = useState(null);
  const [applicationDoc, setApplicationDoc] = useState(null);
  const [faxSubState, setFaxSubState] = useState('ready');
  const [faxProgress, setFaxProgress] = useState({
    activeStepIndex: 0,
    completedSteps: 0,
    pageSent: 0,
  });
  const [isAutoTtsEnabled, setIsAutoTtsEnabled] = useState(true);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isJumpBarOpen, setIsJumpBarOpen] = useState(false);
  const [clock, setClock] = useState('');
  const [scale, setScale] = useState(1);

  const screenScrollRef = useRef(null);
  const firstSpeechRef = useRef(true);
  const faxRunIdRef = useRef(0);
  const faxNavTimerRef = useRef(null);
  const dynamicTtsTextRef = useRef('');

  useEffect(() => {
    return () => {
      applicationDoc?.documents?.forEach((doc) => URL.revokeObjectURL(doc.pdfUrl));
    };
  }, [applicationDoc]);

  const activeSenior = selectedSenior || mockSeniors[0];
  const activeBenefit = selectedBenefit || activeSenior.recommendedBenefits?.[0] || {};

  const activeOcrData = useMemo(
    () =>
      ocrData || {
        seniorId: activeSenior.id,
        name: activeSenior.name,
        maskedRrn: activeSenior.maskedRrn,
        address: activeSenior.address,
        documentType: '주민등록증',
        confidence: 0.98,
      },
    [ocrData, activeSenior],
  );

  const activeApplicationDoc = useMemo(
    () =>
      applicationDoc ||
      createFallbackApplicationDocument({
        senior: activeSenior,
        benefit: activeBenefit,
        ocrData: activeOcrData,
        voiceConsentAt: voiceConsentAt || defaultDemoTimestamp,
      }),
    [applicationDoc, activeSenior, activeBenefit, activeOcrData, voiceConsentAt],
  );

  const activeReceipt = useMemo(
    () =>
      receipt || {
        success: true,
        faxJobId: `FAX-DEMO-2026-${activeSenior.id}`,
        receiptId: `FAX-DEMO-2026-${activeSenior.id}`,
        status: 'SENT',
        faxStatus: 'SENT',
        recipientOrg: activeBenefit.agencyName || activeSenior.communityCenter,
        destinationAgency: activeBenefit.agencyName || activeSenior.communityCenter,
        recipientFaxNumber: '02-000-0000',
        faxNumber: '02-000-0000',
        pageCount: 2,
        transmittedAt: defaultDemoTimestamp,
        sentAt: defaultDemoTimestamp,
        auditHash: activeApplicationDoc.auditHash,
        pdfUrl: activeApplicationDoc.pdfUrl || '',
        hasSignature: true,
        guardianNotified: true,
        guardianName: activeSenior.guardianName,
        guardianPhone: activeSenior.guardianPhone,
        seniorName: activeSenior.name,
        benefitTitle: activeBenefit.title,
      },
    [receipt, activeSenior, activeBenefit, activeApplicationDoc],
  );

  const scenarioCopy = useMemo(
    () => buildScenarioCopy({ seniorName: activeSenior?.name, benefit: activeBenefit }),
    [activeSenior, activeBenefit],
  );

  const activeFailureInfo = useMemo(() => {
    if (currentStep === '5-C') {
      if (failureInfo?.blockType === 'coercion') return failureInfo;
      return {
        success: false,
        verified: false,
        intentConfirmed: false,
        blockType: 'coercion',
        errorCode: 'COERCION_DETECTED',
        judgmentLabel: '모의 시연: BLOCK (실제 대화 분석 아님)',
        message: '신청 과정에서 강압적 유도 및 재촉 정황이 감지되었습니다.',
        caregiverUtterance: scenarioCopy.step2.scripts.coercion.caregiver,
        transcript: scenarioCopy.step2.scripts.coercion.senior,
        checkedAt: defaultDemoTimestamp,
      };
    }

    if (failureInfo && failureInfo.blockType !== 'coercion') {
      return {
        ...failureInfo,
        blockType: 'unconfirmed',
      };
    }

    return {
      success: false,
      verified: false,
      intentConfirmed: false,
      blockType: 'unconfirmed',
      errorCode: 'INTENT_NOT_CONFIRMED',
      judgmentLabel: '모의 시연: BLOCK (실제 대화 분석 아님)',
      message: '어르신의 자발적 신청 의사가 확인되지 않았습니다.',
      transcript: scenarioCopy.step2.scripts.unconfirmed.senior,
      checkedAt: defaultDemoTimestamp,
    };
  }, [currentStep, failureInfo, scenarioCopy]);

  useEffect(() => {
    const tick = () => {
      const now = new Date();
      const hh = String(now.getHours()).padStart(2, '0');
      const mm = String(now.getMinutes()).padStart(2, '0');
      setClock(`${hh}:${mm}`);
    };
    tick();
    const timer = setInterval(tick, 1000 * 15);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const computeScale = () => {
      const reserved = isJumpBarOpen ? jumpBarReservedHeight : 0;
      const availableWidth = window.innerWidth - 24;
      const availableHeight = window.innerHeight - reserved - 24;
      const next = Math.max(
        0.2,
        Math.min(1, availableWidth / deviceOuterWidth, availableHeight / deviceOuterHeight),
      );
      setScale(next);
    };

    computeScale();

    const observer = new ResizeObserver(computeScale);
    observer.observe(document.documentElement);
    if (document.body) observer.observe(document.body);

    window.addEventListener('resize', computeScale);
    window.addEventListener('orientationchange', computeScale);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', computeScale);
      window.removeEventListener('orientationchange', computeScale);
    };
  }, [isJumpBarOpen]);

  const playDynamicTts = useCallback(
    (text, force = false) => {
      const target = typeof text === 'string' && text.trim() ? text.trim() : '';
      if (target) {
        dynamicTtsTextRef.current = target;
      }
      if (!target) return;
      if (!force && !isAutoTtsEnabled) return;

      playGuideMessage(target, {
        onPlay: () => setIsSpeaking(true),
        onEnd: () => setIsSpeaking(false),
        onError: () => setIsSpeaking(false),
      });
    },
    [isAutoTtsEnabled],
  );

  const handleSpeakDynamicTts = useCallback(
    (text) => {
      playDynamicTts(text, false);
    },
    [playDynamicTts],
  );

  useEffect(() => {
    if (firstSpeechRef.current) {
      firstSpeechRef.current = false;
      if (currentStep === '0') return;
    }
    if (!isAutoTtsEnabled || currentStep === '0') {
      stopGuideAudio(() => setIsSpeaking(false));
      return;
    }

    if (currentStep === '5') {
      return () => {
        stopGuideAudio(() => setIsSpeaking(false));
      };
    }

    const dynamicTtsByStep = {
      '5-B': scenarioCopy.blockUnconfirmed.ttsText,
      '5-C': scenarioCopy.blockCoercion.ttsText,
      '6': scenarioCopy.step4.ttsText,
      '8': scenarioCopy.complete.ttsText,
    };

    if (dynamicTtsByStep[currentStep]) {
      playGuideMessage(dynamicTtsByStep[currentStep], {
        onPlay: () => setIsSpeaking(true),
        onEnd: () => setIsSpeaking(false),
        onError: () => setIsSpeaking(false),
      });
      return () => {
        stopGuideAudio(() => setIsSpeaking(false));
      };
    }

    if (!guideTexts[currentStep]) return;

    playStepGuideAudio(currentStep, {
      onPlay: () => setIsSpeaking(true),
      onEnd: () => setIsSpeaking(false),
      onError: () => setIsSpeaking(false),
    });

    return () => {
      stopGuideAudio(() => setIsSpeaking(false));
    };
  }, [currentStep, isAutoTtsEnabled, scenarioCopy]);

  useEffect(() => {
    const stopAudioPlayback = () => {
      stopGuideAudio(() => setIsSpeaking(false));
    };

    const handleVisibilityChange = () => {
      if (document.hidden) {
        stopAudioPlayback();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    window.addEventListener('pagehide', stopAudioPlayback);

    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      window.removeEventListener('pagehide', stopAudioPlayback);
      stopAudioPlayback();
    };
  }, []);

  useEffect(
    () => () => {
      if (faxNavTimerRef.current) {
        clearTimeout(faxNavTimerRef.current);
        faxNavTimerRef.current = null;
      }
    },
    [],
  );

  const handleReplayTts = useCallback(
    (overrideText) => {
      if (currentStep === '5') {
        const text =
          typeof overrideText === 'string' && overrideText.trim()
            ? overrideText
            : dynamicTtsTextRef.current || scenarioCopy.step1.ttsText;
        playDynamicTts(text, true);
        return;
      }

      const dynamicTtsByStep = {
        '5-B': scenarioCopy.blockUnconfirmed.ttsText,
        '5-C': scenarioCopy.blockCoercion.ttsText,
        '6': scenarioCopy.step4.ttsText,
        '8': scenarioCopy.complete.ttsText,
      };

      if (dynamicTtsByStep[currentStep]) {
        playDynamicTts(dynamicTtsByStep[currentStep], true);
        return;
      }

      if (!guideTexts[currentStep]) return;
      playStepGuideAudio(currentStep, {
        onPlay: () => setIsSpeaking(true),
        onEnd: () => setIsSpeaking(false),
        onError: () => setIsSpeaking(false),
      });
    },
    [currentStep, playDynamicTts, scenarioCopy],
  );

  const handleToggleTts = useCallback(() => {
    setIsAutoTtsEnabled((prev) => {
      if (prev) {
        stopGuideAudio(() => setIsSpeaking(false));
      }
      return !prev;
    });
  }, []);

  const handleCollapseJumpBar = useCallback(() => {
    stopGuideAudio(() => setIsSpeaking(false));
    setIsJumpBarOpen(false);
  }, []);

  const goToStep = useCallback((step) => {
    faxRunIdRef.current += 1;
    if (faxNavTimerRef.current) {
      clearTimeout(faxNavTimerRef.current);
      faxNavTimerRef.current = null;
    }
    setFaxSubState('ready');
    setFaxProgress({ activeStepIndex: 0, completedSteps: 0, pageSent: 0 });
    stopGuideAudio(() => setIsSpeaking(false));
    setCurrentStep(step);
    if (screenScrollRef.current) screenScrollRef.current.scrollTop = 0;
  }, []);

  const handleChangeFaxSubState = useCallback((nextState) => {
    faxRunIdRef.current += 1;
    if (faxNavTimerRef.current) {
      clearTimeout(faxNavTimerRef.current);
      faxNavTimerRef.current = null;
    }
    setFaxSubState(nextState);
    if (screenScrollRef.current) screenScrollRef.current.scrollTop = 0;
  }, []);

  const handleStartAssistant = useCallback(() => goToStep('1'), [goToStep]);

  const handleSelectSenior = useCallback(
    (senior) => {
      setSelectedSenior(senior);
      setSelectedBenefit(null);
      setOcrData(null);
      setReceipt(null);
      setFailureInfo(null);
      setVoiceConsentAt(null);
      setApplicationDoc(null);
      goToStep('2');
    },
    [goToStep],
  );

  const handleSelectBenefit = useCallback((benefit) => {
    setSelectedBenefit(benefit);
  }, []);

  const handleStartApplication = useCallback(
    (benefit) => {
      setApplicationDoc(null);
      setReceipt(null);
      setOcrData(null);
      setVoiceConsentAt(null);
      if (benefit) setSelectedBenefit(benefit);
      goToStep('3');
    },
    [goToStep],
  );
  const handleScanConfirmed = useCallback(
    (data) => {
      if (data) setOcrData(data);
      goToStep('4');
    },
    [goToStep],
  );
  const handleCameraReady = useCallback(() => goToStep('5'), [goToStep]);

  const handleVerifySuccess = useCallback(
    (result) => {
      // Mock scenario results must never create actual verification/consent state.
      if (result?.mock) return;
      setVoiceConsentAt(result?.checkedAt || new Date().toISOString());
      goToStep('6');
    },
    [goToStep],
  );

  const handleJumpToStep = useCallback(
    (stepKey) => {
      if (stepKey === '5-C') {
        setFailureInfo({
          success: false,
          verified: false,
          intentConfirmed: false,
          blockType: 'coercion',
          errorCode: 'COERCION_DETECTED',
          judgmentLabel: '모의 시연: BLOCK (실제 대화 분석 아님)',
          message: '신청 과정에서 강압적 유도 및 재촉 정황이 감지되었습니다.',
          caregiverUtterance: scenarioCopy.step2.scripts.coercion.caregiver,
          transcript: scenarioCopy.step2.scripts.coercion.senior,
          checkedAt: defaultDemoTimestamp,
        });
      } else if (stepKey === '5-B') {
        setFailureInfo({
          success: false,
          verified: false,
          intentConfirmed: false,
          blockType: 'unconfirmed',
          errorCode: 'INTENT_NOT_CONFIRMED',
          judgmentLabel: '모의 시연: BLOCK (실제 대화 분석 아님)',
          message: '어르신의 자발적 신청 의사가 확인되지 않았습니다.',
          transcript: scenarioCopy.step2.scripts.unconfirmed.senior,
          checkedAt: defaultDemoTimestamp,
        });
      }
      goToStep(stepKey);
    },
    [goToStep, scenarioCopy],
  );

  const handleVerifyFail = useCallback(
    (info) => {
      const blockType = info?.blockType === 'coercion' ? 'coercion' : 'unconfirmed';
      setFailureInfo({ ...(info || {}), blockType });
      goToStep(blockType === 'coercion' ? '5-C' : '5-B');
    },
    [goToStep],
  );

  const handleDocumentReady = useCallback(
    (generatedDoc) => {
      if (generatedDoc) setApplicationDoc(generatedDoc);
      goToStep('7');
    },
    [goToStep],
  );

  const handleFaxComplete = useCallback(
    (sentReceipt) => {
      if (sentReceipt) setReceipt(sentReceipt);
      goToStep('8');
    },
    [goToStep],
  );

  const handleStartFaxTransmission = useCallback(
    async (busyFlag) => {
      faxRunIdRef.current += 1;
      const currentRunId = faxRunIdRef.current;

      if (faxNavTimerRef.current) {
        clearTimeout(faxNavTimerRef.current);
        faxNavTimerRef.current = null;
      }

      setFaxProgress({ activeStepIndex: 0, completedSteps: 0, pageSent: 0 });
      setFaxSubState('sending');
      if (screenScrollRef.current) screenScrollRef.current.scrollTop = 0;

      let result = null;
      try {
        result = await sendFaxAndNotifyGuardian(activeApplicationDoc, {
          simulateBusy: busyFlag,
          onProgress: (stepIndex, sentCount) => {
            if (faxRunIdRef.current !== currentRunId) return;
            setFaxProgress({
              activeStepIndex: stepIndex,
              completedSteps: stepIndex,
              pageSent: sentCount || 0,
            });
          },
        });
      } catch (err) {
        result = { success: false };
      }

      if (faxRunIdRef.current !== currentRunId) return;

      if (result?.success) {
        setFaxProgress({ activeStepIndex: 3, completedSteps: 4, pageSent: result.pageCount });
        faxNavTimerRef.current = setTimeout(() => {
          if (faxRunIdRef.current !== currentRunId) return;
          handleFaxComplete(result);
        }, 600);
      } else {
        setFaxSubState('failed');
        if (screenScrollRef.current) screenScrollRef.current.scrollTop = 0;
      }
    },
    [activeApplicationDoc, handleFaxComplete],
  );

  const handleReturnToList = useCallback(() => {
    setApplicationDoc(null);
    setReceipt(null);
    goToStep('1');
  }, [goToStep]);

  const handleBack = useCallback(
    (target) => {
      if (typeof target === 'string') goToStep(target);
    },
    [goToStep],
  );

  const sharedTtsProps = {
    onReplayTts: handleReplayTts,
    isSpeaking,
  };

  const renderStep = () => {
    switch (currentStep) {
      case '0':
        return <LegacyAppView onStartAssistant={handleStartAssistant} />;
      case '1':
        return (
          <SeniorListView
            onSelectSenior={handleSelectSenior}
            onBack={() => handleBack('0')}
            {...sharedTtsProps}
          />
        );
      case '2':
        return (
          <BenefitDetailView
            senior={activeSenior}
            selectedBenefit={activeBenefit}
            onSelectBenefit={handleSelectBenefit}
            onStartApplication={handleStartApplication}
            onBack={() => handleBack('1')}
            {...sharedTtsProps}
          />
        );
      case '3':
        return (
          <IdScanView
            senior={activeSenior}
            onScanConfirmed={handleScanConfirmed}
            onBack={() => handleBack('2')}
            {...sharedTtsProps}
          />
        );
      case '4':
        return (
          <CameraGuideView
            senior={activeSenior}
            onReady={handleCameraReady}
            onBack={() => handleBack('3')}
            {...sharedTtsProps}
          />
        );
      case '5':
        return (
          <FaceVoiceVerifyView
            senior={activeSenior}
            benefit={activeBenefit}
            onVerifySuccess={handleVerifySuccess}
            onVerifyFail={handleVerifyFail}
            onBack={() => handleBack('4')}
            onSpeakDynamicTts={handleSpeakDynamicTts}
            {...sharedTtsProps}
          />
        );
      case '5-B':
      case '5-C':
        return (
          <IntentFailedView
            senior={activeSenior}
            benefit={activeBenefit}
            failureInfo={activeFailureInfo}
            onReturnToList={handleReturnToList}
            onBack={() => handleBack('5')}
            {...sharedTtsProps}
          />
        );
      case '6':
        return (
          <SignatureView
            senior={activeSenior}
            benefit={activeBenefit}
            ocrData={activeOcrData}
            voiceConsentAt={voiceConsentAt || defaultDemoTimestamp}
            onDocumentReady={handleDocumentReady}
            onBack={() => handleBack('5')}
            {...sharedTtsProps}
          />
        );
      case '7':
        return (
          <FaxSendingView
            senior={activeSenior}
            benefit={activeBenefit}
            applicationDoc={activeApplicationDoc}
            onFaxComplete={handleFaxComplete}
            onBack={() => handleBack('6')}
            faxSubState={faxSubState}
            faxProgress={faxProgress}
            onStartFax={handleStartFaxTransmission}
            onChangeFaxSubState={handleChangeFaxSubState}
            {...sharedTtsProps}
          />
        );
      case '8':
        return (
          <ReceiptView
            senior={activeSenior}
            benefit={activeBenefit}
            receipt={activeReceipt}
            applicationDoc={activeApplicationDoc}
            onReturnToList={handleReturnToList}
            {...sharedTtsProps}
          />
        );
      default:
        return <LegacyAppView onStartAssistant={handleStartAssistant} />;
    }
  };

  return (
    <>
      {isJumpBarOpen ? (
        <div className="fixed top-2 left-1/2 z-50 -translate-x-1/2 max-w-[96vw]">
          <div className="flex flex-wrap items-center justify-center gap-1 rounded-full border border-slate-300 bg-white/95 px-2.5 py-1 shadow-sm backdrop-blur">
            {demoSteps.map((step) => (
              <button
                key={step.key}
                type="button"
                onClick={() => handleJumpToStep(step.key)}
                className={`rounded-full px-2.5 py-1 text-[11px] font-semibold transition ${
                  currentStep === step.key
                    ? 'bg-[#3182F6] text-white'
                    : 'bg-[#F2F4F6] text-[#4E5968] hover:bg-[#E8F3FF]'
                }`}
              >
                {step.label}
              </button>
            ))}
            <button
              type="button"
              onClick={handleToggleTts}
              className={`rounded-full px-2.5 py-1 text-[11px] font-semibold transition ${
                isAutoTtsEnabled
                  ? 'bg-[#00C471] text-white'
                  : 'bg-[#F04452]/15 text-[#F04452]'
              }`}
            >
              {isAutoTtsEnabled ? 'TTS ON' : 'TTS OFF'}
            </button>
            <button
              type="button"
              onClick={handleCollapseJumpBar}
              className="rounded-full bg-slate-200 px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-300"
            >
              접기
            </button>
          </div>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setIsJumpBarOpen(true)}
          className="fixed top-2 right-3 z-50 rounded-full border border-slate-300 bg-white/95 px-3 py-1.5 text-[11px] font-semibold text-[#4E5968] shadow-sm backdrop-blur hover:bg-slate-100"
        >
          시연 바 열기
        </button>
      )}

      <div
        className="phone-stage"
        style={{ paddingTop: isJumpBarOpen ? `${jumpBarReservedHeight}px` : '0px' }}
      >
        <div
          className="phone-scale-box"
          style={{ transform: `scale(${scale})`, transformOrigin: 'center center' }}
        >
          <div className="iphone-device">
            <div className="hardware-button hardware-button-action" aria-hidden="true" />
            <div className="hardware-button hardware-button-volume-up" aria-hidden="true" />
            <div className="hardware-button hardware-button-volume-down" aria-hidden="true" />
            <div className="hardware-button hardware-button-power" aria-hidden="true" />

            <div className="iphone-screen">
              <div className="ios-status-bar">
                <span className="ios-status-time">{clock}</span>
                <div className="dynamic-island">
                  <span className="dynamic-island-lens" />
                </div>
                <div className="ios-status-icons">
                  <IconCellular />
                  <IconWifi />
                  <IconBattery />
                </div>
              </div>

              <main
                ref={screenScrollRef}
                className={
                  currentStep === '0'
                    ? 'h-full w-full overflow-hidden bg-white'
                    : 'h-full w-full overflow-y-auto overflow-x-hidden bg-white'
                }
              >
                <div
                  key={`${currentStep}-${currentStep === '7' ? faxSubState : ''}`}
                  className={currentStep === '0' ? 'h-full w-full' : 'min-h-full w-full'}
                >
                  {renderStep()}
                </div>
              </main>

              <div className="ios-home-indicator" />
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

function IconCellular() {
  return (
    <svg width="18" height="12" viewBox="0 0 18 12" aria-hidden="true">
      <rect x="0" y="8" width="3" height="4" rx="1" fill="currentColor" />
      <rect x="5" y="6" width="3" height="6" rx="1" fill="currentColor" />
      <rect x="10" y="3" width="3" height="9" rx="1" fill="currentColor" />
      <rect x="15" y="0" width="3" height="12" rx="1" fill="currentColor" />
    </svg>
  );
}

function IconWifi() {
  return (
    <svg width="17" height="12" viewBox="0 0 17 12" aria-hidden="true">
      <path
        d="M8.5 10.6a1.4 1.4 0 1 0 0-2.8 1.4 1.4 0 0 0 0 2.8Z"
        fill="currentColor"
      />
      <path
        d="M4.3 6.2a6.2 6.2 0 0 1 8.4 0"
        stroke="currentColor"
        strokeWidth="1.6"
        fill="none"
        strokeLinecap="round"
      />
      <path
        d="M1.4 3.3a10.4 10.4 0 0 1 14.2 0"
        stroke="currentColor"
        strokeWidth="1.6"
        fill="none"
        strokeLinecap="round"
      />
    </svg>
  );
}

function IconBattery() {
  return (
    <svg width="26" height="13" viewBox="0 0 26 13" aria-hidden="true">
      <rect
        x="0.6"
        y="0.6"
        width="22"
        height="11.8"
        rx="3"
        stroke="currentColor"
        strokeOpacity="0.45"
        fill="none"
      />
      <rect x="2.2" y="2.2" width="18" height="8.6" rx="2" fill="currentColor" />
      <path
        d="M24.4 4.4v4.2a2.2 2.2 0 0 0 0-4.2Z"
        fill="currentColor"
        fillOpacity="0.5"
      />
    </svg>
  );
}
