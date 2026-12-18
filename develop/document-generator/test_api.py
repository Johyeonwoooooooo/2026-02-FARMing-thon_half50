import base64, io, os
import httpx
import pdfFiller

try:
    import pymupdf
except ImportError:
    import fitz as pymupdf
from PIL import Image, ImageDraw
from fieldMaps import formSpecs

BASE = "http://127.0.0.1:8000"


def pngDataUrl(blank=False, offset=0):
    img = Image.new("RGB", (300, 100), "white")
    if not blank:
        d = ImageDraw.Draw(img)
        d.line(
            (
                20 + offset,
                70,
                60 + offset,
                30,
                100 + offset,
                70,
                140 + offset,
                30,
                180 + offset,
                70,
                220 + offset,
                30,
                260 + offset,
                70,
            ),
            fill="black",
            width=5,
        )
    b = io.BytesIO()
    img.save(b, format="PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def basePayload(extra=None):
    p = {
        "applicant": {"name": "Test", "address": "Test"},
        "signatureImage": pngDataUrl(),
    }
    if extra:
        p.update(extra)
    return p


def welfarePayload(signerRole=None, representative=None):
    p = basePayload(
        {"physicalChangeItem": "Bed", "physicalChangeReason": "Test reason"}
    )
    if signerRole:
        p["signerRole"] = signerRole
    if representative:
        p["representative"] = representative
    return p


def integratedPayload():
    return basePayload(
        {
            "consents": {
                "personalInfoAgree": True,
                "adminInfoAgree": True,
                "proxySupportAgree": None,
            },
            "consentSignatures": {
                "personalInfoAgree": pngDataUrl(offset=10),
                "adminInfoAgree": pngDataUrl(offset=20),
            },
            "notifyMethods": ["paper"],
            "applicantRole": "self",
        }
    )


def longtermPayload():
    return basePayload(
        {
            "applicationType": "gradeChange",
            "changeReason": "Test reason",
            "hasGuardian": False,
            "hasInfectiousDisease": False,
            "hasMentalIllness": False,
        }
    )


def assertValidPdf(r, formType):
    assert r.status_code == 200, (formType, r.status_code, r.text)
    assert r.headers.get("content-type", "").startswith("application/pdf")
    assert r.content.startswith(b"%PDF")
    assert "no-store" in r.headers.get("cache-control", "").lower()


def changedCount(pdfBytes, reference, field):
    blank = (
        pymupdf.open(reference)
        if isinstance(reference, (str, os.PathLike))
        else pymupdf.open(stream=reference, filetype="pdf")
    )
    with pymupdf.open(stream=pdfBytes, filetype="pdf") as doc, blank:
        clip = pymupdf.Rect(field.rect)
        mat = pymupdf.Matrix(2, 2)
        pix = doc[field.pageIndex].get_pixmap(matrix=mat, clip=clip)
        bpix = blank[field.pageIndex].get_pixmap(matrix=mat, clip=clip)
        a, b, n = pix.samples, bpix.samples, pix.n
        assert len(a) == len(b)
        return sum(
            a[i] < 120 and a[i : i + n] != b[i : i + n] for i in range(0, len(a), n)
        )


def compareFields(formType, pdfBytes, payload):
    spec = formSpecs[formType]
    templatePath = os.path.join("templates", spec.templateFile)
    unsignedBytes = pdfFiller.fillDocumentPdf(
        formType=formType,
        payload={**payload, "signatureImage": None, "consentSignatures": None},
        outputPath=None,
    )

    def check(key, changed=True, group="textFields"):
        field = getattr(spec, group)[key]
        reference = unsignedBytes if group == "signatureFields" else templatePath
        count = changedCount(pdfBytes, reference, field)
        print(f"{formType}.{group}.{key}: {count}")
        assert (count > 0) == changed
        if group == "signatureFields":
            with pymupdf.open(stream=pdfBytes, filetype="pdf") as doc:
                clip = pymupdf.Rect(field.rect)
                hasImage = any(
                    pymupdf.Rect(info["bbox"]).intersects(clip)
                    for info in doc[field.pageIndex].get_image_info()
                )
            assert hasImage == changed

    check("applicantName")
    if formType == "welfareEquipment":
        check("physicalChangeReason")
    if formType == "longtermCare":
        check("changeReason")
    if formType == "integratedCare" and "paper" in payload["notifyMethods"]:
        field = spec.checkboxes["notifyMethod"]["paper"]
        count = changedCount(pdfBytes, templatePath, field)
        print(f"{formType}.checkboxes.notifyMethod.paper: {count}")
        assert count > 0
    sigKey = (
        "representativeSignature"
        if payload.get("signerRole") == "representative"
        else "applicantSignature"
    )
    check(sigKey, group="signatureFields")
    if formType != "integratedCare":
        return
    check("personalInfoSignature", group="signatureFields")
    check("adminInfoSignature", group="signatureFields")
    if payload["consents"].get("proxySupportAgree") is None:
        check("proxySupportSignature", changed=False, group="signatureFields")


def benefitIds(r):
    return [x["id"] for x in r.json()]


def testInvalid(client):
    valid = welfarePayload()
    p = dict(valid)
    del p["signatureImage"]
    assert 400 <= client.post("/api/pdf/welfareEquipment", json=p).status_code < 500
    p = dict(valid)
    p["signatureImage"] = pngDataUrl(blank=True)
    assert 400 <= client.post("/api/pdf/welfareEquipment", json=p).status_code < 500
    p = dict(valid)
    p["outputPath"] = "/tmp/out.pdf"
    assert 400 <= client.post("/api/pdf/welfareEquipment", json=p).status_code < 500
    assert 400 <= client.post("/api/pdf/bogusForm", json=valid).status_code < 500
    p = dict(valid)
    del p["applicant"]
    assert 400 <= client.post("/api/pdf/welfareEquipment", json=p).status_code < 500
    p = integratedPayload()
    del p["consents"]
    assert 400 <= client.post("/api/pdf/integratedCare", json=p).status_code < 500


def testBenefits(client):
    r = client.get("/api/benefits", params={"grade": 2, "complexCare": "true"})
    assert r.status_code == 200
    assert benefitIds(r) == [
        "Form1_WelfareEquip",
        "Form2_IntegratedCare",
        "Form3_GradeChange",
    ]
    r = client.get("/api/benefits", params={"grade": 1})
    assert r.status_code == 200
    assert benefitIds(r) == ["Form1_WelfareEquip"]
    r = client.get("/api/benefits", params={"grade": 0})
    assert r.status_code == 200
    assert benefitIds(r) == []


def testIntegratedMissingConsentSignature():
    p = integratedPayload()
    del p["consentSignatures"]["adminInfoAgree"]
    r = httpx.post(f"{BASE}/api/pdf/integratedCare", json=p)
    assert r.status_code == 422


def testIntegratedReuseConsentSignature():
    p = integratedPayload()
    p["consentSignatures"]["adminInfoAgree"] = p["consentSignatures"][
        "personalInfoAgree"
    ]
    r = httpx.post(f"{BASE}/api/pdf/integratedCare", json=p)
    assert r.status_code == 422


def testIntegratedReuseMainSignature():
    p = integratedPayload()
    p["consentSignatures"]["personalInfoAgree"] = p["signatureImage"]
    r = httpx.post(f"{BASE}/api/pdf/integratedCare", json=p)
    assert r.status_code == 422


def testIntegratedRefusal():
    p = integratedPayload()
    p["consents"]["personalInfoAgree"] = False
    r = httpx.post(f"{BASE}/api/pdf/integratedCare", json=p)
    assert r.status_code == 422


def testIntegratedProxyTrue():
    p = integratedPayload()
    p["consents"]["proxySupportAgree"] = True
    p["consentSignatures"]["proxySupportAgree"] = pngDataUrl(offset=30)
    r = httpx.post(f"{BASE}/api/pdf/integratedCare", json=p)
    assert r.status_code == 200


def testPlan(client):
    from itertools import permutations

    order = ["welfareEquipment", "integratedCare", "longtermCare"]
    common = ["identityProfile", "idScan", "intent"]
    extra = ["personalInfoAgree", "adminInfoAgree", "proxySupportAgree"]

    for perm in (seq for size in (1, 2, 3) for seq in permutations(order, size)):
        r = client.post("/api/plan", json={"formTypes": list(perm)})
        assert r.status_code == 200
        data = r.json()
        assert [s["id"] for s in data["commonSteps"]] == common
        assert [f["formType"] for f in data["forms"]] == [
            key for key in order if key in perm
        ]

        for f in data["forms"]:
            steps = ["details", "signature"]
            if f["formType"] == "integratedCare":
                steps += extra
            assert [s["id"] for s in f["steps"]] == steps
            assert all(isinstance(a, str) and a for a in f["attachments"])

    for bad in ([], ["welfareEquipment", "welfareEquipment"], ["unknown"]):
        assert client.post("/api/plan", json={"formTypes": bad}).status_code == 422


def main():
    testIntegratedMissingConsentSignature()
    testIntegratedReuseConsentSignature()
    testIntegratedReuseMainSignature()
    testIntegratedRefusal()
    testIntegratedProxyTrue()
    with httpx.Client(base_url=BASE, timeout=30) as client:
        cases = [
            ("welfareEquipment", welfarePayload()),
            ("integratedCare", integratedPayload()),
            ("longtermCare", longtermPayload()),
            (
                "welfareEquipment",
                welfarePayload(
                    "representative", {"name": "Agent", "relation": "family"}
                ),
            ),
        ]
        for formType, payload in cases:
            r = client.post(f"/api/pdf/{formType}", json=payload)
            assertValidPdf(r, formType)
            compareFields(formType, r.content, payload)
        testInvalid(client)
        testBenefits(client)
        testPlan(client)
    print("OK")


if __name__ == "__main__":
    main()
