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
        self.post = self.enterContext(patch.object(provider.requests, "post"))
        self.post.return_value.status_code = 200

    def review(self, text, step="intent", name="김영수"):
        return self.client.post("/api/review", headers=self.headers, json={
            "step": step, "text": text, "benefit": "기초연금", "name": name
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
        self.mockJudgment("clear", "기초연금")
        with patch.object(knowledge, "lookupFacts", return_value=None) as lookup:
            self.assertEqual(200, self.review("기초연금", "benefit").status_code)
            lookup.assert_called_once_with("benefit-basic-pension", "benefit")
        context = json.loads(self.post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertNotIn("참고자료", context)
        self.assertEqual("기초연금", context["답변"])

    def testOnlyServiceAndStepReachOntology(self):
        record = {
            "benefitId": "benefit-basic-pension", "step": "understanding",
            "version": "demo-v1", "facts": ["심사 후 지급 여부를 정한다."],
            "internal": "private metadata",
        }
        self.mockJudgment("unclear", "생활비")
        with patch.object(knowledge, "lookupFacts", return_value=record) as lookup:
            response = self.review("생활비 지원이요.", "understanding")
            lookup.assert_called_once_with("benefit-basic-pension", "understanding")
        self.assertEqual(200, response.status_code)
        context = json.loads(self.post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual({"version": "demo-v1", "facts": record["facts"]}, context["참고자료"])
        self.assertNotIn("private metadata", str(context))

    def testNameAndIntentBypassOntology(self):
        self.mockJudgment("defer", "나중에")
        with patch.object(knowledge, "lookupFacts") as lookup:
            self.assertEqual("clear", self.review("김영수", "name").json["state"])
            self.assertEqual("defer", self.review("나중에 할게요").json["state"])
            lookup.assert_not_called()

    def testInvalidKnowledgeStopsReviewBeforeModelRequest(self):
        record = {
            "benefitId": "benefit-basic-pension", "step": "benefit",
            "version": "demo-v1", "facts": ["생활비 지원"],
        }
        for change in ({"benefitId": "other"}, {"step": "intent"}, {"version": " "},
                       {"facts": []}, {"facts": ["가" * 241]}, {"facts": ["자료"] * 9}):
            with self.subTest(change=change), patch.object(
                knowledge, "lookupFacts", return_value={**record, **change}
            ):
                self.assertEqual(503, self.review("기초연금", "benefit").status_code)
        with patch.object(knowledge, "lookupFacts", side_effect=knowledge.KnowledgeError):
            self.assertEqual(503, self.review("기초연금", "benefit").status_code)
        self.post.assert_not_called()

    def testKnowledgeCannotReplaceAnswerEvidence(self):
        record = {
            "benefitId": "benefit-basic-pension", "step": "understanding",
            "version": "demo-v1", "facts": ["심사를 거칩니다."],
        }
        self.mockJudgment("clear", record["facts"][0])
        with patch.object(knowledge, "lookupFacts", return_value=record):
            self.assertEqual(502, self.review("모릅니다.", "understanding").status_code)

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
