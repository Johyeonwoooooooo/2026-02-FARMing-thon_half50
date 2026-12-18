from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator
from rdflib import Graph, Namespace, RDFS

formTypeMap = {
    "Form1_WelfareEquip": "welfareEquipment",
    "Form2_IntegratedCare": "integratedCare",
    "Form3_GradeChange": "longtermCare",
}


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    formTypes: list[str]

    @field_validator("formTypes")
    @classmethod
    def validateFormTypes(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("formTypes must not be empty")
        if len(value) != len(set(value)):
            raise ValueError("formTypes must not contain duplicates")

        unsupported = [item for item in value if item not in formTypeMap.values()]
        if unsupported:
            raise ValueError(f"unsupported formTypes: {', '.join(unsupported)}")

        return value


def localName(value: Any) -> str:
    text = str(value)
    if "#" in text:
        return text.rsplit("#", 1)[-1]
    return text.rstrip("/").rsplit("/", 1)[-1]


def cleanLabel(text: str) -> str:
    return re.sub(r"서식\s*\d+\s*[_:-]\s*", "", text).strip()


def labelFor(graph: Graph, subject: Any, fallback: str | None = None) -> str:
    label = graph.value(subject, RDFS.label)
    if label is not None:
        return cleanLabel(str(label))
    if fallback is not None:
        return str(fallback)
    return cleanLabel(localName(subject))


def labelsFor(graph: Graph, subject: Any, predicate: Any) -> list[str]:
    labels: set[str] = set()
    for obj in graph.objects(subject, predicate):
        label = graph.value(obj, RDFS.label)
        if label is None:
            label = localName(obj)
        labels.add(cleanLabel(str(label)))
    return sorted(labels)


def attachmentIds(graph: Graph, subject: Any, ns: Namespace) -> set[str]:
    return {localName(obj) for obj in graph.objects(subject, ns.REQUIRES_ATTACHMENT)}


def formSteps(formType: str) -> list[dict[str, str]]:
    detailsLabels = {
        "welfareEquipment": "복지용구 신청 정보 입력",
        "integratedCare": "통합돌봄 신청 정보 입력",
        "longtermCare": "장기요양등급 변경 신청 정보 입력",
    }

    steps = [
        {"id": "details", "label": detailsLabels.get(formType, "신청 정보 입력")},
        {"id": "signature", "label": "서명"},
    ]

    if formType == "integratedCare":
        steps.extend(
            [
                {"id": "personalInfoAgree", "label": "개인정보 수집·이용 동의"},
                {"id": "adminInfoAgree", "label": "행정정보 조회 동의"},
                {"id": "proxySupportAgree", "label": "대리 지원 동의 (선택)"},
            ]
        )

    return steps


def commonSteps(
    selectedIds: list[str], graph: Graph, ns: Namespace
) -> list[dict[str, str]]:
    steps = [{"id": "identityProfile", "label": "이름, 주소, 전화번호 확인"}]

    hasIdCard = False
    for localId in selectedIds:
        subject = ns[localId]
        if "Attach_IDCard" in attachmentIds(graph, subject, ns):
            hasIdCard = True
            break

    if hasIdCard:
        steps.append({"id": "idScan", "label": "신분증 스캔"})

    steps.append({"id": "intent", "label": "신청 의사 확인"})
    return steps


def buildPlan(
    request: PlanRequest,
    graph: Graph,
    ns: Namespace,
    formTypes: dict[str, str],
) -> dict[str, Any]:
    selected = [
        formId for formId in formTypeMap if formTypes[formId] in request.formTypes
    ]

    forms: list[dict[str, Any]] = []
    for localId in selected:
        formType = formTypes[localId]
        subject = ns[localId]

        forms.append(
            {
                "formType": formType,
                "id": localId,
                "title": labelFor(graph, subject, formType),
                "fields": labelsFor(graph, subject, ns.REQUIRES_FIELD),
                "attachments": labelsFor(graph, subject, ns.REQUIRES_ATTACHMENT),
                "actors": labelsFor(graph, subject, ns.ALLOWED_ACTOR),
                "blockedActors": labelsFor(graph, subject, ns.BLOCKED_ACTOR),
                "steps": formSteps(formType),
            }
        )

    return {
        "commonSteps": commonSteps(selected, graph, ns),
        "forms": forms,
    }
