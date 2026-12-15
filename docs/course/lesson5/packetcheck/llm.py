"""
llm.py - Lesson 5 of PacketCheck (part 1 of 2)

Job: the ONE place that talks to an AI. Everything else just does:

    client = ModelClient(settings)
    card = client.structured(FactCard, instructions, document_text)   # -> a checked FactCard
    text = client.text(instructions, question)                        # -> plain text

It's built on LangChain, which gives every AI provider (Claude, the company
gateway, Azure, Gemini...) the same way of being called. So the provider is
just a setting in .env, and nothing outside this file changes when you switch.

Getting a SHAPED answer (a FactCard, not a paragraph) is tried three ways,
because providers differ in what they support:

    1. json_schema        the provider fills in the shape natively (best)
    2. function_calling   the shape is offered as a "tool" the AI must call
    3. prompt             we ask for JSON in words, check it with Pydantic,
                          and ask once more if it was wrong

The first way that works is remembered for the rest of the run.

Run it:   python -m packetcheck.llm                                   (connection check)
          python -m packetcheck.llm samples/RC-DEMO-7741 06_           (a real fact card)
"""

# ============================================================================
# PART 1 - Imports, the three ways, and our own error
# ============================================================================

import json
import sys
import time
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage   # LangChain's two message types
from pydantic import BaseModel, ValidationError

from .settings import GEMINI_OPENAI_URL, Settings

METHODS = ["json_schema", "function_calling", "prompt"]   # tried in this order


class ModelError(RuntimeError):
    """Our own kind of error: "talking to the AI failed", with the reasons.
    Making a class that inherits from RuntimeError is all it takes."""


# ============================================================================
# PART 2 - Small helpers
# ============================================================================

def extract_json(reply: str) -> str:
    """Cut the JSON object out of a reply. Models like to wrap it in ```json
    fences or add "Here you go:", so take everything from the first { to the last }."""
    reply = reply.strip()
    start = reply.find("{")
    end = reply.rfind("}")                  # rfind = search from the right, so the LAST }
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in model reply")
    return reply[start:end + 1]             # +1 because slicing stops just before the end index


def content_to_text(content) -> str:
    """A reply's .content is usually text, but some providers send a list of
    pieces like [{"type": "text", "text": "..."}]. Either way, return text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        pieces = []
        for piece in content:
            if isinstance(piece, dict):
                pieces.append(piece.get("text", ""))
            else:
                pieces.append(str(piece))
        return "".join(pieces)
    return str(content)


# Errors where trying another of the three ways is pointless: a wrong key is
# wrong for all three. We spot them by words in the error's type or message.
FATAL_WORDS_IN_TYPE = ["connect", "timeout", "authentication", "permission", "ratelimit"]
FATAL_WORDS_IN_MESSAGE = ["401", "403", "api key", "api-key", "connection refused", "429"]


def is_fatal(error: Exception) -> bool:
    type_name = type(error).__name__.lower()     # e.g. "authenticationerror"
    message = str(error).lower()
    for word in FATAL_WORDS_IN_TYPE:
        if word in type_name:
            return True
    for word in FATAL_WORDS_IN_MESSAGE:
        if word in message:
            return True
    return False


# ============================================================================
# PART 3 - Build the chat model for your provider
# ============================================================================
# Each provider has its own LangChain package. We import it INSIDE its branch,
# so you only need the package for the provider you actually use: at home
# langchain-anthropic, at work langchain-openai.

def build_chat_model(settings: Settings):
    """Return a LangChain chat model for settings.provider."""
    provider = settings.provider

    # Only send a temperature if .env has one (Lesson 3: None = don't send).
    extra = {}
    if settings.temperature is not None:
        extra["temperature"] = settings.temperature

    if provider == "fake":
        from .fake import FakeChat
        return FakeChat()

    if provider in ("claude", "gemini", "openai") and not settings.api_key:
        raise ModelError("API_KEY is empty in .env")

    if provider == "claude":
        from langchain_anthropic import ChatAnthropic
        options = dict(model=settings.model, api_key=settings.api_key, max_tokens=settings.max_tokens,
                       max_retries=3, timeout=300, **extra)    # **extra adds temperature if there is one
        if settings.base_url:
            options["base_url"] = settings.base_url
        return ChatAnthropic(**options)

    if provider in ("openai", "gemini"):                      # the company gateway, or Gemini
        from langchain_openai import ChatOpenAI
        options = dict(model=settings.model, api_key=settings.api_key, max_retries=3, timeout=300, **extra)
        address = settings.base_url
        if not address and provider == "gemini":
            address = GEMINI_OPENAI_URL
        if address:
            options["base_url"] = address
        if settings.auth_header:                              # gateways that want e.g. "api-key: <key>"
            options["default_headers"] = {settings.auth_header: settings.api_key}
        return ChatOpenAI(**options)

    if provider == "azure":
        from langchain_openai import AzureChatOpenAI
        if not (settings.base_url and settings.api_key and settings.api_version):
            raise ModelError("azure needs BASE_URL (endpoint), API_KEY and API_VERSION in .env")
        return AzureChatOpenAI(azure_endpoint=settings.base_url, api_key=settings.api_key,
                               api_version=settings.api_version, azure_deployment=settings.model,
                               max_retries=3, timeout=300, **extra)

    if provider == "ollama":                                  # a model on your own computer
        from langchain_ollama import ChatOllama               # needs: pip install langchain-ollama
        options = dict(model=settings.model, num_ctx=settings.num_ctx, **extra)
        if settings.base_url:
            options["base_url"] = settings.base_url
        return ChatOllama(**options)

    raise ModelError(f"Unknown PROVIDER '{provider}'. Use claude, gemini, openai, azure, ollama or fake.")


# ============================================================================
# PART 4 - Two ways of asking for a shaped answer
# ============================================================================

def ask_native(chat, schema, system: str, user: str, method: str):
    """Ways 1 and 2: LangChain's with_structured_output() tells the provider the
    shape, and hands back an object of that shape."""
    shaped_chat = chat.with_structured_output(schema, method=method)
    answer = shaped_chat.invoke([SystemMessage(content=system), HumanMessage(content=user)])
    if answer is None:
        raise ValueError("model returned no structured output")
    if isinstance(answer, schema):
        return answer
    return schema.model_validate(answer)          # some providers hand back a dict instead


def ask_with_prompt(send_text, schema, system: str, user: str):
    """Way 3: ask for JSON in plain words, then let Pydantic check it.
    send_text is a FUNCTION (ModelClient.text): functions can be passed around
    like any other value. If the reply doesn't fit, ask once more and say why."""
    request = (f"{user}\n\nRespond with ONLY one JSON object, no markdown, matching this JSON schema:\n"
               f"{json.dumps(schema.model_json_schema())}")
    last_problem = None
    for attempt in range(2):                      # range(2) = 0, 1: two tries
        reply = send_text(system, request)
        try:
            return schema.model_validate_json(extract_json(reply))
        except (ValidationError, ValueError) as problem:      # catch either kind of error
            last_problem = problem
            request += f"\n\nYour previous reply was not valid ({str(problem)[:500]}). Return corrected JSON only."
    raise ValueError(f"invalid JSON after retry: {last_problem}")


# ============================================================================
# PART 5 - The client the rest of PacketCheck uses
# ============================================================================

class ModelClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.chat = None                 # the LangChain chat model, built the first time it's needed
        self.method = ""                 # which of the three ways worked ("" = not known yet)
        self.calls = 0                   # how many AI calls this run (they cost money)
        self.last_call_time = 0.0

    def chat_model(self):
        if self.chat is None:
            self.chat = build_chat_model(self.settings)
        return self.chat

    def wait_for_rate_limit(self):
        """Count the call, and with MAX_RPM set, wait so we stay under that many per minute."""
        self.calls = self.calls + 1
        if self.settings.max_rpm > 0:
            gap = 60.0 / self.settings.max_rpm                      # seconds between calls
            wait = self.last_call_time + gap - time.monotonic()      # monotonic = a clock that never jumps
            if wait > 0:
                time.sleep(wait)
        self.last_call_time = time.monotonic()

    def text(self, system: str, user: str) -> str:
        """Plain-text answer. system = instructions, user = the request."""
        chat = self.chat_model()
        self.wait_for_rate_limit()
        reply = chat.invoke([SystemMessage(content=system), HumanMessage(content=user)])
        return content_to_text(reply.content)

    def structured(self, schema, system: str, user: str):
        """An answer shaped like `schema` (a Pydantic class), already checked."""
        chat = self.chat_model()                 # a missing key fails here, with a clear message
        if self.settings.provider == "fake":
            self.wait_for_rate_limit()
            return chat.structured(schema, system, user)

        # Which ways to try, in order.
        if self.method:                          # one already worked this run: use it, then fall back
            order = [self.method]
            if self.method != "prompt":
                order.append("prompt")
        elif self.settings.structured_mode in METHODS:
            order = [self.settings.structured_mode]   # .env picked one
        else:
            order = list(METHODS)                # list(...) makes a copy, so METHODS never changes

        problems = []
        for method in order:
            try:
                if method == "prompt":
                    answer = ask_with_prompt(self.text, schema, system, user)
                else:
                    self.wait_for_rate_limit()
                    answer = ask_native(chat, schema, system, user, method)
            except Exception as error:
                problems.append(f"  {method}: {type(error).__name__}: {str(error)[:400]}")
                if is_fatal(error):
                    break                        # a wrong key won't get better: stop trying
                continue                         # try the next way
            if not self.method:
                self.method = method             # remember what worked
            return answer
        raise ModelError("Model call failed:\n" + "\n".join(problems))

    def method_used(self) -> str:
        if self.method:
            return self.method
        if self.settings.provider == "fake":
            return "fake"
        return "not yet determined"


# ============================================================================
# PART 6 - Try it from the terminal
# ============================================================================
#   python -m packetcheck.llm                          two tiny calls: plain text, then a shape
#   python -m packetcheck.llm samples/RC-DEMO-7741 06_ the AI reads one file and fills a FactCard
# With PROVIDER=claude these cost a few cents. With PROVIDER=fake they cost nothing.

class Ping(BaseModel):          # the smallest possible shape, for the connection check
    answer: str
    number: int


# A quick test instruction. Lesson 6 writes the real one, in prompts.py.
TEST_INSTRUCTIONS = ("You read one document from a supplier submission packet and fill in a fact card. "
                     "Copy every quote character for character from the document text.")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    try:
        settings = Settings.load()
        client = ModelClient(settings)
        print(f"Talking to {settings.provider}:{settings.model}\n")

        if len(sys.argv) == 1:
            start = time.time()
            reply = client.text("You are a connection test.", "Reply with exactly: OK")
            print(f"1. plain text:  {reply.strip()[:60]!r}  ({time.time() - start:.1f}s)")
            if settings.provider == "fake":
                print("2. structured:  skipped (the fake AI only makes fact cards; try the second command)")
                sys.exit(0)
            start = time.time()
            ping = client.structured(Ping, "You are a connection test.", "Return answer='ready' and number=42.")
            print(f"2. structured:  {ping.model_dump()}  (way: {client.method_used()}, {time.time() - start:.1f}s)")
            print(f"   ping.number + 1 = {ping.number + 1}   (a real int, not text)")
            sys.exit(0)

        if len(sys.argv) != 3:
            print("Usage: python -m packetcheck.llm   or   python -m packetcheck.llm <packet folder> <file name part>")
            sys.exit(1)

        from .reader import read_packet                 # imported here: only this branch needs them
        from .schemas import FactCard
        from .verify import check_quote

        docs, skipped, duplicates = read_packet(Path(sys.argv[1]))
        doc = None
        for candidate in docs:
            if sys.argv[2].lower() in candidate.file_name.lower():
                doc = candidate
                break
        if doc is None:
            print(f"No file name contains {sys.argv[2]!r}")
            sys.exit(1)

        notes = "; ".join(doc.warnings) or "none"
        user = (f"File name: {doc.file_name}\nExtraction notes: {notes}\n\n"
                f"--- DOCUMENT TEXT ---\n{doc.as_prompt_text()}\n--- END OF DOCUMENT TEXT ---\n\n"
                "Return the fact card for this document.")
        start = time.time()
        card = client.structured(FactCard, TEST_INSTRUCTIONS, user)
        print(f"{doc.file_name}: {card.doc_type}, \"{card.title}\"  "
              f"({len(card.facts)} facts, {len(card.concerns)} concerns, way: {client.method_used()}, "
              f"{time.time() - start:.0f}s)\n")
        for item in card.facts + card.concerns:
            status, found_in = check_quote(item.quote, item.location, doc.units)
            print(f"  {status:11} {item.location:28} {item.quote[:60]!r}")
    except Exception as problem:
        # At the very top of a terminal program, catching EVERY error to print one clear line
        # is fine. Deeper inside the code, catch only the errors you expect.
        print(f"Problem: {type(problem).__name__}: {str(problem)[:300]}")
        sys.exit(1)
