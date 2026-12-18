import { InfoCard, SelectButton } from '../components/ui/index.js';

export default function ApplicationFields({ formType, values, onChange }) {
  const setValue = (key, value) => onChange({ ...values, [key]: value });

  const text = (key, label, required = false) => (
    <label className="block" key={key}>
      <span className="block mb-2 text-[18px] text-[#4E5968]">{label}</span>
      <input
        className="w-full h-[56px] px-4 rounded-[16px] bg-white text-[18px] text-[#191F28]"
        type="text"
        value={values[key] ?? ''}
        onChange={(event) => setValue(key, event.target.value)}
        placeholder={`${label} 입력`}
        required={required || key === 'physicalChangeItem' || key === 'physicalChangeReason'}
      />
    </label>
  );

  const choice = (
    key,
    label,
    options = [
      [true, '예'],
      [false, '아니오'],
    ],
  ) => (
    <div className="block" key={key}>
      <div className="block mb-2 text-[18px] text-[#4E5968]">{label}</div>
      <div className="grid grid-cols-2 gap-4">
        {options.map(([value, optionLabel]) => (
          <SelectButton
            key={String(value)}
            selected={values[key] === value}
            onClick={() => setValue(key, value)}
          >
            {optionLabel}
          </SelectButton>
        ))}
      </div>
    </div>
  );

  return (
    <div className="mt-4 grid gap-4">
      {formType === 'welfareEquipment' && (
        <InfoCard title="신청 정보">
          <div className="grid gap-4">{text('longtermCareNumber', '장기요양인정번호 (선택)')}</div>
        </InfoCard>
      )}

      {formType === 'welfareEquipment' && (
        <InfoCard title="복지용구 신청 정보">
          <div className="grid gap-4">
            {text('birthDate', '생년월일 (선택)')}
            {text('physicalChangeItem', '신체변화 품목')}
            {text('physicalChangeReason', '신체변화 사유')}
          </div>
        </InfoCard>
      )}

      {formType === 'longtermCare' && (
        <InfoCard title="장기요양 신청 정보">
          <div className="grid gap-4">
            {text('changeReason', '변경 사유')}
            {choice('hasGuardian', '보호자 여부')}
            {choice('hasInfectiousDisease', '감염병 여부')}
            {choice('hasMentalIllness', '정신질환 여부')}
            {choice('mailAddressType', '우편 수령 주소', [
              ['registeredAddress', '주민등록지'],
              ['actualAddress', '실제 거주지'],
            ])}
            {values.mailAddressType === 'actualAddress' &&
              text('actualAddress', '실제 거주지 주소', true)}
            <p className="text-[18px] text-[#4E5968]">우편 수령인은 신청인으로 접수됩니다.</p>
          </div>
        </InfoCard>
      )}

      {(formType === 'welfareEquipment' || formType === 'longtermCare') && (
        <InfoCard title="서명자 정보">
          <div className="grid gap-4">
            {choice('signerRole', '서명자 구분', [
              ['applicant', '신청인'],
              ['representative', '대리인'],
            ])}
            {values.signerRole === 'representative' && (
              <>
                {text('representativeName', '대리인 성명')}
                {text('representativeRelation', '대리인 관계')}
                <label className="flex items-start gap-3 rounded-[16px] bg-[#E8F3FF] p-4 text-[18px] text-[#191F28]">
                  <input
                    className="mt-1 h-6 w-6 accent-[#3182F6]"
                    type="checkbox"
                    checked={values.representativeEligible === true}
                    onChange={(event) => setValue('representativeEligible', event.target.checked)}
                  />
                  <span>
                    대리인은 개인 요양보호사(간병인)가 아니며, 위임 가능한 자격을 갖추고 있음을
                    확인합니다.
                  </span>
                </label>
              </>
            )}
          </div>
        </InfoCard>
      )}

      {formType === 'integratedCare' && (
        <InfoCard title="통합지원 본인 신청">
          <div className="grid gap-4">
            {choice('personalInfoAgree', '개인정보 수집·이용 동의')}
            {choice('adminInfoAgree', '행정정보 이용 동의')}
            {choice('proxySupportAgree', '대리 지원 동의', [
              [true, '예'],
              [false, '아니오'],
              [null, '미응답'],
            ])}
            {values.proxySupportAgree === true && (
              <p className="text-[18px] text-[#3182F6]">
                대리 지원을 '예'로 선택하면 별도의 서명이 필요합니다.
              </p>
            )}
            {choice('notifyMethod', '안내 방법', [
              ['paper', '서면'],
              ['sms', '문자'],
            ])}
          </div>
        </InfoCard>
      )}
    </div>
  );
}

const has = (v) => v !== undefined && v !== null && String(v).trim() !== '';
const optional = (obj, key, value) => {
  if (has(value)) obj[key] = value;
};
const required = (ok, msg) => {
  if (!ok) throw new Error(msg);
};

export function buildPayload(senior, benefit, signatureDataUrl, values) {
  const applicant = {
    name: senior.name,
    address: senior.address,
    longtermCareGrade: senior.careGrade,
  };
  optional(applicant, 'birthDate', values.birthDate);
  optional(applicant, 'phone', values.phone);
  optional(applicant, 'longtermCareNumber', values.longtermCareNumber);
  const base = { signatureImage: signatureDataUrl, applicant };
  const formType = benefit.formType;
  const representative =
    values.signerRole === 'representative'
      ? { name: values.representativeName, relation: values.representativeRelation }
      : undefined;

  if (formType === 'welfareEquipment') {
    required(has(values.physicalChangeItem), '복지용구 품목을 입력해 주세요.');
    required(has(values.physicalChangeReason), '신체변화 사유를 입력해 주세요.');
    required(
      values.signerRole === 'applicant' || values.signerRole === 'representative',
      '서명자 구분을 선택해 주세요.',
    );
    if (values.signerRole === 'representative') {
      required(has(values.representativeName), '대리인 성명을 입력해 주세요.');
      required(has(values.representativeRelation), '대리인 관계를 입력해 주세요.');
      required(values.representativeEligible === true, '대리인 자격 확인에 동의해 주세요.');
    }
    return {
      ...base,
      category: 'physicalChange',
      physicalChangeItem: values.physicalChangeItem,
      physicalChangeReason: values.physicalChangeReason,
      signerRole: values.signerRole,
      ...(representative ? { representative } : {}),
    };
  }

  if (formType === 'longtermCare') {
    required(has(values.changeReason), '등급변경 사유를 입력해 주세요.');
    required(typeof values.hasGuardian === 'boolean', '후견인 여부를 선택해 주세요.');
    required(typeof values.hasInfectiousDisease === 'boolean', '감염병 여부를 선택해 주세요.');
    required(typeof values.hasMentalIllness === 'boolean', '정신질환 여부를 선택해 주세요.');
    required(
      values.signerRole === 'applicant' || values.signerRole === 'representative',
      '서명자 구분을 선택해 주세요.',
    );
    if (values.signerRole === 'representative') {
      required(has(values.representativeName), '대리인 성명을 입력해 주세요.');
      required(has(values.representativeRelation), '대리인 관계를 입력해 주세요.');
      required(values.representativeEligible === true, '대리인 자격 확인에 동의해 주세요.');
    }
    required(
      values.mailAddressType === 'registeredAddress' || values.mailAddressType === 'actualAddress',
      '우편 수령 주소를 선택해 주세요.',
    );
    if (values.mailAddressType === 'actualAddress') {
      required(has(values.actualAddress), '실제 거주지 주소를 입력해 주세요.');
    }
    return {
      ...base,
      applicationType: 'gradeChange',
      changeReason: values.changeReason,
      hasGuardian: values.hasGuardian,
      hasInfectiousDisease: values.hasInfectiousDisease,
      hasMentalIllness: values.hasMentalIllness,
      applicant: {
        ...applicant,
        ...(values.mailAddressType === 'actualAddress'
          ? { actualAddress: values.actualAddress }
          : {}),
      },
      mailAddressType: values.mailAddressType,
      mailRecipient: 'applicant',

      signerRole: values.signerRole,
      ...(representative ? { representative } : {}),
    };
  }

  if (formType === 'integratedCare') {
    required(values.personalInfoAgree === true, '개인정보 수집·이용 동의가 필요합니다.');
    required(values.adminInfoAgree === true, '행정정보 이용 동의가 필요합니다.');
    required(
      values.notifyMethod === 'paper' || values.notifyMethod === 'sms',
      '알림 방법을 선택해 주세요.',
    );
    return {
      ...base,
      applicantRole: 'self',
      consents: {
        personalInfoAgree: values.personalInfoAgree,
        adminInfoAgree: values.adminInfoAgree,
        proxySupportAgree: values.proxySupportAgree ?? null,
      },
      notifyTarget: 'applicant',
      notifyMethods: [values.notifyMethod],
    };
  }

  throw new Error('지원하지 않는 신청 유형입니다.');
}
