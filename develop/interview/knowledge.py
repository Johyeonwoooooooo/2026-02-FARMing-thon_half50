"""Interview guides and optional ontology context. No audio or identity data is queried."""

benefits = {
    "기초연금": {
        "benefitId": "benefit-basic-pension",
        "guide": "조건에 맞는 어르신에게 매달 생활비를 지원합니다. 신청 후 소득과 재산 등을 심사해 지급 여부를 정합니다.",
        "sample": "매달 생활비를 도와주는데, 내 소득이랑 재산을 먼저 보고 정하는 거죠.",
    },
    "노인맞춤돌봄서비스": {
        "benefitId": "benefit-senior-care",
        "guide": "돌봄이 필요한 어르신의 안부를 확인하고 일상생활을 돕습니다. 신청 후 필요한 도움을 조사해 지원 여부와 내용을 정합니다.",
        "sample": "안부도 물어보고 생활도 도와주는데, 어떤 도움이 필요한지 먼저 살펴본대요.",
    },
}

questions = {
    "name": "어르신, 성함이 어떻게 되세요?",
    "benefit": "어떤 도움을 신청하고 싶으세요?",
    "understanding": "어떤 도움을 받고, 신청 후에는 어떻게 된다고 들으셨어요?",
    "intent": "{benefit} 신청을 지금 진행할까요, 아니면 여기서 멈출까요?",
}

rules = {
    "benefit": "답변이 선택한 복지와 일치하는지 확인. 제도명이나 구체적인 설명으로 식별할 수 있어야 함. 여러 제도에 해당하면 unclear.",
    "understanding": "지원 내용과 신청 후 조사·심사를 거쳐 결정된다는 점 두 가지가 답변에 담겼는지 확인. '바로 받는다' 등 잘못 알면 mistaken, 일부만 답하면 unclear. 정확한 용어를 요구하지 마라.",
    "intent": "본인이 지금 신청을 진행하겠다는 분명한 의사만 clear. '네', '알아서 해요', 타인의 지시, 문의만으로 진행 의사를 추정하지 마라.",
}


class KnowledgeError(Exception):
    """The selected service's supporting facts could not be verified."""


def lookupFacts(benefitId, step):
    """Replace this stub with the ontology adapter described in ONTOLOGY.md."""
    return None


def buildReviewContext(benefit, step, answer):
    info = benefits[benefit]
    context = {
        "선택한 복지": benefit,
        "안내문": info["guide"],
        "질문": questions[step].format(benefit=benefit),
        "기준": rules[step],
        "답변": answer,
    }
    if step not in ("benefit", "understanding"):
        return context

    benefitId = info["benefitId"]
    record = lookupFacts(benefitId, step)
    if record is None:
        return context
    if not isinstance(record, dict) or record.get("benefitId") != benefitId or record.get("step") != step:
        raise KnowledgeError()
    version, facts = record.get("version"), record.get("facts")
    if (
        not isinstance(version, str) or not version.strip() or len(version) > 64
        or not isinstance(facts, list) or not 1 <= len(facts) <= 8
        or any(not isinstance(fact, str) or not fact.strip() or len(fact) > 240 for fact in facts)
    ):
        raise KnowledgeError()
    context["참고자료"] = {"version": version, "facts": facts}
    return context
