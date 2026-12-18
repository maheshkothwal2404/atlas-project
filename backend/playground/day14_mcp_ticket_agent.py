# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "mcp>=1.28,<2",
#     "openai>=1.0.0",
#     "python-dotenv>=1.0.0",
# ]
# ///
"""Streaming terminal agent backed by two local MCP servers.

From the repository root, start the Atlas ticket tracker in one terminal:

    uv run --script backend/playground/day14_mcp_ticket_agent.py serve-atlas

In another terminal, ask the agent to check status, create a ticket, list open
ones, or use the files server when requested:

    uv run --script backend/playground/day14_mcp_ticket_agent.py chat `
        "What is the status of T-1042?"
    uv run --script backend/playground/day14_mcp_ticket_agent.py chat `
        "Create a P2 ticket for the VPN dropping every 10 minutes."
    uv run --script backend/playground/day14_mcp_ticket_agent.py chat `
        "List all open tickets."
    uv run --script backend/playground/day14_mcp_ticket_agent.py chat `
        "Save the open tickets to open-tickets.json."

The chat process launches the local-files MCP server over STDIO. Atlas uses
Streamable HTTP at http://127.0.0.1:8000/mcp and persists tickets to
 data/tickets.csv. Set ATLAS_LLM_API_KEY, ATLAS_LLM_MODEL, and optionally
ATLAS_LLM_BASE_URL in backend/.env or the environment.
"""

import argparse
import asyncio
import csv
import json
import logging
import os
import re
import sys
import threading
from contextlib import AsyncExitStack
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.server.fastmcp import FastMCP
from mcp.types import TextContent
from openai import AsyncOpenAI

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(__file__).resolve()
DEFAULT_CSV = ROOT / "data" / "tickets.csv"
DEFAULT_FILES_ROOT = ROOT / "data" / "mcp_files"
DEFAULT_ATLAS_URL = "http://127.0.0.1:8000/mcp"
MODEL_DEFAULT = "gpt-4o-mini"
MAX_MODEL_TURNS = 8
MAX_OUTPUT_TOKENS = 700
CSV_FIELDS = [
    "ticket_id",
    "title",
    "description",
    "priority",
    "status",
    "created_at",
]
SEED_TICKETS = [
    {
        "ticket_id": "T-1042",
        "title": "VPN drops every 10 minutes",
        "description": "The VPN tunnel disconnects every ten minutes.",
        "priority": "P2",
        "status": "open",
        "created_at": "2026-01-15T10:00:00+00:00",
    },
    {
        "ticket_id": "T-1043",
        "title": "Printer shows offline",
        "description": "The office printer appears offline.",
        "priority": "P3",
        "status": "open",
        "created_at": "2026-01-15T11:00:00+00:00",
    },
    {
        "ticket_id": "T-1050",
        "title": "Lost MFA device",
        "description": "The user no longer has access to their MFA device.",
        "priority": "P1",
        "status": "closed",
        "created_at": "2026-01-14T09:00:00+00:00",
    },
]
LOGGER = logging.getLogger("day14_mcp_ticket_agent")
_CSV_LOCK = threading.RLock()


BASE_SYSTEM_PROMPT = (
    "You are Atlas Copilot, an IT support agent. Use the connected MCP tools "
    "for ticket facts; do not invent ticket status, IDs, or priorities. You can "
    "get ticket status, create tickets, list open tickets, and read or write "
    "local files when the user asks. Use the reusable MCP prompt only when it "
    "helps with the user's goal. Before writing a local file, make sure the "
    "user explicitly requested saving or editing a file. Keep the final answer "
    "concise and report the result of each action."
)


def ensure_ticket_csv(csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    if csv_path.exists():
        return
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(SEED_TICKETS)


def read_tickets(csv_path: Path) -> list[dict[str, str]]:
    ensure_ticket_csv(csv_path)
    with _CSV_LOCK, csv_path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_tickets(csv_path: Path, tickets: list[dict[str, str]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = csv_path.with_suffix(csv_path.suffix + ".tmp")
    with _CSV_LOCK, temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(tickets)
    temporary.replace(csv_path)


def build_atlas_server(csv_path: Path) -> FastMCP:
    server = FastMCP(
        "Atlas Ticket Tracker",
        instructions=(
            "Ticket status, creation, and open-ticket listing backed by a CSV "
            "file. Also offers a reusable ticket workflow prompt."
        ),
        json_response=True,
    )

    @server.tool(title="Get ticket status")
    def get_ticket_status(ticket_id: str) -> dict[str, str]:
        """Get a ticket's current status, priority, title, and description."""
        normalized_id = ticket_id.strip().upper()
        for ticket in read_tickets(csv_path):
            if ticket["ticket_id"].upper() == normalized_id:
                return ticket
        raise ValueError(f"Ticket {normalized_id!r} was not found.")

    @server.tool(title="Create ticket")
    def create_ticket(
        title: str,
        description: str,
        priority: str = "P3",
    ) -> dict[str, str]:
        """Create and persist a new support ticket in the CSV tracker."""
        clean_title = title.strip()
        clean_description = description.strip()
        clean_priority = priority.strip().upper()
        if not clean_title or not clean_description:
            raise ValueError("Both title and description are required.")
        if clean_priority not in {"P1", "P2", "P3"}:
            raise ValueError("priority must be P1, P2, or P3.")

        with _CSV_LOCK:
            tickets = read_tickets(csv_path)
            next_number = max(
                (
                    int(match.group(1))
                    for ticket in tickets
                    if (match := re.fullmatch(r"T-(\d+)", ticket["ticket_id"]))
                ),
                default=1000,
            ) + 1
            ticket = {
                "ticket_id": f"T-{next_number:04d}",
                "title": clean_title,
                "description": clean_description,
                "priority": clean_priority,
                "status": "open",
                "created_at": datetime.now(UTC).isoformat(),
            }
            tickets.append(ticket)
            write_tickets(csv_path, tickets)
        return ticket

    @server.tool(title="List open tickets")
    def list_open_tickets() -> list[dict[str, str]]:
        """List all tickets whose current status is open."""
        return [
            ticket
            for ticket in read_tickets(csv_path)
            if ticket["status"].strip().lower() == "open"
        ]

    @server.prompt(
        title="Ticket support workflow",
        description=(
            "Guidance for choosing tracker tools to answer ticket status, "
            "ticket creation, and open-ticket questions."
        ),
    )
    def ticket_support_workflow(goal: str) -> str:
        """Reusable ticket workflow prompt exposed through MCP."""
        return (
            "Help the user with this ticket-related goal: "
            f"{goal}\n\n"
            "Choose the smallest relevant workflow. For status questions, call "
            "get_ticket_status with the exact ID. For new issues, gather a "
            "concise title, description, and priority, then call create_ticket. "
            "For queue questions, call list_open_tickets. Never claim a write "
            "or lookup succeeded unless the tool result confirms it."
        )

    return server


def safe_local_path(root: Path, requested_path: str) -> Path:
    root = root.resolve()
    requested = Path(requested_path).expanduser()
    resolved = (requested if requested.is_absolute() else root / requested).resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError(f"Path must stay inside the files root: {root}")
    return resolved


def build_files_server(files_root: Path) -> FastMCP:
    root = files_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    server = FastMCP(
        "Atlas Local Files",
        instructions=f"Read and write UTF-8 text files under {root} only.",
        json_response=True,
    )

    @server.tool(title="Read local text file")
    def read_file(path: str) -> str:
        """Read a UTF-8 text file under the configured files root."""
        target = safe_local_path(root, path)
        if not target.is_file():
            raise ValueError(f"File does not exist: {path}")
        if target.stat().st_size > 250_000:
            raise ValueError("File is larger than the 250 KB read limit.")
        return target.read_text(encoding="utf-8")

    @server.tool(title="Write local text file")
    def write_file(path: str, content: str) -> dict[str, str]:
        """Write UTF-8 text to a file under the configured files root."""
        target = safe_local_path(root, path)
        if len(content.encode("utf-8")) > 250_000:
            raise ValueError("Content is larger than the 250 KB write limit.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"path": str(target), "status": "written"}

    return server


def server_tool_schema(server_name: str, tool: Any) -> dict[str, Any]:
    schema = dict(tool.inputSchema or {"type": "object", "properties": {}})
    schema.pop("$schema", None)
    schema.pop("title", None)
    name = f"{server_name}__{tool.name}"
    description = tool.description or (
        f"Call {tool.name} on the {server_name} MCP server."
    )
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": schema,
        },
    }


def mcp_result_as_text(result: Any) -> str:
    structured = getattr(result, "structuredContent", None)
    if structured is None:
        structured = getattr(result, "structured_content", None)
    if structured is not None:
        payload: Any = structured
    else:
        payload = [
            item.text if isinstance(item, TextContent) else str(item)
            for item in (result.content or [])
        ]
    return json.dumps(
        {"isError": bool(result.isError), "result": payload},
        ensure_ascii=False,
        default=str,
    )


def prompt_result_text(result: Any) -> str:
    lines = []
    for message in result.messages:
        content = message.content
        if isinstance(content, str):
            lines.append(content)
        elif isinstance(content, list):
            lines.extend(
                item.text for item in content if isinstance(item, TextContent)
            )
        elif isinstance(content, TextContent):
            lines.append(content.text)
        else:
            lines.append(str(content))
    return "\n".join(lines)


async def connect_servers(
    stack: AsyncExitStack,
    atlas_url: str,
    files_root: Path,
) -> dict[str, ClientSession]:
    http_read, http_write, _ = await stack.enter_async_context(
        streamable_http_client(atlas_url)
    )
    atlas_session = await stack.enter_async_context(
        ClientSession(http_read, http_write)
    )
    await atlas_session.initialize()

    stdio_parameters = StdioServerParameters(
        command=sys.executable,
        args=[str(SCRIPT), "serve-files", "--root", str(files_root.resolve())],
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )
    files_read, files_write = await stack.enter_async_context(
        stdio_client(stdio_parameters)
    )
    files_session = await stack.enter_async_context(
        ClientSession(files_read, files_write)
    )
    await files_session.initialize()
    return {"atlas": atlas_session, "files": files_session}


async def discover_model_tools(
    sessions: dict[str, ClientSession], goal: str
) -> tuple[
    list[dict[str, Any]],
    dict[str, tuple[ClientSession, str]],
    dict[str, tuple[ClientSession, str]],
]:
    model_tools: list[dict[str, Any]] = []
    tool_routes: dict[str, tuple[ClientSession, str]] = {}
    prompt_routes: dict[str, tuple[ClientSession, str]] = {}
    prompt_descriptions = []

    for server_name, session in sessions.items():
        tools = await session.list_tools()
        prompts = await session.list_prompts()
        print(
            f"[MCP] {server_name}: "
            f"{len(tools.tools)} tools, {len(prompts.prompts)} prompts"
        )
        for tool in tools.tools:
            model_tool = server_tool_schema(server_name, tool)
            model_tools.append(model_tool)
            tool_routes[model_tool["function"]["name"]] = (session, tool.name)
            print(f"[MCP tool] {server_name}::{tool.name}")
        for prompt in prompts.prompts:
            prompt_key = f"{server_name}__{prompt.name}"
            prompt_routes[prompt_key] = (session, prompt.name)
            prompt_descriptions.append(
                f"{prompt_key}: {prompt.description or prompt.title or prompt.name}"
            )
            print(f"[MCP prompt] {prompt_key}")

    if prompt_routes:
        model_tools.append(
            {
                "type": "function",
                "function": {
                    "name": "load_reusable_mcp_prompt",
                    "description": (
                        "Load a reusable prompt offered by an MCP server when its "
                        "guidance will help with the user's goal. Copilot chooses "
                        "whether to use it."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "prompt_key": {
                                "type": "string",
                                "enum": sorted(prompt_routes),
                                "description": "The namespaced MCP prompt to load.",
                            },
                            "goal": {
                                "type": "string",
                                "description": (
                                    "The user's current goal for this prompt."
                                ),
                            },
                        },
                        "required": ["prompt_key", "goal"],
                        "additionalProperties": False,
                    },
                },
            }
        )

    if prompt_descriptions:
        print("[MCP prompts discovered for Copilot selection]")
        for description in prompt_descriptions:
            print(f"  {description}")
    return model_tools, tool_routes, prompt_routes


async def stream_agent(
    client: AsyncOpenAI,
    model: str,
    goal: str,
    sessions: dict[str, ClientSession],
    model_tools: list[dict[str, Any]],
    tool_routes: dict[str, tuple[ClientSession, str]],
    prompt_routes: dict[str, tuple[ClientSession, str]],
) -> None:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": BASE_SYSTEM_PROMPT},
        {"role": "user", "content": goal},
    ]
    loaded_prompts: set[str] = set()

    for turn in range(1, MAX_MODEL_TURNS + 1):
        print(f"\n[Model turn {turn}]")
        print("Atlas: ", end="", flush=True)
        stream = await client.chat.completions.create(
            model=model,
            messages=messages,
            tools=model_tools,
            temperature=0,
            max_tokens=MAX_OUTPUT_TOKENS,
            stream=True,
            stream_options={"include_usage": True},
        )

        streamed_text = []
        tool_calls: dict[int, dict[str, Any]] = {}
        finish_reason = None
        usage = None
        async for chunk in stream:
            if chunk.usage is not None:
                usage = chunk.usage
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            if choice.finish_reason:
                finish_reason = choice.finish_reason
            delta = choice.delta
            if delta.content:
                print(delta.content, end="", flush=True)
                streamed_text.append(delta.content)
            for partial in delta.tool_calls or []:
                call = tool_calls.setdefault(
                    partial.index,
                    {
                        "id": "",
                        "type": "function",
                        "function": {"name": "", "arguments": ""},
                    },
                )
                if partial.id:
                    call["id"] = partial.id
                if partial.function and partial.function.name:
                    call["function"]["name"] += partial.function.name
                if partial.function and partial.function.arguments:
                    call["function"]["arguments"] += partial.function.arguments
        print()

        ordered_calls = [tool_calls[index] for index in sorted(tool_calls)]
        if not ordered_calls:
            if usage:
                print(
                    f"[Usage] input={usage.prompt_tokens} output="
                    f"{usage.completion_tokens} total={usage.total_tokens}"
                )
            return

        messages.append(
            {
                "role": "assistant",
                "content": "".join(streamed_text) or None,
                "tool_calls": ordered_calls,
            }
        )

        for call in ordered_calls:
            function = call["function"]
            name = function["name"]
            call_id = call["id"]
            try:
                arguments = json.loads(function["arguments"] or "{}")
                if name == "load_reusable_mcp_prompt":
                    prompt_key = arguments["prompt_key"]
                    session, prompt_name = prompt_routes[prompt_key]
                    if prompt_key in loaded_prompts:
                        observation = (
                            "That MCP prompt is already loaded for this request."
                        )
                    else:
                        prompt_result = await session.get_prompt(
                            prompt_name,
                            arguments={"goal": arguments.get("goal", goal)},
                        )
                        rendered_prompt = prompt_result_text(prompt_result)
                        loaded_prompts.add(prompt_key)
                        observation = (
                            f"Reusable MCP prompt {prompt_key}:\n{rendered_prompt}"
                        )
                        print(f"[MCP prompt loaded] {prompt_key}")
                else:
                    session, original_name = tool_routes[name]
                    print(
                        f"[MCP call] {name} "
                        f"{json.dumps(arguments, ensure_ascii=False)}"
                    )
                    result = await session.call_tool(original_name, arguments=arguments)
                    observation = mcp_result_as_text(result)
                    print(f"[MCP result] {observation}")
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
                observation = json.dumps({"error": str(error)}, ensure_ascii=False)
                print(f"[MCP error] {observation}")

            messages.append(
                {"role": "tool", "tool_call_id": call_id, "content": observation}
            )

        if usage:
            print(
                f"[Usage] input={usage.prompt_tokens} output="
                f"{usage.completion_tokens} total={usage.total_tokens}"
            )
        if finish_reason == "length":
            print("[Agent stopped] Model output reached its per-turn token limit.")
            return

    print(f"[Agent stopped] Reached the {MAX_MODEL_TURNS}-turn safety limit.")


async def run_chat(args: argparse.Namespace) -> None:
    load_dotenv(ROOT / "backend" / ".env")
    api_key = os.environ.get("ATLAS_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set ATLAS_LLM_API_KEY in backend/.env or the environment "
            "before starting chat."
        )
    model = os.environ.get("ATLAS_LLM_MODEL", MODEL_DEFAULT)
    client_options: dict[str, Any] = {"api_key": api_key}
    base_url = os.environ.get("ATLAS_LLM_BASE_URL")
    if base_url:
        client_options["base_url"] = base_url

    async with AsyncOpenAI(**client_options) as client:
        async with AsyncExitStack() as stack:
            sessions = await connect_servers(
                stack,
                args.atlas_url,
                Path(args.files_root).expanduser(),
            )
            model_tools, tool_routes, prompt_routes = await discover_model_tools(
                sessions, args.goal
            )
            print(f"\n[Goal] {args.goal}")
            print(f"[Model] {model}")
            await stream_agent(
                client,
                model,
                args.goal,
                sessions,
                model_tools,
                tool_routes,
                prompt_routes,
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    atlas = commands.add_parser(
        "serve-atlas", help="Serve the CSV-backed ticket MCP server over HTTP."
    )
    atlas.add_argument("--host", default="127.0.0.1")
    atlas.add_argument("--port", type=int, default=8000)
    atlas.add_argument("--csv", type=Path, default=DEFAULT_CSV)

    files = commands.add_parser(
        "serve-files", help="Serve the local files MCP server over STDIO."
    )
    files.add_argument("--root", type=Path, default=DEFAULT_FILES_ROOT)

    chat = commands.add_parser("chat", help="Chat with the streaming MCP agent.")
    chat.add_argument("goal", help="The user's ticket or files request.")
    chat.add_argument("--atlas-url", default=DEFAULT_ATLAS_URL)
    chat.add_argument("--files-root", type=Path, default=DEFAULT_FILES_ROOT)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.command == "serve-atlas":
        csv_path = args.csv.expanduser().resolve()
        ensure_ticket_csv(csv_path)
        server = build_atlas_server(csv_path)
        server.settings.host = args.host
        server.settings.port = args.port
        print(
            f"Atlas Ticket Tracker MCP listening at "
            f"http://{args.host}:{args.port}/mcp; CSV={csv_path}",
            file=sys.stderr,
            flush=True,
        )
        server.run(transport="streamable-http")
    elif args.command == "serve-files":
        build_files_server(args.root.expanduser()).run(transport="stdio")
    else:
        asyncio.run(run_chat(args))


if __name__ == "__main__":
    main()
