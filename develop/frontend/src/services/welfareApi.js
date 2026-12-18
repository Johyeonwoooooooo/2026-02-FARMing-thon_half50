import { mockSeniors, findSeniorById, findBenefitById } from '../data/mockWelfareData.js';

/* ------------------------------------------------------------------ */
/* 기존 유지 API (unchanged)                                            */
/* ------------------------------------------------------------------ */

export function simulateNetworkDelay(delayMs = 250) {
  return new Promise((resolve) => {
    setTimeout(resolve, delayMs);
  });
}

export function fetchSeniors() {
  return Promise.all(
    mockSeniors.map((senior) =>
      fetchBenefits(senior, false).then((benefits) => ({
        ...senior,
        benefits,
        recommendedBenefits: benefits,
      })),
    ),
  ).then((seniors) => ({ success: true, seniors }));
}

export function fetchBenefits(senior, complexCare = false) {
  const gradeMatch = String(senior?.careGrade || '').match(/(\d)\s*등급/);
  const grade = gradeMatch ? gradeMatch[1] : '0';
  const url =
    `/api/benefits?grade=${encodeURIComponent(grade)}` +
    `&complexCare=${complexCare ? 'true' : 'false'}`;
  return fetch(url, { headers: { Accept: 'application/json' } })
    .then((res) =>
      res.ok ? res.json() : Promise.reject(new Error('신청 가능한 서류를 불러오지 못했어요.')),
    )
    .then((list) => (Array.isArray(list) ? list : []))
    .then((list) =>
      list.map((b) => ({
        ...b,
        summary: b.summary ?? b.description ?? '',
        ontologyReasons: [b.reason],
        supportDetail: [b.holdCondition, b.blockCondition].join(' · '),
      })),
    );
}
/**
 * @param {{ expectedSeniorId?: string, simulateMismatch?: boolean }} [options]
 */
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

/**
 * @param {{ seniorId?: string, benefitId?: string, simulateFailure?: boolean }} [options]
 */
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

/**
 * @typedef {object} WelfareDoc
 * @property {string} [documentId]
 * @property {string} [seniorId]
 * @property {string} [benefitId]
 * @property {string} [applicantName]
 * @property {string} [maskedRrn]
 * @property {string} [address]
 * @property {string} [benefitTitle]
 * @property {string} [recipientOrg]
 * @property {string} [destinationAgency]
 * @property {string} [recipientFaxNumber]
 * @property {number} [pageCount]
 * @property {string} [guardianName]
 * @property {string} [guardianPhone]
 * @property {string} [seniorName]
 * @property {string} [auditHash]
 * @property {string} [pdfUrl]
 * @property {string} [voiceConsentAt]
 * @property {string} [signatureDataUrl]
 * @property {string} [createdAt]
 * @property {any} [senior]
 * @property {any} [benefit]
 */

function buildAuditPayloadText(doc = {}) {
  const safe = /** @type {WelfareDoc} */ (doc && typeof doc === 'object' ? doc : {});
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
  const text = typeof payloadText === 'string' ? payloadText : JSON.stringify(payloadText ?? '');
  try {
    const subtle = typeof window !== 'undefined' ? window?.crypto?.subtle : undefined;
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
/* 시연 화면 기본 정보                                                   */
/* ------------------------------------------------------------------ */

/**
 * @param {{
 *   senior?: any,
 *   benefit?: any,
 *   ocrData?: any,
 *   signatureDataUrl?: string,
 *   voiceConsentAt?: string
 * }} [options]
 */
export function createFallbackApplicationDocument({
  senior,
  benefit,
  ocrData,
  signatureDataUrl = '',
  voiceConsentAt,
} = {}) {
  const resolvedSenior = senior || mockSeniors[0] || {};
  const resolvedBenefit =
    benefit || (resolvedSenior?.recommendedBenefits && resolvedSenior.recommendedBenefits[0]) || {};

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
      resolvedBenefit?.agencyName || resolvedSenior?.communityCenter || '관할 주민센터 복지민원실',
    voiceConsentAt: voiceConsentAt || new Date().toISOString(),
    signatureDataUrl,
  };

  const auditHash = fallbackDeterministicHex64(buildAuditPayloadText(draft));

  return {
    ...draft,
    documentType: '주민등록증',
    benefitSummary: resolvedBenefit?.summary || resolvedBenefit?.description || '',
    recipientFaxNumber: '02-000-0000',
    guardianName: resolvedSenior?.guardianName || '',
    guardianPhone: resolvedSenior?.guardianPhone || '',
    auditHash,
  };
}

/* ------------------------------------------------------------------ */
/* 7. PDF 문서 생성                                               */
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
    benefit || (resolvedSenior?.recommendedBenefits && resolvedSenior.recommendedBenefits[0]) || {};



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
      benefit?.agencyName || resolvedSenior?.communityCenter || '관할 주민센터 복지민원실',
    recipientFaxNumber: '02-000-0000',
    guardianName: resolvedSenior?.guardianName || '',
    guardianPhone: resolvedSenior?.guardianPhone || '',
    signatureDataUrl: signatureDataUrl || '',
    voiceConsentAt: voiceConsentAt || new Date().toISOString(),
  };

  const auditHash = await computeAuditHash(buildAuditPayloadText(base));

  return fetch(`/api/pdf/${benefit.formType}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload.body),
  })
    .then((res) => {
      if (!res.ok) throw new Error('PDF 생성에 실패했어요.');
      const ct = res.headers.get('content-type') || '';
      if (!ct.toLowerCase().includes('pdf')) throw new Error('PDF 응답이 아니에요.');
      return res.blob();
    })
    .then((blob) => ({
      ...base,
      auditHash,
      pageCount: benefit.pageCount,
      pdfUrl: URL.createObjectURL(blob),
    }));
}

/* ------------------------------------------------------------------ */
/* 8. 다운로드                                                          */
/* ------------------------------------------------------------------ */

export function downloadApplicationDocument(doc) {
  if (!doc || !doc.pdfUrl) return;
  const a = document.createElement('a');
  a.href = doc.pdfUrl;
  a.download = (doc.fileName || 'application') + '.pdf';
  document.body.appendChild(a);
  a.click();
  a.remove();
}

export function printApplicationDocument(doc) {
  if (!doc || !doc.pdfUrl) return;
  const w = window.open(doc.pdfUrl, '_blank', 'noopener,noreferrer');
  if (w) w.focus();
}
export async function sendFaxAndNotifyGuardian(doc = {}, options = {}) {
  const { simulateBusy = false, onProgress } = options || {};
  const safeDoc = /** @type {WelfareDoc} */ (doc && typeof doc === 'object' ? doc : {});

  const seniorFromId = safeDoc.seniorId ? findSeniorById(safeDoc.seniorId) : null;
  const senior = safeDoc.senior || seniorFromId || mockSeniors[0] || {};

  const benefitFromId =
    senior?.id && safeDoc.benefitId ? findBenefitById(senior.id, safeDoc.benefitId) : null;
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
  const benefitTitle = safeDoc.benefitTitle || benefit?.title || benefit?.name || '';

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

  emitProgress(0, 0, pageCount);
  await simulateNetworkDelay(1200);

  emitProgress(1, 0, pageCount);
  await simulateNetworkDelay(1200);

  emitProgress(2, 0, pageCount);
  await simulateNetworkDelay(1200);

  if (simulateBusy) {
    return {
      success: false,
      status: 'BUSY_RETRY',
      reason: '수신 팩스 회선 통화 중',
    };
  }

  emitProgress(3, 1, pageCount);
  await simulateNetworkDelay(1200);

  emitProgress(3, pageCount, pageCount);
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
