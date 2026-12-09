"""Compare user-only and system-guided ticket summaries and temperatures."""

import getpass
import os
from pathlib import Path

from atlas.usage_store import tracked_chat_completion
from dotenv import load_dotenv
from openai import OpenAI

MODEL_DEFAULT = "gpt-4o-mini"
TICKET = (
    "Payroll system shows the wrong bank account for 40 employees after "
    "yesterday's migration. Salaries run Friday."
)
SYSTEM_RULES = (
    "You summarise IT support tickets. Be factual and use only the ticket details. "
    "Write one sentence of no more than 25 words. Do not give advice."
)


def sample(
    client: OpenAI,
    prompt: str,
    *,
    model: str,
    temperature: float,
    n: int = 5,
) -> list[str]:
    """Generate and print n answers using only a user message."""
    answers: list[str] = []
    for index in range(n):
        response = tracked_chat_completion(
            client,
            "day5_prompt_roles_temperature.sample",
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=80,
            temperature=temperature,
        )
        answer = response.choices[0].message.content or ""
        answers.append(answer)
        print(f"  {index + 1}. {answer}")
    return answers


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    model = os.environ.get("ATLAS_LLM_MODEL", MODEL_DEFAULT)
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
        user_only = tracked_chat_completion(
            client,
            "day5_prompt_roles_temperature.user_only",
            model=model,
            max_tokens=150,
            messages=[{"role": "user", "content": f"Summarise this ticket: {TICKET}"}],
        )
        print("USER MESSAGE ONLY")
        print(user_only.choices[0].message.content or "")

        with_system = tracked_chat_completion(
            client,
            "day5_prompt_roles_temperature.with_system",
            model=model,
            max_tokens=150,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_RULES},
                {"role": "user", "content": TICKET},
            ],
        )
        print("\nWITH SYSTEM RULES")
        print(with_system.choices[0].message.content or "")
        print(f"finish_reason: {with_system.choices[0].finish_reason}")
        print(f"usage: {with_system.usage}")

        prompt = f"Write a one-line summary of this ticket: {TICKET}"
        print("\nFIVE SAMPLES AT TEMPERATURE 0")
        sample(client, prompt, model=model, temperature=0)

        print("\nFIVE SAMPLES AT TEMPERATURE 1.0")
        sample(client, prompt, model=model, temperature=1.0)


if __name__ == "__main__":
    main()
