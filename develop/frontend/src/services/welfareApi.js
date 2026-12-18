import {
  mockSeniors,
  findSeniorById,
  findBenefitById,
} from '../data/mockWelfareData.js';

function simulateNetworkDelay(delayMs = 250) {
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

export async function sendFaxAndNotifyGuardian({ seniorId, benefitId, signatureDataUrl = '' } = {}) {
  await simulateNetworkDelay(450);

  const senior = findSeniorById(seniorId);
  if (!senior) {
    return {
      success: false,
      errorCode: 'INVALID_REQUEST',
      message: '어르신 정보를 찾을 수 없어 신청을 전송하지 못했습니다.',
    };
  }

  const benefit = findBenefitById(seniorId, benefitId);
  if (!benefit) {
    return {
      success: false,
      errorCode: 'INVALID_REQUEST',
      message: '선택한 복지 혜택 정보를 찾을 수 없어 신청을 전송하지 못했습니다.',
    };
  }

  const sentAt = new Date().toISOString();
  const receiptId = `FAX-${Date.now()}-${senior.id}-${benefit.id}`;

  return {
    success: true,
    receiptId,
    faxStatus: 'SENT',
    sentAt,
    destinationAgency: benefit.agencyName || senior.communityCenter,
    faxNumber: '02-3153-6800',
    hasSignature: Boolean(signatureDataUrl),
    guardianNotified: true,
    guardianName: senior.guardianName,
    guardianPhone: senior.guardianPhone,
    seniorName: senior.name,
    benefitTitle: benefit.title,
  };
}
