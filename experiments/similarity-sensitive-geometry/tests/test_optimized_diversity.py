#!/usr/bin/env python3

import sys
from pathlib import Path

import numpy as np

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts")
)

from analyze_optimized_diversity import (
    optimize,
    project_simplex
)


def check(name, z, expected=None):
    n = len(z)

    p, cert, iterations, status = optimize(
        z,
        np.linalg.eigvalsh(z)[-1],
        [np.full(n, 1 / n)]
    )

    assert np.all(p >= 0)
    assert np.isclose(p.sum(), 1)

    d = 1 / (p @ z @ p)

    if expected is not None:
        assert np.isclose(
            d, expected, rtol=1e-5
        ), (name, d, expected)

    assert (
        cert["relative_diversity_interval"] <= 1e-6
    ), (name, cert)

    print(
        name,
        "diversity=", round(d, 8),
        "iterations=", iterations,
        "status=", status
    )

    return p


assert np.allclose(
    project_simplex(np.array([-1., 2., 3.])),
    [0, 0, 1]
)

check(
    "Independent objects",
    np.eye(10),
    10
)

check(
    "Identical objects",
    np.ones((10, 10)),
    1
)

check(
    "One duplicated object",
    np.array([
        [1., 1., 0.],
        [1., 1., 0.],
        [0., 0., 1.]
    ]),
    2
)

check(
    "Equicorrelated objects",
    0.75 * np.eye(10) + 0.25 * np.ones((10, 10)),
    10 / (1 + 9 * 0.25)
)

# PSD nontransitive similarity configuration.
# The unconstrained weighting assigns a negative
# weight to the middle object.
z = np.array([
    [1., 0.7, 0.1],
    [0.7, 1., 0.7],
    [0.1, 0.7, 1.]
])

p = check(
    "Nontransitive similarity chain",
    z,
    2 / 1.1
)

assert p[1] < 1e-5

print("All tests passed.")
