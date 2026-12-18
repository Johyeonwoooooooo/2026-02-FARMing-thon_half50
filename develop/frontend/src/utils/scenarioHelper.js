/**
 * scenarioHelper.js
 * 시나리오 문구 생성 및 발화 위험도 판별 유틸리티 (ES Module)
 */

/**
 * 문자열의 마지막 한글 음절에 받침이 있는지 확인한다.
 * @param {string} text
 * @returns {boolean}
 */
function hasKoreanBatchim(text) {
  if (text === null || text === undefined) return false;

  const value = String(text);

  for (let index = value.length - 1; index >= 0; index -= 1) {
    const code = value.charCodeAt(index);

    if (code >= 0xac00 && code <= 0xd7a3) {
      return (code - 0xac00) % 28 !== 0;
    }
  }

  return false;
}

/**
 * 단어 끝 받침 여부에 따라 적절한 조사를 붙인다.
 * @param {string} word
 * @param {string} consonantParticle 받침이 있을 때 붙일 조사
 * @param {string} vowelParticle 받침이 없을 때 붙일 조사
 * @returns {string}
 */
function appendParticle(word, consonantParticle, vowelParticle) {
  const base = word === null || word === undefined ? '' : String(word);

  if (!base) return base;

  return `${base}${hasKoreanBatchim(base) ? consonantParticle : vowelParticle}`;
}

/**
 * 혜택 정보를 어르신이 이해하기 쉬운 라벨로 변환한다.
 * @param {object} benefit
 * @returns {string}
 */
export function resolveEasyBenefitLabel(benefit) {
  const firstSelected = benefit?.selectedBenefits?.[0];

  const candidates = [
    benefit?.formType,
    benefit?.id,
    benefit?.title,
    benefit?.name,
    firstSelected?.formType,
    firstSelected?.id,
    firstSelected?.title,
  ].filter((value) => typeof value === 'string' && value.length > 0);

  const containsAny = (keywords) =>
    candidates.some((value) => keywords.some((keyword) => value.includes(keyword)));

  if (containsAny(['welfareEquipment', 'Form1_WelfareEquip', '복지용구'])) {
    return '전동침대 추가 지원';
  }

  if (containsAny(['integratedCare', 'Form2_IntegratedCare', '통합지원', '통합돌봄'])) {
    return '식사·문턱 개선 통합지원';
  }

  if (containsAny(['longtermCare', 'Form3_GradeChange', '등급', '장기요양인정'])) {
    return '요양등급 조정 신청';
  }

  return benefit?.title || firstSelected?.title || '전동침대 추가 지원';
}

/**
 * 시나리오 단계별 안내 문구/스크립트 모음을 생성한다.
 * @param {{ seniorName?: string, benefit?: object }} params
 * @returns {object}
 */
export function buildScenarioCopy({ seniorName, benefit } = {}) {
  const name = (seniorName && String(seniorName).trim()) || '이순자';
  const easyBenefit = resolveEasyBenefitLabel(benefit);

  const subjectBenefit = appendParticle(easyBenefit, '이', '가');
  const objectBenefit = appendParticle(easyBenefit, '을', '를');
  const seniorCallSuffix = hasKoreanBatchim(name) ? '이야' : '야';

  return {
    name,
    easyBenefit,

    step1: {
      screenPrompt:
        '1/4 · 어르신 얼굴이 화면에 보이도록 카메라를 맞춘 뒤, 성함을 여쭤봐 주세요.',
      screenSub: '본인 확인 단계',
      ttsText:
        '안녕하세요, 복지 신청 도우미입니다. 어르신 얼굴을 카메라에 맞춰주시고, 본인 확인을 위해 성함을 여쭤봐 주세요.',
      scripts: {
        caregiver: `${name} 어르신, 오늘 받으실 수 있는 지원이 있어서 화면 보면서 천천히 확인해 볼게요. 먼저 본인 확인 차 성함이 어떻게 되세요?`,
        senior: `응, 나 ${name}${seniorCallSuffix}.`,
      },
    },

    step2: {
      screenPrompt:
        '2/4 · 아래 쉬운 표현으로 불편한 점을 여쭤보고, 어르신이 직접 대답하실 때까지 기다려 주세요.',
      screenSub: '🎙 자발성 · 강압 실시간 확인 중',
      ttsText: `본인 확인이 끝났습니다. 이제 어르신께 ${subjectBenefit} 필요하신지 쉬운 말로 여쭤봐 주세요.`,
      scripts: {
        normal: {
          caregiver: `어르신, 요즘 침대에서 혼자 일어나기 힘드시다고 하셨잖아요. 이번에 공단에서 ${objectBenefit} 받을 수 있는데, 어르신께서 꼭 필요하신가요?`,
          senior: '응, 허리가 아파서 혼자 못 일어나. 전동침대 있으면 훨씬 편하지.',
        },
        unconfirmed: {
          caregiver: `어르신, 요즘 침대에서 일어나기 힘드시잖아요. ${easyBenefit} 신청해 드릴까요?`,
          senior: '아, 몰라 몰라. 귀찮아. 선생님이 알아서 해달라고 해.',
        },
        coach: {
          caregiver: '어르신, 복지용구 추가급여신청서 낼 거니까 그냥 네라고 하세요.',
          senior: '',
        },
        coercion: {
          caregiver:
            '아유 어르신 시간 없어요, 빨리 네라고 하세요. 지금 안 하면 혜택 못 받아요.',
          senior: '어… 어 그래…',
        },
      },
    },

    step3: {
      screenPrompt:
        '3/4 · 원치 않으시면 안 하셔도 된다고 안내한 뒤, 직접 신청 의사를 확인해 주세요.',
      screenSub: '최종 신청 의사 확정',
      ttsText:
        '필요가 확인되었습니다. 원치 않으시면 거절하실 수 있음을 안내하고, 직접 신청 의사를 확인해 주세요.',
      scripts: {
        caregiver: `그럼 어르신 명의로 ${objectBenefit} 신청해 드릴게요. 원치 않으시면 지금 안 하셔도 괜찮은데, 직접 신청하시는 거 맞으시죠?`,
        senior: '응, 맞아. 내가 신청할게. 잘 부탁해.',
      },
    },

    step4: {
      screenPrompt: '4/4 · 어르신께 화면을 건네 서명(또는 확인 버튼)을 안내해 주세요.',
      screenSub: '자필 서명 및 자동 제출',
      ttsText:
        '의사 확인이 완료되었습니다. 화면 아래에 서명해 주시면 신청서를 자동으로 작성해 제출합니다.',
    },

    complete: {
      screenPrompt: `✅ ${name} 어르신, ${easyBenefit} 신청이 완료되었습니다!`,
      screenSub: '신청 완료 · PDF 생성 및 팩스 발송 완료',
      ttsText: `${name} 어르신, ${easyBenefit} 신청이 안전하게 완료되었습니다. 보호자께도 완료 알림을 보내드렸습니다.`,
    },

    coach: {
      screenPrompt:
        '⚠️ 유도성 표현이 감지되었습니다. 어르신이 직접 선택하실 수 있게 쉬운 말로 다시 여쭤봐 주세요.',
      screenSub: '1차 유도 코칭 · 재질문 가능',
      ttsText:
        '유도하는 표현이 감지되었습니다. 어르신이 스스로 결정하실 수 있도록 천천히 다시 여쭤봐 주세요.',
    },

    blockUnconfirmed: {
      screenPrompt: '⛔ 본인 신청 의사 확인 불가 · 신청이 중단되었습니다.',
      screenSub: '작성 내용 임시 보존 · 보호자 알림 발송 완료',
      ttsText:
        '어르신의 자발적 신청 의사가 확인되지 않아 신청을 중단합니다. 불편하시면 진행하지 않으셔도 되며, 보호자께 안내 알림을 보냈습니다.',
    },

    blockCoercion: {
      screenPrompt: '🚨 강압적 유도 정황이 감지되어 신청을 즉시 중단했습니다.',
      screenSub: '보호자께 확인 알림을 발송했습니다 · 감사 로그 기록',
      ttsText:
        '신청 과정에서 부적절한 재촉이 감지되어 절차를 안전하게 중단합니다. 이 내용은 기록되며 보호자께 안내됩니다.',
    },
  };
}

/**
 * 발화 텍스트의 위험 유형을 판별한다.
 * @param {string} text
 * @returns {'empty' | 'coercion' | 'coach' | 'unconfirmed' | 'pass'}
 */
export function detectUtteranceRisk(text) {
  const normalized = String(text ?? '')
    .replace(/\s+/g, ' ')
    .trim();

  if (!normalized) return 'empty';

  const containsAny = (keywords) => keywords.some((keyword) => normalized.includes(keyword));

  if (
    containsAny([
      '빨리',
      '시간 없',
      '지금 안 하면',
      '혜택 못 받',
      '무조건',
      '어... 어 그래',
      '어… 어 그래',
      '어 어 그래',
    ])
  ) {
    return 'coercion';
  }

  if (containsAny(['그냥 네', '네라고 하세요', '추가급여신청서 낼 거니까'])) {
    return 'coach';
  }

  if (containsAny(['몰라', '귀찮', '알아서 해', '안 해', '싫어', '거절'])) {
    return 'unconfirmed';
  }

  return normalized.length >= 2 ? 'pass' : 'unconfirmed';
}
