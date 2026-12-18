/**
 * React <-> interview Flask backend client for actual dialogue analysis.
 * Vite proxies /interview-api to 127.0.0.1:8001 and adds the local Origin header.
 */

const apiBase = String(import.meta.env?.VITE_INTERVIEW_API_BASE || '/interview-api').replace(/\/+$/, '');

export const decisionLabels = {
  PASS: '통과',
  RETRY: '재질문 필요',
  HOLD: '보류 · 추가 확인',
  BLOCK: '절차 중단',
};

export const riskTypeLabels = {
  direct_coercion: '직접적 강압',
  indirect_coercion: '간접적 강압',
  leading_question: '유도성 발언',
  time_pressure: '시간적 압박',
  deceptive: '기만성 발언',
  repeated_pressure: '반복적 압박',
};

const formIds = new Set(['Form1_WelfareEquip', 'Form2_IntegratedCare', 'Form3_GradeChange']);
const formTypeMap = {
  welfareEquipment: 'Form1_WelfareEquip',
  integratedCare: 'Form2_IntegratedCare',
  longtermCare: 'Form3_GradeChange',
};
const titleMap = {
  '복지용구 추가급여': 'Form1_WelfareEquip',
  '복지용구 추가급여 신청': 'Form1_WelfareEquip',
  '통합지원': 'Form2_IntegratedCare',
  '의료·요양 통합돌봄': 'Form2_IntegratedCare',
  '장기요양등급 변경': 'Form3_GradeChange',
  '장기요양등급 변경신청': 'Form3_GradeChange',
};

export function resolveInterviewBenefit(benefit) {
  if (!benefit) return null;
  const candidates = [benefit.ontologyForm, benefit.id, benefit.formType, benefit.title];
  for (const candidate of candidates) {
    if (typeof candidate !== 'string') continue;
    const trimmed = candidate.trim();
    if (formIds.has(trimmed)) return trimmed;
    if (formTypeMap[trimmed]) return formTypeMap[trimmed];
    if (titleMap[trimmed]) return titleMap[trimmed];
  }
  return null;
}

async function parseJson(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

async function request(path, { method = 'GET', body, allowUnavailable = false } = {}) {
  const headers = { Accept: 'application/json' };
  if (method === 'POST') headers['X-Interview'] = '1';
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  let response;
  try {
    response = await fetch(`${apiBase}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('인터뷰 분석 서버에 연결할 수 없습니다. 인터뷰 서버(8001) 실행을 확인해 주세요.');
  }
  const data = await parseJson(response);
  if (response.ok) return data;
  if (allowUnavailable && response.status === 503 && data?.analysisAvailable === false) {
    return data;
  }
  const fallback =
    response.status === 403
      ? '인터뷰 서버의 로컬 요청 확인에 실패했습니다. Vite 개발 서버의 /interview-api 프록시로 접속해 주세요.'
      : '인터뷰 분석 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.';
  const error = new Error(data?.error || fallback);
  error.status = response.status;
  error.code = data?.code;
  throw error;
}

export function createInterviewSession({ benefit, snapshot = null }) {
  const body = { benefit };
  if (snapshot) body.snapshot = snapshot;
  return request('/interview/sessions', { method: 'POST', body });
}

export function addInterviewTurn(sessionId, turn) {
  return request(`/interview/sessions/${encodeURIComponent(sessionId)}/turns`, {
    method: 'POST',
    body: turn,
  });
}

export function analyzeInterviewSession(sessionId) {
  return request(`/interview/sessions/${encodeURIComponent(sessionId)}/analyze`, {
    method: 'POST',
    body: {},
    allowUnavailable: true,
  });
}

export async function clearInterviewSession(sessionId) {
  if (!sessionId) return;
  try {
    await fetch(`${apiBase}/interview/sessions/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
      headers: { 'X-Interview': '1' },
      keepalive: true,
    });
  } catch {
    /* cleanup failure must not break navigation */
  }
}
