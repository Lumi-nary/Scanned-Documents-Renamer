import io
import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from src.dispatcher import AIAPIDispatcher

class TestDispatcher(unittest.TestCase):
    def test_mock_dispatcher(self):
        dispatcher = AIAPIDispatcher(
            api_key="mock-key",
            base_url="https://api.deepseek.com/v1",
            model_name="deepseek-chat",
            mock_mode=True
        )

        response = dispatcher.dispatch_prompt("Test document content for AI processing.")
        self.assertIsNotNone(response)
        self.assertIn("Mock AI Summary", response)

    @patch("src.dispatcher.urllib.request.urlopen")
    def test_placeholder_cloud_key_uses_document_fallback(self, urlopen):
        dispatcher = AIAPIDispatcher(
            api_key="your-api-key-here",
            base_url="https://api.deepseek.com/v1",
            model_name="deepseek-chat"
        )
        response = dispatcher.dispatch_prompt("Hello world test payload")
        self.assertIsNone(response)
        urlopen.assert_not_called()

    @patch("src.dispatcher.urllib.request.urlopen")
    def test_local_endpoint_dispatches_without_api_key(self, urlopen):
        urlopen.return_value = self._response("Local result")
        dispatcher = AIAPIDispatcher("", "http://localhost:11434/v1", "gemma4:e4b", provider="ollama")

        self.assertEqual(dispatcher.dispatch_prompt("Read this scan"), "Local result")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:11434/v1/chat/completions")
        self.assertFalse(request.has_header("Authorization"))
        self.assertEqual(json.loads(request.data)["model"], "gemma4:e4b")

    @patch("src.dispatcher.urllib.request.urlopen")
    def test_provider_error_does_not_mock_future_requests(self, urlopen):
        dispatcher = AIAPIDispatcher("test-token")
        urlopen.side_effect = [
            HTTPError("https://openrouter.ai/api/v1/chat/completions", 402, "Payment Required", {}, io.BytesIO(b"")),
            HTTPError("https://openrouter.ai/api/v1/chat/completions", 404, "Model Not Found", {}, io.BytesIO(b"")),
            self._response("Provider recovered"),
        ]

        self.assertIsNone(dispatcher.dispatch_prompt("First"))
        self.assertIsNone(dispatcher.dispatch_prompt("Second"))
        self.assertEqual(dispatcher.dispatch_prompt("Third"), "Provider recovered")
        self.assertEqual(urlopen.call_count, 3)

    @patch("src.dispatcher.urllib.request.urlopen")
    def test_luna_vision_uses_chat_completion_parameters(self, urlopen):
        urlopen.return_value = self._response("Vision result")
        dispatcher = AIAPIDispatcher("test-token", "https://api.openai.com/v1", "gpt-6-luna")

        self.assertEqual(dispatcher.dispatch_vision(["data:image/png;base64,AA=="]), "Vision result")
        payload = json.loads(urlopen.call_args.args[0].data)
        self.assertNotIn("temperature", payload)
        self.assertEqual(payload["reasoning_effort"], "none")
        self.assertEqual(payload["messages"][1]["content"][0]["type"], "image_url")

    @staticmethod
    def _response(content):
        reply = MagicMock()
        response = reply.__enter__.return_value
        response.status = 200
        response.read.return_value = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
        return reply

if __name__ == "__main__":
    unittest.main()
