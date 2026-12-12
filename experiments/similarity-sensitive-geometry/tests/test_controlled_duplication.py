#!/usr/bin/env python3

import sys
from pathlib import Path

import numpy as np

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts")
)

from analyze_similarity_geometry import diversity

from analyze_optimized_diversity import optimize

from analyze_controlled_duplication import (
    threshold_statistics,
    batch_diversity,
    lifted_statistics
)


z = np.array([
    [1., 0.7, 0.1],
    [0.7, 1., 0.7],
    [0.1, 0.7, 1.]
])

m = np.array([5, 2, 1])

indices = np.repeat(
    np.arange(len(m)), m
)

expanded = z[np.ix_(indices, indices)]

implicit_p = m / m.sum()

explicit_p = np.full(
    len(indices), 1 / len(indices)
)

implicit = diversity(z, implicit_p)
explicit = diversity(expanded, explicit_p)

batch = batch_diversity(
    z, implicit_p[:, None]
)

for q in implicit:
    assert np.isclose(
        implicit[q], explicit[q], rtol=1e-12
    )

    assert np.isclose(
        implicit[q], batch[q][0], rtol=1e-12
    )

    print(q, implicit[q], explicit[q])

for threshold in (0.5, 0.8, 0.99):
    adjacency = (
        z >= threshold
    ).astype(float)

    expanded_adjacency = adjacency[
        np.ix_(indices, indices)
    ]

    a = threshold_statistics(adjacency, m)

    b = threshold_statistics(
        expanded_adjacency,
        np.ones(len(indices))
    )

    for key in (
        "sum_inverse_neighbourhood_weights",
        "instance_ess"
    ):
        assert np.isclose(a[key], b[key])

p, cert, _, _ = optimize(
    z,
    np.linalg.eigvalsh(z)[-1],
    [np.full(len(z), 1 / len(z))]
)

p_expanded, cert_expanded, _, _ = optimize(
    expanded,
    np.linalg.eigvalsh(expanded)[-1],
    [explicit_p]
)

assert cert["relative_diversity_interval"] <= 1e-6
assert cert_expanded["relative_diversity_interval"] <= 1e-6

assert np.isclose(
    1 / (p @ z @ p),
    1 / (p_expanded @ expanded @ p_expanded),
    rtol=1e-5
)

lifted = (p / m)[indices]

assert np.isclose(lifted.sum(), 1)

assert np.isclose(
    lifted @ expanded @ lifted,
    p @ z @ p
)

stats = lifted_statistics(p, m)

assert np.isclose(
    stats["instance_ess"],
    1 / np.dot(lifted, lifted)
)

# Exact magnitude invariance under duplication.
w = np.linalg.pinv(z) @ np.ones(len(z))

w_expanded = (
    np.linalg.pinv(expanded)
    @ np.ones(len(expanded))
)

assert np.isclose(
    w.sum(), w_expanded.sum()
)

print("All duplication tests passed.")
