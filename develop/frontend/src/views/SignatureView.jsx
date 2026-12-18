import { useEffect, useRef, useState } from 'react';
import { PageContainer, BottomCTA } from '../components/ui/index.js';
import SignatureStep from './SignatureStep.jsx';
import { buildPayload } from './ApplicationFields.jsx';
import { generateApplicationPdf } from '../services/welfareApi.js';
export default function SignatureView(props) {
  const forms = props.benefit?.plan?.forms || [];
  const [formIndex, setFormIndex] = useState(1),
    [stepIndex, setStepIndex] = useState(1),
    [values, setValues] = useState({ phone: props.benefit?.phone }),
    [mainSig, setMainSig] = useState('');
  const consentRef = useRef({}),
    docsRef = useRef([]),
    transferredRef = useRef(false);
  const activeRef = useRef(false);
  useEffect(() => {
    activeRef.current = true;
    return () => {
      activeRef.current = false;
      if (!transferredRef.current) docsRef.current.forEach((d) => URL.revokeObjectURL(d.pdfUrl));
    };
  }, []);
  if (!forms.length) {
    return (
      <PageContainer>
        <BottomCTA label="신청서를 다시 선택해 주세요" onClick={props.onBack} />
      </PageContainer>
    );
  }
  const currentForm = forms[formIndex - 1],
    currentBenefit =
      props.benefit.selectedBenefits?.find((b) => b.formType === currentForm?.formType) ||
      props.benefit.selectedBenefits?.[formIndex - 1],
    steps = currentForm?.steps.slice(1) || [],
    currentStep = steps[stepIndex - 1];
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

    const doc = await generateApplicationPdf({
      ...props,
      benefit: currentBenefit,
      body:
        currentBenefit.formType === 'integratedCare'
          ? { ...body, consentSignatures: consentRef.current }
          : body,
      signatureDataUrl: main,
    });
    if (!activeRef.current) {
      URL.revokeObjectURL(doc.pdfUrl);
      return;
    }
    docsRef.current.push(doc);
    setValues({ phone: props.benefit?.phone });
    setMainSig('');
    consentRef.current = {};
    if (formIndex < forms.length) {
      setFormIndex(formIndex + 1);
      setStepIndex(1);
    } else {
      transferredRef.current = true;
      const docs = docsRef.current;
      const pageCount = docs.reduce((n, d) => n + (d.pageCount || 0), 0);
      const joined = docs
        .map((d) => d.recipientOrg)
        .filter(Boolean)
        .join(', ');
      props.onDocumentReady({
        ...docs[0],
        documents: docs,
        pageCount,
        benefitTitle: props.benefit.title || props.benefit.selectedBenefits?.[0]?.title,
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
