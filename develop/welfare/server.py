"""FastAPI entry point. The live catalog receives no applicant profile data."""

from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import httpx

from .catalog import Catalog, CatalogError
from .eligibility import Eligibility
from .models import (
    CatalogPage,
    Mode,
    Policy,
    PolicySnapshot,
    RecommendationRequest,
    RecommendationResult,
    SnapshotRequest,
    Source,
    SourceIssue,
    sources,
)

demoPath = Path(__file__).with_name("demo.json")
envFile = Path(__file__).resolve().parents[2] / ".env"
recommendationPageSize = 100
koreaTime = ZoneInfo("Asia/Seoul")


@dataclass(frozen=True)
class Settings:
    key: str | None = field(repr=False)
    bindings: dict[str, str]
    maxPages: int = 10
    elderCode: str = "006"

    @classmethod
    def fromEnvironment(cls):
        maxPages = int(os.getenv("WELFARE_CATALOG_MAX_PAGES", "10"))
        if not 1 <= maxPages <= 50:
            raise ValueError("WELFARE_CATALOG_MAX_PAGES must be between 1 and 50")
        bindings = json.loads(os.getenv("WELFARE_POLICY_BINDINGS", "{}"))
        if not isinstance(bindings, dict) or any(not isinstance(value, str) for value in bindings.values()):
            raise ValueError("WELFARE_POLICY_BINDINGS must be a JSON object of policy IDs to form names")
        key = os.getenv("DATA_GO_KR_SERVICE_KEY")
        if key is None:
            key = dotenv_values(envFile, interpolate=False, encoding="utf-8-sig").get("DATA_GO_KR_SERVICE_KEY")
        key = (key or "").strip()
        return cls(key if key and key != "여기에_일반_인증키" else None, bindings, maxPages)


def demoPolicies(source: Source) -> list[Policy]:
    rows = json.loads(demoPath.read_text(encoding="utf-8"))
    return [Policy(**row) for row in rows if row["source"] == source]


def buildSnapshot(policy: Policy, formId: str, mode: Mode, eligibility: Eligibility) -> PolicySnapshot:
    meta = eligibility.formMetadata(formId)
    fetchedAt = datetime.now(koreaTime).isoformat(timespec="seconds")
    content = {
        "mode": mode,
        "source": policy.source,
        "serviceId": policy.serviceId,
        "ontologyForm": formId,
        "formLabel": meta["formLabel"],
        "title": policy.title,
        "provider": policy.provider,
        "summary": policy.summary,
        "province": policy.province,
        "district": policy.district,
        "lifeStage": policy.lifeStage,
        "url": policy.url,
        "startDate": policy.startDate,
        "endDate": policy.endDate,
        "supportTarget": policy.supportTarget,
        "selectionCriteria": policy.selectionCriteria,
        "supportDetails": policy.supportDetails,
        "applicationMethod": policy.applicationMethod,
        "requiredDocuments": policy.requiredDocuments,
        "ruleSummary": meta["ruleSummary"],
        "references": meta["references"],
    }
    version = sha256(
        json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return PolicySnapshot(snapshotVersion=version, fetchedAt=fetchedAt, **content)


def fetchCandidates(catalog: Catalog, source: Source, maxPages: int) -> tuple[list[Policy], list[SourceIssue]]:
    candidates: dict[str, Policy] = {}
    for page in range(1, maxPages + 1):
        try:
            policies, total = catalog.listPage(source, page, recommendationPageSize)
        except CatalogError as exc:
            return list(candidates.values()), [SourceIssue(source, exc.code)]
        candidates.update((policy.serviceId, policy) for policy in policies)
        if total is not None and page * recommendationPageSize >= total:
            return list(candidates.values()), []
        if total is None and not policies:
            return list(candidates.values()), []
    return list(candidates.values()), [SourceIssue(source, "pageLimitReached")]


def createApp(settings: Settings | None = None, transport: httpx.BaseTransport | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        config = settings or Settings.fromEnvironment()
        app.state.config = config
        app.state.eligibility = Eligibility(bindings=config.bindings)
        with httpx.Client(transport=transport, timeout=8.0, follow_redirects=False) as client:
            app.state.catalog = Catalog(client, config.key, config.elderCode)
            yield

    app = FastAPI(title="장기요양 복지정책 추천", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validationError(_request: Request, error: RequestValidationError):
        errors = [{"loc": e["loc"], "type": e["type"], "msg": e["msg"]} for e in error.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    @app.get("/api/welfare/policies", response_model=CatalogPage)
    def listPolicies(
        request: Request,
        source: Source = "central",
        page: Annotated[int, Query(ge=1, le=1000)] = 1,
        pageSize: Annotated[int, Query(ge=1, le=100)] = 20,
        includeDetails: bool = False,
        mode: Mode = "live",
    ):
        if mode == "demo":
            policies = demoPolicies(source)
            start = (page - 1) * pageSize
            return CatalogPage(mode, source, page, pageSize, len(policies), policies[start:start + pageSize], [])

        catalog = request.app.state.catalog
        if includeDetails and pageSize > 20:
            raise HTTPException(422, detail="includeDetails 요청은 pageSize 20 이하를 사용하세요.")
        try:
            policies, total = catalog.listPage(source, page, pageSize)
        except CatalogError as exc:
            status = 503 if exc.code == "missingServiceKey" else 502
            raise HTTPException(status, detail={"source": source, "code": exc.code}) from None

        issues = []
        if includeDetails:
            for index, policy in enumerate(policies):
                try:
                    policies[index] = catalog.withDetails(policy)
                except CatalogError as exc:
                    issues.append(SourceIssue(source, exc.code, policy.serviceId))
        return CatalogPage(mode, source, page, pageSize, total, policies, issues)

    @app.get("/api/welfare/policies/test")
    def testPolicyProviders(request: Request):
        catalog = request.app.state.catalog
        results = []
        for source in sources:
            try:
                policies, total = catalog.listPage(source, page=1, pageSize=20)
            except CatalogError as exc:
                results.append({"source": source, "status": "error", "code": exc.code})
                continue
            results.append({
                "source": source,
                "status": "ok" if policies else "empty",
                "returnedCount": len(policies),
                "upstreamTotal": total,
            })

        failures = [result for result in results if result["status"] == "error"]
        if not failures:
            return {"status": "ok", "sources": results}
        if len(failures) < len(results):
            return {"status": "partial", "sources": results}
        statusCode = 503 if not catalog.key else 502
        return JSONResponse({"status": "failed", "sources": results}, status_code=statusCode)

    @app.post("/api/welfare/snapshot", response_model=PolicySnapshot)
    def snapshotPolicy(request: Request, body: SnapshotRequest):
        """Freeze one selected policy for the interview.

        Upstream calls:
        - policy object supplied (from selection): 0 calls (required for private)
        - mode=demo: 0 calls
        - live central/local without policy: exactly 1 detail call (servId=<serviceId>)
        """
        catalog = request.app.state.catalog
        eligibility = request.app.state.eligibility

        if body.policy is not None:
            if body.policy.source != body.source or body.policy.serviceId != body.serviceId:
                raise HTTPException(422, detail={"code": "policyIdentityMismatch"})
            policy = Policy(**body.policy.model_dump())
        elif body.mode == "demo":
            policy = next(
                (item for item in demoPolicies(body.source) if item.serviceId == body.serviceId),
                None,
            )
            if policy is None:
                raise HTTPException(404, detail={"code": "policyNotFound"})
        elif body.source == "private":
            raise HTTPException(422, detail={"code": "privatePolicyRequired"})
        else:
            if not catalog.key:
                raise HTTPException(503, detail={"code": "missingServiceKey"})
            try:
                policy = catalog.detail(body.source, body.serviceId)
            except CatalogError as exc:
                status = 503 if exc.code == "missingServiceKey" else 502
                raise HTTPException(status, detail={"source": body.source, "code": exc.code}) from None

        mapped = eligibility.formFor(policy)
        if mapped is None:
            raise HTTPException(422, detail={
                "code": "unsupportedOntologyForm",
                "source": body.source,
                "serviceId": body.serviceId,
            })
        if body.formId is not None and mapped != body.formId:
            raise HTTPException(422, detail={
                "code": "formMismatch",
                "ontologyForm": mapped,
                "requestedFormId": body.formId,
            })
        return buildSnapshot(policy, mapped, body.mode, eligibility)

    @app.post("/api/welfare/recommendations", response_model=RecommendationResult)
    def recommendPolicies(request: Request, body: RecommendationRequest):
        config = request.app.state.config
        catalog = request.app.state.catalog
        eligibility = request.app.state.eligibility
        today = datetime.now(koreaTime).date()
        if body.mode == "live" and not catalog.key:
            raise HTTPException(503, detail={"code": "missingServiceKey"})

        items, issues = [], []
        evaluated = 0
        sourcesRead = 0
        for source in sources:
            if source not in body.sources:
                continue
            if body.mode == "demo":
                policies = demoPolicies(source)
                sourcesRead += 1
            else:
                policies, sourceIssues = fetchCandidates(catalog, source, config.maxPages)
                issues.extend(sourceIssues)
                if policies or not sourceIssues or sourceIssues[0].code == "pageLimitReached":
                    sourcesRead += 1

            for policy in policies:
                if not eligibility.formFor(policy):
                    continue
                if body.mode == "live":
                    try:
                        policy = catalog.withDetails(policy)
                    except CatalogError as exc:
                        issues.append(SourceIssue(source, exc.code, policy.serviceId))
                        continue
                evaluated += 1
                result = eligibility.evaluate(policy, body.profile, today)
                if result is not None:
                    items.append(result)

        if sourcesRead == 0:
            raise HTTPException(502, detail={
                "code": "allSourcesUnavailable", "sources": jsonable_encoder(issues),
            })
        return RecommendationResult(body.mode, not issues, evaluated, items, issues)

    return app


app = createApp()
