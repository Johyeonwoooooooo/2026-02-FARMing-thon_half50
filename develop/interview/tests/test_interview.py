import base64
import io
import json
import unittest
import wave
from unittest.mock import patch

from develop.interview import knowledge, provider
from develop.interview.server import app


def speechSample():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", "PCM"))
        out.writeframes(bytes(16000))
    return buf.getvalue()


class InterviewTests(unittest.TestCase):
    def setUp(self):
        config = patch.dict(app.config, TESTING=True, API_KEY="private-test-key")
        config.start()
        self.addCleanup(config.stop)
        self.client = app.test_client()
        self.headers = {"X-Interview": "1"}
        self.client.delete("/api/session")
        self.post = self.enterContext(patch.object(provider.requests, "post"))
        self.post.return_value.status_code = 200

    def review(self, text, step="intent", name="김영수"):
        return self.client.post("/api/review", headers=self.headers, json={
            "step": step, "text": text, "benefit": "복지용구 추가급여", "name": name
        })

    def mockJudgment(self, state, quote):
        content = json.dumps({
            "state": state, "evidence": quote, "reason": "판단 근거", "follow_up": "질문"
        })
        self.post.return_value.json.return_value = {"choices": [{"message": {"content": content}}]}

    def testKeyIsNotRenderedOrServed(self):
        self.assertNotIn(b"private-test-key", self.client.get("/").data)
        self.assertEqual(404, self.client.get("/.env").status_code)
        self.assertEqual(404, self.client.get("/vision/../.env").status_code)
        self.assertEqual(403, self.client.post("/api/review", headers={
            **self.headers, "Origin": "https://example.com"
        }).status_code)

    def testNameIsLocalAndRejectsSubstringMatch(self):
        self.assertEqual("clear", self.review("저는 김 영수입니다.", "name").json["state"])
        self.assertEqual("unclear", self.review("김영수가 아니고 이영수야", "name").json["state"])
        self.assertEqual("unclear", self.review("김영수", "name", "김영").json["state"])
        self.post.assert_not_called()

    def testAudioIsSentOnlyToTranscription(self):
        self.post.return_value.json.return_value = {"text": "  제 이름은 김영수예요. "}
        audio = speechSample()
        response = self.client.post("/api/transcribe", data=audio, headers=self.headers,
                                    content_type="audio/wav")
        self.assertEqual("제 이름은 김영수예요.", response.json["text"])
        url, = self.post.call_args.args
        self.assertEqual("https://openrouter.ai/api/v1/audio/transcriptions", url)
        payload = self.post.call_args.kwargs["json"]
        self.assertEqual("ko", payload["language"])
        self.assertEqual(audio, base64.b64decode(payload["input_audio"]["data"]))
        self.assertEqual("no-store", response.headers["Cache-Control"])

    def testInvalidDataNeverLeavesServer(self):
        self.assertEqual(400, self.review(" ", "benefit").status_code)
        self.assertEqual(400, self.review("네", ["intent"]).status_code)
        for invalid in (b"bad", speechSample()[:-50]):
            response = self.client.post("/api/transcribe", data=invalid, headers=self.headers,
                                        content_type="audio/wav")
            self.assertEqual(400, response.status_code)
        self.post.assert_not_called()

    def testRefusalIsPreservedAndNameNotAttached(self):
        self.mockJudgment("decline", "안 할래요")
        result = self.review("오늘은 안 할래요.").json
        self.assertEqual("decline", result["state"])
        self.assertEqual("", result["follow_up"])
        payload = self.post.call_args.kwargs["json"]
        self.assertNotIn("김영수", str(payload))
        self.assertTrue(payload["response_format"]["json_schema"]["strict"])

    def testDefaultReviewNeedsNoOntology(self):
        self.mockJudgment("clear", "복지용구 추가급여")
        with patch.object(knowledge, "lookupFacts", return_value=None) as lookup:
            self.assertEqual(200, self.review("복지용구 추가급여", "benefit").status_code)
            lookup.assert_called_once_with("Form1_WelfareEquip", "benefit")
        context = json.loads(self.post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertNotIn("참고자료", context)
        self.assertEqual("복지용구 추가급여", context["답변"])

    def testOnlyServiceAndStepReachOntology(self):
        record = {
            "benefitId": "Form1_WelfareEquip", "step": "understanding",
            "version": "welfare-ontology-v3-test", "facts": ["접수 후 10일 이내 처리한다."],
            "internal": "private metadata",
        }
        self.mockJudgment("unclear", "복지용구")
        with patch.object(knowledge, "lookupFacts", return_value=record) as lookup:
            response = self.review("복지용구를 신청하고 싶어요.", "understanding")
            lookup.assert_called_once_with("Form1_WelfareEquip", "understanding")
        self.assertEqual(200, response.status_code)
        context = json.loads(self.post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual({"version": "welfare-ontology-v3-test", "facts": record["facts"]}, context["참고자료"])
        self.assertNotIn("private metadata", str(context))

    def testNameAndIntentBypassOntology(self):
        self.mockJudgment("defer", "나중에")
        with patch.object(knowledge, "lookupFacts") as lookup:
            self.assertEqual("clear", self.review("김영수", "name").json["state"])
            self.assertEqual("defer", self.review("나중에 할게요").json["state"])
            lookup.assert_not_called()

    def testInvalidKnowledgeStopsReviewBeforeModelRequest(self):
        record = {
            "benefitId": "Form1_WelfareEquip", "step": "benefit",
            "version": "welfare-ontology-v3-test", "facts": ["복지용구 추가급여"],
        }
        for change in ({"benefitId": "other"}, {"step": "intent"}, {"version": " "},
                       {"facts": []}, {"facts": ["가" * 241]}, {"facts": ["자료"] * 9}):
            with self.subTest(change=change), patch.object(
                knowledge, "lookupFacts", return_value={**record, **change}
            ):
                self.assertEqual(503, self.review("복지용구 추가급여", "benefit").status_code)
        with patch.object(knowledge, "lookupFacts", side_effect=knowledge.KnowledgeError):
            self.assertEqual(503, self.review("복지용구 추가급여", "benefit").status_code)
        self.post.assert_not_called()

    def testKnowledgeCannotReplaceAnswerEvidence(self):
        record = {
            "benefitId": "Form1_WelfareEquip", "step": "understanding",
            "version": "welfare-ontology-v3-test", "facts": ["접수 후 10일 이내 처리한다."],
        }
        self.mockJudgment("clear", record["facts"][0])
        with patch.object(knowledge, "lookupFacts", return_value=record):
            self.assertEqual(502, self.review("모릅니다.", "understanding").status_code)

    def testLookupFactsReadsThreeOntologyForms(self):
        for formId in ("Form1_WelfareEquip", "Form2_IntegratedCare", "Form3_GradeChange"):
            for step in ("benefit", "understanding"):
                with self.subTest(formId=formId, step=step):
                    record = knowledge.lookupFacts(formId, step)
                    self.assertEqual(formId, record["benefitId"])
                    self.assertEqual(step, record["step"])
                    self.assertTrue(record["version"].startswith("welfare-ontology-v3-"))
                    self.assertTrue(1 <= len(record["facts"]) <= 8)
                    self.assertTrue(all(0 < len(fact) <= 240 for fact in record["facts"]))
        self.assertIsNone(knowledge.lookupFacts("benefit-basic-pension", "benefit"))
        self.assertIsNone(knowledge.lookupFacts("Form1_WelfareEquip", "intent"))

    def testSessionSelectionCarriesSnapshotToReviewWithoutLeakingExtraFields(self):
        snapshot = {
            "source": "central",
            "serviceId": "C1",
            "ontologyForm": "Form1_WelfareEquip",
            "title": "복지용구 추가급여 신청",
            "provider": "국민건강보험공단",
            "summary": "급여확인서를 확인하고 추가급여를 신청합니다.",
            "supportDetails": "급여확인서 미포함 품목",
            "applicationMethod": "공단 방문",
            "ruleSummary": "장기요양 유효 등급자 + 급여확인서 미포함 품목 또는 사용연한 내 훼손",
            "snapshotVersion": "abc123",
            "fetchedAt": "2026-12-19T10:00:00+09:00",
            "internal": "must not reach LLM",
        }
        selected = self.client.post("/api/session", headers=self.headers, json={
            "benefit": "Form1_WelfareEquip", "snapshot": snapshot,
        })
        self.assertEqual(200, selected.status_code)
        self.assertTrue(selected.json["hasSnapshot"])
        session = self.client.get("/api/session").json
        self.assertEqual("복지용구 추가급여", session["benefit"])
        self.assertEqual("C1", session["snapshot"]["serviceId"])

        self.mockJudgment("clear", "복지용구 추가급여")
        with patch.object(knowledge, "lookupFacts", return_value=None):
            response = self.client.post("/api/review", headers=self.headers, json={
                "step": "understanding", "text": "복지용구 추가급여를 신청할게요.",
            })
        self.assertEqual(200, response.status_code)
        context = json.loads(self.post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual("C1", context["정책정보"]["serviceId"])
        self.assertEqual("Form1_WelfareEquip", context["정책정보"]["ontologyForm"])
        self.assertNotIn("internal", context["정책정보"])
        self.assertNotIn("must not reach LLM", str(context))

    def testSessionRejectsMismatchedOrInvalidSnapshot(self):
        response = self.client.post("/api/session", headers=self.headers, json={
            "benefit": "복지용구 추가급여",
            "snapshot": {"source": "central", "serviceId": "C1",
                         "ontologyForm": "Form2_IntegratedCare", "title": "다른 서식"},
        })
        self.assertEqual(400, response.status_code)
        response = self.client.post("/api/session", headers=self.headers, json={
            "benefit": "복지용구 추가급여",
            "snapshot": {"source": "unknown", "serviceId": "C1",
                         "ontologyForm": "Form1_WelfareEquip", "title": "복지용구"},
        })
        self.assertEqual(400, response.status_code)
        self.assertEqual(400, self.client.post("/api/session", headers=self.headers, json={
            "benefit": "존재하지 않는 서비스",
        }).status_code)

    def testUnsupportedOutputIsNotAccepted(self):
        for state, quote in (("clear", "지금 신청해요"), ("pass", "네"), ("clear", "")):
            self.mockJudgment(state, quote)
            self.assertEqual(502, self.review("네").status_code)

    def testNoFakeSuccessOnBadKey(self):
        with patch.dict(app.config, API_KEY=""):
            self.assertEqual(502, self.review("지금 신청할게요").status_code)
            self.post.assert_not_called()
        self.post.return_value.status_code = 401
        response = self.review("지금 신청할게요")
        self.assertEqual(502, response.status_code)
        self.assertNotIn(b"private-test-key", response.data)


if __name__ == "__main__":
    unittest.main()
