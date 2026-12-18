import { useEffect, useRef, useState } from 'react';
import SignatureStep from './SignatureStep.jsx';
import { buildPayload } from './ApplicationFields.jsx';
import {
  createFallbackApplicationDocument,
  generateApplicationPdf,
} from '../services/welfareApi.js';

export default function SignatureView(props) {
  const hasPlanForms =
    Array.isArray(props.benefit?.plan?.forms) && props.benefit.plan.forms.length > 0;
  const fallbackFormType = props.benefit?.formType || 'welfareEquipment';
  const fallbackBenefit = {
    ...(props.benefit || {}),
    formType: fallbackFormType,
    title: props.benefit?.title || '복지용구 추가급여 신청',
    agencyName: props.benefit?.agencyName || props.senior?.communityCenter || '국민건강보험공단',
    pageCount: props.benefit?.pageCount || 2,
  };
  const fallbackFormPlan = {
    formType: fallbackFormType,
    steps: [
      { id: 'info', label: '신청 서류 확인' },
      { id: 'signature', label: '신청인 본인 서명' },
    ],
    attachments: ['신분증 사본'],
    blockedActors: ['개인 요양보호사(간병인)'],
  };
  const forms = hasPlanForms ? props.benefit.plan.forms : [fallbackFormPlan];
  const createInitialValues = () =>
    hasPlanForms
      ? { phone: props.benefit?.phone }
      : {
          phone: props.benefit?.phone,
          physicalChangeItem: '전동침대',
          physicalChangeReason: '거동 불편 및 와상 돌봄 필요',
          signerRole: 'applicant',
        };

  const [formIndex, setFormIndex] = useState(1),
    [stepIndex, setStepIndex] = useState(1),
    [values, setValues] = useState(createInitialValues),
    [mainSig, setMainSig] = useState('');
  const consentRef = useRef({}),
    docsRef = useRef([]),
    transferredRef = useRef(false);
  const activeRef = useRef(false);
  useEffect(() => {
    activeRef.current = true;
    return () => {
      activeRef.current = false;
      if (!transferredRef.current) {
        docsRef.current.forEach((d) => {
          if (d?.pdfUrl) URL.revokeObjectURL(d.pdfUrl);
        });
      }
    };
  }, []);
  const currentForm = forms[formIndex - 1] || fallbackFormPlan,
    currentBenefit = hasPlanForms
      ? props.benefit.selectedBenefits?.find((b) => b.formType === currentForm?.formType) ||
        props.benefit.selectedBenefits?.[formIndex - 1] ||
        fallbackBenefit
      : fallbackBenefit,
    steps = currentForm?.steps?.slice(1) || fallbackFormPlan.steps.slice(1),
    currentStep = steps[stepIndex - 1] || steps[0];
  const isConsent = (id) =>
    ['personalInfoAgree', 'adminInfoAgree', 'proxySupportAgree'].includes(id);
  const nextStep = (vals) => {
    let next = stepIndex + 1;
    while (next <= steps.length && isConsent(steps[next - 1].id) && !vals[steps[next - 1].id])
      next++;
    return next;
  };
  const finishForm = async (vals, main) => {
    const body = buildPayload(props.senior, currentBenefit, main, vals);

    let doc;
    try {
      doc = await generateApplicationPdf({
        ...props,
        benefit: currentBenefit,
        body:
          currentBenefit.formType === 'integratedCare'
            ? { ...body, consentSignatures: consentRef.current }
            : body,
        signatureDataUrl: main,
      });
    } catch (error) {
      if (hasPlanForms) throw error;
      doc = createFallbackApplicationDocument({
        senior: props.senior,
        benefit: currentBenefit,
        ocrData: props.ocrData,
        signatureDataUrl: main,
        voiceConsentAt: props.voiceConsentAt,
      });
    }
    if (!activeRef.current) {
      if (doc?.pdfUrl) URL.revokeObjectURL(doc.pdfUrl);
      return;
    }
    docsRef.current.push(doc);
    setValues(createInitialValues());
    setMainSig('');
    consentRef.current = {};
    if (formIndex < forms.length) {
      setFormIndex(formIndex + 1);
      setStepIndex(1);
    } else {
      transferredRef.current = true;
      const docs = docsRef.current;
      const pageCount = docs.reduce((n, d) => n + (d.pageCount || 2), 0);
      const joined = docs
        .map((d) => d.recipientOrg)
        .filter(Boolean)
        .join(', ');
      props.onDocumentReady({
        ...docs[0],
        documents: docs,
        pageCount,
        benefitTitle:
          props.benefit?.title ||
          props.benefit?.selectedBenefits?.[0]?.title ||
          currentBenefit.title,
        recipientOrg: joined,
      });
    }
  };
  const onSigned = async (vals, image) => {
    if (stepIndex === 1) {
      setMainSig(image);
      setValues(vals);
      const next = nextStep(vals);
      if (next <= steps.length) setStepIndex(next);
      else await finishForm(vals, image);
    } else {
      consentRef.current = { ...consentRef.current, [currentStep.id]: image };
      setValues(vals);
      const next = nextStep(vals);
      if (next <= steps.length) setStepIndex(next);
      else await finishForm(vals, mainSig);
    }
  };
  return (
    <SignatureStep
      key={`${formIndex}-${stepIndex}`}
      {...props}
      benefit={currentBenefit}
      formPlan={currentForm}
      step={currentStep}
      initialValues={values}
      progressText={currentBenefit.title}
      onSigned={onSigned}
    />
  );
}
