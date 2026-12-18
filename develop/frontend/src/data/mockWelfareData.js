export const mockSeniors = [
  {
    id: 'senior-kim',
    name: '김영숙',
    age: 84,
    careGrade: '장기요양 1등급',
    mobilityStatus: '와상(침상 생활)',
    address: '서울시 마포구 성산로 128, 102동 405호',
    maskedRrn: '420315-*******',
    communityCenter: '성산1동 주민센터',
    guardianName: '김민수',
    guardianRelation: '장남',
    guardianPhone: '010-4821-3910',
    recommendedBenefits: [
      {
        id: 'benefit-visit-care',
        title: '장기요양 재가급여(방문요양)',
        summary: '와상 어르신 가정에 요양보호사가 방문하여 신체활동 및 가사 지원을 제공합니다.',
        ontologyReasons: ['장기요양 1등급', '와상 상태', '기초연금 수급'],
        supportDetail: '월 한도 내에서 방문요양 서비스를 이용할 수 있으며, 본인부담금은 소득에 따라 감경됩니다. 신청은 국민건강보험공단을 통해 진행됩니다.',
        agencyName: '국민건강보험공단',
      },
      {
        id: 'benefit-basic-pension',
        title: '기초연금 신청',
        summary: '만 65세 이상 어르신 중 소득인정액 기준을 충족하면 매월 연금을 지급합니다.',
        ontologyReasons: ['만 65세 이상', '기초연금 수급', '저소득 어르신'],
        supportDetail: '소득인정액에 따라 월 최대 33만 원을 지급하며, 주민센터에서 신청할 수 있습니다.',
        agencyName: '성산1동 주민센터',
      },
      {
        id: 'benefit-energy-voucher',
        title: '에너지바우처 지원',
        summary: '취약계층 어르신 가구에 냉·난방 에너지 비용을 바우처로 지원합니다.',
        ontologyReasons: ['기초연금 수급', '와상 상태', '취약계층 가구'],
        supportDetail: '여름·겨울철 에너지 사용 비용을 국민행복카드 또는 지역화폐로 지원받을 수 있습니다.',
        agencyName: '한국에너지공단',
      },
    ],
  },
  {
    id: 'senior-park',
    name: '박철민',
    age: 79,
    careGrade: '장기요양 2등급',
    mobilityStatus: '거동 불편(실내 휠체어)',
    address: '서울시 은평구 통일로 715, 203호',
    maskedRrn: '470902-*******',
    communityCenter: '불광1동 주민센터',
    guardianName: '박지연',
    guardianRelation: '장녀',
    guardianPhone: '010-9132-7745',
    recommendedBenefits: [
      {
        id: 'benefit-special-transport',
        title: '특별교통수단(장애인·고령자 이동지원)',
        summary: '휠체어 이용 어르신이 병원이나 외출 시 이용할 수 있는 이동 서비스입니다.',
        ontologyReasons: ['장기요양 2등급', '휠체어 이용', '거동 불편'],
        supportDetail: '사전 예약 후 저렴한 요금으로 차량을 이용할 수 있으며, 보호자 동반이 가능합니다.',
        agencyName: '불광1동 주민센터',
      },
      {
        id: 'benefit-medical-expense',
        title: '의료비 본인부담금 지원',
        summary: '고령·저소득 어르신의 병원 진료비 중 본인부담금 일부를 지원합니다.',
        ontologyReasons: ['장기요양 2등급', '기초연금 수급', '저소득 어르신'],
        supportDetail: '연간 한도 내에서 입원·외래 본인부담금을 지원받을 수 있으며, 주민센터에 신청합니다.',
        agencyName: '불광1동 주민센터',
      },
    ],
  },
  {
    id: 'senior-lee',
    name: '이순자',
    age: 88,
    careGrade: '장기요양 1등급',
    mobilityStatus: '와상(전적 도움 필요)',
    address: '경기도 고양시 덕양구 화신로 260, 501동 802호',
    maskedRrn: '381124-*******',
    communityCenter: '화정1동 행정복지센터',
    guardianName: '이현우',
    guardianRelation: '아들',
    guardianPhone: '010-5503-2189',
    recommendedBenefits: [
      {
        id: 'benefit-visit-nursing',
        title: '장기요양 방문간호 서비스',
        summary: '간호사가 가정을 방문하여 건강 체크와 투약·처치 관리를 제공합니다.',
        ontologyReasons: ['장기요양 1등급', '와상 상태', '전적 도움 필요'],
        supportDetail: '의사 처방에 따라 방문간호를 월 한도 내에서 이용할 수 있으며, 본인부담금이 발생합니다.',
        agencyName: '국민건강보험공단',
      },
      {
        id: 'benefit-emergency-safety',
        title: '응급안전안심서비스',
        summary: '와상·독거 어르신 가정에 응급호출 장비를 설치해 위급 상황에 대응합니다.',
        ontologyReasons: ['와상 상태', '독거 어르신', '응급 위험 높음'],
        supportDetail: '화재·응급 상황 발생 시 자동으로 119에 신고되며, 생활지원사가 정기 방문합니다.',
        agencyName: '화정1동 행정복지센터',
      },
    ],
  },
];

export function findSeniorById(seniorId) {
  return mockSeniors.find((senior) => senior.id === seniorId) || null;
}

export function findBenefitById(seniorId, benefitId) {
  const senior = findSeniorById(seniorId);
  if (!senior) {
    return null;
  }
  return senior.recommendedBenefits.find((benefit) => benefit.id === benefitId) || null;
}
