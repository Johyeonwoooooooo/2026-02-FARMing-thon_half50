"""Interview guides and ontology context. No audio or identity data is queried."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from unicodedata import normalize

benefits = {
    "복지용구 추가급여": {
        "benefitId": "Form1_WelfareEquip",
        "guide": (
            "장기요양 유효 등급자가 급여확인서에 없는 품목이나 사용연한 내 훼손된 복지용구의 "
            "추가급여를 신청합니다. 사전에 기존 복지용구 급여확인서를 확인하고, 접수 후 10일 이내 "
            "국민건강보험공단에서 처리합니다."
        ),
        "sample": (
            "복지용구 추가급여는 유효한 등급이 있어야 하고, 급여확인서에 없는 품목이나 "
            "사용연한 내 훼손된 물품을 신청하는 거예요. 접수 후 10일 이내 공단에서 처리한다고 들었어요."
        ),
    },
    "통합지원": {
        "benefitId": "Form2_IntegratedCare",
        "guide": (
            "노쇠·장애·질병 등으로 돌봄이 필요한 분이 본인·친족·후견인 동의를 거쳐 "
            "의료·요양 등 지역 돌봄 통합지원을 신청합니다. 지역 운영 서비스를 확인하고, "
            "접수 후 5일 이내 시장·군수·구청장(읍·면·동장)이 처리합니다."
        ),
        "sample": (
            "돌봄이 필요하고 동의를 하면 통합지원을 신청할 수 있고, 지역 운영 서비스를 확인한 뒤 "
            "접수 후 5일 이내 읍면동에서 처리한대요."
        ),
    },
    "장기요양등급 변경": {
        "benefitId": "Form3_GradeChange",
        "guide": (
            "기존 장기요양 유효 등급(2~5등급·인지지원등급)을 받은 분이 상태 변화 사유를 적어 "
            "등급 변경을 신청합니다. 1등급 상향은 차단되며, 65세 미만은 노인성 질병 진단서가 필요합니다. "
            "접수 후 30일 이내 국민건강보험공단이 처리합니다."
        ),
        "sample": (
            "기존 등급이 있고 상태가 달라져서 변경 신청을 하는 거예요. 1등급으로는 올릴 수 없고, "
            "65세 미만이면 진단서가 필요하며, 30일 이내 처리된다고 들었어요."
        ),
    },
}

questions = {
    "name": "어르신, 성함이 어떻게 되세요?",
    "benefit": "어떤 도움을 신청하고 싶으세요?",
    "understanding": "어떤 도움을 받고, 신청 후에는 어떻게 된다고 들으셨어요?",
    "intent": "{benefit} 신청을 지금 진행할까요, 아니면 여기서 멈출까요?",
}

rules = {
    "benefit": (
        "답변이 선택한 복지서식과 일치하는지 확인. 서식명이나 신청 내용·허용 조건으로 식별할 수 있어야 함. "
        "여러 서식에 해당하면 unclear."
    ),
    "understanding": (
        "안내문에 적힌 지원 내용(신청 구분·허용 조건)과 신청 후 절차(처리기간·처리기관·사전확인)가 "
        "답변에 담겼는지 확인. '바로 받는다' 등 잘못 알면 mistaken, 일부만 답하면 unclear. "
        "정확한 용어를 요구하지 마라."
    ),
    "intent": (
        "본인이 지금 신청을 진행하겠다는 분명한 의사만 clear. '네', '알아서 해요', 타인의 지시, "
        "문의만으로 진행 의사를 추정하지 마라."
    ),
}


class KnowledgeError(Exception):
    """The selected service's supporting facts could not be verified."""


def _normalizeKey(value) -> str:
    if not isinstance(value, str):
        return ""
    return "".join(ch for ch in normalize("NFKC", value) if ch.isalnum()).lower()


benefitAliases = {}
for _name, _info in benefits.items():
    benefitAliases[_normalizeKey(_name)] = _name
    benefitAliases[_normalizeKey(_info["benefitId"])] = _name
benefitAliases.update({
    _normalizeKey(alias): target
    for target, aliases in {
        "복지용구 추가급여": [
            "복지용구 추가급여신청", "복지용구 추가급여 신청", "복지용구 추가급여신청서",
            "복지용구 추가급여 신청서", "서식1_복지용구 추가급여신청서",
        ],
        "통합지원": [
            "통합지원 신청", "통합지원신청", "통합지원 신청서", "통합지원신청서",
            "서식2_통합지원 신청서", "의료·요양 통합돌봄", "지역 돌봄 통합지원",
        ],
        "장기요양등급 변경": [
            "장기요양등급 변경신청", "장기요양등급 변경 신청서", "장기요양등급 변경신청서",
            "서식3_장기요양등급 변경신청서", "장기요양등급변경",
        ],
    }.items()
    for alias in aliases
})


def resolveBenefit(value) -> str | None:
    """Accept display name, formId (Form1_...), or a known policy title."""
    return benefitAliases.get(_normalizeKey(value))


ontologyPath = Path(__file__).resolve().parents[2] / "welfare_ontology_v3.ttl"
supportedForms = ("Form1_WelfareEquip", "Form2_IntegratedCare", "Form3_GradeChange")
_graph = None
_graphError = None
_ontologyVersion = None


def _loadOntology():
    global _graph, _graphError, _ontologyVersion
    if _graph is not None:
        return _graph
    if _graphError is not None:
        raise KnowledgeError() from _graphError
    try:
        from rdflib import Graph

        graph = Graph().parse(ontologyPath, format="turtle")
        _ontologyVersion = "welfare-ontology-v3-" + sha256(ontologyPath.read_bytes()).hexdigest()[:12]
        _graph = graph
        return graph
    except Exception as exc:  # noqa: BLE001 - convert parser/dependency errors to 503
        _graphError = exc
        raise KnowledgeError() from exc


def _label(graph, node):
    from rdflib import RDFS

    value = graph.value(node, RDFS.label)
    return str(value).strip() if value is not None else ""


def _objectText(graph, form, predicate):
    from rdflib import RDFS

    return ", ".join(
        sorted({
            str(graph.value(value, RDFS.label) or value).strip()
            for value in graph.objects(form, predicate)
        })
    )


def _factsFor(graph, formId: str, step: str) -> list[str]:
    from rdflib import Namespace, RDF, RDFS

    ns = Namespace("http://example.org/welfare-ontology#")
    form = ns[formId]
    if (form, RDF.type, ns.WelfareForm) not in graph:
        raise KnowledgeError()

    def value(predicate):
        raw = graph.value(form, predicate)
        return str(raw).strip() if raw is not None else ""

    label = _label(graph, form)
    if not label:
        raise KnowledgeError()

    rows = [
        ("서식명", label),
        ("신청구분", value(ns.applicationTypes)),
    ]
    if step == "benefit":
        rows.append(("신청 가능 조건", value(ns.allowCondition)))
    else:
        rows.extend([
            ("신청 가능 조건", value(ns.allowCondition)),
            ("처리기간", value(ns.processingDays)),
            ("처리기관", value(ns.recipientAgency)),
            ("사전확인", _objectText(graph, form, ns.REQUIRES_PRECHECK)),
            ("보류 조건", value(ns.holdCondition)),
            ("차단 조건", value(ns.blockCondition)),
        ])

    facts = []
    for prefix, raw in rows:
        if not raw:
            continue
        text = f"{prefix}: {raw}"
        if len(text) <= 240:
            facts.append(text)
        else:
            facts.extend(text[index:index + 240] for index in range(0, len(text), 240))
    if not 1 <= len(facts) <= 8:
        raise KnowledgeError()
    return facts


def lookupFacts(benefitId, step):
    """Read verified facts for one of the three ontology WelfareForm nodes.

    Only benefitId and step are lookup keys; no participant text, name, or audio
    is passed to the ontology. Legacy/unsupported IDs return None (fallback).
    """
    if step not in ("benefit", "understanding") or benefitId not in supportedForms:
        return None
    graph = _loadOntology()
    return {
        "benefitId": benefitId,
        "step": step,
        "version": _ontologyVersion,
        "facts": _factsFor(graph, benefitId, step),
    }


snapshotLimits = {
    "source": 30,
    "serviceId": 200,
    "ontologyForm": 80,
    "formLabel": 200,
    "title": 300,
    "provider": 300,
    "summary": 1200,
    "province": 100,
    "district": 100,
    "lifeStage": 200,
    "url": 1000,
    "startDate": 40,
    "endDate": 40,
    "supportTarget": 1200,
    "selectionCriteria": 1200,
    "supportDetails": 1600,
    "applicationMethod": 1000,
    "requiredDocuments": 1000,
    "ruleSummary": 800,
    "fetchedAt": 64,
    "snapshotVersion": 128,
}
snapshotRequired = ("source", "serviceId", "ontologyForm", "title")


def sanitizeSnapshot(snapshot, expectedFormId: str):
    """Whitelist the policy snapshot from the selection stage for LLM context."""
    if snapshot is None:
        return None
    if not isinstance(snapshot, dict):
        raise KnowledgeError()
    if snapshot.get("ontologyForm") != expectedFormId:
        raise KnowledgeError()
    clean = {}
    for key, limit in snapshotLimits.items():
        raw = snapshot.get(key)
        if raw is None:
            continue
        if not isinstance(raw, str):
            raise KnowledgeError()
        text = raw.strip()
        if not text:
            continue
        if key in snapshotRequired and len(text) > limit:
            raise KnowledgeError()
        clean[key] = text if len(text) <= limit else text[:limit]
    if clean.get("source") not in ("central", "local", "private"):
        raise KnowledgeError()
    if not clean.get("serviceId") or not clean.get("title"):
        raise KnowledgeError()
    references = snapshot.get("references")
    if references is not None:
        if (
            not isinstance(references, list)
            or len(references) > 10
            or any(not isinstance(item, str) or not item.strip() or len(item) > 300 for item in references)
        ):
            raise KnowledgeError()
        clean["references"] = [item.strip() for item in references]
    return clean


def buildReviewContext(benefit, step, answer, snapshot=None):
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

    cleanSnapshot = sanitizeSnapshot(snapshot, info["benefitId"])
    benefitId = info["benefitId"]
    record = lookupFacts(benefitId, step)
    if record is not None:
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
    if cleanSnapshot is not None:
        context["정책정보"] = cleanSnapshot
    return context


snapshotFactLabels = (
    ("title", "서비스명"),
    ("provider", "제공기관"),
    ("summary", "요약"),
    ("supportTarget", "지원 대상·자격"),
    ("selectionCriteria", "선정 기준"),
    ("supportDetails", "지원 내용"),
    ("applicationMethod", "신청 방법"),
    ("requiredDocuments", "제출 서류"),
    ("province", "지역(시도)"),
    ("district", "지역(시군구)"),
    ("lifeStage", "생애주기"),
    ("startDate", "사업 시작일(신청 기한으로 추정하지 말 것)"),
    ("endDate", "사업 종료일(신청 기한으로 추정하지 말 것)"),
    ("ruleSummary", "적용 조건 요약"),
    ("formLabel", "서식명"),
    ("url", "안내 링크"),
)


def buildPolicyReferences(benefitId: str, snapshot: dict | None = None) -> dict:
    """Return ID-tagged ontology and policy snapshot facts for explanation checks.

    The optional snapshot must already have passed sanitizeSnapshot() for this
    benefitId. Only stored facts are returned; missing fields stay missing so
    the model can classify a claim as insufficient_evidence rather than false.
    """
    if benefitId not in supportedForms:
        raise KnowledgeError()
    from rdflib import RDF, RDFS, Namespace

    graph = _loadOntology()
    ns = Namespace("http://example.org/welfare-ontology#")
    form = ns[benefitId]
    if (form, RDF.type, ns.WelfareForm) not in graph:
        raise KnowledgeError()

    def value(predicate) -> str:
        raw = graph.value(form, predicate)
        return str(raw).strip() if raw is not None else ""

    def nodeLabels(predicate) -> str:
        labels = {
            str(graph.value(node, RDFS.label) or node).strip()
            for node in graph.objects(form, predicate)
        }
        return " / ".join(sorted(label for label in labels if label))

    facts: list[dict[str, str]] = []
    seen: set[str] = set()

    def addFact(factId: str, source: str, field: str, label: str, raw) -> None:
        if isinstance(raw, (list, tuple)):
            raw = " / ".join(str(item).strip() for item in raw if str(item).strip())
        text = str(raw).strip() if raw is not None else ""
        if not text or factId in seen:
            return
        seen.add(factId)
        facts.append({
            "id": factId,
            "source": source,
            "field": field,
            "label": label,
            "text": text[:1600],
        })

    # Keep IDs stable and explicit instead of deriving labels from blank nodes.
    addFact(f"ttl:{benefitId}:formLabel", "ontology", "formLabel", "서식명", value(RDFS.label))
    for field, label in (
        ("applicationTypes", "신청구분·지원 내용"),
        ("allowCondition", "신청 자격·조건"),
        ("holdCondition", "보류 조건"),
        ("blockCondition", "차단 조건"),
        ("processingDays", "처리기간"),
        ("recipientAgency", "처리기관"),
        ("feeInfo", "수수료"),
        ("revisionDate", "서식 개정일"),
    ):
        addFact(f"ttl:{benefitId}:{field}", "ontology", field, label, value(ns[field]))

    minGrade = graph.value(form, ns.minGrade)
    maxGrade = graph.value(form, ns.maxGrade)
    if minGrade is not None or maxGrade is not None:
        if minGrade is not None and maxGrade is not None:
            gradeText = f"{int(minGrade)}~{int(maxGrade)}등급 (6은 인지지원등급)"
        elif minGrade is not None:
            gradeText = f"{int(minGrade)}등급 이상"
        else:
            gradeText = f"{int(maxGrade)}등급 이하"
        addFact(f"ttl:{benefitId}:gradeRange", "ontology", "gradeRange", "신청 가능 등급 범위", gradeText)
    blockedGrades = sorted({int(item) for item in graph.objects(form, ns.blockedForGrade)})
    if blockedGrades:
        addFact(
            f"ttl:{benefitId}:blockedForGrade", "ontology", "blockedForGrade", "차단 등급",
            ", ".join(f"{grade}등급" for grade in blockedGrades),
        )
    diseaseAge = graph.value(form, ns.requiresDiseaseCertUnderAge)
    if diseaseAge is not None:
        addFact(
            f"ttl:{benefitId}:requiresDiseaseCertUnderAge", "ontology", "requiresDiseaseCertUnderAge",
            "노인성 질병 진단서 필요 연령", f"만 {int(diseaseAge)}세 미만은 노인성 질병 진단서 필요",
        )
    addFact(f"ttl:{benefitId}:precheck", "ontology", "precheck", "사전 확인 서류", nodeLabels(ns.REQUIRES_PRECHECK))
    addFact(
        f"ttl:{benefitId}:attachments", "ontology", "attachments", "필수·조건부 제출 서류",
        nodeLabels(ns.REQUIRES_ATTACHMENT),
    )
    addFact(f"ttl:{benefitId}:consents", "ontology", "consents", "동의서", nodeLabels(ns.REQUIRES_CONSENT))

    if snapshot is not None:
        if not isinstance(snapshot, dict) or snapshot.get("ontologyForm") != benefitId:
            raise KnowledgeError()
        for field, label in snapshotFactLabels:
            raw = snapshot.get(field)
            if isinstance(raw, str) and raw.strip():
                addFact(f"snapshot:{field}", "policy_snapshot", field, label, raw)

    if not facts:
        raise KnowledgeError()
    return {
        "formId": benefitId,
        "ontologyVersion": _ontologyVersion,
        "snapshotVersion": (snapshot or {}).get("snapshotVersion"),
        "facts": facts,
    }
