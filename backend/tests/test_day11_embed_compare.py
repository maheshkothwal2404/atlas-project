import numpy as np
import pytest

from backend.playground.day11_embed_compare import find_nearest_neighbors


def test_find_nearest_neighbors_ignores_diagonal() -> None:
    similarities = np.array(
        [
            [1.0, 0.8, 0.0],
            [0.8, 1.0, 0.6],
            [0.0, 0.6, 1.0],
        ]
    )

    indices, scores = find_nearest_neighbors(similarities)

    assert indices.tolist() == [1, 0, 1]
    assert scores.tolist() == [0.8, 0.8, 0.6]


@pytest.mark.parametrize(
    "similarities",
    [
        np.array([1.0, 0.5]),
        np.array([[1.0]]),
        np.array([[1.0, 0.2, 0.3], [0.2, 1.0, 0.4]]),
    ],
)
def test_find_nearest_neighbors_rejects_invalid_matrices(
    similarities: np.ndarray,
) -> None:
    with pytest.raises(ValueError):
        find_nearest_neighbors(similarities)
