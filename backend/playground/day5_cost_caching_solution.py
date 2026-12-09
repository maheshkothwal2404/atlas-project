"""Try it 5: log LLM costs, demonstrate caching, and enforce a budget."""

import getpass
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from atlas.usage_store import tracked_chat_completion
from dotenv import load_dotenv
from openai import OpenAI

MODEL_DEFAULT = "gpt-4o-mini"
LOG_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "day5_try5_calls.jsonl"
)
MAX_OUTPUT_TOKENS = 60

# Example USD prices per million tokens from the Day 5 lesson; verify provider prices.
PRICES = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "gpt-4o": (2.50, 10.00),
}

TICKETS = [
    (
        "VPN drops every 10 minutes since the 2.4 update. "
        "Priya in Finance can't finish month-end close."
    ),
    (
        "Payroll system shows the wrong bank account for 40 employees after "
        "yesterday's migration. Salaries run Friday."
    ),
    "Printer on floor 3 (HP LaserJet M507) jams on every double-sided job.",
    (
        "Customer Acme Ltd was charged twice for invoice INV-2207. "
        "They want a refund today."
    ),
    (
        "Outlook crashes when opening attachments larger than 10 MB. "
        "Happens to Rahul and two others."
    ),
    "Das VPN bricht alle zehn Minuten ab, seit dem Update auf Version 2.4.",
    "New joiner Meera has no access to Jira or Confluence. Start date was Monday.",
    (
        "The checkout page returns HTTP 500 for all users in the EU region. "
        "Revenue impact is ongoing."
    ),
    "Teams calls freeze after 20 minutes on the Wi-Fi in building B.",
    "Please reset MFA for Arjun; he lost his phone.",
]


def price_for(model: str) -> tuple[float, float]:
    """Find the configured price for a model, including dated model IDs."""
    matching = [name for name in PRICES if model.startswith(name)]
    if not matching:
        raise ValueError(
            f"No example price configured for model {model!r}. "
            "Update PRICES before running this exercise."
        )
    return PRICES[max(matching, key=len)]


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = price_for(model)
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


def log_response(
    response: Any, started: float, purpose: str, log_path: Path
) -> dict[str, Any]:
    usage = response.usage
    if usage is None:
        raise RuntimeError("The API response did not include token usage.")

    entry = {
        "ts": datetime.now(UTC).isoformat(),
        "purpose": purpose,
        "model": response.model,
        "input_tokens": usage.prompt_tokens,
        "output_tokens": usage.completion_tokens,
        "cost_usd": cost_usd(
            response.model, usage.prompt_tokens, usage.completion_tokens
        ),
        "latency_ms": round((time.perf_counter() - started) * 1000),
        "ok": True,
    }
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry) + "\n")
    return entry


class BudgetExceeded(RuntimeError):
    """Raised when a call's worst-case estimate exceeds the available budget."""


class Budget:
    def __init__(self, cap_usd: float) -> None:
        self.cap_usd = cap_usd
        self.spent_usd = 0.0

    def reserve(self, model: str, input_tokens: int, max_output_tokens: int) -> None:
        worst_case = cost_usd(model, input_tokens, max_output_tokens)
        if self.spent_usd + worst_case > self.cap_usd:
            raise BudgetExceeded(
                f"Spent ${self.spent_usd:.6f} of ${self.cap_usd:.6f}; "
                f"next call could cost ${worst_case:.6f}."
            )

    def charge(self, cost: float) -> None:
        self.spent_usd += cost


class CachedCompleter:
    """Cache exact temperature-zero requests for this run; log only API calls."""

    def __init__(self, client: OpenAI, model: str, log_path: Path) -> None:
        self.client = client
        self.model = model
        self.log_path = log_path
        self.cache: dict[str, str] = {}
        self.entries: list[dict[str, Any]] = []

    def complete(
        self, messages: list[dict[str, str]], *, purpose: str
    ) -> tuple[str, bool]:
        params = {"temperature": 0, "max_tokens": MAX_OUTPUT_TOKENS}
        cache_payload = json.dumps(
            {"model": self.model, "messages": messages, **params}, sort_keys=True
        )
        key = hashlib.sha256(cache_payload.encode("utf-8")).hexdigest()
        if key in self.cache:
            return self.cache[key], False

        started = time.perf_counter()
        response = tracked_chat_completion(
            self.client,
            purpose,
            model=self.model, messages=messages, **params
        )
        entry = log_response(response, started, purpose, self.log_path)
        self.entries.append(entry)
        answer = response.choices[0].message.content or ""
        self.cache[key] = answer
        return answer, True


def report_costs(entries: list[dict[str, Any]], label: str) -> None:
    if not entries:
        print(f"{label}: 0 API calls; $0.000000 total")
        return
    costs = pd.Series([entry["cost_usd"] for entry in entries], dtype="float64")
    print(
        f"{label}: {len(costs)} API calls; "
        f"${costs.sum():.6f} total; ${costs.mean():.7f} per call"
    )


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    model = os.environ.get("ATLAS_LLM_MODEL", MODEL_DEFAULT)
    price_for(model)  # Reject unknown pricing before making any API calls.

    api_key = os.environ.get("ATLAS_LLM_API_KEY") or getpass.getpass(
        "OpenAI API key (input hidden): "
    )
    if not api_key:
        raise SystemExit("An API key is required.")

    client_options = {"api_key": api_key}
    base_url = os.environ.get("ATLAS_LLM_BASE_URL")
    if base_url:
        client_options["base_url"] = base_url

    print(
        "This exercise can make up to 20 paid model calls "
        "(10 summaries and 10 cache misses)."
    )
    print(f"JSONL cost log: {LOG_PATH}")

    with OpenAI(**client_options) as client:
        uncached_entries = []
        for ticket in TICKETS:
            started = time.perf_counter()
            response = tracked_chat_completion(
                client,
                "day5_cost_caching.try_it_5",
                model=model,
                temperature=0,
                max_tokens=MAX_OUTPUT_TOKENS,
                messages=[
                    {
                        "role": "user",
                        "content": f"One-line summary: {ticket}",
                    }
                ],
            )
            entry = log_response(response, started, "tryit5_uncached", LOG_PATH)
            uncached_entries.append(entry)

        report_costs(uncached_entries, "Ten uncached summaries")

        completer = CachedCompleter(client, model, LOG_PATH)
        for run in (1, 2):
            entries_before = len(completer.entries)
            paid_calls = 0
            for ticket in TICKETS:
                _, called_api = completer.complete(
                    [{"role": "user", "content": f"One-line summary: {ticket}"}],
                    purpose=f"tryit5_cache_run{run}",
                )
                paid_calls += called_api
            new_entries = completer.entries[entries_before:]
            report_costs(new_entries, f"Cached run {run} ({paid_calls} paid calls)")

        tiny_budget = Budget(cap_usd=0.0001)
        try:
            # The output allowance alone exceeds this tiny budget at the example price.
            tiny_budget.reserve(
                model, input_tokens=0, max_output_tokens=400
            )
        except BudgetExceeded as error:
            print(f"Budget correctly refused the next call: {error}")
        else:
            raise RuntimeError("The tiny budget should have refused the request.")

        print(f"JSONL cost log saved: {LOG_PATH}")


if __name__ == "__main__":
    main()
