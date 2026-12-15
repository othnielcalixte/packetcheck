"""Tests for llm.py and fake.py. No key, no internet: a "stub" plays the AI.

A stub is a small stand-in object with the same methods as the real thing,
programmed to behave exactly as a test needs (refuse a way, give a bad reply)."""

import pytest
from pydantic import BaseModel

from packetcheck.llm import ModelClient, ModelError, extract_json
from packetcheck.schemas import FactCard
from packetcheck.settings import Settings


class Ping(BaseModel):
    answer: str
    number: int


def make_settings(provider="claude", api_key="test-key", structured_mode="auto") -> Settings:
    return Settings(provider=provider, model="test-model", base_url="", api_key=api_key, api_version="",
                    auth_header="", structured_mode=structured_mode, temperature=None, num_ctx=16384,
                    max_tokens=8192, chunk_chars=12000, max_rpm=0, output_dir="reviews")


class StubReply:
    def __init__(self, content):
        self.content = content


class StubShapedChat:
    def invoke(self, messages):
        return {"answer": "ready", "number": 42}        # a dict, like some providers return


class StubChat:
    """Pretends to be a LangChain chat model.
    native_ways: which of json_schema / function_calling it supports.
    replies: what it says, in order, when asked for plain text.
    error: if set, every native request fails with this message."""

    def __init__(self, native_ways=(), replies=(), error=""):
        self.native_ways = list(native_ways)
        self.replies = list(replies)
        self.error = error
        self.asked = []                                  # a log of what the client tried
        self.messages_seen = []

    def with_structured_output(self, schema, method):
        self.asked.append(method)
        if self.error:
            raise RuntimeError(self.error)
        if method not in self.native_ways:
            raise NotImplementedError(f"{method} is not supported")
        return StubShapedChat()

    def invoke(self, messages):
        self.asked.append("text")
        self.messages_seen.append(messages)
        return StubReply(self.replies.pop(0))            # pop(0) takes the first item off the list


def client_with(stub, **settings_changes) -> ModelClient:
    client = ModelClient(make_settings(**settings_changes))
    client.chat = stub                                   # use the stub instead of a real AI
    return client


def test_extract_json_cuts_the_object_out_of_a_chatty_reply():
    reply = 'Sure! Here it is:\n```json\n{"answer": "ready", "number": 42}\n```'
    assert extract_json(reply) == '{"answer": "ready", "number": 42}'


def test_extract_json_without_an_object_is_an_error():
    with pytest.raises(ValueError):
        extract_json("Sorry, I can't help with that.")


def test_the_first_way_that_works_is_used_and_remembered():
    stub = StubChat(native_ways=["function_calling"])
    client = client_with(stub)
    assert client.structured(Ping, "sys", "user").number == 42
    assert stub.asked == ["json_schema", "function_calling"]     # tried json_schema first
    assert client.method_used() == "function_calling"
    client.structured(Ping, "sys", "user")
    assert stub.asked[-1] == "function_calling"                  # the second call goes straight there
    assert client.calls == 3


def test_falls_back_to_asking_for_json_in_words():
    stub = StubChat(native_ways=[], replies=['Here you go:\n{"answer": "ready", "number": 42}'])
    client = client_with(stub)
    assert client.structured(Ping, "sys", "user") == Ping(answer="ready", number=42)
    assert client.method_used() == "prompt"


def test_a_wrong_reply_gets_one_more_try_with_the_reason():
    stub = StubChat(replies=['{"answer": "ready"}', '{"answer": "ready", "number": 42}'])
    client = client_with(stub, structured_mode="prompt")
    assert client.structured(Ping, "sys", "user").number == 42
    second_request = stub.messages_seen[1][1].content            # [1] = the HumanMessage
    assert "was not valid" in second_request
    assert "number" in second_request                            # Pydantic named the missing field


def test_a_wrong_key_stops_after_the_first_try():
    stub = StubChat(error="Error code: 401 - invalid x-api-key")
    client = client_with(stub)
    with pytest.raises(ModelError, match="401"):
        client.structured(Ping, "sys", "user")
    assert stub.asked == ["json_schema"]                         # didn't waste two more calls


def test_an_empty_key_gives_a_clear_message():
    client = ModelClient(make_settings(api_key=""))
    with pytest.raises(ModelError, match="API_KEY is empty"):
        client.structured(Ping, "sys", "user")


def test_the_fake_ai_fills_a_fact_card_with_two_planted_mistakes():
    prompt = ("File name: report.pdf\nExtraction notes: none\n\n--- DOCUMENT TEXT ---\n"
              "[page 1]\nExecuted per protocol OQ-7741-01 on 2026-09-03.\n\n"
              "[page 2]\nApproved by (Quality Assurance)\n--- END OF DOCUMENT TEXT ---\n")
    client = ModelClient(make_settings(provider="fake"))
    card = client.structured(FactCard, "sys", prompt)
    assert card.title == "report.pdf"
    quotes = [fact.quote for fact in card.facts]
    assert "Executed per protocol OQ-7741-01 on 2026-09-03." in quotes
    assert "this sentence was invented by the fake model" in quotes
    moved = card.facts[-1]                                       # the real quote put on the wrong page
    assert moved.location == "page 2"
    assert moved.quote == "Executed per protocol OQ-7741-01 on 2026-09-03."
    assert client.text("sys", "hello") == "OK (fake model)"
