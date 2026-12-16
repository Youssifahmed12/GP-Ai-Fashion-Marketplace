"""A small client for the Gemini REST API.

Uses only the standard library, so there is nothing extra to install.
The key is read from the GEMINI_API_KEY environment variable and never
written in the code.
"""

import http.client
import json
import os
import time
import urllib.error
import urllib.request

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Tried in this order. Change with the GEMINI_MODEL environment variable
# (comma separated), because model names change over time.
DEFAULT_MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]

# Busy-server answers: wait, then try again with the same model.
RETRY_STATUSES = {429, 500, 503}
WAITS = [2, 4]  # seconds to wait before the 2nd and 3rd attempt


class LLMError(Exception):
    """Raised with a clear message when the LLM call cannot succeed."""


def check_key(key):
    """Return the key if it looks like a real key, else explain what is wrong."""
    if not key:
        raise LLMError(
            'GEMINI_API_KEY is not set. In this terminal run: $env:GEMINI_API_KEY = "your key"'
        )
    if not key.isascii() or not key.isprintable() or " " in key:
        raise LLMError(
            "GEMINI_API_KEY contains characters that cannot be part of a key. "
            "Copy it again directly from aistudio.google.com/apikey"
        )
    return key


def models_from_env():
    """Read GEMINI_MODEL (comma separated) or fall back to the defaults."""
    raw = os.environ.get("GEMINI_MODEL", "")
    models = [name.strip() for name in raw.split(",") if name.strip()]
    return models or list(DEFAULT_MODELS)


class GeminiClient:
    """Calls Gemini and returns its answer already parsed as a dict."""

    def __init__(self, api_key=None, models=None, timeout=45, urlopen=None, sleep=None):
        if api_key is None:
            api_key = os.environ.get("GEMINI_API_KEY", "")
        self.api_key = check_key(api_key)
        self.models = models or models_from_env()
        self.timeout = timeout
        # urlopen and sleep can be replaced in tests, so tests never use the internet.
        self._urlopen = urlopen or urllib.request.urlopen
        self._sleep = sleep or time.sleep

    def json(self, system, message, schema, temperature=0.2):
        """Send one message and return Gemini's answer as a dict shaped by `schema`.

        system: the rules for the model (who it is, what to return).
        message: the shopper's text.
        schema: the JSON schema the answer must follow.
        """
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": message}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        }
        data = json.dumps(body).encode("utf-8")

        problems = []
        for model in self.models:
            answer = self._try_model(model, data, problems)
            if answer is not None:
                return answer
        raise LLMError(
            "No Gemini model answered. Check your internet and try again in a minute. "
            "Details: " + "; ".join(problems)
        )

    def _try_model(self, model, data, problems):
        """Try one model (with retries). Return the answer, or None to move on."""
        request = urllib.request.Request(
            URL.format(model=model),
            data=data,
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
            method="POST",
        )
        for attempt in range(len(WAITS) + 1):
            try:
                response = self._urlopen(request, timeout=self.timeout)
                try:
                    raw = response.read()
                finally:
                    close = getattr(response, "close", None)
                    if close:
                        close()
                return self._extract(json.loads(raw))
            except urllib.error.HTTPError as error:
                status = error.code
                if status in RETRY_STATUSES:
                    if attempt < len(WAITS):
                        self._sleep(WAITS[attempt])
                        continue
                    problems.append(f"{model}: {status} (busy)")
                    return None
                if status == 404:
                    problems.append(f"{model}: 404 (model not found)")
                    return None
                detail = error.read().decode("utf-8", "replace")[:200]
                if status in (400, 401, 403):
                    raise LLMError(
                        f"Gemini returned {status}: {detail} "
                        "If it says the API key is not valid, create a new key at aistudio.google.com/apikey"
                    ) from error
                raise LLMError(f"Gemini returned {status}: {detail}") from error
            except (TimeoutError, urllib.error.URLError) as error:
                problems.append(f"{model}: {error}")
                return None
            except (ConnectionError, http.client.HTTPException) as error:
                # The server hung up without answering (for example RemoteDisconnected).
                # urllib does not wrap this one, and it is usually temporary,
                # so wait and try the same model again like a busy answer.
                if attempt < len(WAITS):
                    self._sleep(WAITS[attempt])
                    continue
                problems.append(f"{model}: connection closed ({type(error).__name__})")
                return None
            except OSError as error:
                # Any other network problem, for example an SSL error.
                problems.append(f"{model}: {error}")
                return None
        return None

    @staticmethod
    def _extract(payload):
        """Pull the JSON text out of Gemini's wrapper and parse it."""
        try:
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise LLMError("Gemini answered, but not in the expected JSON shape.") from error