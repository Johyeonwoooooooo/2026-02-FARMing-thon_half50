import {
  mockSeniors,
  findSeniorById,
  findBenefitById,
} from '../data/mockWelfareData.js';

/* ------------------------------------------------------------------ */
/* 기존 유지 API (unchanged)                                            */
/* ------------------------------------------------------------------ */

export function simulateNetworkDelay(delayMs = 250) {
  return new Promise((resolve) => {
    setTimeout(resolve, delayMs);
  });
}

export async function fetchSeniors() {
  await simulateNetworkDelay();
  return {
    success: true,
    seniors: mockSeniors,
  };
}

export async function fetchBenefits(seniorId) {
  await simulateNetworkDelay();
  const senior = findSeniorById(seniorId);
  if (!senior) {
    return {
      success: false,
      errorCode: 'SENIOR_NOT_FOUND',
      message: '해당 어르신 정보를 찾을 수 없습니다.',
    };
  }
  return {
    success: true,
    senior,
    benefits: senior.recommendedBenefits,
  };
}

export async function scanIdCardOcr({ expectedSeniorId, simulateMismatch = false } = {}) {
  await simulateNetworkDelay(400);
  const senior = findSeniorById(expectedSeniorId);
  if (!senior) {
    return {
      success: false,
      matched: false,
      errorCode: 'SENIOR_NOT_FOUND',
      message: '선택하신 어르신 정보를 찾을 수 없습니다.',
    };
  }

  if (simulateMismatch) {
    return {
      success: false,
      matched: false,
      errorCode: 'ID_MISMATCH',
      message: '선택하신 어르신의 신분증과 일치하지 않습니다. 어르신 신분증을 다시 확인해 주세요.',
      ocrData: {
        name: '홍길동',
        maskedRrn: '500101-*******',
        address: '서울시 종로구 사직로 10',
        documentType: '주민등록증',
      },
    };
  }

  return {
    success: true,
    matched: true,
    ocrData: {
      seniorId: senior.id,
      name: senior.name,
      maskedRrn: senior.maskedRrn,
      address: senior.address,
      documentType: '주민등록증',
      confidence: 0.98,
    },
  };
}

export async function verifyFaceAndIntent({ seniorId, benefitId, simulateFailure = false } = {}) {
  await simulateNetworkDelay(500);

  if (simulateFailure) {
    return {
      success: false,
      verified: false,
      livenessPassed: true,
      intentConfirmed: false,
      errorCode: 'INTENT_NOT_CONFIRMED',
      message: '어르신의 신청 의사가 명확히 확인되지 않았습니다.',
      checkedAt: new Date().toISOString(),
    };
  }

  return {
    success: true,
    verified: true,
    livenessPassed: true,
    intentConfirmed: true,
    matchScore: 0.96,
    transcript: '네, 신청할게요.',
    seniorId,
    benefitId,
    checkedAt: new Date().toISOString(),
  };
}

/* ------------------------------------------------------------------ */
/* 내부 헬퍼                                                            */
/* ------------------------------------------------------------------ */

const htmlEscapeMap = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

function maskRrnValue(rawRrn) {
  const text = String(rawRrn || '').trim();
  if (!text) return '******-*******';
  const [front] = text.split('-');
  return `${front || '******'}-*******`;
}

function resolveMaskedRrn(explicit, senior, ocrData) {
  if (explicit) return explicit;
  if (ocrData?.maskedRrn) return ocrData.maskedRrn;
  if (senior?.maskedRrn) return senior.maskedRrn;
  return maskRrnValue(ocrData?.rrn || senior?.rrn || senior?.residentNumber);
}

function buildAuditPayloadText(doc = {}) {
  const safe = doc && typeof doc === 'object' ? doc : {};
  return [
    safe.documentId,
    safe.seniorId,
    safe.benefitId,
    safe.applicantName,
    safe.maskedRrn,
    safe.address,
    safe.benefitTitle,
    safe.recipientOrg,
    safe.voiceConsentAt,
    safe.signatureDataUrl ? 'SIGNED' : 'NO-SIGN',
    safe.createdAt,
  ]
    .map((part) => String(part ?? ''))
    .join('|');
}

/* ------------------------------------------------------------------ */
/* 1. 결정적 64자 hex 폴백 해시                                          */
/* ------------------------------------------------------------------ */

export function fallbackDeterministicHex64(input) {
  const text = String(input ?? '');
  let hex = '';
  for (let pass = 0; pass < 8; pass += 1) {
    let hash = 0x811c9dc5 ^ Math.imul(pass + 1, 0x9e3779b1);
    for (let i = 0; i < text.length; i += 1) {
      hash ^= text.charCodeAt(i);
      hash = Math.imul(hash, 0x01000193);
      hash ^= hash >>> 13;
    }
    hash ^= pass;
    hash = Math.imul(hash ^ (hash >>> 16), 0x85ebca6b);
    hex += (hash >>> 0).toString(16).padStart(8, '0');
  }
  return hex.slice(0, 64);
}

/* ------------------------------------------------------------------ */
/* 2. SHA-256 감사 해시 (subtle 없으면 결정적 폴백)                     */
/* ------------------------------------------------------------------ */

export async function computeAuditHash(payloadText) {
  const text =
    typeof payloadText === 'string' ? payloadText : JSON.stringify(payloadText ?? '');
  try {
    const subtle =
      typeof window !== 'undefined' ? window?.crypto?.subtle : undefined;
    if (!subtle || typeof subtle.digest !== 'function') {
      throw new Error('SubtleCrypto unavailable');
    }
    const buffer = await subtle.digest('SHA-256', new TextEncoder().encode(text));
    return Array.from(new Uint8Array(buffer))
      .map((byte) => byte.toString(16).padStart(2, '0'))
      .join('');
  } catch {
    return fallbackDeterministicHex64(text);
  }
}

/* ------------------------------------------------------------------ */
/* 3. HTML 이스케이프                                                   */
/* ------------------------------------------------------------------ */

export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => htmlEscapeMap[ch]);
}

/* ------------------------------------------------------------------ */
/* 4. 인쇄용 2페이지 A4 문서 HTML                                       */
/* ------------------------------------------------------------------ */

export function buildApplicationDocumentHtml(doc = {}) {
  const safe = doc && typeof doc === 'object' ? doc : {};

  const applicantName = escapeHtml(safe.applicantName || '-');
  const maskedRrn = escapeHtml(safe.maskedRrn || '-');
  const address = escapeHtml(safe.address || '-');
  const benefitTitle = escapeHtml(safe.benefitTitle || '-');
  const recipientOrg = escapeHtml(
    safe.recipientOrg || '관할 주민센터 복지민원실',
  );
  const voiceConsentAt = escapeHtml(safe.voiceConsentAt || '-');
  const auditHash = escapeHtml(safe.auditHash || '');
  const documentType = escapeHtml(safe.documentType || '주민등록증');

  const signatureDataUrl =
    typeof safe.signatureDataUrl === 'string' &&
    safe.signatureDataUrl.startsWith('data:')
      ? safe.signatureDataUrl
      : '';

  const row = (label, value) =>
    `<tr><th>${escapeHtml(label)}</th><td>${escapeHtml(value ?? '-')}</td></tr>`;

  return `<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<title>사회보장급여(복지) 본인 직접 신청서</title>
<style>
  @page { size: A4; margin: 0; }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: #e5e7eb;
    color: #111827;
    font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif;
  }
  .page {
    position: relative;
    width: 210mm;
    min-height: 297mm;
    padding: 20mm 18mm;
    margin: 0 auto 8mm;
    background: #ffffff;
    page-break-after: always;
    break-after: page;
  }
  .page:last-child { page-break-after: auto; break-after: auto; }
  .doc-header { text-align: center; margin-bottom: 14mm; }
  .doc-header h1 {
    margin: 0 0 6px;
    font-size: 22px;
    letter-spacing: 1px;
    border-bottom: 2px solid #111827;
    display: inline-block;
    padding-bottom: 6px;
  }
  .doc-header .subtitle { margin: 0; font-size: 12px; color: #4b5563; }
  .badge {
    display: inline-block;
    padding: 3px 10px;
    border: 1px solid #9ca3af;
    border-radius: 999px;
    font-size: 11px;
    color: #374151;
    margin-top: 8px;
  }
  table.info { width: 100%; border-collapse: collapse; font-size: 13px; }
  table.info th,
  table.info td {
    border: 1px solid #9ca3af;
    padding: 9px 11px;
    text-align: left;
    vertical-align: top;
    word-break: break-all;
  }
  table.info th {
    width: 32%;
    background: #f3f4f6;
    font-weight: 600;
    color: #374151;
  }
  .section-title {
    margin: 14mm 0 6px;
    font-size: 14px;
    font-weight: 700;
    color: #111827;
  }
  .signature-box {
    margin-top: 8px;
    min-height: 34mm;
    border: 1px dashed #9ca3af;
    border-radius: 6px;
    padding: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .signature-box img { max-height: 30mm; max-width: 100%; object-fit: contain; }
  .signature-empty { font-size: 12px; color: #9ca3af; }
  .audit {
    margin-top: 12mm;
    padding: 10px 12px;
    border: 1px solid #d1d5db;
    background: #f9fafb;
    border-radius: 6px;
    font-size: 11px;
    color: #374151;
    word-break: break-all;
  }
  .audit strong { display: block; margin-bottom: 4px; color: #111827; font-size: 12px; }
  .notice {
    margin-top: 10mm;
    padding: 10px 12px;
    border-left: 4px solid #2563eb;
    background: #eff6ff;
    font-size: 12px;
    color: #1e3a8a;
    line-height: 1.6;
  }
  .footer {
    position: absolute;
    bottom: 12mm;
    left: 18mm;
    right: 18mm;
    text-align: center;
    font-size: 10px;
    color: #9ca3af;
  }
</style>
</head>
<body>
  <section class="page">
    <div class="doc-header">
      <h1>사회보장급여(복지) 본인 직접 신청서</h1>
      <p class="subtitle">사회보장급여의 이용·제공 및 수급권자 발굴에 관한 법률 제9조에 따른 신청</p>
      <span class="badge">1/2 신청서 (서명 포함)</span>
    </div>
    <table class="info">
      <tbody>
        ${row('신청인 성명', safe.applicantName || '-')}
        ${row('주민등록번호', safe.maskedRrn || '-')}
        ${row('주소', safe.address || '-')}
        ${row('신청 급여', safe.benefitTitle || '-')}
        ${row('접수 기관', safe.recipientOrg || '관할 주민센터 복지민원실')}
        ${row('음성 동의 일시', safe.voiceConsentAt || '-')}
        ${row('감사 해시', safe.auditHash || '-')}
      </tbody>
    </table>
    <p class="section-title">신청인 서명</p>
    <div class="signature-box">
      ${signatureDataUrl ? `<img src="${signatureDataUrl}" alt="신청인 서명" />` : '<span class="signature-empty">서명 없음</span>'}
    </div>
    <div class="audit">
      <strong>문서 무결성 감사 해시 (SHA-256 / 결정적 폴백)</strong>
      ${auditHash || 'N/A'}
    </div>
    <div class="footer">사회보장급여(복지) 본인 직접 신청서 · 페이지 1/2</div>
  </section>

  <section class="page">
    <div class="doc-header">
      <h1>신분증 사본 (뒷자리 마스킹)</h1>
      <p class="subtitle">본인 확인용 신분증 사본</p>
      <span class="badge">2/2 신분증 사본 (뒷자리 마스킹)</span>
    </div>
    <table class="info">
      <tbody>
        ${row('증명서 종류', safe.documentType || '주민등록증')}
        ${row('성명', safe.applicantName || '-')}
        ${row('주민등록번호', safe.maskedRrn || '-')}
        ${row('주소', safe.address || '-')}
      </tbody>
    </table>
    <div class="notice">
      주민등록번호 뒷자리는 법령에 따라 자동 마스킹 처리되었습니다.
    </div>
    <div class="footer">신분증 사본 · 페이지 2/2</div>
  </section>
</body>
</html>`;
}

/* ------------------------------------------------------------------ */
/* 5. Blob URL 생성                                                     */
/* ------------------------------------------------------------------ */

export function createHtmlBlobUrl(htmlContent) {
  try {
    if (typeof Blob === 'undefined' || typeof URL === 'undefined' || !URL.createObjectURL) {
      return '';
    }
    return URL.createObjectURL(
      new Blob([htmlContent ?? ''], { type: 'text/html;charset=utf-8' }),
    );
  } catch {
    return '';
  }
}

/* ------------------------------------------------------------------ */
/* 내부: 문서 객체 조립 (동기)                                           */
/* ------------------------------------------------------------------ */

function assembleApplicationDocument(input = {}) {
  const {
    documentId,
    createdAt,
    seniorId,
    benefitId,
    applicantName,
    maskedRrn,
    address,
    documentType,
    benefitTitle,
    benefitSummary,
    recipientOrg,
    recipientFaxNumber,
    guardianName,
    guardianPhone,
    signatureDataUrl,
    voiceConsentAt,
    auditHash,
  } = input;

  const base = {
    documentId: documentId || `WF-${Date.now().toString(36).toUpperCase()}`,
    createdAt: createdAt || new Date().toISOString(),
    seniorId: seniorId || '',
    benefitId: benefitId || '',
    applicantName: applicantName || '',
    maskedRrn: maskedRrn || '-',
    address: address || '',
    documentType: documentType || '주민등록증',
    benefitTitle: benefitTitle || '',
    benefitSummary: benefitSummary || '',
    recipientOrg: recipientOrg || '관할 주민센터 복지민원실',
    recipientFaxNumber: recipientFaxNumber || '02-000-0000',
    guardianName: guardianName || '',
    guardianPhone: guardianPhone || '',
    signatureDataUrl: signatureDataUrl || '',
    voiceConsentAt: voiceConsentAt || '',
    auditHash: auditHash || '',
    pageCount: 2,
  };

  const pages = [
    {
      pageNumber: 1,
      key: 'applicationForm',
      title: '복지 신청서',
      badgeLabel: '1/2 신청서 (서명 포함)',
      rows: [
        { label: '신청인 성명', value: base.applicantName },
        { label: '주민등록번호', value: base.maskedRrn },
        { label: '주소', value: base.address },
        { label: '신청 급여', value: base.benefitTitle },
        { label: '접수 기관', value: base.recipientOrg },
        { label: '음성 동의 일시', value: base.voiceConsentAt },
        { label: '감사 해시', value: base.auditHash },
      ],
      signatureDataUrl: base.signatureDataUrl,
      voiceConsentAt: base.voiceConsentAt,
      auditHash: base.auditHash,
    },
    {
      pageNumber: 2,
      key: 'maskedIdCopy',
      title: '마스킹 신분증 사본',
      badgeLabel: '2/2 신분증 사본 (뒷자리 마스킹)',
      documentType: base.documentType,
      holderName: base.applicantName,
      maskedRrn: base.maskedRrn,
      address: base.address,
      maskingNote: '주민등록번호 뒷자리 자동 마스킹 완료',
    },
  ];

  const htmlContent = buildApplicationDocumentHtml(base);
  const pdfUrl = createHtmlBlobUrl(htmlContent);

  return { ...base, pages, htmlContent, pdfUrl };
}

/* ------------------------------------------------------------------ */
/* 6. 동기 폴백 문서 (데모 7/8단계 안전)                                */
/* ------------------------------------------------------------------ */

export function createFallbackApplicationDocument({
  senior,
  benefit,
  ocrData,
  signatureDataUrl = '',
  voiceConsentAt,
} = {}) {
  const resolvedSenior = senior || mockSeniors[0] || {};
  const resolvedBenefit =
    benefit ||
    (resolvedSenior?.recommendedBenefits && resolvedSenior.recommendedBenefits[0]) ||
    {};

  const createdAt = new Date().toISOString();
  const documentId = `WF-${Date.now().toString(36).toUpperCase()}`;

  const draft = {
    documentId,
    createdAt,
    seniorId: resolvedSenior?.id || '',
    benefitId: resolvedBenefit?.id || '',
    applicantName: resolvedSenior?.name || ocrData?.name || '',
    maskedRrn: resolveMaskedRrn(null, resolvedSenior, ocrData),
    address: resolvedSenior?.address || ocrData?.address || '',
    benefitTitle: resolvedBenefit?.title || resolvedBenefit?.name || '',
    recipientOrg:
      resolvedBenefit?.agencyName ||
      resolvedSenior?.communityCenter ||
      '관할 주민센터 복지민원실',
    voiceConsentAt: voiceConsentAt || new Date().toISOString(),
    signatureDataUrl,
  };

  const auditHash = fallbackDeterministicHex64(buildAuditPayloadText(draft));

  return assembleApplicationDocument({
    ...draft,
    documentType: '주민등록증',
    benefitSummary: resolvedBenefit?.summary || resolvedBenefit?.description || '',
    recipientFaxNumber: '02-000-0000',
    guardianName: resolvedSenior?.guardianName || '',
    guardianPhone: resolvedSenior?.guardianPhone || '',
    auditHash,
  });
}

/* ------------------------------------------------------------------ */
/* 7. PDF(HTML) 문서 생성                                               */
/* ------------------------------------------------------------------ */

export async function generateApplicationPdf(payload = {}) {
  const {
    senior,
    benefit,
    ocrData,
    signatureDataUrl = '',
    voiceConsentAt,
    maskedRrn,
  } = payload || {};

  const resolvedSenior = senior || mockSeniors[0] || {};
  const resolvedBenefit =
    benefit ||
    (resolvedSenior?.recommendedBenefits && resolvedSenior.recommendedBenefits[0]) ||
    {};

  await simulateNetworkDelay(300);

  const createdAt = new Date().toISOString();
  const documentId = `WF-${Date.now().toString(36).toUpperCase()}`;

  const base = {
    documentId,
    createdAt,
    seniorId: resolvedSenior?.id || '',
    benefitId: resolvedBenefit?.id || '',
    applicantName: resolvedSenior?.name || ocrData?.name || '',
    maskedRrn: resolveMaskedRrn(maskedRrn, resolvedSenior, ocrData),
    address: resolvedSenior?.address || ocrData?.address || '',
    documentType: ocrData?.documentType || '주민등록증',
    benefitTitle: resolvedBenefit?.title || resolvedBenefit?.name || '',
    benefitSummary: resolvedBenefit?.summary || resolvedBenefit?.description || '',
    recipientOrg:
      benefit?.agencyName ||
      resolvedSenior?.communityCenter ||
      '관할 주민센터 복지민원실',
    recipientFaxNumber: '02-000-0000',
    guardianName: resolvedSenior?.guardianName || '',
    guardianPhone: resolvedSenior?.guardianPhone || '',
    signatureDataUrl: signatureDataUrl || '',
    voiceConsentAt: voiceConsentAt || new Date().toISOString(),
  };

  const auditHash = await computeAuditHash(buildAuditPayloadText(base));

  return assembleApplicationDocument({ ...base, auditHash });
}

/* ------------------------------------------------------------------ */
/* 8. 다운로드                                                          */
/* ------------------------------------------------------------------ */

export function downloadApplicationDocument(doc) {
  const safeDoc = doc && typeof doc === 'object' ? doc : {};
  const htmlContent = safeDoc.htmlContent || buildApplicationDocumentHtml(safeDoc);
  const url = createHtmlBlobUrl(htmlContent);
  if (!url || typeof document === 'undefined') return '';

  try {
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `복지신청서_${safeDoc.applicantName || '신청인'}.html`;
    anchor.rel = 'noopener';
    anchor.style.display = 'none';
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    setTimeout(() => {
      try {
        URL.revokeObjectURL(url);
      } catch {
        /* noop */
      }
    }, 4000);
    return url;
  } catch {
    return '';
  }
}

/* ------------------------------------------------------------------ */
/* 9. 인쇄                                                              */
/* ------------------------------------------------------------------ */

export function printApplicationDocument(doc) {
  if (typeof document === 'undefined') return false;

  const safeDoc = doc && typeof doc === 'object' ? doc : {};
  const htmlContent = safeDoc.htmlContent || buildApplicationDocumentHtml(safeDoc);

  try {
    const iframe = document.createElement('iframe');
    iframe.setAttribute('aria-hidden', 'true');
    iframe.style.position = 'fixed';
    iframe.style.right = '0';
    iframe.style.bottom = '0';
    iframe.style.width = '0';
    iframe.style.height = '0';
    iframe.style.border = '0';
    iframe.style.visibility = 'hidden';
    document.body.appendChild(iframe);

    const frameWindow = iframe.contentWindow;
    const frameDoc = frameWindow?.document;
    if (!frameDoc) throw new Error('iframe document unavailable');

    frameDoc.open();
    frameDoc.write(htmlContent);
    frameDoc.close();

    const triggerPrint = () => {
      try {
        frameWindow.focus();
        frameWindow.print();
      } catch {
        try {
          window.print();
        } catch {
          /* noop */
        }
      } finally {
        setTimeout(() => {
          try {
            document.body.removeChild(iframe);
          } catch {
            /* noop */
          }
        }, 1500);
      }
    };

    if (frameDoc.readyState === 'complete') {
      setTimeout(triggerPrint, 250);
    } else {
      iframe.onload = () => setTimeout(triggerPrint, 250);
    }
    return true;
  } catch {
    try {
      window.print();
      return true;
    } catch {
      return false;
    }
  }
}

/* ------------------------------------------------------------------ */
/* 10. 팩스 전송 + 보호자 알림                                          */
/* ------------------------------------------------------------------ */

export async function sendFaxAndNotifyGuardian(doc = {}, options = {}) {
  const { simulateBusy = false, onProgress } = options || {};
  const safeDoc = doc && typeof doc === 'object' ? doc : {};

  const seniorFromId = safeDoc.seniorId ? findSeniorById(safeDoc.seniorId) : null;
  const senior = safeDoc.senior || seniorFromId || mockSeniors[0] || {};

  const benefitFromId =
    senior?.id && safeDoc.benefitId
      ? findBenefitById(senior.id, safeDoc.benefitId)
      : null;
  const benefit =
    safeDoc.benefit ||
    benefitFromId ||
    (senior?.recommendedBenefits && senior.recommendedBenefits[0]) ||
    {};

  const recipientOrg =
    safeDoc.recipientOrg ||
    safeDoc.destinationAgency ||
    benefit?.agencyName ||
    senior?.communityCenter ||
    '관할 주민센터 복지민원실';

  const recipientFaxNumber = safeDoc.recipientFaxNumber || '02-000-0000';
  const pageCount = safeDoc.pageCount || 2;
  const guardianName = safeDoc.guardianName || senior?.guardianName || '';
  const guardianPhone = safeDoc.guardianPhone || senior?.guardianPhone || '';
  const seniorName = safeDoc.seniorName || safeDoc.applicantName || senior?.name || '';
  const benefitTitle =
    safeDoc.benefitTitle || benefit?.title || benefit?.name || '';

  const auditHash =
    safeDoc.auditHash ||
    fallbackDeterministicHex64(
      `${safeDoc.seniorId || senior?.id || ''}|${safeDoc.benefitId || benefit?.id || ''}`,
    );

  const emitProgress = (step, page, total) => {
    if (typeof onProgress !== 'function') return;
    try {
      onProgress(step, page, total);
    } catch {
      /* noop */
    }
  };

  emitProgress(0, 0, 2);
  await simulateNetworkDelay(1200);

  emitProgress(1, 0, 2);
  await simulateNetworkDelay(1200);

  emitProgress(2, 0, 2);
  await simulateNetworkDelay(1200);

  if (simulateBusy) {
    return {
      success: false,
      status: 'BUSY_RETRY',
      reason: '수신 팩스 회선 통화 중',
    };
  }

  emitProgress(3, 1, 2);
  await simulateNetworkDelay(1200);

  emitProgress(3, 2, 2);
  await simulateNetworkDelay(400);

  const transmittedAt = new Date().toISOString();
  const faxJobId = `FAX-${Date.now().toString(36).toUpperCase()}`;

  return {
    success: true,
    faxJobId,
    receiptId: faxJobId,
    status: 'SENT',
    faxStatus: 'SENT',
    recipientOrg,
    destinationAgency: recipientOrg,
    recipientFaxNumber,
    faxNumber: recipientFaxNumber,
    pageCount,
    transmittedAt,
    sentAt: transmittedAt,
    auditHash,
    pdfUrl: safeDoc.pdfUrl || '',
    guardianNotified: true,
    guardianName,
    guardianPhone,
    seniorName,
    benefitTitle,
  };
}
