import asyncio
import sqlite3
from types import SimpleNamespace

from atlas.usage_store import (
    TrackedOpenAIClient,
    record_api_usage,
    tracked_chat_completion,
)


def test_record_api_usage_stores_task_model_and_token_counts(tmp_path) -> None:
    database_path = tmp_path / "data" / "usage.sqlite3"

    record_api_usage(
        "support_answer",
        "gpt-test",
        {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
        database_path=database_path,
    )

    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            """
            SELECT task_name, model, input_tokens, output_tokens, total_tokens, outcome
            FROM api_token_usage
            """
        ).fetchone()

    assert row == ("support_answer", "gpt-test", 12, 8, 20, "success")


def test_usage_without_provider_counts_is_stored_as_unavailable(tmp_path) -> None:
    database_path = tmp_path / "usage.sqlite3"

    record_api_usage(
        "support_answer",
        "gpt-test",
        database_path=database_path,
    )

    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            """
            SELECT input_tokens, output_tokens, total_tokens, outcome
            FROM api_token_usage
            """
        ).fetchone()

    assert row == (None, None, None, "success_usage_unavailable")


def test_tracked_completion_records_provider_usage(tmp_path, monkeypatch) -> None:
    from atlas import usage_store

    database_path = tmp_path / "usage.sqlite3"

    class Response:
        model = "gpt-test"
        usage = {"prompt_tokens": 4, "completion_tokens": 3, "total_tokens": 7}

    class Completions:
        def create(self, **_parameters):
            return Response()

    class Client:
        chat = type("Chat", (), {"completions": Completions()})()

    monkeypatch.setattr(usage_store, "USAGE_DATABASE", database_path)

    client = TrackedOpenAIClient(Client(), "summarize")
    response = client.chat.completions.create(model="gpt-test")

    assert response.model == "gpt-test"
    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            "SELECT task_name, total_tokens FROM api_token_usage"
        ).fetchone()
    assert row == ("summarize", 7)


def test_tracked_stream_records_final_chunk_usage(tmp_path, monkeypatch) -> None:
    from atlas import usage_store

    database_path = tmp_path / "usage.sqlite3"
    monkeypatch.setattr(usage_store, "USAGE_DATABASE", database_path)

    class Completions:
        def create(self, **_parameters):
            return iter(
                [
                    SimpleNamespace(
                        usage={
                            "prompt_tokens": 9,
                            "completion_tokens": 6,
                            "total_tokens": 15,
                        }
                    )
                ]
            )

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=Completions())
    )

    chunks = list(
        tracked_chat_completion(client, "stream_reply", "gpt-test", stream=True)
    )

    assert len(chunks) == 1
    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            "SELECT task_name, total_tokens FROM api_token_usage"
        ).fetchone()
    assert row == ("stream_reply", 15)


def test_tracked_async_stream_records_final_chunk_usage(tmp_path, monkeypatch) -> None:
    from atlas import usage_store

    database_path = tmp_path / "usage.sqlite3"
    monkeypatch.setattr(usage_store, "USAGE_DATABASE", database_path)

    class AsyncStream:
        def __aiter__(self):
            self._chunks = iter(
                [
                    SimpleNamespace(
                        usage={
                            "prompt_tokens": 9,
                            "completion_tokens": 6,
                            "total_tokens": 15,
                        }
                    )
                ]
            )
            return self

        async def __anext__(self):
            try:
                return next(self._chunks)
            except StopIteration:
                raise StopAsyncIteration from None

    class Completions:
        async def create(self, **_parameters):
            return AsyncStream()

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=Completions())
    )

    tracked_client = TrackedOpenAIClient(
        client,
        "async_stream_reply",
        asynchronous=True,
    )

    async def consume():
        stream = await tracked_client.chat.completions.create(
            model="gpt-test",
            stream=True,
        )
        return [chunk async for chunk in stream]

    assert len(asyncio.run(consume())) == 1
    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            "SELECT task_name, total_tokens FROM api_token_usage"
        ).fetchone()
    assert row == ("async_stream_reply", 15)
