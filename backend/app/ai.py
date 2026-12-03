import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

MODEL = "gpt-6.2-sol"

# The API key lives in .env in the project root (git-ignored)
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def get_client() -> OpenAI:
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set. Add it to .env in the project root.")
    return OpenAI(timeout=60)


def ask(prompt: str, client: OpenAI | None = None) -> str:
    """Send one prompt to the model and return its text reply."""
    client = client or get_client()
    response = client.responses.create(model=MODEL, input=prompt)
    return response.output_text


if __name__ == "__main__":
    # Manual connectivity check: uv run python -m app.ai
    print(ask("What is 2+2? Reply with just the number."))
