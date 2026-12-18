import { useEffect, useRef, useState } from 'react';

const careEmblemIcon = (
  <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">
    <path d="M12 20.5S4 15.8 4 10.3A4.3 4.3 0 0 1 12 7.6a4.3 4.3 0 0 1 8 2.7c0 5.5-8 10.2-8 10.2z" fill="#1f6feb" />
    <path d="M9 12.4h6" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" />
    <path d="M12 9.4v6" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" />
  </svg>
);

const playIcon = (
  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
    <circle cx="12" cy="12" r="10" fill="#e11d48" />
    <path d="M10 8.5l6 3.5-6 3.5z" fill="#fff" />
  </svg>
);

const serviceModules = [
  {
    id: 'videoConsult',
    title: '영상·음성 AI 상담',
    description: '화상대화형 인터페이스 연동 예정',
    icon: (
      <svg viewBox="0 0 24 24" width="30" height="30" aria-hidden="true" focusable="false">
        <rect x="3" y="6" width="12" height="12" rx="3" fill="none" stroke="currentColor" strokeWidth="2" />
        <path d="M15 11.2l6-3.2v8l-6-3.2z" fill="currentColor" />
      </svg>
    )
  },
  {
    id: 'eligibilityCheck',
    title: '맞춤 복지·자격 진단',
    description: '경량 온톨로지 1·2차 추론 연동 예정',
    icon: (
      <svg viewBox="0 0 24 24" width="30" height="30" aria-hidden="true" focusable="false">
        <rect x="3.5" y="4" width="17" height="16" rx="4" fill="none" stroke="currentColor" strokeWidth="2" />
        <path d="M8 12.2l2.6 2.6 5.4-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  },
  {
    id: 'documentFax',
    title: '서류 자동 생성 및 팩스 제출',
    description: '3종 법정 서식 PDF·전자팩스 연동 예정',
    icon: (
      <svg viewBox="0 0 24 24" width="30" height="30" aria-hidden="true" focusable="false">
        <path d="M7 3h7l4 4v14H7z" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
        <path d="M14 3v4h4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
        <path d="M10 13h5M10 16.5h5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      </svg>
    )
  }
];

export default function App() {
  const [isServiceOpen, setIsServiceOpen] = useState(false);
  const [selectedModuleId, setSelectedModuleId] = useState(null);
  const backButtonRef = useRef(null);

  useEffect(() => {
    if (isServiceOpen) {
      backButtonRef.current?.focus();
    }
  }, [isServiceOpen]);

  const handleOpenService = () => setIsServiceOpen(true);

  const handleCloseService = () => {
    setIsServiceOpen(false);
    setSelectedModuleId(null);
  };

  const handleSelectModule = (moduleId) => {
    setSelectedModuleId((prevModuleId) => (prevModuleId === moduleId ? null : moduleId));
  };

  const selectedModule = serviceModules.find((module) => module.id === selectedModuleId) ?? null;

  return (
    <div className="phone-shell">
      <div className="home-screen" aria-hidden={isServiceOpen ? 'true' : undefined}>
        <div className="home-mockup">
          <header className="app-header">
            <span className="brand">
              {careEmblemIcon}
              <span>노인장기요양보험</span>
            </span>
            <span className="header-actions">
              <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">
                <circle cx="12" cy="8" r="3.6" fill="none" stroke="currentColor" strokeWidth="2" />
                <path d="M4.5 20c0-4.1 3.4-6.6 7.5-6.6s7.5 2.5 7.5 6.6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              </svg>
              <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">
                <path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              </svg>
            </span>
          </header>

          <div className="login-banner">
            <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false">
              <circle cx="12" cy="12" r="10" fill="#e8eef8" />
              <circle cx="12" cy="9.6" r="3.2" fill="#8ba6c9" />
              <path d="M6.4 19c.7-3 2.9-4.6 5.6-4.6s4.9 1.6 5.6 4.6z" fill="#8ba6c9" />
            </svg>
            <p>로그인 후 이용해주세요.</p>
            <span className="pill-button">로그인</span>
          </div>

          <div className="main-banner">
            <h2>방문 요양 서비스</h2>
            <p>서비스 안내 페이지로 이동</p>
            <span className="banner-button">바로가기</span>
            <svg
              className="banner-illustration"
              viewBox="0 0 120 90"
              width="130"
              height="98"
              aria-hidden="true"
              focusable="false"
            >
              <circle cx="86" cy="30" r="16" fill="#ffffff" opacity="0.35" />
              <circle cx="86" cy="26" r="7" fill="#ffffff" opacity="0.8" />
              <path d="M74 44c0-7 5.4-11 12-11s12 4 12 11z" fill="#ffffff" opacity="0.8" />
              <rect x="24" y="48" width="52" height="30" rx="8" fill="#ffffff" opacity="0.6" />
              <path d="M34 62h32" stroke="#1f6feb" strokeWidth="3" strokeLinecap="round" />
            </svg>
            <span className="carousel-indicator">|| — · ·</span>
          </div>

          <section className="section">
            <h3 className="section-title">서비스 모의화면을 확인해 보세요.</h3>
            <div className="mockup-card">
              <span className="mockup-card-text">
                <span className="mockup-card-strong">서비스 모의화면 &gt;</span>
                <span className="mockup-card-desc">모의 서비스 화면으로 모바일사용의 어려움을 해소 하세요</span>
              </span>
              <svg viewBox="0 0 60 60" width="60" height="60" aria-hidden="true" focusable="false">
                <rect x="18" y="6" width="24" height="42" rx="6" fill="#ffffff" opacity="0.85" />
                <rect x="22" y="12" width="16" height="26" rx="3" fill="#6b4ef2" opacity="0.7" />
                <circle cx="30" cy="43" r="2.4" fill="#6b4ef2" />
              </svg>
            </div>
          </section>

          <section className="section">
            <h3 className="section-title">
              {playIcon}
              교육 동영상을 시청하세요.
            </h3>
            <div className="video-card">
              <div className="video-thumb">
                <svg viewBox="0 0 320 140" width="100%" height="140" aria-hidden="true" focusable="false">
                  <rect width="320" height="140" fill="#e6edf9" />
                  <circle cx="160" cy="66" r="26" fill="#1f6feb" />
                  <path d="M152 54l22 12-22 12z" fill="#ffffff" />
                  <rect x="20" y="108" width="120" height="10" rx="5" fill="#c3d3ea" />
                </svg>
                <span className="badge">의사소견서</span>
              </div>
              <p className="video-text">
                보건복지부 지정 치매전문교육을 이수한 의사나 한의사를 통해 치매진단 보완서류 발급
              </p>
            </div>
          </section>
        </div>
      </div>

      <button
        type="button"
        className="assistant-fab"
        onClick={handleOpenService}
        aria-label="AI 돌봄 비서 열기"
      >
        <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true" focusable="false">
          <rect x="3.5" y="7" width="17" height="12" rx="5" fill="none" stroke="currentColor" strokeWidth="2" />
          <path d="M12 4v3" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          <circle cx="9" cy="13" r="1.6" fill="currentColor" />
          <circle cx="15" cy="13" r="1.6" fill="currentColor" />
        </svg>
        <span>AI 돌봄 비서</span>
      </button>

      <section
        className={`service-screen${isServiceOpen ? ' is-open' : ''}`}
        aria-hidden={isServiceOpen ? undefined : 'true'}
        aria-label="AI 장기요양 행정 비서"
      >
        <header className="service-header">
          <button
            type="button"
            className="back-button"
            ref={backButtonRef}
            onClick={handleCloseService}
            aria-label="스마트 장기요양 앱 홈으로 돌아가기"
          >
            ←
          </button>
          <h2>AI 장기요양 행정 비서</h2>
        </header>

        <div className="service-body">
          <p className="service-intro">원하시는 서비스를 선택해 주세요.</p>

          {serviceModules.map((module) => {
            const isSelected = module.id === selectedModuleId;
            return (
              <button
                key={module.id}
                type="button"
                className={`module-card${isSelected ? ' is-selected' : ''}`}
                onClick={() => handleSelectModule(module.id)}
                aria-pressed={isSelected}
              >
                <span className="module-icon">{module.icon}</span>
                <span className="module-text">
                  <span className="module-title">{module.title}</span>
                  <span className="module-desc">{module.description}</span>
                </span>
              </button>
            );
          })}

          {selectedModule && (
            <div className="notice-box" role="status" aria-live="polite">
              <strong>{selectedModule.title}</strong> 모듈은 다음 단계에서 연동될 예정입니다.
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
