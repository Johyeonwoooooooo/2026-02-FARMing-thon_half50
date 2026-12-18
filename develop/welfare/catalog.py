"""Read-only adapters for the three public welfare catalogs."""

from dataclasses import replace
from hashlib import sha256
from urllib.parse import unquote
from xml.etree.ElementTree import Element, ParseError

import httpx
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from .models import Policy, Source

centralBase = "https://apis.data.go.kr/B554287/NationalWelfareInformationsV001"
localBase = "https://apis.data.go.kr/B554287/LocalGovernmentWelfareInformations"
privateUrl = (
    "https://api.odcloud.kr/api/15116392/v1/uddi:e42c15c4-d478-4210-922f-fb32233dc8f6"
)
xmlOperations = {
    "central": (centralBase + "/NationalWelfarelistV001", centralBase + "/NationalWelfaredetailedV001"),
    "local": (localBase + "/LcgvWelfarelist", localBase + "/LcgvWelfaredetailed"),
}


class CatalogError(Exception):
    def __init__(self, source: Source, code: str):
        self.source = source
        self.code = code
        super().__init__(code)


def xmlText(node: Element | None) -> str:
    if node is None:
        return ""
    return " ".join(part.strip() for part in node.itertext() if part.strip())


def field(node: Element, *names: str) -> str | None:
    for name in names:
        if value := xmlText(node.find(name)):
            return value
    return None


def readXml(body: bytes, source: Source) -> Element:
    try:
        root = ElementTree.fromstring(body)
    except (ParseError, DefusedXmlException):
        raise CatalogError(source, "invalidResponse") from None
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    codes = [xmlText(node) for node in root.iter() if node.tag in {"resultCode", "returnReasonCode"}]
    if root.tag == "OpenAPI_ServiceResponse" or any(code not in {"0", "00", "000", "0000"} for code in codes):
        raise CatalogError(source, "providerError")
    return root


def applicationMethod(node: Element) -> str | None:
    if value := field(node, "aplyMtdCn"):
        return value
    methods = [
        field(entry, "servSeDetailNm") or xmlText(entry)
        for entry in node.findall(".//applmetList")
    ]
    return " / ".join(dict.fromkeys(filter(None, methods))) or field(node, "aplyMtdNm")


def readXmlPolicy(node: Element, source: Source) -> Policy | None:
    serviceId, title = field(node, "servId"), field(node, "servNm")
    if not serviceId or not title:
        return None
    return Policy(
        source=source,
        serviceId=serviceId,
        title=title,
        summary=field(node, "servDgst", "wlfareInfoOutlCn"),
        provider=field(node, "jurMnofNm", "bizChrDeptNm"),
        province=field(node, "ctpvNm"),
        district=field(node, "sggNm"),
        lifeStage=field(node, "lifeNmArray", "lifeArray"),
        url=field(node, "servDtlLink"),
        startDate=field(node, "enfcBgngYmd"),
        endDate=field(node, "enfcEndYmd"),
        supportTarget=field(node, "tgtrDtlCn", "sprtTrgtCn"),
        selectionCriteria=field(node, "slctCritCn"),
        supportDetails=field(node, "alwServCn"),
        applicationMethod=applicationMethod(node),
    )


def readPrivatePolicy(row: dict) -> Policy | None:
    def value(name: str) -> str | None:
        item = row.get(name)
        if isinstance(item, str):
            return item.strip() or None
        return None

    title, lifeStage = value("사업명"), value("생애주기")
    if not title or not lifeStage or not any(term in lifeStage for term in ("노년", "노인", "어르신")):
        return None
    provider, startDate = value("기관명"), value("사업시작일")
    serviceId = sha256("\0".join((provider or "", title, startDate or "")).encode()).hexdigest()[:24]
    return Policy(
        source="private",
        serviceId=serviceId,
        title=title,
        provider=provider,
        lifeStage=lifeStage,
        summary=value("사업목적"),
        startDate=startDate,
        endDate=value("사업종료일"),
        supportTarget=value("지원대상"),
        supportDetails=value("지원내용"),
        applicationMethod=value("신청방법"),
        requiredDocuments=value("제출서류"),
    )


class Catalog:
    def __init__(self, client: httpx.Client, key: str | None, elderCode: str = "006"):
        self.client = client
        self.key = unquote(key.strip()) if key else None
        self.elderCode = elderCode

    def request(self, source: Source, url: str, params: dict) -> httpx.Response:
        if not self.key:
            raise CatalogError(source, "missingServiceKey")
        try:
            response = self.client.get(url, params={**params, "serviceKey": self.key})
            response.raise_for_status()
        except httpx.TimeoutException:
            raise CatalogError(source, "providerTimeout") from None
        except (httpx.RequestError, httpx.HTTPStatusError):
            raise CatalogError(source, "providerUnavailable") from None
        return response

    def listPage(self, source: Source, page: int, pageSize: int) -> tuple[list[Policy], int | None]:
        if source == "private":
            response = self.request(source, privateUrl, {"page": page, "perPage": pageSize})
            try:
                payload = response.json()
                rows, total = payload["data"], int(payload["totalCount"])
                if not isinstance(rows, list) or total < 0 or any(not isinstance(row, dict) for row in rows):
                    raise ValueError
            except (ValueError, TypeError, KeyError):
                raise CatalogError(source, "invalidResponse") from None
            policies = [policy for row in rows if (policy := readPrivatePolicy(row))]
        else:
            url, _ = xmlOperations[source]
            params = {"pageNo": page, "numOfRows": pageSize, "lifeArray": self.elderCode}
            if source == "central":
                params.update(callTp="L", srchKeyCode="001")
            root = readXml(self.request(source, url, params).content, source)
            try:
                totalText = root.findtext(".//totalCount")
                total = int(totalText) if totalText is not None else None
                if total is not None and total < 0:
                    raise ValueError
            except ValueError:
                raise CatalogError(source, "invalidResponse") from None
            policies = [policy for node in root.iter() if (policy := readXmlPolicy(node, source))]
            if not policies:
                emptyList = total is None and root.find(".//wantedList") is not None
                pastLastPage = total is not None and (page - 1) * pageSize >= total
                if not (emptyList or pastLastPage):
                    raise CatalogError(source, "invalidResponse")
        return list({policy.serviceId: policy for policy in policies}.values()), total

    def detail(self, source: Source, serviceId: str) -> Policy:
        """Fetch one policy by its upstream servId (one request, no list scan)."""
        if source == "private":
            raise CatalogError(source, "privateDetailUnsupported")
        _, url = xmlOperations[source]
        params = {"servId": serviceId}
        if source == "central":
            params["callTp"] = "D"
        root = readXml(self.request(source, url, params).content, source)
        for node in root.iter():
            policy = readXmlPolicy(node, source)
            if policy is not None and policy.serviceId == serviceId:
                return policy
        raise CatalogError(source, "invalidDetail")

    def withDetails(self, policy: Policy) -> Policy:
        source = policy.source
        if source == "private":
            return policy
        detail = self.detail(source, policy.serviceId)
        updates = {name: value for name, value in vars(detail).items() if value is not None}
        return replace(policy, **updates)
