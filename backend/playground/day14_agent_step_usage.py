# /// script
# requires-python = ">=3.12"
# dependencies = ["openai>=1.0.0", "python-dotenv>=1.0.0"]
# ///
"""Standalone hand-built agent loop with per-step output token accounting.

Run from the repository root with:
    uv run --script backend/playground/day14_agent_step_usage.py

The script optionally reads backend/.env, or accepts ATLAS_LLM_API_KEY,
ATLAS_LLM_BASE_URL, and ATLAS_LLM_MODEL from the environment.
"""

import argparse
import ast
import getpass
import json
import logging
import operator as op
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

MODEL_DEFAULT = "gpt-4o-mini"
MAX_OUTPUT_TOKENS = 500
MAX_MODEL_CALLS = 6
DEFAULT_GOAL = (
    "For ticket T-1042, find the fix for its VPN drops and calculate how many "
    "SLA minutes remain."
)
logger = logging.getLogger("day14_agent")
USAGE_TASK_NAME = "day14_agent_step_usage"

KB = [
    {
        "id": "vpn-ike-rekey",
        "title": "VPN drops every 10 minutes",
        "text": (
            "The IKE rekey runs every 10 minutes and can fail when a home router "
            "blocks it. Allow UDP 500 and 4500 on the home router."
        ),
    },
    {
        "id": "vpn-mtu",
        "title": "VPN slow or freezing on home Wi-Fi",
        "text": "Lower the VPN adapter MTU to 1400. If pages still freeze, try 1380.",
    },
    {
        "id": "sla-policy",
        "title": "Support SLA targets",
        "text": (
            "Resolution SLA: P1 4 hours, P2 8 hours, P3 24 hours. "
            "The clock pauses while a ticket is waiting-on-customer."
        ),
    },
]
TICKETS = {
    "T-1042": {
        "status": "open",
        "priority": "P2",
        "title": "VPN drops every 10 minutes",
        "opened_min_ago": 200,
        "sla_h": 8,
    },
    "T-1043": {
        "status": "waiting-on-customer",
        "priority": "P3",
        "title": "Printer shows offline",
        "opened_min_ago": 1500,
        "sla_h": 24,
    },
    "T-1050": {
        "status": "closed",
        "priority": "P1",
        "title": "Lost MFA device",
        "opened_min_ago": 3000,
        "sla_h": 4,
    },
}

SYSTEM = (
    "You are Atlas, an IT help-desk agent. For ticket questions, use "
    "lookup_ticket. Search support guidance with search_kb and use calculator "
    "for arithmetic. Cite KB article ids in square brackets. Answer briefly "
    "using only the tool observations. For this request, look up the ticket, "
    "search its issue in the KB, and calculate the remaining SLA minutes."
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_kb",
            "description": "Search the support knowledge base for a relevant article.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_ticket",
            "description": "Look up a support ticket by its ID, such as T-1042.",
            "parameters": {
                "type": "object",
                "properties": {"ticket_id": {"type": "string"}},
                "required": ["ticket_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate a basic arithmetic expression exactly.",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
                "additionalProperties": False,
            },
        },
    }
]


@dataclass
class StepUsage:
    model_call: int
    action: str
    output_tokens: int
    cumulative_output_tokens: int
    remaining_output_tokens: int
    finish_reason: str


@dataclass
class AgentResult:
    status: str
    answer: str
    reason: str
    model_calls: int
    output_tokens: int
    steps: list[StepUsage]
    fallback_used: bool = False


def search_kb(query: str) -> str:
    """Return the best keyword matches from the small demo knowledge base."""
    words = {word.lower() for word in query.split() if len(word) > 2}
    scored = []
    for article in KB:
        text = f"{article['title']} {article['text']}".lower()
        score = sum(word in text for word in words)
        if score:
            scored.append((score, article))
    if not scored:
        return "No matching article. Try different keywords or answer without the KB."

    scored.sort(key=lambda item: item[0], reverse=True)
    return "\n".join(
        f"[{article['id']}] {article['title']}: {article['text']}"
        for _, article in scored[:3]
    )


_OPERATIONS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
    ast.USub: op.neg,
    ast.UAdd: op.pos,
}


def safe_calculate(expression: str) -> int | float:
    """Evaluate numbers and basic arithmetic only; never execute Python code."""
    if not expression.strip() or len(expression) > 100:
        raise ValueError("Expression must contain 1 to 100 characters.")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as error:
        raise ValueError("Use numbers and +, -, *, /, %, or ** only.") from error

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATIONS:
            return _OPERATIONS[type(node.op)](evaluate(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATIONS:
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 1e6):
                raise ValueError("Exponent is too large.")
            if isinstance(node.op, (ast.Div, ast.Mod)) and right == 0:
                raise ValueError("Division by zero is not allowed.")
            result = _OPERATIONS[type(node.op)](left, right)
            if not isinstance(result, (int, float)) or abs(result) > 1e15:
                raise ValueError("Calculation result is out of range.")
            return result
        raise ValueError("Only basic arithmetic is allowed.")

    result = evaluate(tree)
    return int(result) if float(result).is_integer() else round(result, 6)


def dispatch_tool(name: str, raw_arguments: str) -> str:
    """Validate and run one of the three locally implemented tools."""
    arguments = json.loads(raw_arguments)
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")

    if name == "search_kb":
        query = arguments.get("query")
        if not isinstance(query, str) or len(query.strip()) < 3:
            raise ValueError("query must be a string with at least 3 characters.")
        return search_kb(query)

    if name == "lookup_ticket":
        ticket_id = arguments.get("ticket_id")
        if not isinstance(ticket_id, str) or not re.fullmatch(r"T-\d{3,6}", ticket_id):
            raise ValueError("ticket_id must look like T-1042.")
        ticket = TICKETS.get(ticket_id)
        if ticket is None:
            raise ValueError(f"No ticket {ticket_id}. Check the ticket ID.")
        return (
            f"{ticket_id}: {ticket['status']}, {ticket['priority']}, "
            f"\"{ticket['title']}\", opened {ticket['opened_min_ago']} minutes ago, "
            f"SLA {ticket['sla_h']} hours."
        )

    if name == "calculator":
        expression = arguments.get("expression")
        if not isinstance(expression, str):
            raise ValueError("expression must be a string.")
        return str(safe_calculate(expression))

    available = "search_kb, lookup_ticket, calculator"
    raise ValueError(f"Unknown tool {name!r}. Available tools: {available}.")


def fallback_answer(reason: str, evidence: list[str]) -> str:
    """Give an honest partial response when a run ends at a budget limit."""
    lines = [
        "I could not complete the request because the agent budget was "
        f"exceeded ({reason})."
    ]
    if evidence:
        lines.append("Verified information so far:")
        lines.extend(f"- {item}" for item in evidence)
    else:
        lines.append("No tool result was verified before the run stopped.")
    lines.append(
        "The complete answer is not verified; please retry with a higher budget."
    )
    return "\n".join(lines)


def budget_exceeded_result(
    reason: str,
    model_calls: int,
    output_tokens: int,
    steps: list[StepUsage],
    evidence: list[str],
) -> AgentResult:
    logger.warning(
        "agent_stop reason=budget_exceeded budget=%s model_calls=%d output_tokens=%d",
        reason,
        model_calls,
        output_tokens,
    )
    return AgentResult(
        "budget_exceeded",
        fallback_answer(reason, evidence),
        reason,
        model_calls,
        output_tokens,
        steps,
        fallback_used=True,
    )


def create_chat_completion(
    client: Any,
    model: str,
    *,
    track_usage: bool,
    **parameters: Any,
) -> Any:
    """Call the OpenAI SDK and persist real-call token usage in Atlas's DB."""
    if not track_usage:
        return client.chat.completions.create(model=model, **parameters)

    source_path = str(Path(__file__).resolve().parents[1] / "src")
    if source_path not in sys.path:
        sys.path.insert(0, source_path)
    from atlas.usage_store import tracked_chat_completion

    return tracked_chat_completion(
        client,
        USAGE_TASK_NAME,
        model,
        **parameters,
    )


def run_agent(
    client: Any,
    model: str,
    goal: str,
    *,
    max_output_tokens: int = MAX_OUTPUT_TOKENS,
    max_model_calls: int = MAX_MODEL_CALLS,
    track_usage: bool = True,
) -> AgentResult:
    """Manually run model -> tool -> observation, bounded by two budgets."""
    if max_output_tokens < 1 or max_model_calls < 1:
        raise ValueError("Both budgets must be at least one.")

    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": goal},
    ]
    output_tokens = 0
    steps: list[StepUsage] = []
    evidence: list[str] = []

    for model_call in range(1, max_model_calls + 1):
        remaining_tokens = max_output_tokens - output_tokens
        if remaining_tokens <= 0:
            return budget_exceeded_result(
                "max_output_tokens", model_call - 1, output_tokens, steps, evidence
            )

        response = create_chat_completion(
            client,
            model=model,
            track_usage=track_usage,
            messages=messages,
            tools=TOOLS,
            temperature=0,
            max_tokens=remaining_tokens,
        )
        choice = response.choices[0]
        usage = getattr(response, "usage", None)
        if usage is None or getattr(usage, "completion_tokens", None) is None:
            steps.append(
                StepUsage(
                    model_call,
                    "usage unavailable",
                    0,
                    output_tokens,
                    remaining_tokens,
                    choice.finish_reason or "unknown",
                )
            )
            evidence.append("The model response did not include output token usage.")
            return budget_exceeded_result(
                "output_usage_unavailable", model_call, output_tokens, steps, evidence
            )

        step_tokens = usage.completion_tokens
        output_tokens += step_tokens
        tool_calls = choice.message.tool_calls or []
        if choice.finish_reason == "length":
            action = "incomplete output"
        elif tool_calls:
            action = "tool calls: " + ", ".join(
                call.function.name for call in tool_calls
            )
        else:
            action = "final answer"
        steps.append(
            StepUsage(
                model_call,
                action,
                step_tokens,
                output_tokens,
                max(0, max_output_tokens - output_tokens),
                choice.finish_reason or "unknown",
            )
        )

        if choice.finish_reason == "length":
            if choice.message.content:
                evidence.append(f"Partial model output: {choice.message.content}")
            return budget_exceeded_result(
                "max_output_tokens", model_call, output_tokens, steps, evidence
            )

        if not tool_calls:
            answer = choice.message.content or ""
            if not answer.strip():
                return budget_exceeded_result(
                    "no_final_output", model_call, output_tokens, steps, evidence
                )
            return AgentResult(
                "completed", answer, "final", model_call, output_tokens, steps
            )

        messages.append(
            {
                "role": "assistant",
                "content": choice.message.content,
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in tool_calls
                ],
            }
        )

        for call in tool_calls:
            try:
                observation = dispatch_tool(
                    call.function.name, call.function.arguments
                )
                evidence.append(f"{call.function.name}: {observation}")
            except (TypeError, ValueError, json.JSONDecodeError) as error:
                observation = f"Tool error: {error}"

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": observation,
                }
            )

    return budget_exceeded_result(
        "max_model_calls", max_model_calls, output_tokens, steps, evidence
    )


class BudgetDemoClient:
    """Fake OpenAI-compatible client that keeps requesting KB searches."""

    def __init__(self) -> None:
        self.call_number = 0
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create_completion)
        )

    def create_completion(self, **_: Any) -> Any:
        self.call_number += 1
        demo_calls = [
            ("lookup_ticket", {"ticket_id": "T-1042"}),
            ("search_kb", {"query": "VPN drops every 10 minutes"}),
            ("calculator", {"expression": "8*60-200"}),
            ("search_kb", {"query": "vpn drops"}),
        ]
        tool_name, arguments = demo_calls[
            min(self.call_number - 1, len(demo_calls) - 1)
        ]
        tool_call = SimpleNamespace(
            id=f"demo-call-{self.call_number}",
            function=SimpleNamespace(
                name=tool_name,
                arguments=json.dumps(arguments),
            ),
        )
        message = SimpleNamespace(content=None, tool_calls=[tool_call])
        choice = SimpleNamespace(message=message, finish_reason="tool_calls")
        return SimpleNamespace(
            choices=[choice],
            usage=SimpleNamespace(completion_tokens=12),
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--goal", default=DEFAULT_GOAL)
    parser.add_argument("--max-output-tokens", type=int, default=MAX_OUTPUT_TOKENS)
    parser.add_argument("--max-model-calls", type=int, default=MAX_MODEL_CALLS)
    parser.add_argument(
        "--demo-budget-stop",
        action="store_true",
        help="Use a fake model that loops until the model-call budget stops it.",
    )
    args = parser.parse_args()

    if args.max_output_tokens < 1 or args.max_model_calls < 1:
        parser.error("budgets must be greater than zero")

    if args.demo_budget_stop:
        client = BudgetDemoClient()
        model = "offline-demo"
        max_model_calls = min(args.max_model_calls, 4)
    else:
        load_dotenv(Path(__file__).resolve().parents[1] / ".env")
        api_key = os.environ.get("ATLAS_LLM_API_KEY") or getpass.getpass(
            "OpenAI API key (input hidden): "
        )
        if not api_key:
            raise SystemExit("An API key is required.")

        client_options = {"api_key": api_key}
        base_url = os.environ.get("ATLAS_LLM_BASE_URL")
        if base_url:
            client_options["base_url"] = base_url
        client = OpenAI(**client_options)
        model = os.environ.get("ATLAS_LLM_MODEL", MODEL_DEFAULT)
        max_model_calls = args.max_model_calls

    try:
        result = run_agent(
            client,
            model,
            args.goal,
            max_output_tokens=args.max_output_tokens,
            max_model_calls=max_model_calls,
            track_usage=not args.demo_budget_stop,
        )
    finally:
        if isinstance(client, OpenAI):
            client.close()

    if result.status == "budget_exceeded":
        print(f"\nSTOP REASON: budget_exceeded ({result.reason})")
    else:
        print("\nSTOP REASON: final_answer")
    print(f"\nResponse:\n{result.answer}")
    if result.fallback_used:
        print("\nResponse type: fallback")

    print("\nPer-step output token usage:")
    print("Call | Action | This call | Cumulative | Remaining | Finish")
    for step in result.steps:
        print(
            f"{step.model_call:>4} | {step.action} | "
            f"{step.output_tokens:>9,} | "
            f"{step.cumulative_output_tokens:>10,} | "
            f"{step.remaining_output_tokens:>9,} | {step.finish_reason}"
        )
    print(
        f"\nTotal: {result.output_tokens:,}/{args.max_output_tokens:,} output tokens "
        f"across {result.model_calls}/{max_model_calls} model calls."
    )
    if not args.demo_budget_stop:
        usage_database = (
            Path(__file__).resolve().parents[2] / "data" / "api_usage.sqlite3"
        )
        print(
            f"\nToken usage saved to {usage_database} "
            "(table: api_token_usage)."
        )


if __name__ == "__main__":
    main()
