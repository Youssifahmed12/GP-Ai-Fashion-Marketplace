import http.client
import io
import json
import os
import unittest
import urllib.error
from unittest import mock

from master.llm import DEFAULT_MODELS, GeminiClient, LLMError, check_key, models_from_env


def gemini_payload(answer):
    """Build the wrapper that Gemini puts around its JSON answer."""
    text = json.dumps(answer)
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


class FakeResponse:
    """Stands in for the object urlopen returns."""

    def __init__(self, payload):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._raw


def http_error(code, body=b"error"):
    return urllib.error.HTTPError("http://fake", code, "error", {}, io.BytesIO(body))


class ScriptedUrlopen:
    """Each call returns or raises the next item of a script."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        self.requests = []

    def __call__(self, request, timeout=None):
        self.calls.append(request.full_url)
        self.requests.append(request)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class CheckKeyTests(unittest.TestCase):
    def test_missing_key_is_explained(self):
        with self.assertRaises(LLMError) as context:
            check_key("")
        self.assertIn("not set", str(context.exception))

    def test_key_copied_as_bullets_is_rejected(self):
        with self.assertRaises(LLMError):
            check_key("AIzaSy\u2022\u2022\u2022\u2022")

    def test_normal_key_is_accepted(self):
        self.assertEqual(check_key("AIzaSyABC123"), "AIzaSyABC123")


class ModelsFromEnvTests(unittest.TestCase):
    def test_reads_comma_separated_models(self):
        with mock.patch.dict(os.environ, {"GEMINI_MODEL": "model-a, model-b"}):
            self.assertEqual(models_from_env(), ["model-a", "model-b"])

    def test_falls_back_to_defaults_when_empty(self):
        with mock.patch.dict(os.environ, {"GEMINI_MODEL": ""}):
            self.assertEqual(models_from_env(), DEFAULT_MODELS)


class GeminiClientTests(unittest.TestCase):
    def make(self, script, models=None):
        opener = ScriptedUrlopen(script)
        waits = []
        client = GeminiClient(
            api_key="testkey",
            models=models or ["m1", "m2"],
            urlopen=opener,
            sleep=waits.append,
        )
        return client, opener, waits

    def test_returns_the_parsed_answer(self):
        client, _, _ = self.make([FakeResponse(gemini_payload({"a": 1}))])
        self.assertEqual(client.json("system", "hello", {}), {"a": 1})

    def test_request_has_the_key_header_and_the_expected_body(self):
        client, opener, _ = self.make([FakeResponse(gemini_payload({"ok": True}))])
        schema = {"type": "OBJECT"}
        client.json("the rules", "hello", schema)
        request = opener.requests[0]
        self.assertEqual(request.get_header("X-goog-api-key"), "testkey")
        body = json.loads(request.data)
        self.assertEqual(body["systemInstruction"]["parts"][0]["text"], "the rules")
        self.assertEqual(body["contents"][0]["parts"][0]["text"], "hello")
        self.assertEqual(body["generationConfig"]["responseSchema"], schema)
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")

    def test_retries_the_same_model_when_busy(self):
        client, opener, waits = self.make(
            [http_error(503), FakeResponse(gemini_payload({"ok": True}))]
        )
        self.assertEqual(client.json("s", "m", {}), {"ok": True})
        self.assertEqual(waits, [2])
        self.assertEqual(len(opener.calls), 2)
        self.assertIn("m1", opener.calls[1])

    def test_retries_on_every_busy_status(self):
        for status in (429, 500, 503):
            with self.subTest(status=status):
                client, opener, waits = self.make(
                    [http_error(status), FakeResponse(gemini_payload({"ok": True}))]
                )
                self.assertEqual(client.json("s", "m", {}), {"ok": True})
                self.assertEqual(waits, [2])
                self.assertIn("m1", opener.calls[1])

    def test_moves_to_next_model_when_model_not_found(self):
        client, opener, _ = self.make(
            [http_error(404), FakeResponse(gemini_payload({"ok": True}))]
        )
        self.assertEqual(client.json("s", "m", {}), {"ok": True})
        self.assertIn("m1", opener.calls[0])
        self.assertIn("m2", opener.calls[1])

    def test_moves_to_next_model_on_timeout(self):
        client, opener, _ = self.make(
            [TimeoutError(), FakeResponse(gemini_payload({"ok": True}))]
        )
        self.assertEqual(client.json("s", "m", {}), {"ok": True})
        self.assertIn("m2", opener.calls[1])

    def test_moves_to_next_model_on_network_error(self):
        client, opener, _ = self.make(
            [urllib.error.URLError("no internet"), FakeResponse(gemini_payload({"ok": True}))]
        )
        self.assertEqual(client.json("s", "m", {}), {"ok": True})
        self.assertIn("m2", opener.calls[1])

    def test_retries_when_the_server_closes_the_connection(self):
        client, opener, waits = self.make(
            [
                http.client.RemoteDisconnected("closed without a response"),
                FakeResponse(gemini_payload({"ok": True})),
            ]
        )
        self.assertEqual(client.json("s", "m", {}), {"ok": True})
        self.assertEqual(waits, [2])
        self.assertIn("m1", opener.calls[1])

    def test_moves_on_when_the_connection_keeps_closing(self):
        script = [http.client.RemoteDisconnected("closed")] * 3
        script.append(FakeResponse(gemini_payload({"ok": True})))
        client, opener, waits = self.make(script)
        self.assertEqual(client.json("s", "m", {}), {"ok": True})
        self.assertEqual(waits, [2, 4])
        self.assertIn("m1", opener.calls[2])
        self.assertIn("m2", opener.calls[3])

    def test_bad_key_stops_at_once_without_retrying(self):
        client, opener, waits = self.make([http_error(400, b"API key not valid")])
        with self.assertRaises(LLMError) as context:
            client.json("s", "m", {})
        self.assertIn("400", str(context.exception))
        self.assertEqual(len(opener.calls), 1)
        self.assertEqual(waits, [])

    def test_all_models_busy_gives_a_clear_error(self):
        client, opener, _ = self.make([http_error(503) for _ in range(6)])
        with self.assertRaises(LLMError) as context:
            client.json("s", "m", {})
        self.assertIn("No Gemini model answered", str(context.exception))
        self.assertEqual(len(opener.calls), 6)

    def test_unexpected_answer_shape_is_an_llm_error(self):
        client, _, _ = self.make([FakeResponse({"candidates": []})])
        with self.assertRaises(LLMError):
            client.json("s", "m", {})


if __name__ == "__main__":
    unittest.main()