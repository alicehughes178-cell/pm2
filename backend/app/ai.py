import os
from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

MODEL = "gpt-6.2-sol"

# The API key lives in .env in the project root (git-ignored)
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

T = TypeVar("T", bound=BaseModel)


class AIConfigError(RuntimeError):
    """The AI cannot be used because it is not set up (no API key)."""


class AIOutputError(Exception):
    """The AI answered, but not with the structure that was asked for."""


def get_client() -> OpenAI:
    if not os.environ.get("OPENAI_API_KEY"):
        raise AIConfigError("OPENAI_API_KEY is not set. Add it to .env in the project root.")
    return OpenAI(timeout=60)


def ask(prompt: str, client: OpenAI | None = None) -> str:
    """Send one prompt to the model and return its text reply."""
    client = client or get_client()
    response = client.responses.create(model=MODEL, input=prompt)
    return response.output_text


def ask_structured(messages: list[dict], text_format: type[T], client: OpenAI | None = None) -> T:
    """Send a conversation to the model and return its answer as a `text_format` object."""
    client = client or get_client()
    response = client.responses.parse(model=MODEL, input=messages, text_format=text_format)
    if response.output_parsed is None:
        raise AIOutputError("The AI did not return a usable answer.")
    return response.output_parsed


if __name__ == "__main__":
    # Manual connectivity check: uv run python -m app.ai
    print(ask("What is 2+2? Reply with just the number."))
