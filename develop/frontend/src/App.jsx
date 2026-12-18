import { useEffect, useRef, useState } from 'react';
import smartCareHomeImg from './assets/smartCareHome.png';

function formatClockTime(date) {
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');
  return `${hours}:${minutes}`;
}

function IconAssistant() {
  return (
    <svg
      className="assistant-fab-icon"
      viewBox="0 0 24 24"
      width="22"
      height="22"
      aria-hidden="true"
      focusable="false"
    >
      <path
        d="M12 3.2v2.1M6.8 5.3h10.4a3.1 3.1 0 0 1 3.1 3.1v6.4a3.1 3.1 0 0 1-3.1 3.1H6.8a3.1 3.1 0 0 1-3.1-3.1V8.4a3.1 3.1 0 0 1 3.1-3.1Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="9.4" cy="11.1" r="1.25" fill="currentColor" />
      <circle cx="14.6" cy="11.1" r="1.25" fill="currentColor" />
      <path
        d="M9.7 14.3h4.6"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
}

function IconCellular() {
  return (
    <svg viewBox="0 0 18 12" width="18" height="12" aria-hidden="true" focusable="false">
      <rect x="0" y="8" width="3" height="4" rx="1" fill="currentColor" />
      <rect x="5" y="5.6" width="3" height="6.4" rx="1" fill="currentColor" />
      <rect x="10" y="3.1" width="3" height="8.9" rx="1" fill="currentColor" />
      <rect x="15" y="0.6" width="3" height="11.4" rx="1" fill="currentColor" />
    </svg>
  );
}

function IconWifi() {
  return (
    <svg
      viewBox="0 0 18 14"
      width="17"
      height="13"
      aria-hidden="true"
      focusable="false"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
    >
      <path d="M1.5 5.5Q9 -0.5 16.5 5.5" />
      <path d="M4.4 8.6Q9 4.6 13.6 8.6" />
      <circle cx="9" cy="11.7" r="1.15" fill="currentColor" stroke="none" />
    </svg>
  );
}

function IconBattery() {
  return (
    <svg viewBox="0 0 27 13" width="26" height="13" aria-hidden="true" focusable="false">
      <rect
        x="0.6"
        y="0.6"
        width="23"
        height="11.8"
        rx="3.7"
        fill="none"
        stroke="currentColor"
        strokeOpacity="0.4"
        strokeWidth="1.1"
      />
      <rect x="2.3" y="2.3" width="18.5" height="8.4" rx="2.4" fill="currentColor" />
      <path d="M25.3 4.5v4a2.3 2.3 0 0 0 0-4Z" fill="currentColor" fillOpacity="0.45" />
    </svg>
  );
}

function IconVideoConsult() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="26"
      height="26"
      aria-hidden="true"
      focusable="false"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <rect x="2.6" y="6" width="12.4" height="12" rx="3.2" />
      <path d="M15 11.2 21 8v8l-6-3.2v-1.6Z" />
    </svg>
  );
}

function IconEligibilityCheck() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="26"
      height="26"
      aria-hidden="true"
      focusable="false"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <rect x="2.6" y="4.6" width="18.8" height="14.8" rx="3.6" />
      <path d="m8.1 12.1 2.6 2.6 5.2-5.3" />
    </svg>
  );
}

function IconDocumentFax() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="26"
      height="26"
      aria-hidden="true"
      focusable="false"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M6.6 2.9h7.4L19.4 8.3v12.6a1.6 1.6 0 0 1-1.6 1.6H6.6a1.6 1.6 0 0 1-1.6-1.6V4.5a1.6 1.6 0 0 1 1.6-1.6Z" />
      <path d="M13.7 3.1v5.1h5.3" />
      <path d="M8.6 13.1h6.8M8.6 16.7h4.9" />
    </svg>
  );
}

const serviceModules = [
  {
    id: 'videoConsult',
    title: '영상·음성 AI 상담',
    description: '화상대화형 인터페이스 연동 예정',
    iconComponent: IconVideoConsult,
  },
  {
    id: 'eligibilityCheck',
    title: '맞춤 복지·자격 진단',
    description: '경량 온톨로지 1·2차 추론 연동 예정',
    iconComponent: IconEligibilityCheck,
  },
  {
    id: 'documentFax',
    title: '서류 자동 생성 및 팩스 제출',
    description: '3종 법정 서식 PDF·전자팩스 연동 예정',
    iconComponent: IconDocumentFax,
  },
];

export default function App() {
  const phoneStageRef = useRef(null);
  const phoneScaleBoxRef = useRef(null);
  const assistantFabRef = useRef(null);
  const backButtonRef = useRef(null);
  const shouldRestoreFocusRef = useRef(false);

  const [scaleFactor, setScaleFactor] = useState(1);
  const [clockText, setClockText] = useState(() => formatClockTime(new Date()));
  const [isServiceOpen, setIsServiceOpen] = useState(false);
  const [selectedModuleId, setSelectedModuleId] = useState(null);

  useEffect(() => {
    const stageElement = phoneStageRef.current;
    if (!stageElement) {
      return undefined;
    }

    const updateScaleFactor = () => {
      const stageRect = stageElement.getBoundingClientRect();
      const availableWidth = stageRect.width;
      const availableHeight = stageRect.height;
      const nextScaleFactor = Math.max(
        0.2,
        Math.min((availableWidth - 24) / 421, (availableHeight - 24) / 880, 1)
      );
      setScaleFactor(nextScaleFactor);
    };

    updateScaleFactor();

    const resizeObserver = new ResizeObserver(updateScaleFactor);
    resizeObserver.observe(stageElement);
    window.addEventListener('resize', updateScaleFactor);
    window.addEventListener('orientationchange', updateScaleFactor);

    return () => {
      resizeObserver.disconnect();
      window.removeEventListener('resize', updateScaleFactor);
      window.removeEventListener('orientationchange', updateScaleFactor);
    };
  }, []);

  useEffect(() => {
    const clockTimerId = window.setInterval(() => {
      setClockText(formatClockTime(new Date()));
    }, 1000);

    return () => {
      window.clearInterval(clockTimerId);
    };
  }, []);

  useEffect(() => {
    if (!isServiceOpen) {
      return undefined;
    }

    const handleEscapeKey = (event) => {
      if (event.key === 'Escape' || event.key === 'Esc') {
        shouldRestoreFocusRef.current = true;
        setIsServiceOpen(false);
      }
    };

    window.addEventListener('keydown', handleEscapeKey);
    return () => {
      window.removeEventListener('keydown', handleEscapeKey);
    };
  }, [isServiceOpen]);

  useEffect(() => {
    if (isServiceOpen) {
      const openFocusTimer = window.setTimeout(() => {
        if (backButtonRef.current) {
          backButtonRef.current.focus();
        }
      }, 320);

      return () => {
        window.clearTimeout(openFocusTimer);
      };
    }

    if (shouldRestoreFocusRef.current) {
      shouldRestoreFocusRef.current = false;
      const closeFocusTimer = window.setTimeout(() => {
        if (assistantFabRef.current) {
          assistantFabRef.current.focus();
        }
      }, 340);

      return () => {
        window.clearTimeout(closeFocusTimer);
      };
    }

    return undefined;
  }, [isServiceOpen]);

  const handleOpenService = () => {
    if (assistantFabRef.current) {
      assistantFabRef.current.blur();
    }
    setSelectedModuleId(null);
    setIsServiceOpen(true);
  };

  const handleCloseService = () => {
    shouldRestoreFocusRef.current = true;
    setIsServiceOpen(false);
  };

  const handleModuleSelect = (moduleId) => {
    setSelectedModuleId((currentModuleId) =>
      currentModuleId === moduleId ? null : moduleId
    );
  };

  const selectedModule =
    serviceModules.find((serviceModule) => serviceModule.id === selectedModuleId) || null;

  return (
    <div className="phone-stage" ref={phoneStageRef}>
      <div
        className="phone-scale-box"
        ref={phoneScaleBoxRef}
        style={{
          transform: `scale(${scaleFactor})`,
          transformOrigin: 'center center',
        }}
      >
        <div className="iphone-device">
          <div className="hardware-button hardware-button-action" aria-hidden="true" />
          <div className="hardware-button hardware-button-volume-up" aria-hidden="true" />
          <div className="hardware-button hardware-button-volume-down" aria-hidden="true" />
          <div className="hardware-button hardware-button-power" aria-hidden="true" />

          <div className="iphone-screen">
            <section
              className="home-screen"
              aria-hidden={isServiceOpen ? 'true' : undefined}
            >
              <img
                className="home-screen-image"
                src={smartCareHomeImg}
                alt="스마트 장기요양 앱 메인 화면"
                draggable={false}
              />
            </section>

            <button
              type="button"
              className="assistant-fab"
              ref={assistantFabRef}
              onClick={handleOpenService}
              aria-label="AI 돌봄 비서 열기"
              aria-hidden={isServiceOpen ? 'true' : undefined}
              tabIndex={isServiceOpen ? -1 : 0}
            >
              <IconAssistant />
              <span className="assistant-fab-label">AI 돌봄 비서</span>
            </button>

            <section
              className={`service-screen${isServiceOpen ? ' is-open' : ''}`}
              aria-hidden={isServiceOpen ? undefined : 'true'}
              aria-label="AI 장기요양 행정 비서"
            >
              <header className="service-header">
                <button
                  type="button"
                  className="service-back-button"
                  ref={backButtonRef}
                  onClick={handleCloseService}
                  aria-label="스마트 장기요양 앱 홈으로 돌아가기"
                  tabIndex={isServiceOpen ? 0 : -1}
                >
                  ←
                </button>
                <h2 className="service-title">AI 장기요양 행정 비서</h2>
              </header>

              <div className="service-body">
                <p className="service-intro">원하시는 서비스를 선택해 주세요.</p>

                <div className="service-module-list">
                  {serviceModules.map((serviceModule) => {
                    const isSelected = selectedModuleId === serviceModule.id;
                    const ModuleIcon = serviceModule.iconComponent;

                    return (
                      <button
                        key={serviceModule.id}
                        type="button"
                        className={`service-module-card${isSelected ? ' is-selected' : ''}`}
                        aria-pressed={isSelected}
                        tabIndex={isServiceOpen ? 0 : -1}
                        onClick={() => handleModuleSelect(serviceModule.id)}
                      >
                        <span className="service-module-icon" aria-hidden="true">
                          <ModuleIcon />
                        </span>
                        <span className="service-module-text">
                          <span className="service-module-title">{serviceModule.title}</span>
                          <span className="service-module-description">
                            {serviceModule.description}
                          </span>
                        </span>
                        <span className="service-module-chevron" aria-hidden="true">
                          ›
                        </span>
                      </button>
                    );
                  })}
                </div>

                {selectedModule && (
                  <div className="service-notice-box" role="status" aria-live="polite">
                    <strong>{selectedModule.title}</strong> 모듈은 다음 단계에서 연동될 예정입니다.
                  </div>
                )}
              </div>
            </section>

            <div className="ios-status-bar" aria-hidden="true">
              <span className="ios-status-time">{clockText}</span>
              <div className="dynamic-island">
                <span className="dynamic-island-lens" />
              </div>
              <div className="ios-status-icons">
                <IconCellular />
                <IconWifi />
                <IconBattery />
              </div>
            </div>

            <div className="ios-home-indicator" aria-hidden="true" />
          </div>
        </div>
      </div>
    </div>
  );
}
