from datetime import date
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import httpx

from develop.welfare.eligibility import Eligibility
from develop.welfare.models import ApplicantProfile, Policy
from develop.welfare.server import Settings, createApp

centralList = """
<wantedList xmlns="urn:test">
  <totalCount>2</totalCount>
  <servList><servId>C1</servId><servNm>장기요양등급 변경신청</servNm></servList>
  <servList><servId>C2</servId><servNm>기초연금</servNm></servList>
</wantedList>
"""
centralDetail = """
<wantedDtl><servId>C1</servId><servNm>장기요양등급 변경신청</servNm>
  <tgtrDtlCn>장기요양 인정자</tgtrDtlCn><slctCritCn>변경 사유 필요</slctCritCn>
  <applmetList><servSeDetailNm>공단 방문</servSeDetailNm></applmetList>
</wantedDtl>
"""
localList = """
<response><header><resultCode>00</resultCode></header>
<body><totalCount>1</totalCount><items><item><servId>L1</servId><servNm>의료·요양 통합돌봄</servNm>
<ctpvNm>서울특별시</ctpvNm><sggNm>중구</sggNm></item></items></body></response>
"""
localDetail = """
<response><resultCode>00</resultCode><servId>L1</servId><servNm>의료·요양 통합돌봄</servNm>
<ctpvNm>서울특별시</ctpvNm><sggNm>중구</sggNm><sprtTrgtCn>돌봄 필요 대상</sprtTrgtCn>
<aplyMtdCn>행정복지센터 신청</aplyMtdCn></response>
"""
profile = {"age": 80, "validLtcGrade": True, "ltcGrade": 4, "conditionChanged": True,
           "province": "서울", "district": "중구", "complexCareNeed": True,
           "localServiceAvailable": True, "applicationConsent": True}


class WelfareApiTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.failedSource = None
        self.api = TestClient(createApp(Settings("test%2Bkey", {}), httpx.MockTransport(self.provider)))
        self.addCleanup(self.api.__exit__, None, None, None)
        self.api.__enter__()

    def provider(self, request):
        self.calls.append(request.url)
        self.assertEqual(request.url.params["serviceKey"], "test+key")
        self.assertNotIn("age", request.url.params)
        self.assertNotIn("ctpvNm", request.url.params)
        self.assertNotIn("sggNm", request.url.params)
        path = request.url.path
        if request.url.host == "api.odcloud.kr":
            self.assertTrue(path.endswith("uddi:e42c15c4-d478-4210-922f-fb32233dc8f6"))
            return httpx.Response(200, json={"totalCount": 2, "data": [
                {"기관명": "복지관", "사업명": "노년 식사 지원", "생애주기": "노년", "신청방법": "방문"},
                {"기관명": "복지관", "사업명": "아동 학습 지원", "생애주기": "아동"},
            ]})
        if self.failedSource == "central" and "NationalWelfare" in path:
            return httpx.Response(200, text="<OpenAPI_ServiceResponse><returnReasonCode>30</returnReasonCode></OpenAPI_ServiceResponse>")
        if self.failedSource == "local" and "LocalGovernment" in path:
            return httpx.Response(502)
        if path.endswith("NationalWelfarelistV001"):
            self.assertEqual(request.url.params["callTp"], "L")
            self.assertEqual(request.url.params["lifeArray"], "006")
            return httpx.Response(200, text=centralList)
        if path.endswith("NationalWelfaredetailedV001"):
            self.assertEqual(request.url.params["callTp"], "D")
            self.assertEqual(request.url.params["servId"], "C1")
            return httpx.Response(200, text=centralDetail)
        if path.endswith("LcgvWelfarelist"):
            return httpx.Response(200, text=localList)
        if path.endswith("LcgvWelfaredetailed"):
            return httpx.Response(200, text=localDetail)
        self.fail("Unexpected upstream operation")

    def test_catalog_keeps_unmapped_policy_and_normalizes_all_three_sources(self):
        central = self.api.get("/api/welfare/policies").json()
        self.assertEqual([p["title"] for p in central["items"]], ["장기요양등급 변경신청", "기초연금"])
        local = self.api.get("/api/welfare/policies?source=local&includeDetails=true").json()
        self.assertEqual(local["items"][0]["applicationMethod"], "행정복지센터 신청")
        private = self.api.get("/api/welfare/policies?source=private").json()
        self.assertEqual(private["upstreamTotal"], 2)
        self.assertEqual([p["title"] for p in private["items"]], ["노년 식사 지원"])

    def test_provider_check_calls_all_sources_and_reports_partial_failure(self):
        for failedSource, status in ((None, "ok"), ("local", "partial")):
            with self.subTest(failedSource=failedSource):
                self.failedSource = failedSource
                self.calls.clear()
                response = self.api.get("/api/welfare/policies/test")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(self.calls), 3)
                result = response.json()
                self.assertEqual(result["status"], status)
                central, local, private = result["sources"]
                self.assertEqual([item["source"] for item in result["sources"]],
                                 ["central", "local", "private"])
                self.assertEqual(central["returnedCount"], 2)
                if failedSource:
                    self.assertEqual(local, {"source": "local", "status": "error",
                                             "code": "providerUnavailable"})
                else:
                    self.assertEqual(local["status"], "ok")
                self.assertEqual(private["returnedCount"], 1)

    def test_provider_check_distinguishes_missing_key_from_upstream_failure(self):
        for key, statusCode, code in ((None, 503, "missingServiceKey"),
                                     ("testKey", 502, "providerUnavailable")):
            with self.subTest(keyConfigured=bool(key)):
                transport = httpx.MockTransport(lambda request: httpx.Response(502))
                with TestClient(createApp(Settings(key, {}), transport)) as api:
                    response = api.get("/api/welfare/policies/test")
                self.assertEqual(response.status_code, statusCode)
                self.assertEqual(response.json()["status"], "failed")
                self.assertEqual([item["code"] for item in response.json()["sources"]], [code] * 3)

    def test_provider_check_reports_empty_filtered_page_without_error(self):
        def provider(request):
            if request.url.host == "api.odcloud.kr":
                return httpx.Response(200, json={"totalCount": 1, "data": []})
            return self.provider(request)

        with TestClient(createApp(Settings("test%2Bkey", {}), httpx.MockTransport(provider))) as api:
            response = api.get("/api/welfare/policies/test")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sources"][-1],
                         {"source": "private", "status": "empty", "returnedCount": 0,
                          "upstreamTotal": 1})

    def test_recommendations_exclude_unmapped_policy_and_include_graph_evidence(self):
        response = self.api.post("/api/welfare/recommendations", json={"profile": profile})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result["catalogComplete"])
        self.assertEqual([item["ontologyForm"] for item in result["items"]],
                         ["Form3_GradeChange", "Form2_IntegratedCare"])
        first = result["items"][0]
        self.assertEqual(first["policy"]["applicationMethod"], "공단 방문")
        self.assertIn("유효한 장기요양 4등급", first["matchedFacts"])
        self.assertTrue(first["references"])

    def test_no_recommendation_when_facts_or_local_eligibility_are_missing(self):
        body = {"mode": "demo", "profile": {"age": 80, "ltcGrade": 4, "conditionChanged": True,
                                          "province": "서울", "district": "종로구",
                                          "complexCareNeed": True, "localServiceAvailable": True,
                                          "applicationConsent": True}}
        self.assertEqual(self.api.post("/api/welfare/recommendations", json=body).json()["items"], [])
        self.assertEqual(self.calls, [])

    def test_provider_failure_distinguished_from_empty_results(self):
        self.failedSource = "central"
        response = self.api.get("/api/welfare/policies")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"]["code"], "providerError")
        request = {"profile": profile, "sources": ["central", "local"]}
        result = self.api.post("/api/welfare/recommendations", json=request).json()
        self.assertFalse(result["catalogComplete"])
        self.assertEqual(result["items"][0]["ontologyForm"], "Form2_IntegratedCare")
        response = self.api.post("/api/welfare/recommendations", json={**request, "sources": ["central"]})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"]["sources"][0]["source"], "central")

    def test_missing_key_does_not_use_demo_data(self):
        with TestClient(createApp(Settings(None, {}))) as api:
            self.assertEqual(api.get("/api/welfare/policies").status_code, 503)
            self.assertEqual(api.post("/api/welfare/recommendations", json={"profile": profile}).status_code, 503)

    def test_dotenv_key_is_used_for_all_three_live_sources(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("DATA_GO_KR_SERVICE_KEY='test%2Bkey'\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True), patch("develop.welfare.server.envFile", path):
                with TestClient(createApp(transport=httpx.MockTransport(self.provider))) as api:
                    for source in ("central", "local", "private"):
                        response = api.get("/api/welfare/policies", params={"source": source})
                        self.assertEqual(response.status_code, 200)
                        self.assertNotIn("test+key", response.text)
        self.assertEqual(len(self.calls), 3)

    def test_dotenv_placeholder_is_unset_and_environment_has_priority(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("DATA_GO_KR_SERVICE_KEY='여기에_일반_인증키'\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True), patch("develop.welfare.server.envFile", path):
                self.assertIsNone(Settings.fromEnvironment().key)
                with patch.dict(os.environ, {"DATA_GO_KR_SERVICE_KEY": "test-runtime-key"}):
                    settings = Settings.fromEnvironment()
                    self.assertEqual(settings.key, "test-runtime-key")
                    self.assertNotIn("test-runtime-key", repr(settings))

    def test_date_and_numeric_rules(self):
        rules = Eligibility()
        today = date(2026, 1, 10)
        expired = Policy("local", "L2", "의료·요양 통합돌봄", province="서울특별시", district="중구",
                         endDate="20251231")
        self.assertIsNone(rules.evaluate(expired, ApplicantProfile.model_validate(profile), today))
        gradeChange = Policy("central", "C1", "장기요양등급 변경신청")
        for overrides in ({"ltcGrade": 1}, {"age": 64}):
            applicant = ApplicantProfile.model_validate({**profile, **overrides})
            self.assertIsNone(rules.evaluate(gradeChange, applicant, today))
        applicant = ApplicantProfile.model_validate({**profile, "age": 64, "diseaseCertificateAvailable": True})
        self.assertIsNotNone(rules.evaluate(gradeChange, applicant, today))

    def test_equipment_requires_certificate_and_item_facts(self):
        rules = Eligibility()
        policy = Policy("central", "C3", "복지용구 추가급여 신청")
        facts = {**profile, "inFacility": False, "benefitCertificateChecked": True,
                 "equipmentAlreadyCovered": False, "equipmentNotListed": True}
        applicant = ApplicantProfile.model_validate(facts)
        self.assertIsNotNone(rules.evaluate(policy, applicant, date.today()))
        blocked = ApplicantProfile.model_validate({**facts, "equipmentAlreadyCovered": True})
        self.assertIsNone(rules.evaluate(policy, blocked, date.today()))

    def test_snapshot_live_uses_one_detail_call_and_maps_ontology_form(self):
        self.calls.clear()
        response = self.api.post("/api/welfare/snapshot", json={
            "source": "central", "serviceId": "C1", "mode": "live",
        })
        self.assertEqual(200, response.status_code)
        snapshot = response.json()
        self.assertEqual("Form3_GradeChange", snapshot["ontologyForm"])
        self.assertEqual("C1", snapshot["serviceId"])
        self.assertEqual("장기요양등급 변경신청", snapshot["title"])
        self.assertEqual("공단 방문", snapshot["applicationMethod"])
        self.assertEqual("서식3_장기요양등급 변경신청서", snapshot["formLabel"])
        self.assertTrue(snapshot["snapshotVersion"])
        self.assertTrue(snapshot["ruleSummary"])
        self.assertTrue(snapshot["references"])
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(self.calls[0].path.endswith("NationalWelfaredetailedV001"))
        self.assertEqual(self.calls[0].params["callTp"], "D")
        self.assertEqual(self.calls[0].params["servId"], "C1")

    def test_snapshot_with_selected_policy_skips_upstream_and_supports_demo(self):
        self.calls.clear()
        policy = {
            "source": "central", "serviceId": "C1", "title": "장기요양등급 변경신청",
            "provider": "공단", "supportTarget": "장기요양 인정자",
        }
        response = self.api.post("/api/welfare/snapshot", json={
            "source": "central", "serviceId": "C1", "formId": "Form3_GradeChange",
            "mode": "live", "policy": policy,
        })
        self.assertEqual(200, response.status_code)
        self.assertEqual("Form3_GradeChange", response.json()["ontologyForm"])
        self.assertEqual(self.calls, [])

        demo = self.api.post("/api/welfare/snapshot", json={
            "source": "central", "serviceId": "DEMO-EQUIPMENT", "mode": "demo",
        })
        self.assertEqual(200, demo.status_code)
        self.assertEqual("Form1_WelfareEquip", demo.json()["ontologyForm"])
        self.assertEqual(self.calls, [])

    def test_snapshot_rejects_private_without_selected_policy_and_form_mismatch(self):
        self.assertEqual(422, self.api.post("/api/welfare/snapshot", json={
            "source": "private", "serviceId": "DEMO-MEAL", "mode": "live",
        }).status_code)
        mismatch = self.api.post("/api/welfare/snapshot", json={
            "source": "central", "serviceId": "DEMO-EQUIPMENT",
            "mode": "demo", "formId": "Form2_IntegratedCare",
        })
        self.assertEqual(422, mismatch.status_code)
        self.assertEqual("formMismatch", mismatch.json()["detail"]["code"])

        policy = {"source": "private", "serviceId": "DEMO-MEAL", "title": "가상 복지관 식사 지원"}
        with TestClient(createApp(
            Settings("test%2Bkey", {"private:DEMO-MEAL": "Form2_IntegratedCare"}),
            httpx.MockTransport(self.provider),
        )) as api:
            ok = api.post("/api/welfare/snapshot", json={
                "source": "private", "serviceId": "DEMO-MEAL", "mode": "live", "policy": policy,
            })
        self.assertEqual(200, ok.status_code)
        self.assertEqual("Form2_IntegratedCare", ok.json()["ontologyForm"])
        self.assertEqual(ok.json()["title"], "가상 복지관 식사 지원")

    def test_snapshot_live_requires_service_key_without_policy(self):
        with TestClient(createApp(Settings(None, {}))) as api:
            response = api.post("/api/welfare/snapshot", json={
                "source": "central", "serviceId": "C1", "mode": "live",
            })
        self.assertEqual(503, response.status_code)
        self.assertEqual("missingServiceKey", response.json()["detail"]["code"])


if __name__ == "__main__":
    unittest.main()
