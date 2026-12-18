"""PDF filler for Korean welfare and long-term care application forms.

This module maps validated application payloads onto PDF templates defined in
``fieldMaps`` and writes the resulting filled PDF document.
"""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from typing import Any, Optional, Union

import pymupdf
from PIL import Image

try:
    from .fieldMaps import (
        FormSpec,
        MarkFieldSpec,
        TextFieldSpec,
        formSpecs,
        getFormSpec,
    )
    from .schemas import (
        IntegratedCarePayload,
        LongtermCarePayload,
        WelfareEquipmentPayload,
        parseApplicationDate,
        validateFormPayload,
    )
except ImportError:
    from fieldMaps import (
        FormSpec,
        MarkFieldSpec,
        TextFieldSpec,
        formSpecs,
        getFormSpec,
    )
    from schemas import (
        IntegratedCarePayload,
        LongtermCarePayload,
        WelfareEquipmentPayload,
        parseApplicationDate,
        validateFormPayload,
    )


# ---------------------------------------------------------------------------
# Generic attribute helpers
# ---------------------------------------------------------------------------

def fetchAttr(obj: Any, name: str, default: Any = None) -> Any:
    """Retrieve an attribute or mapping key regardless of representation."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        value = obj.get(name)
        return value if value is not None else default
    value = getattr(obj, name, None)
    return value if value is not None else default


def lookupInSection(section: Any, name: str) -> Any:
    """Look up a field spec inside a mapping or list of field specs."""
    if section is None:
        return None
    if isinstance(section, dict):
        return section.get(name)
    if isinstance(section, (list, tuple)):
        for item in section:
            itemName = (
                fetchAttr(item, "fieldName")
                or fetchAttr(item, "name")
                or fetchAttr(item, "key")
            )
            if itemName == name:
                return item
    return None


def getSpecPageIndex(spec: Any) -> int:
    """Determine the target page index for a field spec."""
    for attrName in ("page", "pageIndex", "targetPage", "targetPageIndex"):
        value = fetchAttr(spec, attrName)
        if value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                continue
    return 0


def resolveMarkSpec(
    formSpec: Any,
    sectionName: str,
    name: str,
    subKey: Optional[str] = None,
) -> Any:
    """Resolve a checkbox or circle-mark spec, optionally by a sub-key."""
    section = fetchAttr(formSpec, sectionName)
    group = lookupInSection(section, name)
    if group is None:
        return None
    if subKey is not None:
        if isinstance(group, dict):
            return group.get(subKey)
        sub = getattr(group, subKey, None)
        if sub is not None:
            return sub
        return group
    return group


def getTextFieldSpec(formSpec: Any, name: str) -> Any:
    """Find a text-field spec, checking both text and signature sections."""
    for sectionName in ("textFields", "signatureFields"):
        spec = lookupInSection(fetchAttr(formSpec, sectionName), name)
        if spec is not None and fetchAttr(spec, "rect") is not None:
            return spec
    return None


def getSignatureSpec(formSpec: Any, name: str) -> Any:
    """Find a signature-field spec."""
    for sectionName in ("signatureFields", "textFields"):
        spec = lookupInSection(fetchAttr(formSpec, sectionName), name)
        if spec is not None and fetchAttr(spec, "rect") is not None:
            return spec
    return None


def safeParseApplicationDate(dateValue: Any) -> Any:
    """Call ``parseApplicationDate`` defensively."""
    if dateValue is None:
        return None
    try:
        return parseApplicationDate(dateValue)
    except Exception:
        return None


def extractDateParts(parsedDate: Any) -> tuple:
    """Normalize the result of ``parseApplicationDate`` into (year, month, day)."""
    if parsedDate is None:
        return None, None, None
    if isinstance(parsedDate, dict):
        return (
            parsedDate.get("year"),
            parsedDate.get("month"),
            parsedDate.get("day"),
        )
    if isinstance(parsedDate, (tuple, list)):
        items = list(parsedDate)
        while len(items) < 3:
            items.append(None)
        return items[0], items[1], items[2]
    if isinstance(parsedDate, str):
        match = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", parsedDate)
        if match:
            return match.group(1), match.group(2), match.group(3)
        return None, None, None
    yearValue = fetchAttr(parsedDate, "year")
    monthValue = fetchAttr(parsedDate, "month")
    dayValue = fetchAttr(parsedDate, "day")
    return yearValue, monthValue, dayValue


def joinPhoneValues(phoneValue: Any, mobileValue: Any) -> Optional[str]:
    """Combine phone and mobile values into a single display string."""
    parts = []
    if phoneValue is not None and str(phoneValue).strip():
        parts.append(str(phoneValue).strip())
    if mobileValue is not None and str(mobileValue).strip():
        mobileText = str(mobileValue).strip()
        if mobileText not in parts:
            parts.append(mobileText)
    if not parts:
        return None
    if len(parts) == 1:
        return parts[0]
    return " / ".join(parts)


def getSignatureSource(payload: Any) -> Any:
    """Extract a signature payload from various possible attribute names."""
    for name in (
        "signature",
        "signatureImage",
        "signatureSource",
        "signatureBytes",
        "signatureData",
        "signatureBase64",
    ):
        value = fetchAttr(payload, name)
        if value is not None:
            return value
    return None


# ---------------------------------------------------------------------------
# Public utility functions
# ---------------------------------------------------------------------------

def resolveKoreanFontPath(
    customFontPath: Optional[Union[str, Path]] = None,
) -> Path:
    """Locate a usable Korean TrueType/OpenType font file."""
    candidatePaths = []
    if customFontPath is not None:
        candidatePaths.append(Path(customFontPath))
    candidatePaths.extend(
        [
            Path("C:/Windows/Fonts/malgun.ttf"),
            Path("C:/Windows/Fonts/gulim.ttc"),
            Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
            Path("/System/Library/Fonts/AppleSDGothicNeo.ttc"),
        ]
    )
    for candidatePath in candidatePaths:
        try:
            if candidatePath.is_file():
                return candidatePath
        except OSError:
            continue
    raise FileNotFoundError(
        "Korean font file not found. Provide a valid customFontPath argument."
    )


def listSupportedForms() -> list:
    """Return metadata for every form type declared in fieldMaps."""
    results = []
    if isinstance(formSpecs, dict):
        iterable = formSpecs.items()
    else:
        iterable = [
            (fetchAttr(spec, "formType") or "", spec) for spec in formSpecs
        ]
    for formTypeKey, spec in iterable:
        results.append(
            {
                "formType": fetchAttr(spec, "formType") or formTypeKey,
                "displayName": fetchAttr(spec, "displayName") or "",
                "templateFile": fetchAttr(spec, "templateFile") or "",
                "targetPages": fetchAttr(spec, "targetPages") or [],
            }
        )
    return results


def drawCheckmark(
    page: "pymupdf.Page",
    rectTuple: tuple,
    color: tuple = (0.05, 0.12, 0.35),
    strokeWidth: Optional[float] = None,
) -> None:
    """Draw a crisp vector checkmark inside ``rectTuple``."""
    rect = pymupdf.Rect(rectTuple)
    width = rect.width
    height = rect.height
    if width <= 0 or height <= 0:
        return
    if strokeWidth is None:
        strokeWidth = max(1.4, min(width, height) * 0.16)
    innerMargin = max(strokeWidth * 0.9, min(width, height) * 0.18)
    left = rect.x0 + innerMargin
    right = rect.x1 - innerMargin
    top = rect.y0 + innerMargin
    bottom = rect.y1 - innerMargin
    if right <= left or bottom <= top:
        return
    startPoint = (left, top + (bottom - top) * 0.48)
    middlePoint = (left + (right - left) * 0.42, bottom)
    endPoint = (right, top)
    page.draw_polyline(
        [startPoint, middlePoint, endPoint],
        color=color,
        width=strokeWidth,
        lineCap=1,
        lineJoin=1,
    )


def drawCircleMark(
    page: "pymupdf.Page",
    rectTuple: tuple,
    color: tuple = (0.05, 0.12, 0.35),
    strokeWidth: float = 1.2,
) -> None:
    """Draw a clean oval around the number inside ``rectTuple``."""
    rect = pymupdf.Rect(rectTuple)
    if rect.width <= 0 or rect.height <= 0:
        return
    inset = max(strokeWidth * 0.8, min(rect.width, rect.height) * 0.1)
    ovalRect = pymupdf.Rect(
        rect.x0 + inset,
        rect.y0 + inset,
        rect.x1 - inset,
        rect.y1 - inset,
    )
    if ovalRect.width <= 0 or ovalRect.height <= 0:
        return
    page.draw_oval(ovalRect, color=color, width=strokeWidth)


def insertFittedText(
    page: "pymupdf.Page",
    spec: "TextFieldSpec",
    text: Optional[str],
    fontPath: Path,
    fontName: str = "koreanFont",
    minFontSize: float = 5.5,
    color: tuple = (0.05, 0.08, 0.16),
) -> None:
    """Insert text into ``spec.rect`` after choosing the largest fitting size."""
    if text is None:
        return
    cleanText = str(text).strip()
    if not cleanText:
        return
    rectValue = fetchAttr(spec, "rect")
    if rectValue is None:
        return
    targetRect = pymupdf.Rect(rectValue)
    maxFontSize = fetchAttr(spec, "maxFontSize")
    if maxFontSize is None:
        maxFontSize = 12.0
    align = fetchAttr(spec, "align")
    if align is None:
        align = 0

    chosenSize = None
    finalRect = targetRect
    fontSize = float(maxFontSize)
    lowerBound = float(minFontSize)

    while fontSize >= lowerBound - 1e-9:
        scratchDoc = pymupdf.open()
        try:
            scratchPage = scratchDoc.new_page(
                width=page.rect.width, height=page.rect.height
            )
            remainingHeight = scratchPage.insert_textbox(
                targetRect,
                cleanText,
                fontsize=fontSize,
                fontname=fontName,
                fontfile=str(fontPath),
                align=align,
            )
            if isinstance(remainingHeight, (int, float)) and remainingHeight >= 0:
                if "\n" not in cleanText and remainingHeight > fontSize * 0.6:
                    yOffset = max(
                        0.0, (targetRect.height - fontSize * 1.25) / 2.0
                    )
                    testRect = pymupdf.Rect(
                        targetRect.x0,
                        targetRect.y0 + yOffset,
                        targetRect.x1,
                        targetRect.y1,
                    )
                    testResult = scratchPage.insert_textbox(
                        testRect,
                        cleanText,
                        fontsize=fontSize,
                        fontname=fontName,
                        fontfile=str(fontPath),
                        align=align,
                    )
                    if (
                        isinstance(testResult, (int, float))
                        and testResult >= 0
                    ):
                        finalRect = testRect
                    else:
                        finalRect = targetRect
                chosenSize = fontSize
                break
        finally:
            scratchDoc.close()
        fontSize -= 0.5

    if chosenSize is None:
        chosenSize = lowerBound
        finalRect = targetRect

    page.insert_textbox(
        finalRect,
        cleanText,
        fontsize=chosenSize,
        fontname=fontName,
        fontfile=str(fontPath),
        align=align,
        color=color,
    )


def loadSignatureBytes(
    signatureSource: Optional[Union[str, Path, bytes]],
) -> Optional[bytes]:
    """Decode a signature image from bytes, a path, or a base64 string."""
    if signatureSource is None:
        return None

    if isinstance(signatureSource, bytes):
        rawData = signatureSource
    elif isinstance(signatureSource, (bytearray, memoryview)):
        rawData = bytes(signatureSource)
    else:
        textValue = str(signatureSource).strip()
        if not textValue:
            return None
        if textValue.startswith("data:"):
            splitParts = textValue.split(",", 1)
            encodedPart = splitParts[1] if len(splitParts) > 1 else ""
            try:
                rawData = base64.b64decode(encodedPart)
            except Exception:
                return None
        else:
            pathValue = Path(textValue)
            try:
                exists = pathValue.exists() and pathValue.is_file()
            except OSError:
                exists = False
            if exists:
                rawData = pathValue.read_bytes()
            else:
                try:
                    rawData = base64.b64decode(textValue, validate=True)
                except Exception:
                    return None

    try:
        image = Image.open(io.BytesIO(rawData))
    except Exception:
        return None

    image = image.convert("RGBA")
    boundingBox = image.getbbox()
    if boundingBox is None:
        return None

    padding = 4
    left = max(0, boundingBox[0] - padding)
    upper = max(0, boundingBox[1] - padding)
    right = min(image.width, boundingBox[2] + padding)
    lower = min(image.height, boundingBox[3] + padding)
    croppedImage = image.crop((left, upper, right, lower))

    buffer = io.BytesIO()
    croppedImage.save(buffer, format="PNG")
    return buffer.getvalue()


def overlaySignature(page: "pymupdf.Page", rectTuple: tuple, signatureBytes: Optional[bytes]) -> None:
    if not signatureBytes:
        return

    import io
    import pymupdf
    from PIL import Image

    with Image.open(io.BytesIO(signatureBytes)) as signatureImage:
        imgWidth, imgHeight = signatureImage.size

    if imgWidth <= 0 or imgHeight <= 0:
        return

    targetRect = pymupdf.Rect(rectTuple)
    scaleFactor = min(targetRect.width / imgWidth, targetRect.height / imgHeight)

    drawWidth = imgWidth * scaleFactor
    drawHeight = imgHeight * scaleFactor

    xOffset = targetRect.x0 + (targetRect.width - drawWidth) / 2.0
    yOffset = targetRect.y0 + (targetRect.height - drawHeight) / 2.0

    drawRect = pymupdf.Rect(xOffset, yOffset, xOffset + drawWidth, yOffset + drawHeight)

    page.insert_image(drawRect, stream=signatureBytes, keep_proportion=True, overlay=True)


# ---------------------------------------------------------------------------
# Internal fill helpers
# ---------------------------------------------------------------------------

def fillTextField(
    doc: "pymupdf.Document",
    formSpec: Any,
    name: str,
    value: Any,
    fontPath: Path,
) -> None:
    if value is None:
        return
    textValue = str(value).strip()
    if not textValue:
        return
    spec = getTextFieldSpec(formSpec, name)
    if spec is None:
        return
    pageIndex = getSpecPageIndex(spec)
    if pageIndex < 0 or pageIndex >= doc.page_count:
        return
    page = doc[pageIndex]
    insertFittedText(page, spec, textValue, fontPath)


def fillSignatureField(
    doc: "pymupdf.Document",
    formSpec: Any,
    name: str,
    source: Any,
) -> None:
    if source is None:
        return
    signatureBytes = loadSignatureBytes(source)
    if not signatureBytes:
        return
    spec = getSignatureSpec(formSpec, name)
    if spec is None:
        return
    rectValue = fetchAttr(spec, "rect")
    if rectValue is None:
        return
    pageIndex = getSpecPageIndex(spec)
    if pageIndex < 0 or pageIndex >= doc.page_count:
        return
    overlaySignature(doc[pageIndex], rectValue, signatureBytes)


def fillCheckbox(
    doc: "pymupdf.Document",
    formSpec: Any,
    groupName: str,
    subKey: Optional[str] = None,
) -> None:
    spec = resolveMarkSpec(formSpec, "checkboxes", groupName, subKey)
    if spec is None:
        return
    rectValue = fetchAttr(spec, "rect")
    if rectValue is None:
        return
    pageIndex = getSpecPageIndex(spec)
    if pageIndex < 0 or pageIndex >= doc.page_count:
        return
    drawCheckmark(doc[pageIndex], rectValue)


def fillCircleMark(
    doc: "pymupdf.Document",
    formSpec: Any,
    groupName: str,
    subKey: Optional[str] = None,
) -> None:
    spec = resolveMarkSpec(formSpec, "circleMarks", groupName, subKey)
    if spec is None:
        return
    rectValue = fetchAttr(spec, "rect")
    if rectValue is None:
        return
    pageIndex = getSpecPageIndex(spec)
    if pageIndex < 0 or pageIndex >= doc.page_count:
        return
    drawCircleMark(doc[pageIndex], rectValue)


# ---------------------------------------------------------------------------
# Form-specific fillers
# ---------------------------------------------------------------------------

def fillWelfareEquipment(doc, formSpec, payload, fontPath):
    categoryValue = fetchAttr(payload, "category")
    if categoryValue is not None:
        fillCheckbox(doc, formSpec, "category", categoryValue)
    applicant = fetchAttr(payload, "applicant")
    if applicant is not None:
        fillTextField(doc, formSpec, "applicantName", fetchAttr(applicant, "name"), fontPath)
        fillTextField(doc, formSpec, "applicantBirthDate", fetchAttr(applicant, "birthDate"), fontPath)
        fillTextField(doc, formSpec, "applicantAddress", fetchAttr(applicant, "address"), fontPath)
        fillTextField(doc, formSpec, "applicantActualAddress", fetchAttr(applicant, "actualAddress"), fontPath)
        applicantPhoneValue = fetchAttr(applicant, "mobile") or fetchAttr(applicant, "phone")
        if applicantPhoneValue is not None:
            fillTextField(doc, formSpec, "applicantPhone", applicantPhoneValue, fontPath)
        fillTextField(doc, formSpec, "applicantLongtermCareNumber", fetchAttr(applicant, "longtermCareNumber"), fontPath)
        fillTextField(doc, formSpec, "applicantLongtermCareGrade", fetchAttr(applicant, "longtermCareGrade"), fontPath)
    representative = fetchAttr(payload, "representative")
    if representative is not None:
        fillTextField(doc, formSpec, "representativeName", fetchAttr(representative, "name"), fontPath)
        fillTextField(doc, formSpec, "representativeBirthDate", fetchAttr(representative, "birthDate"), fontPath)
        fillTextField(doc, formSpec, "representativeRelation", fetchAttr(representative, "relation"), fontPath)
        fillTextField(doc, formSpec, "representativeAddress", fetchAttr(representative, "address"), fontPath)
        fillTextField(doc, formSpec, "representativePhone", fetchAttr(representative, "phone"), fontPath)
        fillTextField(doc, formSpec, "representativeMobile", fetchAttr(representative, "mobile"), fontPath)
        representativeTypeValue = fetchAttr(representative, "representativeType")
        if representativeTypeValue is not None:
            fillCircleMark(doc, formSpec, "representativeType", representativeTypeValue)
    fillTextField(doc, formSpec, "physicalChangeItem", fetchAttr(payload, "physicalChangeItem"), fontPath)
    fillTextField(doc, formSpec, "physicalChangeReason", fetchAttr(payload, "physicalChangeReason"), fontPath)
    fillTextField(doc, formSpec, "damageProduct", fetchAttr(payload, "damageProduct"), fontPath)
    fillTextField(doc, formSpec, "damageReason", fetchAttr(payload, "damageReason"), fontPath)
    fillTextField(doc, formSpec, "otherItem", fetchAttr(payload, "otherItem"), fontPath)
    fillTextField(doc, formSpec, "otherReason", fetchAttr(payload, "otherReason"), fontPath)
    parsedDate = safeParseApplicationDate(fetchAttr(payload, "applicationDate"))
    if parsedDate is not None:
        yearValue, monthValue, dayValue = extractDateParts(parsedDate)
        if yearValue is not None:
            fillTextField(doc, formSpec, "dateYear", str(yearValue), fontPath)
        if monthValue is not None:
            fillTextField(doc, formSpec, "dateMonth", str(monthValue), fontPath)
        if dayValue is not None:
            fillTextField(doc, formSpec, "dateDay", str(dayValue), fontPath)
    signerRole = fetchAttr(payload, "signerRole", "applicant")
    if signerRole is not None:
        fillTextField(doc, formSpec, "signerRole", signerRole, fontPath)
    signatureSource = getSignatureSource(payload)
    if signerRole == "representative" and representative is not None:
        signerName = fetchAttr(representative, "name")
        if signerName is not None:
            fillTextField(doc, formSpec, "representativeSignName", signerName, fontPath)
        fillSignatureField(doc, formSpec, "representativeSignature", signatureSource)
    else:
        signerName = fetchAttr(applicant, "name") if applicant is not None else None
        if signerName is not None:
            fillTextField(doc, formSpec, "applicantSignName", signerName, fontPath)
        fillSignatureField(doc, formSpec, "applicantSignature", signatureSource)

def fillIntegratedCare(doc, formSpec, payload, fontPath):
    applicant = fetchAttr(payload, "applicant")
    if applicant is not None:
        fillTextField(doc, formSpec, "applicantName", fetchAttr(applicant, "name"), fontPath)
        fillTextField(doc, formSpec, "applicantResidentId", fetchAttr(applicant, "residentId"), fontPath)
        fillTextField(doc, formSpec, "applicantPhone", fetchAttr(applicant, "phone"), fontPath)
        fillTextField(doc, formSpec, "applicantMobile", fetchAttr(applicant, "mobile"), fontPath)
        fillTextField(doc, formSpec, "applicantEmail", fetchAttr(applicant, "email"), fontPath)
        fillTextField(doc, formSpec, "applicantAddress", fetchAttr(applicant, "address"), fontPath)
        fillTextField(doc, formSpec, "applicantActualAddress", fetchAttr(applicant, "actualAddress"), fontPath)
    relative = fetchAttr(payload, "relative")
    if relative is not None:
        fillTextField(doc, formSpec, "relativeName", fetchAttr(relative, "name"), fontPath)
        fillTextField(doc, formSpec, "relativePhone", fetchAttr(relative, "phone"), fontPath)
        fillTextField(doc, formSpec, "relativeMobile", fetchAttr(relative, "mobile"), fontPath)
        fillTextField(doc, formSpec, "relativeEmail", fetchAttr(relative, "email"), fontPath)
        fillTextField(doc, formSpec, "relativeAddress", fetchAttr(relative, "address"), fontPath)
        relativeRelationValue = fetchAttr(relative, "relation")
        if relativeRelationValue is not None:
            fillCheckbox(doc, formSpec, "relativeRelation", relativeRelationValue)
    agencyStaff = fetchAttr(payload, "agencyStaff")
    if agencyStaff is not None:
        fillTextField(doc, formSpec, "agencyOrgName", fetchAttr(agencyStaff, "organizationName"), fontPath)
        fillTextField(doc, formSpec, "agencyOrgAddress", fetchAttr(agencyStaff, "organizationAddress"), fontPath)
        fillTextField(doc, formSpec, "agencyStaffName", fetchAttr(agencyStaff, "staffName"), fontPath)
        fillTextField(doc, formSpec, "agencyStaffPhone", fetchAttr(agencyStaff, "staffPhone"), fontPath)
    notifyTargetValue = fetchAttr(payload, "notifyTarget")
    if notifyTargetValue is not None:
        fillCheckbox(doc, formSpec, "notifyTarget", notifyTargetValue)
    notifyMethods = fetchAttr(payload, "notifyMethods") or []
    for methodValue in notifyMethods:
        fillCheckbox(doc, formSpec, "notifyMethod", str(methodValue))
    fillTextField(doc, formSpec, "notifyMethodOtherText", fetchAttr(payload, "notifyMethodOtherText"), fontPath)
    guardian = fetchAttr(payload, "guardian")
    if guardian is not None:
        fillTextField(doc, formSpec, "guardianName", fetchAttr(guardian, "name"), fontPath)
        fillTextField(doc, formSpec, "guardianRelation", fetchAttr(guardian, "relation"), fontPath)
        fillTextField(doc, formSpec, "guardianPhone", fetchAttr(guardian, "phone"), fontPath)
        fillTextField(doc, formSpec, "guardianMobile", fetchAttr(guardian, "mobile"), fontPath)
        fillTextField(doc, formSpec, "guardianEmail", fetchAttr(guardian, "email"), fontPath)
    applicantRoleValue = fetchAttr(payload, "applicantRole")
    if applicantRoleValue is not None:
        fillCheckbox(doc, formSpec, "applicantRole", applicantRoleValue)
    parsedDate = safeParseApplicationDate(fetchAttr(payload, "applicationDate"))
    if parsedDate is not None:
        yearValue, monthValue, dayValue = extractDateParts(parsedDate)
        if yearValue is not None:
            fillTextField(doc, formSpec, "dateYear", str(yearValue), fontPath)
        if monthValue is not None:
            fillTextField(doc, formSpec, "dateMonth", str(monthValue), fontPath)
        if dayValue is not None:
            fillTextField(doc, formSpec, "dateDay", str(dayValue), fontPath)
    signerName = fetchAttr(applicant, "name") if applicant is not None else None
    if signerName is not None:
        fillTextField(doc, formSpec, "applicantSignName", signerName, fontPath)
    signatureSource = getSignatureSource(payload)
    fillSignatureField(doc, formSpec, "applicantSignature", signatureSource)
    consents = fetchAttr(payload, "consents")
    consentSignatures = fetchAttr(payload, "consentSignatures")
    if consents is not None:
        personalInfoAgree = fetchAttr(consents, "personalInfoAgree")
        if personalInfoAgree is not None:
            subKey = "agree" if personalInfoAgree else "disagree"
            fillCheckbox(doc, formSpec, "personalInfoConsent", subKey)
            if personalInfoAgree:
                personalInfoSignature = fetchAttr(consentSignatures, "personalInfoAgree") if consentSignatures is not None else None
                if personalInfoSignature is not None:
                    if signerName is not None:
                        fillTextField(doc, formSpec, "personalInfoSignName", signerName, fontPath)
                    fillSignatureField(doc, formSpec, "personalInfoSignature", personalInfoSignature)
        adminInfoAgree = fetchAttr(consents, "adminInfoAgree")
        if adminInfoAgree is not None:
            subKey = "agree" if adminInfoAgree else "disagree"
            fillCheckbox(doc, formSpec, "adminInfoConsent", subKey)
            if adminInfoAgree:
                adminInfoSignature = fetchAttr(consentSignatures, "adminInfoAgree") if consentSignatures is not None else None
                if adminInfoSignature is not None:
                    if signerName is not None:
                        fillTextField(doc, formSpec, "adminInfoSignName", signerName, fontPath)
                    fillSignatureField(doc, formSpec, "adminInfoSignature", adminInfoSignature)
        proxySupportAgree = fetchAttr(consents, "proxySupportAgree")
        if proxySupportAgree is not None:
            proxySupportAgencyName = fetchAttr(consents, "proxySupportAgencyName")
            if proxySupportAgencyName is not None:
                fillTextField(doc, formSpec, "proxySupportAgencyName", proxySupportAgencyName, fontPath)
            subKey = "agree" if proxySupportAgree else "disagree"
            fillCheckbox(doc, formSpec, "proxySupportConsent", subKey)
            if proxySupportAgree:
                proxySupportSignature = fetchAttr(consentSignatures, "proxySupportAgree") if consentSignatures is not None else None
                if proxySupportSignature is not None:
                    if signerName is not None:
                        fillTextField(doc, formSpec, "proxySupportSignName", signerName, fontPath)
                    fillSignatureField(doc, formSpec, "proxySupportSignature", proxySupportSignature)

def fillLongtermCare(doc, formSpec, payload, fontPath):
    applicationTypeValue = fetchAttr(payload, "applicationType")
    if applicationTypeValue is not None:
        fillCheckbox(doc, formSpec, "applicationType", applicationTypeValue)
    applicant = fetchAttr(payload, "applicant")
    if applicant is not None:
        fillTextField(doc, formSpec, "applicantName", fetchAttr(applicant, "name"), fontPath)
        fillTextField(doc, formSpec, "applicantResidentId", fetchAttr(applicant, "residentId"), fontPath)
        fillTextField(doc, formSpec, "applicantRegisteredAddress", fetchAttr(applicant, "address"), fontPath)
        fillTextField(doc, formSpec, "applicantActualAddress", fetchAttr(applicant, "actualAddress"), fontPath)
        applicantPhoneValue = joinPhoneValues(fetchAttr(applicant, "phone"), fetchAttr(applicant, "mobile"))
        if applicantPhoneValue is not None:
            fillTextField(doc, formSpec, "applicantPhone", applicantPhoneValue, fontPath)
    representative = fetchAttr(payload, "representative")
    if representative is not None:
        fillTextField(doc, formSpec, "representativeName", fetchAttr(representative, "name"), fontPath)
        fillTextField(doc, formSpec, "representativeResidentId", fetchAttr(representative, "residentId"), fontPath)
        fillTextField(doc, formSpec, "representativeAddress", fetchAttr(representative, "address"), fontPath)
        representativePhoneValue = joinPhoneValues(fetchAttr(representative, "phone"), fetchAttr(representative, "mobile"))
        if representativePhoneValue is not None:
            fillTextField(doc, formSpec, "representativePhone", representativePhoneValue, fontPath)
        fillTextField(doc, formSpec, "representativeRelation", fetchAttr(representative, "relation"), fontPath)
        representativeTypeValue = fetchAttr(representative, "representativeType")
        if representativeTypeValue is not None:
            fillCheckbox(doc, formSpec, "representativeType", representativeTypeValue)
    hasGuardian = fetchAttr(payload, "hasGuardian")
    if hasGuardian is not None:
        fillCheckbox(doc, formSpec, "hasGuardian", "yes" if hasGuardian else "no")
    guardian = fetchAttr(payload, "guardian")
    if hasGuardian and guardian is not None:
        fillTextField(doc, formSpec, "guardianName", fetchAttr(guardian, "name"), fontPath)
        fillTextField(doc, formSpec, "guardianRelation", fetchAttr(guardian, "relation"), fontPath)
        fillTextField(doc, formSpec, "guardianAddress", fetchAttr(guardian, "address"), fontPath)
        guardianPhoneValue = joinPhoneValues(fetchAttr(guardian, "phone"), fetchAttr(guardian, "mobile"))
        if guardianPhoneValue is not None:
            fillTextField(doc, formSpec, "guardianPhone", guardianPhoneValue, fontPath)
    mailRecipientValue = fetchAttr(payload, "mailRecipient")
    if mailRecipientValue is not None:
        fillCheckbox(doc, formSpec, "mailRecipient", mailRecipientValue)
    mailAddressTypeValue = fetchAttr(payload, "mailAddressType")
    if mailAddressTypeValue is not None:
        fillCheckbox(doc, formSpec, "mailAddressType", mailAddressTypeValue)
    fillTextField(doc, formSpec, "changeReason", fetchAttr(payload, "changeReason"), fontPath)
    hasInfectiousDisease = fetchAttr(payload, "hasInfectiousDisease")
    if hasInfectiousDisease is not None:
        fillCheckbox(doc, formSpec, "infectiousDisease", "yes" if hasInfectiousDisease else "no")
    hasMentalIllness = fetchAttr(payload, "hasMentalIllness")
    if hasMentalIllness is not None:
        fillCheckbox(doc, formSpec, "mentalIllness", "yes" if hasMentalIllness else "no")
    parsedDate = safeParseApplicationDate(fetchAttr(payload, "applicationDate"))
    if parsedDate is not None:
        yearValue, monthValue, dayValue = extractDateParts(parsedDate)
        if yearValue is not None:
            fillTextField(doc, formSpec, "dateYear", str(yearValue), fontPath)
        if monthValue is not None:
            fillTextField(doc, formSpec, "dateMonth", str(monthValue), fontPath)
        if dayValue is not None:
            fillTextField(doc, formSpec, "dateDay", str(dayValue), fontPath)
    signerRole = fetchAttr(payload, "signerRole", "applicant")
    if signerRole is not None:
        fillTextField(doc, formSpec, "signerRole", signerRole, fontPath)
    signatureSource = getSignatureSource(payload)
    if signerRole == "representative" and representative is not None:
        signerName = fetchAttr(representative, "name")
        if signerName is not None:
            fillTextField(doc, formSpec, "representativeSignName", signerName, fontPath)
        fillSignatureField(doc, formSpec, "representativeSignature", signatureSource)
    else:
        signerName = fetchAttr(applicant, "name") if applicant is not None else None
        if signerName is not None:
            fillTextField(doc, formSpec, "applicantSignName", signerName, fontPath)
        fillSignatureField(doc, formSpec, "applicantSignature", signatureSource)


# ---------------------------------------------------------------------------
# Top-level document API
# ---------------------------------------------------------------------------

def fillDocumentPdf(
    formType: str,
    payload: Union[
        dict,
        "WelfareEquipmentPayload",
        "IntegratedCarePayload",
        "LongtermCarePayload",
    ],
    outputPath: Optional[Union[str, Path]] = None,
    fontPath: Optional[Union[str, Path]] = None,
    templateDir: Optional[Union[str, Path]] = None,
) -> bytes:
    """Validate, fill, and serialize a form PDF."""
    if not formType:
        raise ValueError("formType must be provided")

    normalizedPayload = payload
    if isinstance(payload, dict):
        try:
            validated = validateFormPayload(formType, payload)
        except TypeError:
            validated = validateFormPayload(payload)
        if validated is not None:
            normalizedPayload = validated

    try:
        formSpec = getFormSpec(formType)
    except KeyError:
        raise ValueError(f"Unsupported form type: {formType}")
    except Exception:
        formSpec = None
    if formSpec is None:
        raise ValueError(f"Unsupported form type: {formType}")

    resolvedFontPath = resolveKoreanFontPath(fontPath)

    if templateDir is not None:
        baseDir = Path(templateDir)
    else:
        baseDir = Path(__file__).resolve().parent / "templates"

    templateFileName = fetchAttr(formSpec, "templateFile") or f"{formType}.pdf"
    templateFilePath = Path(templateFileName)
    if not templateFilePath.is_absolute():
        templateFilePath = baseDir / templateFilePath
    if not templateFilePath.exists():
        raise FileNotFoundError(f"Template file not found: {templateFilePath}")

    doc = pymupdf.open(str(templateFilePath))
    try:
        fillerFunction = None
        dispatchPairs = (
            ("welfareEquipment", fillWelfareEquipment),
            ("integratedCare", fillIntegratedCare),
            ("longtermCare", fillLongtermCare),
        )
        for knownType, functionRef in dispatchPairs:
            if formType == knownType or formType.lower() == knownType.lower():
                fillerFunction = functionRef
                break
        if fillerFunction is None:
            raise ValueError(f"Unsupported form type: {formType}")
        fillerFunction(doc, formSpec, normalizedPayload, resolvedFontPath)
        doc.subset_fonts()
        pdfBytes = doc.tobytes(deflate=True, garbage=3)
    finally:
        doc.close()

    if outputPath is not None:
        outputPathValue = Path(outputPath)
        outputPathValue.parent.mkdir(parents=True, exist_ok=True)
        outputPathValue.write_bytes(pdfBytes)

    return pdfBytes


def renderPdfPreviewImages(
    pdfSource: Union[bytes, str, Path],
    outputDir: Union[str, Path],
    prefix: str = "preview",
    dpi: int = 150,
    pageIndices: Optional[list] = None,
) -> list:
    """Render pages of a PDF to PNG previews on disk."""
    outputDirPath = Path(outputDir)
    outputDirPath.mkdir(parents=True, exist_ok=True)

    if isinstance(pdfSource, (bytes, bytearray)):
        doc = pymupdf.open(stream=bytes(pdfSource), filetype="pdf")
    else:
        doc = pymupdf.open(str(pdfSource))

    savedPaths = []
    try:
        zoomFactor = dpi / 72.0
        matrix = pymupdf.Matrix(zoomFactor, zoomFactor)
        if pageIndices is None:
            indices = list(range(doc.page_count))
        else:
            indices = list(pageIndices)
        for pageIndex in indices:
            if pageIndex < 0 or pageIndex >= doc.page_count:
                continue
            page = doc[pageIndex]
            pixmap = page.get_pixmap(matrix=matrix)
            filePath = outputDirPath / f"{prefix}_p{pageIndex + 1}.png"
            pixmap.save(str(filePath))
            savedPaths.append(filePath)
    finally:
        doc.close()

    return savedPaths
