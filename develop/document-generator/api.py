import io, base64, threading, pdfFiller
from datetime import date
from schemas import payloadModelMap, parseApplicationDate
from fastapi import FastAPI, HTTPException, Query, Response
from PIL import Image
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from pathlib import Path
from plan import PlanRequest, buildPlan, formTypeMap as formTypes
from rdflib import Graph, Namespace
from rdflib.namespace import RDFS

app = FastAPI()
pdfLock = threading.Lock()
NS = Namespace("http://example.org/welfare-ontology#")
g = Graph().parse(
    Path(__file__).resolve().parents[2] / "welfare_ontology_v3.ttl", format="turtle"
)


@app.post("/api/plan")
def applicationPlan(request: PlanRequest):
    return buildPlan(request, g, NS, formTypes)


def localName(x):
    return str(x).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def literalText(v):
    return "" if v is None else str(v)


def gradeValues(s, p):
    return [int(o) for o in g.objects(s, p) if str(o).strip().isdigit()]


@app.get("/api/benefits")
def benefits(grade: int = Query(0, ge=0, le=6), complexCare: bool = Query(False)):
    statuses = []
    if grade > 0:
        statuses.append(NS.Status_ValidLTCGrade)
    if complexCare:
        statuses.append(NS.Status_ComplexCareNeed)
    if not statuses:
        return []
    forms = {f for s in statuses for f in g.objects(s, NS.ELIGIBLE_FOR)}
    out = []
    for f in sorted(forms):
        if any(grade < x for x in gradeValues(f, NS.minGrade)):
            continue
        if any(grade > x for x in gradeValues(f, NS.maxGrade)):
            continue
        if grade in gradeValues(f, NS.blockedForGrade):
            continue
        title = literalText(g.value(f, RDFS.label))
        if title.startswith(("서식1_", "서식2_", "서식3_")):
            title = title[4:]
        reasons = [
            literalText(g.value(s, RDFS.label))
            for s in statuses
            if (s, NS.ELIGIBLE_FOR, f) in g
        ]
        out.append(
            {
                "id": localName(f),
                "formType": formTypes[localName(f)],
                "title": title,
                "agencyName": literalText(g.value(f, NS.recipientAgency)),
                "description": literalText(g.value(f, NS.allowCondition)),
                "reason": ", ".join(filter(None, reasons)),
                "processingDays": literalText(g.value(f, NS.processingDays)),
                "pageCount": int(literalText(g.value(f, NS.pageCount)) or 0),
                "holdCondition": literalText(g.value(f, NS.holdCondition)),
                "blockCondition": literalText(g.value(f, NS.blockCondition)),
            }
        )
    return out


def validateApplication(model, body, formType):
    parsed = parseApplicationDate(model.applicationDate)
    date(parsed.year, parsed.month, parsed.day)
    if formType == "longtermCare":
        if (
            not {"hasGuardian", "hasMentalIllness", "hasInfectiousDisease"}
            <= body.keys()
        ):
            raise ValueError("invalid")
        if (
            model.applicationType == "gradeChange"
            and not (model.changeReason or "").strip()
        ):
            raise ValueError("invalid")
    if formType == "integratedCare" and not body.get("notifyMethods"):
        raise ValueError("invalid")
    applicant = getattr(model, "applicant", None)
    if (
        not applicant
        or not isinstance(getattr(applicant, "name", None), str)
        or not applicant.name.strip()
    ):
        raise ValueError("invalid")
    if (
        not isinstance(getattr(applicant, "address", None), str)
        or not applicant.address.strip()
    ):
        raise ValueError("invalid")
    if getattr(model, "signerRole", None) == "representative":
        rep = getattr(model, "representative", None)
        if (
            not rep
            or not isinstance(getattr(rep, "name", None), str)
            or not rep.name.strip()
        ):
            raise ValueError("invalid")
    if formType == "integratedCare":
        if getattr(model, "applicantRole", None) != "self":
            raise ValueError("invalid")
        consents = body.get("consents")
        if not isinstance(consents, dict):
            raise ValueError("invalid")
        for k in ("personalInfoAgree", "adminInfoAgree"):
            if consents.get(k) is not True:
                raise ValueError("invalid")
        proxySupportAgree = consents.get("proxySupportAgree")
        if proxySupportAgree is not None and not isinstance(proxySupportAgree, bool):
            raise ValueError("invalid")

        consentSignatures = body.get("consentSignatures")
        if consentSignatures is None:
            consentSignatures = {}
        if not isinstance(consentSignatures, dict):
            raise ValueError("invalid")

        requiredKeys = []
        if consents.get("personalInfoAgree") is True:
            requiredKeys.append("personalInfoAgree")
        if consents.get("adminInfoAgree") is True:
            requiredKeys.append("adminInfoAgree")
        if consents.get("proxySupportAgree") is True:
            requiredKeys.append("proxySupportAgree")

        for key in consentSignatures:
            if key not in requiredKeys:
                raise ValueError("invalid")

        signaturesToCheck = []
        mainSignature = body.get("signatureImage")
        if mainSignature is not None:
            validateSignature(mainSignature)
            signaturesToCheck.append(mainSignature)

        for key in requiredKeys:
            if key not in consentSignatures:
                raise ValueError("invalid")
            img = consentSignatures[key]
            validateSignature(img)
            signaturesToCheck.append(img)

        seen = set()
        for s in signaturesToCheck:
            b = base64.b64decode(s.split(",", 1)[1])
            if b in seen:
                raise ValueError("invalid")
            seen.add(b)


def validateSignature(s):
    if not isinstance(s, str) or not s.startswith("data:image/png;base64,"):
        raise ValueError("invalid")
    b64 = s.split(",", 1)[1]
    if len(b64) > 2_800_000:
        raise ValueError("invalid")
    try:
        raw = base64.b64decode(b64, validate=True)
    except Exception:
        raise ValueError("invalid")
    if len(raw) > 2_000_000:
        raise ValueError("invalid")
    try:
        img = Image.open(io.BytesIO(raw))
        if img.format != "PNG":
            raise ValueError("invalid")
        w, h = img.size
        if w < 20 or h < 10 or w * h > 4000000:
            raise ValueError("invalid")
        img.load()
    except ValueError:
        raise
    except Exception:
        raise ValueError("invalid")
    rgba = img.convert("RGBA")
    bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    comp = Image.alpha_composite(bg, rgba)
    g = comp.convert("L")
    hist = g.histogram()
    if sum(hist[:200]) < 10:
        raise ValueError("invalid")


@app.exception_handler(RequestValidationError)
async def invalidRequest(request, exc):
    return Response(b'{"detail":"invalid"}', 422, media_type="application/json")


@app.post("/api/pdf/{formType}")
def makePdf(formType: str, body: dict):
    cls = payloadModelMap.get(formType)
    if cls is None:
        raise HTTPException(404)
    try:
        model = cls.model_validate(body, strict=True, extra="forbid")
        validateApplication(model, body, formType)
        validateSignature(getattr(model, "signatureImage", None))
    except (ValidationError, ValueError, OverflowError):
        raise HTTPException(422, "invalid") from None
    data = model.model_dump()
    try:
        with pdfLock:
            pdf = pdfFiller.fillDocumentPdf(
                formType=formType, payload=data, outputPath=None
            )
    except Exception:
        raise HTTPException(500, "error") from None
    return Response(
        pdf, media_type="application/pdf", headers={"Cache-Control": "no-store"}
    )
