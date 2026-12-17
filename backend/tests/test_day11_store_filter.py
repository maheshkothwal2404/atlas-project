import numpy as np
import pytest

from backend.playground.day11_store_filter import (
    ARTICLES,
    build_chunks,
    query_collection,
    upsert_chunks,
)


def test_build_chunks_preserves_heading_and_filter_metadata() -> None:
    chunks = build_chunks()

    assert chunks
    assert len({chunk.chunk_id for chunk in chunks}) == len(chunks)
    assert {chunk.metadata["team"] for chunk in chunks} == {
        "network",
        "identity",
        "hardware",
        "software",
    }
    assert all(" > " in chunk.text for chunk in chunks)
    assert all(
        {"doc_id", "title", "team", "status", "updated", "url"}
        <= chunk.metadata.keys()
        for chunk in chunks
    )
    assert len(ARTICLES) > 3


@pytest.mark.parametrize(
    ("size", "overlap"),
    [(0, 0), (4, 4), (4, 5), (4, -1)],
)
def test_build_chunks_rejects_invalid_chunk_sizes(size: int, overlap: int) -> None:
    with pytest.raises(ValueError):
        build_chunks(size=size, overlap=overlap)


def test_upsert_and_query_apply_team_filter_before_ranking(tmp_path) -> None:
    chromadb = pytest.importorskip("chromadb")
    chunks = build_chunks()
    collection = chromadb.PersistentClient(path=str(tmp_path)).create_collection(
        "test_chunks",
        metadata={"hnsw:space": "cosine"},
    )
    vectors = np.zeros((len(chunks), 2), dtype=np.float32)
    for index, chunk in enumerate(chunks):
        vectors[index, index % 2] = 1.0

    upsert_chunks(collection, chunks, vectors)

    result = query_collection(collection, vectors[0], team="hardware", count=100)

    assert result["ids"][0]
    assert all(metadata["team"] == "hardware" for metadata in result["metadatas"][0])


def test_upsert_rejects_embedding_count_mismatch() -> None:
    chunks = build_chunks()

    with pytest.raises(ValueError):
        upsert_chunks(object(), chunks, np.zeros((1, 2), dtype=np.float32))
