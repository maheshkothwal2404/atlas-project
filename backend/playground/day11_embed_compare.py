"""Day 11 Try it 1: embed ticket titles and compare their similarities."""

import argparse
import pickle
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

MODEL_NAME = "all-MiniLM-L6-v2"
TICKET_TITLES = [
    "VPN keeps disconnecting at home",
    "Remote access tunnel keeps failing",
    "Forgot my password",
    "Password reset link expired",
    "Printer prints faded pages",
    "Printer is jammed again",
    "Laptop won't turn on",
    "Need access to the Finance drive",
    "Outlook out-of-office setup",
    "Wi-Fi password for guests",
]
DEFAULT_OUTPUT_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "day11_title_embeddings.pkl"
)


def find_nearest_neighbors(
    similarities: NDArray[np.floating[Any]],
) -> tuple[NDArray[np.intp], NDArray[np.floating[Any]]]:
    if similarities.ndim != 2 or similarities.shape[0] != similarities.shape[1]:
        raise ValueError("The similarity matrix must be square.")
    if similarities.shape[0] < 2:
        raise ValueError("At least two vectors are required to find neighbors.")

    scores = similarities.copy()
    np.fill_diagonal(scores, -np.inf)
    indices = np.argmax(scores, axis=1)
    nearest_scores = scores[np.arange(scores.shape[0]), indices]
    return indices, nearest_scores


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Embed the Day 11 ticket titles and compare their similarity."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"pickle output path (default: {DEFAULT_OUTPUT_PATH})",
    )
    args = parser.parse_args()

    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)
    normalized_vectors = np.asarray(
        model.encode(
            TICKET_TITLES,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ),
        dtype=np.float32,
    )
    if type(model[-1]).__name__ == "Normalize":
        model.pop(-1)
    raw_vectors = np.asarray(
        model.encode(
            TICKET_TITLES,
            normalize_embeddings=False,
            convert_to_numpy=True,
            show_progress_bar=False,
        ),
        dtype=np.float32,
    )
    if normalized_vectors.shape != raw_vectors.shape:
        raise ValueError(
            "Normalized and unnormalized embeddings have different shapes."
        )
    if normalized_vectors.shape[0] != len(TICKET_TITLES):
        raise ValueError(
            "The embedding model returned an unexpected number of vectors."
        )

    normalized_similarities = normalized_vectors @ normalized_vectors.T
    raw_similarities = raw_vectors @ raw_vectors.T
    normalized_neighbors, normalized_scores = find_nearest_neighbors(
        normalized_similarities
    )
    raw_neighbors, raw_scores = find_nearest_neighbors(raw_similarities)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "format_version": 1,
        "model_name": MODEL_NAME,
        "titles": TICKET_TITLES,
        "normalized_embeddings": normalized_vectors,
        "raw_embeddings": raw_vectors,
        "raw_embedding_method": "model output before its Normalize layer",
    }
    with args.output.open("wb") as output_file:
        pickle.dump(payload, output_file, protocol=pickle.HIGHEST_PROTOCOL)

    print(f"Saved embeddings to {args.output}")
    print(f"Model: {MODEL_NAME} | dimensions: {normalized_vectors.shape[1]}")
    print("\nNearest neighbour for each title:")
    print(
        f"{'TITLE':34} {'COSINE NEIGHBOR':34} {'SCORE':>7} "
        f"{'RAW NEIGHBOR':34} {'SCORE':>7}"
    )
    for index, title in enumerate(TICKET_TITLES):
        print(
            f"{title[:34]:34} "
            f"{TICKET_TITLES[normalized_neighbors[index]][:34]:34} "
            f"{normalized_scores[index]:7.2f} "
            f"{TICKET_TITLES[raw_neighbors[index]][:34]:34} "
            f"{raw_scores[index]:7.2f}"
        )

    negation_vectors = np.asarray(
        model.encode(
            ["VPN works", "VPN does not work"],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ),
        dtype=np.float32,
    )
    negation_score = float(negation_vectors[0] @ negation_vectors[1])
    print(f"\nSimilarity of 'VPN works' and 'VPN does not work': {negation_score:.2f}")

    same_neighbors = normalized_neighbors == raw_neighbors
    print(
        "Same nearest neighbour with and without normalization: "
        f"{int(np.count_nonzero(same_neighbors))}/{len(TICKET_TITLES)} titles"
    )
    print("Raw embedding norms:", np.linalg.norm(raw_vectors, axis=1).round(2))


if __name__ == "__main__":
    main()
