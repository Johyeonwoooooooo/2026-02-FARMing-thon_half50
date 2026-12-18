"""Evaluate the three application paths defined by the repository ontology."""

from datetime import date
from pathlib import Path
import re
from unicodedata import normalize

from rdflib import Graph, Namespace, RDF, RDFS

from .models import ApplicantProfile, Policy, Recommendation

welfare = Namespace("http://example.org/welfare-ontology#")
ontologyPath = Path(__file__).resolve().parents[2] / "welfare_ontology_v3.ttl"

formLabels = {
    "Form1_WelfareEquip": ("복지용구 추가급여", "복지용구 추가급여 신청", "복지용구 추가급여신청서"),
    "Form2_IntegratedCare": (
        "의료·요양 통합돌봄", "의료·요양 등 지역 돌봄의 통합지원", "지역 돌봄 통합지원", "지역사회 통합돌봄",
    ),
    "Form3_GradeChange": ("장기요양등급 변경", "장기요양등급 변경신청", "장기요양등급 변경신청서"),
}


def normalizedTitle(title: str) -> str:
    return "".join(char for char in normalize("NFKC", title) if char.isalnum())


titleToForm = {normalizedTitle(title): name for name, labels in formLabels.items() for title in labels}
provinceAliases = {
    "서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시", "인천": "인천광역시",
    "광주": "광주광역시", "대전": "대전광역시", "울산": "울산광역시", "세종": "세종특별자치시",
    "경기": "경기도", "강원": "강원특별자치도", "강원도": "강원특별자치도",
    "충북": "충청북도", "충남": "충청남도", "전북": "전북특별자치도", "전라북도": "전북특별자치도",
    "전남": "전라남도", "경북": "경상북도", "경남": "경상남도", "제주": "제주특별자치도",
    "제주도": "제주특별자치도",
}


def normalizedRegion(value: str | None) -> str:
    return "".join((value or "").split())


def sameProvince(first: str | None, second: str | None) -> bool:
    left, right = normalizedRegion(first), normalizedRegion(second)
    return bool(left and right and provinceAliases.get(left, left) == provinceAliases.get(right, right))


def matchesRegion(policy: Policy, profile: ApplicantProfile) -> bool:
    if policy.source == "local" or policy.province:
        if not sameProvince(policy.province, profile.province):
            return False
    district = normalizedRegion(policy.district)
    return district in {"", "전체", "시군구전체"} or district == normalizedRegion(profile.district)


def isActive(policy: Policy, today: date) -> bool:
    try:
        for raw, isStart in ((policy.startDate, True), (policy.endDate, False)):
            if raw:
                digits = re.sub(r"[-./]", "", raw)
                if len(digits) != 8 or not digits.isascii() or not digits.isdigit():
                    return False
                boundary = date.fromisoformat(digits)
                if (isStart and today < boundary) or (not isStart and today > boundary):
                    return False
    except ValueError:
        return False
    return True


class Eligibility:
    def __init__(self, path: Path = ontologyPath, bindings: dict[str, str] | None = None):
        self.graph = Graph().parse(path, format="turtle")
        self.bindings = bindings or {}
        if set(self.bindings.values()) - formLabels.keys():
            raise ValueError("WELFARE_POLICY_BINDINGS contains an unsupported ontology form")

    def formFor(self, policy: Policy) -> str | None:
        binding = self.bindings.get(f"{policy.source}:{policy.serviceId}")
        if binding or policy.source == "private":
            return binding
        return titleToForm.get(normalizedTitle(policy.title))

    def formMetadata(self, formId: str) -> dict:
        """Return the ontology label/rule/references for one of the 3 forms."""
        if formId not in formLabels:
            raise ValueError("unsupported ontology form")
        form = welfare[formId]
        if (form, RDF.type, welfare.WelfareForm) not in self.graph:
            raise ValueError("ontology form not found")
        return {
            "formLabel": str(self.graph.value(form, RDFS.label) or formId),
            "ruleSummary": str(self.graph.value(form, welfare.allowCondition) or ""),
            "references": sorted(
                str(self.graph.value(ref, RDFS.label) or ref)
                for ref in self.graph.objects(form, welfare.CITED_BY)
            ),
        }

    def intValue(self, form, predicate) -> int | None:
        value = self.graph.value(form, predicate)
        return int(value) if value is not None else None

    def eligibleFacts(self, name: str, profile: ApplicantProfile) -> list[str]:
        form = welfare[name]
        if (form, RDF.type, welfare.WelfareForm) not in self.graph:
            return []
        status = welfare.Status_ComplexCareNeed if name == "Form2_IntegratedCare" else welfare.Status_ValidLTCGrade
        if (status, welfare.ELIGIBLE_FOR, form) not in self.graph:
            return []
        if name == "Form2_IntegratedCare":
            if profile.complexCareNeed and profile.localServiceAvailable and profile.applicationConsent:
                return ["복합 돌봄 필요 확인", "지역 운영 서비스 확인", "신청 동의 확인"]
            return []

        grade = profile.ltcGrade
        if profile.validLtcGrade is not True or grade is None:
            return []
        minGrade = self.intValue(form, welfare.minGrade)
        maxGrade = self.intValue(form, welfare.maxGrade)
        blockedGrades = {int(value) for value in self.graph.objects(form, welfare.blockedForGrade)}
        if (minGrade is None or maxGrade is None or not minGrade <= grade <= maxGrade
                or grade in blockedGrades):
            return []
        gradeFact = "유효한 인지지원등급" if grade == 6 else f"유효한 장기요양 {grade}등급"

        if name == "Form1_WelfareEquip":
            if (profile.inFacility is False and profile.benefitCertificateChecked
                    and profile.equipmentAlreadyCovered is False):
                if profile.equipmentNotListed:
                    return [gradeFact, "급여확인서에서 미포함 품목 확인", "시설입소 상태 아님"]
                if profile.damagedWithinReplacementPeriod:
                    return [gradeFact, "급여확인서 조회 및 사용연한 내 훼손 확인", "시설입소 상태 아님"]
            return []

        if not profile.conditionChanged:
            return []
        facts = [gradeFact, "등급 변경 신청 사유 확인"]
        ageLimit = self.intValue(form, welfare.requiresDiseaseCertUnderAge)
        if ageLimit is not None and profile.age < ageLimit:
            if not profile.diseaseCertificateAvailable:
                return []
            facts.append("온톨로지 기준 연령 미만 진단서 확인")
        return facts

    def evaluate(self, policy: Policy, profile: ApplicantProfile, today: date) -> Recommendation | None:
        name = self.formFor(policy)
        if not name or not matchesRegion(policy, profile) or not isActive(policy, today):
            return None
        facts = self.eligibleFacts(name, profile)
        if not facts:
            return None
        form = welfare[name]
        return Recommendation(
            policy=policy,
            ontologyForm=name,
            formLabel=str(self.graph.value(form, RDFS.label) or name),
            ruleSummary=str(self.graph.value(form, welfare.allowCondition) or ""),
            matchedFacts=facts,
            references=sorted(
                str(self.graph.value(ref, RDFS.label) or ref)
                for ref in self.graph.objects(form, welfare.CITED_BY)
            ),
        )
