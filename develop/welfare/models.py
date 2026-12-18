from dataclasses import dataclass, field
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Source = Literal["central", "local", "private"]
Mode = Literal["live", "demo"]
Region = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
sources: tuple[Source, ...] = ("central", "local", "private")


@dataclass(frozen=True)
class Policy:
    source: Source
    serviceId: str
    title: str
    provider: str | None = None
    summary: str | None = None
    province: str | None = None
    district: str | None = None
    lifeStage: str | None = None
    url: str | None = None
    startDate: str | None = None
    endDate: str | None = None
    supportTarget: str | None = None
    selectionCriteria: str | None = None
    supportDetails: str | None = None
    applicationMethod: str | None = None
    requiredDocuments: str | None = None


class ApplicantProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    age: int = Field(ge=0, le=130)
    province: Region | None = None
    district: Region | None = None
    ltcGrade: int | None = Field(default=None, ge=1, le=6)
    validLtcGrade: bool | None = None
    benefitCertificateChecked: bool | None = None
    equipmentAlreadyCovered: bool | None = None
    equipmentNotListed: bool | None = None
    damagedWithinReplacementPeriod: bool | None = None
    inFacility: bool | None = None
    complexCareNeed: bool | None = None
    localServiceAvailable: bool | None = None
    applicationConsent: bool | None = None
    conditionChanged: bool | None = None
    diseaseCertificateAvailable: bool | None = None


class PolicyInput(BaseModel):
    """Selected policy object returned by /recommendations or /policies.

    Passing this object to /snapshot lets the interview use the selected policy
    without another upstream request (especially required for private data).
    """

    model_config = ConfigDict(extra="forbid")

    source: Source
    serviceId: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=300)
    provider: str | None = Field(default=None, max_length=300)
    summary: str | None = Field(default=None, max_length=2000)
    province: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    lifeStage: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=1000)
    startDate: str | None = Field(default=None, max_length=40)
    endDate: str | None = Field(default=None, max_length=40)
    supportTarget: str | None = Field(default=None, max_length=2000)
    selectionCriteria: str | None = Field(default=None, max_length=2000)
    supportDetails: str | None = Field(default=None, max_length=4000)
    applicationMethod: str | None = Field(default=None, max_length=2000)
    requiredDocuments: str | None = Field(default=None, max_length=2000)


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: ApplicantProfile
    sources: set[Source] = Field(default_factory=lambda: set(sources), min_length=1)
    mode: Mode = "live"


class SnapshotRequest(BaseModel):
    """Freeze the selected policy for the interview (selection -> interview)."""

    model_config = ConfigDict(extra="forbid")

    source: Source
    serviceId: str = Field(min_length=1, max_length=200)
    formId: str | None = Field(default=None, max_length=80)
    mode: Mode = "live"
    policy: PolicyInput | None = None


@dataclass(frozen=True)
class SourceIssue:
    source: Source
    code: str
    serviceId: str | None = None


@dataclass(frozen=True)
class CatalogPage:
    mode: Mode
    source: Source
    page: int
    pageSize: int
    upstreamTotal: int | None
    items: list[Policy]
    issues: list[SourceIssue]


@dataclass(frozen=True)
class Recommendation:
    policy: Policy
    ontologyForm: str
    formLabel: str
    ruleSummary: str
    matchedFacts: list[str]
    references: list[str]


@dataclass(frozen=True)
class RecommendationResult:
    mode: Mode
    catalogComplete: bool
    evaluatedPolicies: int
    items: list[Recommendation]
    issues: list[SourceIssue]


@dataclass(frozen=True)
class PolicySnapshot:
    """Verified policy context passed to the interview after selection."""

    snapshotVersion: str
    fetchedAt: str
    mode: Mode
    source: Source
    serviceId: str
    ontologyForm: str
    formLabel: str
    title: str
    provider: str | None = None
    summary: str | None = None
    province: str | None = None
    district: str | None = None
    lifeStage: str | None = None
    url: str | None = None
    startDate: str | None = None
    endDate: str | None = None
    supportTarget: str | None = None
    selectionCriteria: str | None = None
    supportDetails: str | None = None
    applicationMethod: str | None = None
    requiredDocuments: str | None = None
    ruleSummary: str = ""
    references: list[str] = field(default_factory=list)
