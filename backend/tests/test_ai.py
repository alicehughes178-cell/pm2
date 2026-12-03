import os
from types import SimpleNamespace

import pytest

from app import ai


class FakeClient:
    """Stands in for the OpenAI client and records what it is asked."""

    def __init__(self, reply="4"):
        self.calls = []
        self.responses = SimpleNamespace(create=self.create)
        self.reply = reply

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=self.reply)


def test_ask_sends_the_prompt_to_the_configured_model():
    client = FakeClient()
    ai.ask("What is 2+2?", client=client)
    assert client.calls == [{"model": "gpt-6.2-sol", "input": "What is 2+2?"}]


def test_ask_returns_the_models_text():
    assert ai.ask("anything", client=FakeClient(reply="four")) == "four"


def test_model_name_is_gpt_6_2_sol():
    assert ai.MODEL == "gpt-6.2-sol"


def test_missing_api_key_gives_a_clear_error(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY is not set"):
        ai.get_client()


def test_blank_api_key_gives_a_clear_error(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY is not set"):
        ai.ask("hello")


def test_client_is_built_when_a_key_is_present(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    assert ai.get_client().api_key == "test-key-not-real"


@pytest.mark.skipif(not os.environ.get("OPENAI_API_KEY"), reason="OPENAI_API_KEY is not set")
def test_real_model_answers_two_plus_two():
    reply = ai.ask("What is 2+2? Reply with just the number.")
    assert "4" in reply
