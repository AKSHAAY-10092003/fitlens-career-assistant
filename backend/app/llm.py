"""Thin wrapper around the Gemini API.

- generate_json: structured output validated against a pydantic schema.
- generate_text: free-text (markdown) answers for the chat.
- Retries on rate limits / transient errors with backoff (free tier hits 429 often).
- Every call is logged as one JSON line in data/logs/llm_calls.jsonl (purpose, latency,
  tokens, status) so cost and failures can be inspected without extra tooling.
"""
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

RETRYABLE_CODES = {429, 500, 502, 503, 504}
REQUEST_TIMEOUT_MS = 60_000  # one call normally takes 1-5 s; a hung connection must not block a user for minutes


class LLMError(RuntimeError):
    pass


class LLMNotConfigured(LLMError):
    pass


class GeminiLLM:
    def __init__(self, api_key: str, model: str, log_file: Path, max_attempts: int = 4):
        self.api_key = api_key
        self.model = model
        self.log_file = log_file
        self.max_attempts = max_attempts
        self._client: genai.Client | None = None

    @property
    def client(self) -> genai.Client:
        if not self.api_key:
            raise LLMNotConfigured("GEMINI_API_KEY is not set. Add it to the .env file and restart.")
        if self._client is None:
            self._client = genai.Client(
                api_key=self.api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS)
            )
        return self._client

    # ------------------------------------------------------------------ public
    def generate_json(self, purpose: str, system: str, user: str, schema: type[T]) -> T:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=schema,
        )
        response = self._generate(purpose, user, config)
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, schema):
            return parsed
        try:
            return schema.model_validate_json(response.text or "")
        except ValidationError as exc:
            raise LLMError(f"The model returned an invalid answer for '{purpose}'. Please retry.") from exc

    def generate_text(self, purpose: str, system: str, user: str, temperature: float = 0.2) -> str:
        config = types.GenerateContentConfig(system_instruction=system, temperature=temperature)
        response = self._generate(purpose, user, config)
        text = (response.text or "").strip()
        if not text:
            raise LLMError(f"The model returned an empty answer for '{purpose}'. Please retry.")
        return text

    # ------------------------------------------------------------------ internals
    def _generate(self, purpose: str, user: str, config: types.GenerateContentConfig):
        delay = 5.0
        for attempt in range(1, self.max_attempts + 1):
            started = time.perf_counter()
            try:
                response = self.client.models.generate_content(model=self.model, contents=user, config=config)
            except LLMNotConfigured:
                raise
            except Exception as exc:  # noqa: BLE001 - SDK raises several error types
                code = getattr(exc, "code", None)
                self._log(purpose, started, attempt, error=f"{code}: {exc}"[:300])
                if code == 429 and "per day" in str(exc).lower():  # retrying cannot help until tomorrow
                    raise LLMError(
                        f"Daily Gemini free-tier quota for '{self.model}' is used up. "
                        "Try again tomorrow, or set another model in GEMINI_MODEL."
                    ) from exc
                # code None = no HTTP answer at all (timeout, dropped connection): also worth a retry
                if (code in RETRYABLE_CODES or code is None) and attempt < self.max_attempts:
                    log.warning("Gemini %s failed with %s, retrying in %.0fs", purpose, code, delay)
                    time.sleep(delay)
                    delay *= 2
                    continue
                if code == 429:
                    raise LLMError("Gemini rate limit reached (free tier). Wait a minute and try again.") from exc
                if code is None:
                    raise LLMError("Gemini did not respond (network problem or timeout). Please try again.") from exc
                raise LLMError(f"Gemini request failed: {exc}") from exc
            self._log(purpose, started, attempt, response=response)
            return response
        raise LLMError("Gemini request failed after retries.")  # unreachable, keeps type checkers happy

    def _log(self, purpose: str, started: float, attempt: int, response=None, error: str | None = None) -> None:
        usage = getattr(response, "usage_metadata", None)
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "purpose": purpose,
            "model": self.model,
            "attempt": attempt,
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "status": "error" if error else "ok",
            "input_tokens": getattr(usage, "prompt_token_count", None),
            "output_tokens": getattr(usage, "candidates_token_count", None),
            "total_tokens": getattr(usage, "total_token_count", None),
        }
        if error:
            entry["error"] = error
        log.info("llm_call %s", json.dumps(entry))
        try:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with self.log_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry) + "\n")
        except OSError:
            log.exception("Could not write LLM call log")
