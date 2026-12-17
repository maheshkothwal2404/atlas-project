"""Day 11 Try it 3: store heading chunks in Chroma and filter by team."""

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

MODEL_NAME = "all-MiniLM-L6-v2"
DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "day11_chroma"
RESULT_COUNT = 4


@dataclass(frozen=True)
class Article:
    doc_id: str
    title: str
    team: str
    status: str
    updated: int
    url: str
    sections: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    metadata: dict[str, str | int]


ARTICLES = (
    Article(
        "kb-42",
        "Fix VPN drops on home Wi-Fi",
        "network",
        "published",
        20260312,
        "https://help.acme.example/kb-42",
        (
            (
                "Symptoms",
                "The VPN client disconnects every few minutes on home Wi-Fi. "
                "Video calls freeze and file transfers restart.",
            ),
            (
                "Lower the MTU",
                "Large packets can be dropped by a home router. Open the VPN "
                "adapter settings and lower the MTU from 1500 to 1400. Save, "
                "disconnect, and reconnect. If drops continue, try 1380.",
            ),
            (
                "Still dropping?",
                "Export the VPN client log and raise a ticket for the network "
                "team. Include your router model and internet provider.",
            ),
        ),
    ),
    Article(
        "kb-05",
        "VPN disconnects every few minutes (client 1.x)",
        "network",
        "archived",
        20220310,
        "https://help.acme.example/kb-05",
        (
            (
                "Fix",
                "For the old 1.x VPN client, reinstall version 1.9 and set "
                "the MTU to 1500.",
            ),
        ),
    ),
    Article(
        "kb-08",
        "Install the Acme VPN client",
        "network",
        "published",
        20260105,
        "https://help.acme.example/kb-08",
        (
            (
                "Download and install",
                "Open Software Center, search for Acme VPN version 2.4 or "
                "later, and choose Install. Restart when prompted.",
            ),
            (
                "Sign in",
                "Open the VPN client, choose Connect, and sign in with your "
                "Acme email. Approve the MFA prompt on your phone.",
            ),
        ),
    ),
    Article(
        "kb-61",
        "Connect to office Wi-Fi",
        "network",
        "published",
        20251120,
        "https://help.acme.example/kb-61",
        (
            ("Staff network", "Join AcmeCorp Wi-Fi with your Acme email."),
            (
                "Guests",
                "Visitors join AcmeGuest using a daily code from reception. "
                "Guest access lasts eight hours.",
            ),
        ),
    ),
    Article(
        "kb-17",
        "Reset your password",
        "identity",
        "published",
        20260210,
        "https://help.acme.example/kb-17",
        (
            (
                "Self-service reset",
                "Open the password portal, choose Forgot password, enter "
                "your Acme email, approve MFA, and choose a new password.",
            ),
            (
                "If the reset link expired",
                "Reset links expire after 15 minutes. Start again in the "
                "portal and use the new link straight away.",
            ),
        ),
    ),
    Article(
        "kb-23",
        "Fix printer jams and faded prints",
        "hardware",
        "published",
        20250722,
        "https://help.acme.example/kb-23",
        (
            (
                "Paper jams",
                "Open the front door and slowly pull jammed paper in the "
                "direction of the paper path.",
            ),
            (
                "Faded prints",
                "Faded pages mean toner is low. Replace the toner from the "
                "supply cupboard.",
            ),
        ),
    ),
    Article(
        "kb-45",
        "Laptop will not power on",
        "hardware",
        "published",
        20260120,
        "https://help.acme.example/kb-45",
        (
            (
                "First checks",
                "Connect the charger and wait 15 minutes. Then hold the "
                "power button for 20 seconds to reset the power controller.",
            ),
            (
                "Still nothing",
                "Raise a hardware ticket with your asset tag. A loan laptop "
                "can be collected from the IT bar.",
            ),
        ),
    ),
    Article(
        "kb-30",
        "Set an out-of-office reply in Outlook",
        "software",
        "published",
        20251201,
        "https://help.acme.example/kb-30",
        (
            (
                "Turn it on",
                "In Outlook Settings, open Automatic replies, enable them, "
                "set start and end dates, and write your messages.",
            ),
        ),
    ),
)


def build_chunks(
    articles: tuple[Article, ...] = ARTICLES,
    *,
    size: int = 180,
    overlap: int = 30,
) -> list[Chunk]:
    if size < 1 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk size must be positive and overlap smaller than size.")

    chunks: list[Chunk] = []
    step = size - overlap
    for article in articles:
        metadata: dict[str, str | int] = {
            "doc_id": article.doc_id,
            "title": article.title,
            "team": article.team,
            "status": article.status,
            "updated": article.updated,
            "url": article.url,
        }
        for heading, body in article.sections:
            words = body.split()
            for start in range(0, max(len(words) - overlap, 1), step):
                part = words[start : start + size]
                chunks.append(
                    Chunk(
                        chunk_id=f"{article.doc_id}:{len(chunks)}",
                        text=f"{article.title} > {heading}\n{' '.join(part)}",
                        metadata=metadata,
                    )
                )
    return chunks


def upsert_chunks(collection: Any, chunks: list[Chunk], vectors: NDArray[Any]) -> None:
    if vectors.ndim != 2 or vectors.shape[0] != len(chunks):
        raise ValueError("Each chunk must have exactly one embedding vector.")
    if not chunks:
        raise ValueError("Cannot index an empty chunk list.")

    collection.upsert(
        ids=[chunk.chunk_id for chunk in chunks],
        documents=[chunk.text for chunk in chunks],
        embeddings=vectors.tolist(),
        metadatas=[chunk.metadata for chunk in chunks],
    )


def query_collection(
    collection: Any,
    vector: NDArray[Any],
    *,
    team: str | None = None,
    status: str | None = None,
    count: int = RESULT_COUNT,
) -> dict[str, Any]:
    if count < 1:
        raise ValueError("Result count must be positive.")
    options: dict[str, Any] = {
        "query_embeddings": [vector.tolist()],
        "n_results": min(count, collection.count()),
    }
    filters = []
    if team is not None:
        filters.append({"team": team})
    if status is not None:
        filters.append({"status": status})
    if len(filters) == 1:
        options["where"] = filters[0]
    elif filters:
        options["where"] = {"$and": filters}
    return collection.query(**options)


def print_results(label: str, result: dict[str, Any]) -> None:
    print(f"\n{label}")
    ids = result["ids"][0]
    documents = result["documents"][0]
    metadata = result["metadatas"][0]
    distances = result["distances"][0]
    if not ids:
        print("  No matching chunks.")
        return
    for chunk_id, text, details, distance in zip(
        ids, documents, metadata, distances
    ):
        print(
            f"  {chunk_id:<10} distance={distance:.3f} "
            f"team={details['team']:<8} "
            f"status={details['status']:<9}"
        )
        print(f"    {text[:110].replace(chr(10), ' ')}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare Chroma metrics and team-filtered retrieval."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"persistent Chroma database path (default: {DEFAULT_DB_PATH})",
    )
    args = parser.parse_args()

    import chromadb
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)
    if type(model[-1]).__name__ == "Normalize":
        model.pop(-1)

    chunks = build_chunks()
    texts = [chunk.text for chunk in chunks]
    raw_vectors = np.asarray(
        model.encode(
            texts,
            normalize_embeddings=False,
            convert_to_numpy=True,
            show_progress_bar=False,
        ),
        dtype=np.float32,
    )
    cosine_vectors = raw_vectors / np.linalg.norm(raw_vectors, axis=1, keepdims=True)

    args.db.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(args.db))
    cosine_collection = client.get_or_create_collection(
        "day11_try3_cosine",
        metadata={"hnsw:space": "cosine"},
    )
    default_collection = client.get_or_create_collection("day11_try3_default")
    upsert_chunks(cosine_collection, chunks, cosine_vectors)
    upsert_chunks(default_collection, chunks, raw_vectors)

    print(f"Stored {len(chunks)} chunks from {len(ARTICLES)} articles.")
    print(f"Chroma collections use metrics: {cosine_collection.metadata} and ")
    print(f"{default_collection.metadata or {'hnsw:space': 'l2 (default)'}}")

    metric_questions = (
        "VPN keeps dropping at home",
        "How do I reset it?",
        "Which Wi-Fi can visitors use?",
        "Printer has faded pages",
        "How do I install VPN?",
    )
    print("\nMetric comparison (normalized cosine vs default L2):")
    changed_question: str | None = None
    for question in metric_questions:
        query_vector = np.asarray(
            model.encode(
                [question],
                normalize_embeddings=False,
                convert_to_numpy=True,
                show_progress_bar=False,
            )[0],
            dtype=np.float32,
        )
        normalized_query = query_vector / np.linalg.norm(query_vector)
        cosine_result = query_collection(cosine_collection, normalized_query)
        l2_result = query_collection(default_collection, query_vector)
        cosine_ids = cosine_result["ids"][0]
        l2_ids = l2_result["ids"][0]
        print(f"\n  Question: {question}")
        cosine_distances = np.round(cosine_result["distances"][0], 3).tolist()
        l2_distances = np.round(l2_result["distances"][0], 3).tolist()
        print(f"  cosine: {list(zip(cosine_ids, cosine_distances))}")
        print(f"  L2:     {list(zip(l2_ids, l2_distances))}")
        if changed_question is None and cosine_ids != l2_ids:
            changed_question = question

    if changed_question:
        print(f"\nMetric changes the ranking for: {changed_question!r}")
    else:
        print(
            "\nThese samples keep the same top-k order across metrics; "
            "compare their distances, which use different scales."
        )

    filter_question = "How do I reset it?"
    raw_query_vector = np.asarray(
        model.encode(
            [filter_question],
            normalize_embeddings=False,
            convert_to_numpy=True,
            show_progress_bar=False,
        )[0],
        dtype=np.float32,
    )
    cosine_query_vector = raw_query_vector / np.linalg.norm(raw_query_vector)
    cosine_unfiltered = query_collection(cosine_collection, cosine_query_vector)
    cosine_hardware = query_collection(
        cosine_collection,
        cosine_query_vector,
        team="hardware",
    )
    l2_unfiltered = query_collection(default_collection, raw_query_vector)
    l2_hardware = query_collection(
        default_collection,
        raw_query_vector,
        team="hardware",
    )
    print(f"\nTeam-filter comparison for: {filter_question!r}")
    print_results("Cosine, without team filter:", cosine_unfiltered)
    print_results("Cosine, with team=hardware:", cosine_hardware)
    print_results("Default L2, without team filter:", l2_unfiltered)
    print_results("Default L2, with team=hardware:", l2_hardware)


if __name__ == "__main__":
    main()
