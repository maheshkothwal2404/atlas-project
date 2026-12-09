"""Stream a help-desk answer and report first-token and total latency."""

import getpass
import os
import time
from pathlib import Path

from atlas.usage_store import tracked_chat_completion
from dotenv import load_dotenv
from openai import OpenAI

MODEL_DEFAULT = "gpt-4o-mini"
QUESTION = "In about 150 words, how should a help desk triage support tickets?"


def stream_answer(client: OpenAI, model: str, question: str) -> None:
    start = time.perf_counter()
    first_token_time: float | None = None
    usage = None

    stream = tracked_chat_completion(
        client,
        "day5_streaming_timing",
        model=model,
        messages=[{"role": "user", "content": question}],
        max_tokens=300,
        stream=True,
        stream_options={"include_usage": True},
    )
    with stream:
        for chunk in stream:
            if chunk.choices:
                delta = chunk.choices[0].delta.content
                if delta:
                    if first_token_time is None:
                        first_token_time = time.perf_counter()
                    print(delta, end="", flush=True)
            if chunk.usage is not None:
                usage = chunk.usage

    end = time.perf_counter()
    print("\n")
    if first_token_time is None:
        print("Time to first non-empty token: unavailable (no text was streamed)")
    else:
        print(f"Time to first non-empty token: {first_token_time - start:.2f} seconds")
    print(f"Total time: {end - start:.2f} seconds")
    print(f"Final chunk usage: {usage}")


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    api_key = os.environ.get("ATLAS_LLM_API_KEY") or getpass.getpass(
        "OpenAI API key (input hidden): "
    )
    if not api_key:
        raise SystemExit("An API key is required.")

    options = {"api_key": api_key}
    base_url = os.environ.get("ATLAS_LLM_BASE_URL")
    if base_url:
        options["base_url"] = base_url

    with OpenAI(**options) as client:
        stream_answer(
            client,
            os.environ.get("ATLAS_LLM_MODEL", MODEL_DEFAULT),
            QUESTION,
        )


if __name__ == "__main__":
    main()
