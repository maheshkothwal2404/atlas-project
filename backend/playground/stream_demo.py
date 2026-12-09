import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator
from urllib.error import URLError
from urllib.request import Request as URLRequest
from urllib.request import urlopen

from fastapi import Body, FastAPI, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("stream_demo")

WORD_DELAY_SECONDS = 0.05
ANSWER = (
    "Atlas helps support teams find accurate answers quickly. Each request "
    "streams partial results to keep interfaces responsive. If clients disconnect, "
    "servers stop generating unused output. Errors use events because response "
    "headers are already sent early for users safely and cleanly."
)
WORDS = ANSWER.split()
DOCUMENTS_API_URL = os.getenv("DOCUMENTS_API_URL", "http://127.0.0.1:8000")

app = FastAPI(title="Atlas SSE Stream Demo", version="0.1.0")


class StreamInput(BaseModel):
    query: str = Field(default="", max_length=200)


def search_documents(query: str) -> list[dict[str, str]]:
    payload = json.dumps({"query": query}).encode("utf-8")
    request = URLRequest(
        f"{DOCUMENTS_API_URL}/documents/search",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        documents = json.load(response)
    if not isinstance(documents, list):
        raise ValueError("The documents API returned an invalid response.")
    return documents


def build_search_answer(query: str, documents: list[dict[str, str]]) -> str:
    if not documents:
        return f"No saved documents matched “{query}”. Try different keywords."

    answer = [f"I found {len(documents)} matching document(s) for “{query}”."]
    for document in documents:
        answer.append(
            f"Document: {document['title']}. "
            f"Category: {document['category']}. "
            f"Summary: {document['summary']}. "
            f"Record ID: {document['id']}."
        )
    return " ".join(answer)


async def stream_answer(
    request: Request,
    fail: bool,
    query: str = "",
) -> AsyncIterator[str]:
    words = WORDS
    if query.strip():
        try:
            documents = await asyncio.to_thread(search_documents, query.strip())
            words = build_search_answer(query.strip(), documents).split()
        except (
            URLError,
            TimeoutError,
            ValueError,
            KeyError,
            json.JSONDecodeError,
        ) as error:
            logger.exception("Could not search saved documents")
            message = json.dumps(
                {"message": f"Could not search documents: {error}"}
            )
            yield f"event: error\ndata: {message}\n\n"
            return

    try:
        for index, word in enumerate(words, start=1):
            if await request.is_disconnected():
                logger.info("Client disconnected after %s words", index - 1)
                return

            yield f"event: token\ndata: {json.dumps(word)}\n\n"
            await asyncio.sleep(WORD_DELAY_SECONDS)
            if fail and index >= min(20, len(words)):
                message = json.dumps(
                    {"message": f"Demo stream failed after word {index}."}
                )
                yield f"event: error\ndata: {message}\n\n"
                return
    except asyncio.CancelledError:
        logger.info("Client disconnected; cancelling stream generation")
        raise

    yield "event: done\ndata: {}\n\n"


@app.post("/stream")
async def stream(
    request: Request,
    fail: bool = Query(default=False),
    body: StreamInput = Body(default=StreamInput()),
) -> StreamingResponse:
    return StreamingResponse(
        stream_answer(request, fail, body.query),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
