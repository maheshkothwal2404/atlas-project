"""Ask an OpenAI-compatible model a question and report token usage."""

import getpass
import os
from pathlib import Path

from atlas.usage_store import tracked_chat_completion
from dotenv import load_dotenv
from openai import OpenAI


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    model = os.environ.get("ATLAS_LLM_MODEL", "gpt-4o-mini")
    question = input("Enter your question: ")
    if not question.strip():
        raise SystemExit("Question cannot be empty.")

    api_key = os.environ.get("ATLAS_LLM_API_KEY") or getpass.getpass(
        "OpenAI API key (input hidden): "
    )
    if not api_key:
        raise SystemExit("An API key is required.")

    client_options = {"api_key": api_key}
    base_url = os.environ.get("ATLAS_LLM_BASE_URL")
    if base_url:
        client_options["base_url"] = base_url

    with OpenAI(**client_options) as client:
        response = tracked_chat_completion(
            client,
            "ask_and_measure_tokens",
            model=model,
            messages=[{"role": "user", "content": question}],
        )

    answer = response.choices[0].message.content or ""
    print(f"\nAnswer:\n{answer}")
    print("\nText lengths:")
    print(f"Input:  {len(question):,} characters")
    print(f"Output: {len(answer):,} characters")

    if response.usage:
        print("\nAPI-reported token usage (includes chat formatting):")
        print(f"Input tokens:  {response.usage.prompt_tokens:,}")
        print(f"Output tokens: {response.usage.completion_tokens:,}")
        print(f"Total tokens:  {response.usage.total_tokens:,}")
    else:
        print("\nAPI-reported token usage was not included in the response.")


if __name__ == "__main__":
    main()
