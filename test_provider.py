import os
import unittest
from unittest.mock import Mock, patch

import httpx
from openai import OpenAI
from src.study.agents import StructuredLLM
from src.study.discovery import RESOURCES, web_lookup
from src.study.provider import GOOGLE, DEFAULT_MODEL, settings, make_client
from src.study.schema import StudyError, Understanding


class ProviderTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_settings(self):
        env = {"OPENAI_API_KEY": "AIza-alias"}
        self.assertEqual(settings(env), (GOOGLE, DEFAULT_MODEL, "AIza-alias"))
        os.environ["GEMINI_API_KEY"] = "AIza-env"
        self.assertEqual(settings(env)[2], "AIza-env")
        env["STUDYMATE_BASE_URL"] = "https://example.org/v1"
        self.assertEqual(settings(env)[2], "")
        with self.assertRaises(StudyError):
            make_client("sk-test", DEFAULT_MODEL)

    def test_retry(self):
        client = Mock()
        create = client.chat.completions.create
        choice = Mock(finish_reason="stop")
        choice.message.content = "{}"
        create.return_value.choices = [choice]
        with self.assertRaises(StudyError):
            StructuredLLM("test", client=client).ask(Understanding, "Check.")
        self.assertEqual(create.call_count, 2)

    def test_unsupported_grounding(self):
        def respond(req):
            if b"grounding" in req.content:
                return httpx.Response(400, json={"error": {"message": "unsupported"}})
            message = dict(role="assistant", content='{"results":[{"url":"https://example.edu"},'
                           '{"url":"javascript:alert(1)"}]}')
            return httpx.Response(200, json={"choices": [{"message": message, "index": 0,
                                                          "finish_reason": "stop"}]})
        with httpx.Client(transport=httpx.MockTransport(respond)) as http:
            client = OpenAI(api_key="test", base_url=GOOGLE, http_client=http)
            links = web_lookup("Math", RESOURCES, "test", client=client)
            self.assertEqual(len(links), 1)
            self.assertIn("Unverified", links[0].region)
