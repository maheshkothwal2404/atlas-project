from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

USAGE_DATABASE = (
    Path(__file__).resolve().parents[3] / "data" / "api_usage.sqlite3"
)


class _TrackedSyncStream:
    def __init__(self, stream: Any, task_name: str, model: str) -> None:
        self._stream = stream
        self._task_name = task_name
        self._model = model
        self._usage = None
        self._recorded = False

    def __iter__(self) -> Any:
        completed = False
        try:
            for chunk in self._stream:
                usage = getattr(chunk, "usage", None)
                if usage is not None:
                    self._usage = usage
                yield chunk
            completed = True
        except Exception:
            self._record("failed")
            raise
        finally:
            if not self._recorded:
                self._record("success" if completed else "incomplete")

    def __enter__(self) -> _TrackedSyncStream:
        self._stream.__enter__()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> Any:
        if not self._recorded:
            self._record("failed" if exc_type is not None else "incomplete")
        return self._stream.__exit__(exc_type, exc, traceback)

    def _record(self, outcome: str) -> None:
        if not self._recorded:
            record_api_usage(self._task_name, self._model, self._usage, outcome=outcome)
            self._recorded = True


class _TrackedAsyncStream:
    def __init__(self, stream: Any, task_name: str, model: str) -> None:
        self._stream = stream
        self._task_name = task_name
        self._model = model
        self._usage = None
        self._recorded = False

    def __aiter__(self) -> Any:
        return self._iterate()

    async def _iterate(self) -> Any:
        completed = False
        try:
            async for chunk in self._stream:
                usage = getattr(chunk, "usage", None)
                if usage is not None:
                    self._usage = usage
                yield chunk
            completed = True
        except Exception:
            self._record("failed")
            raise
        finally:
            if not self._recorded:
                self._record("success" if completed else "incomplete")

    async def __aenter__(self) -> _TrackedAsyncStream:
        await self._stream.__aenter__()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> Any:
        if not self._recorded:
            self._record("failed" if exc_type is not None else "incomplete")
        return await self._stream.__aexit__(exc_type, exc, traceback)

    def _record(self, outcome: str) -> None:
        if not self._recorded:
            record_api_usage(self._task_name, self._model, self._usage, outcome=outcome)
            self._recorded = True


def tracked_chat_completion(
    client: Any,
    task_name: str,
    model: str,
    **parameters: Any,
) -> Any:
    try:
        response = client.chat.completions.create(model=model, **parameters)
    except Exception:
        record_api_usage(task_name, model, outcome="failed")
        raise

    if parameters.get("stream"):
        return _TrackedSyncStream(response, task_name, model)

    record_api_usage(task_name, response.model, response.usage)
    return response


async def tracked_async_chat_completion(
    client: Any,
    task_name: str,
    model: str,
    **parameters: Any,
) -> Any:
    try:
        response = await client.chat.completions.create(model=model, **parameters)
    except Exception:
        record_api_usage(task_name, model, outcome="failed")
        raise

    if parameters.get("stream"):
        return _TrackedAsyncStream(response, task_name, model)

    record_api_usage(task_name, response.model, response.usage)
    return response


class _TrackedCompletions:
    def __init__(self, client: Any, task_name: str) -> None:
        self._client = client
        self._task_name = task_name

    def create(self, *, model: str, **parameters: Any) -> Any:
        return tracked_chat_completion(
            self._client,
            self._task_name,
            model,
            **parameters,
        )


class _TrackedAsyncCompletions(_TrackedCompletions):
    async def create(self, *, model: str, **parameters: Any) -> Any:
        return await tracked_async_chat_completion(
            self._client,
            self._task_name,
            model,
            **parameters,
        )


class _Chat:
    def __init__(self, completions: Any) -> None:
        self.completions = completions


class TrackedOpenAIClient:
    def __init__(
        self,
        client: Any,
        task_name: str,
        *,
        asynchronous: bool = False,
    ) -> None:
        self._client = client
        completions_type = (
            _TrackedAsyncCompletions if asynchronous else _TrackedCompletions
        )
        self.chat = _Chat(completions_type(client, task_name))

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


def record_api_usage(
    task_name: str,
    model: str,
    usage: Any = None,
    *,
    outcome: str = "success",
    database_path: str | Path | None = None,
) -> None:
    prompt_tokens = getattr(usage, "prompt_tokens", None)
    completion_tokens = getattr(usage, "completion_tokens", None)
    total_tokens = getattr(usage, "total_tokens", None)

    if isinstance(usage, dict):
        prompt_tokens = usage.get("prompt_tokens", usage.get("input_tokens"))
        completion_tokens = usage.get(
            "completion_tokens",
            usage.get("output_tokens"),
        )
        total_tokens = usage.get("total_tokens")

    if (
        total_tokens is None
        and prompt_tokens is not None
        and completion_tokens is not None
    ):
        total_tokens = prompt_tokens + completion_tokens

    path = Path(database_path) if database_path is not None else USAGE_DATABASE
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path, timeout=10) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS api_token_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                used_at TEXT NOT NULL,
                task_name TEXT NOT NULL,
                model TEXT NOT NULL,
                input_tokens INTEGER,
                output_tokens INTEGER,
                total_tokens INTEGER,
                outcome TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO api_token_usage (
                used_at,
                task_name,
                model,
                input_tokens,
                output_tokens,
                total_tokens,
                outcome
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now(UTC).isoformat(),
                task_name,
                model,
                prompt_tokens,
                completion_tokens,
                total_tokens,
                outcome if usage is not None else f"{outcome}_usage_unavailable",
            ),
        )
