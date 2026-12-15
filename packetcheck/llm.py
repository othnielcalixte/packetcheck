"""
One wrapper around every model backend, built on LangChain.

    client = ModelClient(settings)
    card = client.structured(FactCard, system_prompt, user_prompt)   # -> FactCard instance
    text = client.text(system_prompt, user_prompt)                   # -> str

Structured output is tried three ways, because gateways and small models differ:
  1. json_schema       (native structured output)
  2. function_calling  (tool-call trick)
  3. prompt            (ask for JSON, validate with Pydantic, retry once with the error)
Whichever works first is remembered for the rest of the run.
"""

from __future__ import annotations

import base64
import json
import re
import time
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from .settings import GEMINI_OPENAI_URL, Settings

T = TypeVar("T", bound=BaseModel)
METHODS = ["json_schema", "function_calling", "prompt"]


class ModelError(RuntimeError):
    pass


def _is_fatal(exc: Exception) -> bool:
    """Errors where trying another structured-output method is pointless."""
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return (
        "connect" in name
        or "timeout" in name
        or "authentication" in name
        or "permission" in name
        or "401" in msg
        or "403" in msg
        or "api key" in msg
        or "api-key" in msg
        or "connection refused" in msg
        or "ratelimit" in name
        or "429" in msg
    )


def extract_json(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S)
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in model reply")
    return raw[start : end + 1]


def _human(user: str, pdf: bytes | None = None):
    """The request message; with pdf, the page goes along as a LangChain standard file block
    (translated for each provider, so it isn't Claude-only)."""
    from langchain_core.messages import HumanMessage

    if pdf is None:
        return HumanMessage(content=user)
    return HumanMessage(content=[
        {"type": "file", "base64": base64.b64encode(pdf).decode("ascii"), "mime_type": "application/pdf"},
        {"type": "text", "text": user},
    ])


def _content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):  # some providers return content blocks
        return "".join(
            b.get("text", "") if isinstance(b, dict) else str(b) for b in content
        )
    return str(content)


class ModelClient:
    def __init__(self, settings: Settings):
        self.s = settings
        self._chat = None
        self._method: str | None = None
        self._last_call = 0.0
        self.calls = 0

    # ------------------------------------------------------------------ backends
    def chat_model(self):
        if self._chat is not None:
            return self._chat
        s, p = self.s, self.s.provider
        common = {}
        if s.temperature is not None:
            common["temperature"] = s.temperature

        if p == "ollama":
            from langchain_ollama import ChatOllama

            kw = dict(model=s.model, num_ctx=s.num_ctx, **common)
            if s.base_url:
                kw["base_url"] = s.base_url
            self._chat = ChatOllama(**kw)

        elif p in ("gemini", "openai"):
            from langchain_openai import ChatOpenAI

            if not s.api_key:
                raise ModelError("API_KEY is empty in .env")
            kw = dict(
                model=s.model, api_key=s.api_key, max_retries=3, timeout=300, **common
            )
            base = s.base_url or (GEMINI_OPENAI_URL if p == "gemini" else "")
            if base:
                kw["base_url"] = base
            if s.auth_header:  # company gateways that want e.g. "api-key: <key>"
                kw["default_headers"] = {s.auth_header: s.api_key}
            self._chat = ChatOpenAI(**kw)

        elif p in ("anthropic", "claude"):
            from langchain_anthropic import ChatAnthropic

            if not s.api_key:
                raise ModelError("API_KEY is empty in .env")
            kw = dict(
                model=s.model,
                api_key=s.api_key,
                max_tokens=s.max_tokens,
                max_retries=3,
                timeout=300,
                **common,
            )
            if s.base_url:
                kw["base_url"] = s.base_url
            self._chat = ChatAnthropic(**kw)

        elif p == "azure":
            from langchain_openai import AzureChatOpenAI

            if not (s.base_url and s.api_key and s.api_version):
                raise ModelError(
                    "azure needs BASE_URL (endpoint), API_KEY and API_VERSION in .env"
                )
            self._chat = AzureChatOpenAI(
                azure_endpoint=s.base_url,
                api_key=s.api_key,
                api_version=s.api_version,
                azure_deployment=s.model,
                max_retries=3,
                timeout=300,
                **common,
            )
        elif p == "fake":
            from .fake import FakeChat

            self._chat = FakeChat()
        else:
            raise ModelError(
                f"Unknown PROVIDER '{p}'. Use claude, gemini, openai, azure, ollama or fake."
            )
        return self._chat

    def _throttle(self):
        self.calls += 1
        if self.s.max_rpm > 0:
            gap = 60.0 / self.s.max_rpm
            wait = self._last_call + gap - time.monotonic()
            if wait > 0:
                time.sleep(wait)
        self._last_call = time.monotonic()

    # ------------------------------------------------------------------ calls
    def text(self, system: str, user: str, pdf: bytes | None = None) -> str:
        if self.s.provider == "fake":
            return self.chat_model().invoke(None).content
        from langchain_core.messages import SystemMessage

        self._throttle()
        reply = self.chat_model().invoke(
            [SystemMessage(content=system), _human(user, pdf)]
        )
        return _content_to_text(reply.content)

    def structured(self, schema: type[T], system: str, user: str, pdf: bytes | None = None) -> T:
        """pdf: optional one-page PDF the model reads along with the request (scanned pages)."""
        if self.s.provider == "fake":
            self._throttle()
            return self.chat_model().structured(schema, system, user)

        if self._method:
            order = [self._method] + (["prompt"] if self._method != "prompt" else [])
        elif self.s.structured_mode in METHODS:
            order = [self.s.structured_mode]
        else:
            order = list(METHODS)

        errors = []
        for method in order:
            try:
                out = (
                    self._prompt_json(schema, system, user, pdf)
                    if method == "prompt"
                    else self._native(schema, system, user, method, pdf)
                )
                self._method = self._method or method
                return out
            except Exception as exc:  # noqa: BLE001 - we report every failure below
                errors.append(f"  {method}: {type(exc).__name__}: {str(exc)[:400]}")
                if _is_fatal(exc):
                    break
        raise ModelError("Model call failed:\n" + "\n".join(errors))

    def _native(self, schema: type[T], system: str, user: str, method: str,
                pdf: bytes | None = None) -> T:
        from langchain_core.messages import SystemMessage

        self._throttle()
        runnable = self.chat_model().with_structured_output(schema, method=method)
        out = runnable.invoke(
            [SystemMessage(content=system), _human(user, pdf)]
        )
        if out is None:
            raise ValueError("model returned no structured output")
        return out if isinstance(out, schema) else schema.model_validate(out)

    def _prompt_json(self, schema: type[T], system: str, user: str, pdf: bytes | None = None) -> T:
        ask = (
            f"{user}\n\nRespond with ONLY one JSON object, no markdown, matching this JSON schema:\n"
            f"{json.dumps(schema.model_json_schema())}"
        )
        last_err = None
        for _ in range(2):
            raw = self.text(system, ask, pdf)
            try:
                return schema.model_validate_json(extract_json(raw))
            except (ValidationError, ValueError) as exc:
                last_err = exc
                ask += f"\n\nYour previous reply was not valid ({str(exc)[:500]}). Return corrected JSON only."
        raise ValueError(f"invalid JSON after retry: {last_err}")

    @property
    def method_used(self) -> str:
        return self._method or (
            "fake" if self.s.provider == "fake" else "not yet determined"
        )
