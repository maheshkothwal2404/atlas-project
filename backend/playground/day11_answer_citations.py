"""Day 11 Try it 4: retrieve chunks, generate a cited answer, and check citations."""

import getpass
import logging
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from atlas.usage_store import tracked_chat_completion
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from numpy.typing import NDArray
from pydantic import BaseModel, Field

if __package__:
    from backend.playground.day11_store_filter import (
        DEFAULT_DB_PATH,
        MODEL_NAME,
        build_chunks,
        query_collection,
        upsert_chunks,
    )
else:
    from day11_store_filter import (
        DEFAULT_DB_PATH,
        MODEL_NAME,
        build_chunks,
        query_collection,
        upsert_chunks,
    )

LOGGER = logging.getLogger("day11_rag")
K = 4
MIN_SCORE = 0.30
DEFAULT_LLM_MODEL = "gpt-4o-mini"
TEMPLATE_DIRECTORY = Path(__file__).resolve().parent / "templates"


class Answer(BaseModel):
    text: str = Field(description="The answer with source citations such as [1].")
    found: bool = Field(description="False if the sources do not answer the question.")


NOT_FOUND = Answer(
    text="I can't find this in the knowledge base.",
    found=False,
)
CITATION_PATTERN = re.compile(r"\[(\d+)\]")


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    title: str
    text: str
    team: str
    score: float


def cited(text: str) -> set[int]:
    return {int(number) for number in CITATION_PATTERN.findall(text)}


def check(answer: Answer, hits: list[Hit]) -> Answer:
    if not answer.found:
        return NOT_FOUND

    citations = cited(answer.text)
    if not citations or not citations <= set(range(1, len(hits) + 1)):
        LOGGER.warning(
            "Rejected answer with invalid citations: citations=%s available=%d",
            sorted(citations),
            len(hits),
        )
        return NOT_FOUND
    return answer


def to_strict_json_schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title", None)
    schema["required"] = list(schema["properties"])
    schema["additionalProperties"] = False
    for property_schema in schema["properties"].values():
        property_schema.pop("title", None)
    return schema


def answer_format() -> dict[str, Any]:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "answer",
            "strict": True,
            "schema": to_strict_json_schema(Answer),
        },
    }


def render_prompt(question: str, hits: list[Hit]) -> str:
    environment = Environment(
        loader=FileSystemLoader(TEMPLATE_DIRECTORY),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )
    return environment.get_template("ask/v1.j2").render(
        question=question,
        hits=hits,
    )


def generate_answer(client: Any, model: str, prompt: str) -> Answer:
    response = tracked_chat_completion(
        client,
        "day11_rag.try_it_4",
        model=model,
        temperature=0,
        max_tokens=400,
        response_format=answer_format(),
        messages=[{"role": "user", "content": prompt}],
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("The model returned an empty structured answer.")
    return Answer.model_validate_json(content)


def retrieve(
    question: str,
    *,
    collection: Any,
    embed: Callable[[list[str]], NDArray[Any]],
    team: str | None = None,
    k: int = K,
) -> list[Hit]:
    if k < 1:
        raise ValueError("k must be positive.")

    query_vector = np.asarray(embed([question])[0], dtype=np.float32)
    norm = float(np.linalg.norm(query_vector))
    if norm == 0:
        raise ValueError("The embedding model returned a zero-length query vector.")
    query_vector /= norm
    result = query_collection(
        collection,
        query_vector,
        team=team,
        status="published",
        count=k,
    )
    hits: list[Hit] = []
    for chunk_id, text, metadata, distance in zip(
        result["ids"][0],
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0],
    ):
        hits.append(
            Hit(
                chunk_id=chunk_id,
                title=metadata["title"],
                text=text,
                team=metadata["team"],
                score=round(1 - distance, 4),
            )
        )
    return hits


def ask(
    question: str,
    *,
    collection: Any,
    embed: Callable[[list[str]], NDArray[Any]],
    generate: Callable[[str], Answer],
    team: str | None = None,
    k: int = K,
) -> tuple[Answer, list[Hit]]:
    hits = retrieve(
        question,
        collection=collection,
        embed=embed,
        team=team,
        k=k,
    )
    if not hits or hits[0].score < MIN_SCORE:
        return NOT_FOUND, []

    prompt = render_prompt(question, hits)
    return check(generate(prompt), hits), hits


def load_chroma_collection(database_path: Path) -> tuple[Any, Any]:
    import chromadb
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)
    if type(model[-1]).__name__ == "Normalize":
        model.pop(-1)

    chunks = build_chunks()
    raw_vectors = np.asarray(
        model.encode(
            [chunk.text for chunk in chunks],
            normalize_embeddings=False,
            convert_to_numpy=True,
            show_progress_bar=False,
        ),
        dtype=np.float32,
    )
    vectors = raw_vectors / np.linalg.norm(raw_vectors, axis=1, keepdims=True)

    database_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(database_path))
    collection = client.get_or_create_collection(
        "day11_try3_cosine",
        metadata={"hnsw:space": "cosine"},
    )
    if collection.metadata.get("hnsw:space") != "cosine":
        raise ValueError("The answer exercise requires a cosine Chroma collection.")
    upsert_chunks(collection, chunks, vectors)

    def embed(texts: list[str]) -> NDArray[Any]:
        return np.asarray(
            model.encode(
                texts,
                normalize_embeddings=False,
                convert_to_numpy=True,
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )

    return collection, embed


def main() -> None:
    import argparse

    from dotenv import load_dotenv
    from openai import OpenAI

    parser = argparse.ArgumentParser(
        description=(
            "Answer two knowledge-base questions with citations and refuse "
            "one off-topic question."
        )
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    model_name = os.environ.get("ATLAS_LLM_MODEL", DEFAULT_LLM_MODEL)
    api_key = os.environ.get("ATLAS_LLM_API_KEY") or getpass.getpass(
        "OpenAI API key (input hidden): "
    )
    if not api_key:
        raise SystemExit("An API key is required to generate answers.")

    client_options = {"api_key": api_key}
    base_url = os.environ.get("ATLAS_LLM_BASE_URL")
    if base_url:
        client_options["base_url"] = base_url

    collection, embed = load_chroma_collection(args.db)
    questions = (
        "How do I fix VPN drops at home?",
        "My password reset link expired. What should I do?",
        "What is the capital of Mars?",
    )
    with OpenAI(**client_options) as client:
        for question in questions:
            answer, hits = ask(
                question,
                collection=collection,
                embed=embed,
                generate=lambda prompt: generate_answer(client, model_name, prompt),
                k=K,
            )
            print(f"Q: {question}\nA: {answer.text} (found={answer.found})")
            for citation in sorted(cited(answer.text)):
                hit = hits[citation - 1]
                print(f"  [{citation}] {hit.chunk_id}: {hit.text[:120]!r}")
            print()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
