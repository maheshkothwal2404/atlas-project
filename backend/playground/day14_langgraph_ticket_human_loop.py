# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "langchain-openai>=1.0.0",
#     "langgraph>=1.0.0",
#     "langgraph-checkpoint-sqlite>=3.0.0",
#     "python-dotenv>=1.0.0",
# ]
# ///
"""Ticket support agent with a durable LangGraph human-approval pause.

Start a thread, inspect the approval prompt, then resume it from another process:

    uv run --script backend/playground/day14_langgraph_ticket_human_loop.py start `
        --thread-id ticket-1042 --ticket-id T-1042
    uv run --script backend/playground/day14_langgraph_ticket_human_loop.py resume `
        --thread-id ticket-1042 --feedback "approve: user confirms the VPN drops"

Use --demo on both commands to exercise the SQLite checkpoint without an API key.
Checkpoints are stored in data/day14_ticket_checkpoints.sqlite3.
"""

import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

ROOT = Path(__file__).resolve().parents[2]
CHECKPOINT_DB = ROOT / "data" / "day14_ticket_checkpoints.sqlite3"
MODEL_DEFAULT = "gpt-4o-mini"
LOGGER = logging.getLogger("day14_langgraph_ticket_agent")

TICKETS: dict[str, dict[str, Any]] = {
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

ANSWER_RULES = (
    "You are Atlas, an IT support agent. Answer the user's question using the "
    "ticket record and human feedback below. Do not invent missing ticket facts. "
    "If the ticket was not found and the human did not provide enough details, "
    "say what information is missing. Clearly label facts that come only from "
    "human feedback as user-provided. Keep the answer concise."
)


class TicketState(TypedDict, total=False):
    ticket_id: str
    question: str
    ticket: dict[str, Any] | None
    lookup_note: str
    human_feedback: str
    approved: bool
    answer: str
    status: str


def lookup_ticket(state: TicketState) -> dict[str, Any]:
    ticket_id = state["ticket_id"].strip().upper()
    ticket = TICKETS.get(ticket_id)
    if ticket is None:
        return {
            "ticket": None,
            "lookup_note": f"No local ticket record was found for {ticket_id}.",
        }
    return {"ticket": {"ticket_id": ticket_id, **ticket}, "lookup_note": ""}


def approve_node(state: TicketState) -> dict[str, Any]:
    """Always ask a human to review the ticket or supply missing ticket details."""
    ticket = state.get("ticket")
    if ticket is None:
        instruction = (
            f"Ticket {state['ticket_id']} was not found in the local sample data. "
            "Provide relevant ticket details, then begin your response with "
            "'approve:' to continue or 'reject:' to stop."
        )
    else:
        instruction = (
            "Review the ticket below and provide any useful user context. Begin "
            "your response with 'approve:' to let the agent answer or 'reject:' "
            "to stop."
        )

    feedback = interrupt(
        {
            "node": "approve",
            "ticket_id": state["ticket_id"],
            "question": state.get("question", ""),
            "ticket": ticket,
            "lookup_note": state.get("lookup_note", ""),
            "instruction": instruction,
        }
    )
    if not isinstance(feedback, str) or not feedback.strip():
        feedback = "reject: no human feedback was provided"

    decision, _, notes = feedback.strip().partition(":")
    approved = decision.strip().lower() in {"approve", "approved", "yes", "y"}
    return {
        "human_feedback": notes.strip() if notes else feedback.strip(),
        "approved": approved,
        "status": "approved" if approved else "rejected",
    }


def route_after_approval(state: TicketState) -> Literal["answer", "rejected"]:
    return "answer" if state.get("approved") else "rejected"


async def answer_node(state: TicketState, model: Any) -> dict[str, str]:
    prompt = {
        "ticket_id": state["ticket_id"],
        "question": state.get("question", "What should I know about this ticket?"),
        "ticket_record": state.get("ticket"),
        "lookup_note": state.get("lookup_note", ""),
        "human_feedback": state.get("human_feedback", ""),
    }
    response = await model.ainvoke(
        [
            SystemMessage(content=ANSWER_RULES),
            HumanMessage(content=json.dumps(prompt, ensure_ascii=True)),
        ]
    )
    return {"answer": str(response.content), "status": "answered"}


def rejected_node(state: TicketState) -> dict[str, str]:
    return {
        "answer": (
            "A human reviewer rejected this response. No ticket guidance was "
            "sent to the user."
        ),
        "status": "rejected",
    }


def build_graph(model: Any, checkpointer: AsyncSqliteSaver) -> Any:
    async def answer(state: TicketState) -> dict[str, str]:
        return await answer_node(state, model)

    builder = StateGraph(TicketState)
    builder.add_node("lookup_ticket", lookup_ticket)
    builder.add_node("approve", approve_node)
    builder.add_node("answer", answer)
    builder.add_node("rejected", rejected_node)
    builder.add_edge(START, "lookup_ticket")
    builder.add_edge("lookup_ticket", "approve")
    builder.add_conditional_edges(
        "approve",
        route_after_approval,
        {"answer": "answer", "rejected": "rejected"},
    )
    builder.add_edge("answer", END)
    builder.add_edge("rejected", END)
    return builder.compile(checkpointer=checkpointer)


class DemoModel:
    """Deterministic answer model for checkpoint/resume demos without API calls."""

    async def ainvoke(self, messages: list[Any]) -> Any:
        request = json.loads(messages[-1].content)
        ticket = request.get("ticket_record")
        if ticket:
            summary = (
                f"Ticket {ticket['ticket_id']} is {ticket['status']} with priority "
                f"{ticket['priority']}: {ticket['title']}."
            )
        else:
            summary = f"No ticket record was found for {request['ticket_id']}."
        feedback = request.get("human_feedback") or "No additional human context."
        return SimpleNamespace(content=f"{summary} Reviewer context: {feedback}")


def create_model(*, demo: bool) -> Any:
    if demo:
        return DemoModel()

    load_dotenv(ROOT / "backend" / ".env")
    api_key = os.environ.get("ATLAS_LLM_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set ATLAS_LLM_API_KEY in backend/.env or the environment, "
            "or pass --demo."
        )
    options: dict[str, Any] = {
        "model": os.environ.get("ATLAS_LLM_MODEL", MODEL_DEFAULT),
        "api_key": api_key,
        "temperature": 0,
    }
    base_url = os.environ.get("ATLAS_LLM_BASE_URL")
    if base_url:
        options["base_url"] = base_url
    return ChatOpenAI(**options)


async def run_cli(args: argparse.Namespace) -> None:
    CHECKPOINT_DB.parent.mkdir(parents=True, exist_ok=True)
    model = create_model(demo=args.demo)
    config = {"configurable": {"thread_id": args.thread_id}}

    async with AsyncSqliteSaver.from_conn_string(str(CHECKPOINT_DB)) as saver:
        graph = build_graph(model, saver)

        if args.command == "start":
            previous_state = await graph.aget_state(config)
            if previous_state.values:
                raise SystemExit(
                    f"Thread {args.thread_id!r} already exists. Resume it or "
                    "use a new thread ID."
                )
            initial_state: TicketState = {
                "ticket_id": args.ticket_id,
                "question": args.question,
                "status": "started",
            }
            result = await graph.ainvoke(initial_state, config)
            pending = result.get("__interrupt__", ())
            if pending:
                for item in pending:
                    print("HUMAN INPUT REQUIRED")
                    print(json.dumps(item.value, indent=2, ensure_ascii=True))
                print(
                    "\nCheckpoint saved. Continue in a new process with the same "
                    f"thread ID: {args.thread_id}"
                )
            else:
                print("Graph finished without an interrupt.")
            return

        snapshot = await graph.aget_state(config)
        if not snapshot.values:
            raise SystemExit(
                f"No saved checkpoint for thread {args.thread_id!r}. Run start first."
            )
        if not snapshot.interrupts:
            raise SystemExit(
                f"Thread {args.thread_id!r} has no pending human approval to resume."
            )
        result = await graph.ainvoke(
            Command(resume=args.feedback),
            config,
        )

    print(f"\nStatus: {result.get('status', 'unknown')}")
    print(f"Answer: {result.get('answer', '')}")
    print(f"Thread ID: {args.thread_id}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    start = commands.add_parser(
        "start", help="Look up a ticket and pause for human review."
    )
    start.add_argument("--thread-id", required=True)
    start.add_argument("--ticket-id", required=True)
    start.add_argument(
        "--question",
        default="What is the status and recommended next step for this ticket?",
    )
    start.add_argument(
        "--demo", action="store_true", help="Use a fake model; no API call."
    )

    resume = commands.add_parser(
        "resume", help="Resume a saved thread with human feedback."
    )
    resume.add_argument("--thread-id", required=True)
    resume.add_argument("--feedback", required=True)
    resume.add_argument(
        "--demo", action="store_true", help="Use a fake model; no API call."
    )
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = build_parser().parse_args()
    asyncio.run(run_cli(args))


if __name__ == "__main__":
    main()
