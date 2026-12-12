#!/usr/bin/env python3

"""Construct geometry calibrated exclusively on preceding manuscripts."""

import json
from pathlib import Path

import numpy as np

from analyze_chronological_enrichment import (
    read,
    write,
    sha256,
    NAMES,
    SCALES,
)

BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/historical-geometry-v1"

CHRONOLOGY = (
    BASE / "results/chronological-enrichment-v1/"
    "chronological-background.json"
)

OUT = BASE / "results/preceding-geometry-v1"

OUT.mkdir(parents=True, exist_ok=True)

chronology = read(CHRONOLOGY)

initial = chronology["snapshots"][0]

assert initial["cutoff"] == "2026-08-29"

training_rows = set(
    initial["background_matrix_rows"]
)

assert len(training_rows) == 863

source_path = SOURCE / "R1-original/geometry.npz"

with np.load(source_path, allow_pickle=False) as d:

    rows = d["matrix_rows"].astype(np.int64)
    x = d["vectors"].astype(np.float64)
    original_cosine = d["cosine"].copy()
    original_distance = d["distance"].copy()

assert x.shape == (1425, 768)
assert len(set(rows)) == 1425
assert training_rows <= set(rows)

assert np.allclose(
    np.linalg.norm(x, axis=1),
    1.0,
    rtol=0,
    atol=1e-12
)

training_mask = np.isin(
    rows,
    sorted(training_rows)
)

assert training_mask.sum() == 863

training = x[training_mask]

# All fitted quantities below depend exclusively
# on the strictly preceding training population.

mean = training.mean(axis=0)

centred = x - mean
training_centred = centred[training_mask]

assert np.max(
    np.abs(training_centred.mean(axis=0))
) < 1e-12

# PCA is fitted to centred, unnormalized vectors.
# Normalization follows projection.

_, singular_values, vt = np.linalg.svd(
    training_centred,
    full_matrices=False
)

components = vt[:200].copy()

variance = (
    singular_values ** 2
    / (len(training) - 1)
)

explained_ratio = variance / variance.sum()

assert components.shape == (200, 768)

assert np.allclose(
    components @ components.T,
    np.eye(200),
    rtol=0,
    atol=1e-10
)


def normalize(v):

    norms = np.linalg.norm(
        v,
        axis=1,
        keepdims=True
    )

    assert np.isfinite(norms).all()
    assert norms.min() > 1e-12

    return v / norms


representations = {
    "R1-original": x,
    "R2-centred": normalize(centred),
    "R3-pca200": normalize(
        centred @ components.T
    ),
}

preprocessing_path = OUT / "preprocessing.npz"

np.savez_compressed(
    preprocessing_path,
    matrix_rows=rows,
    training_matrix_rows=rows[training_mask],
    global_mean=mean,
    pca_components=components,
    pca_explained_variance=variance[:200],
    pca_explained_variance_ratio=explained_ratio[:200],
)

training_positions = np.flatnonzero(training_mask)

training_triangle = np.triu_indices(
    len(training_positions),
    k=1
)

summary = {
    "experiment": "preceding-geometry-v1",
    "training_cutoff": initial["cutoff"],
    "training_population": len(training),
    "transformed_population": len(rows),
    "preprocessing_refitted_after_cutoff": False,
    "source_geometry_sha256": sha256(source_path),
    "chronology_sha256": sha256(CHRONOLOGY),
    "preprocessing_sha256": sha256(preprocessing_path),
    "pca_dimensions": 200,
    "pca_explained_variance_ratio": float(
        explained_ratio[:200].sum()
    ),
    "representations": {},
}

for name, vectors in representations.items():

    if name == "R1-original":

        cosine = original_cosine.copy()
        distance = original_distance.copy()

    else:

        cosine = np.clip(
            vectors @ vectors.T,
            -1.0,
            1.0
        )

        cosine = (cosine + cosine.T) / 2

        np.fill_diagonal(cosine, 1.0)

        distance = 1.0 - cosine

        np.fill_diagonal(distance, 0.0)

    assert np.isfinite(distance).all()
    assert distance.min() >= 0

    assert np.allclose(
        distance,
        distance.T,
        rtol=0,
        atol=1e-12
    )

    training_distance = distance[
        np.ix_(
            training_positions,
            training_positions
        )
    ]

    preceding_median = float(np.median(
        training_distance[training_triangle]
    ))

    assert preceding_median > 0

    retrospective_path = (
        SOURCE / name / "geometry.npz"
    )

    with np.load(
        retrospective_path,
        allow_pickle=False
    ) as d:

        retrospective_rows = d["matrix_rows"]
        retrospective_distance = d["distance"]

    assert np.array_equal(
        retrospective_rows,
        rows
    )

    retrospective_training_distance = (
        retrospective_distance[
            np.ix_(
                training_positions,
                training_positions
            )
        ]
    )

    retrospective_preceding_median = float(
        np.median(
            retrospective_training_distance[
                training_triangle
            ]
        )
    )

    directory = OUT / name
    directory.mkdir(exist_ok=True)

    path = directory / "geometry.npz"

    np.savez_compressed(
        path,
        matrix_rows=rows,
        vectors=vectors,
        cosine=cosine,
        distance=distance,
    )

    summary["representations"][name] = {
        "population": len(rows),
        "dimension": vectors.shape[1],
        "preceding_median": preceding_median,
        "retrospective_preceding_median": (
            retrospective_preceding_median
        ),
        "absolute_bandwidths": [
            scale * preceding_median
            for scale in SCALES
        ],
        "retrospective_geometry_preceding_bandwidths": [
            scale * retrospective_preceding_median
            for scale in SCALES
        ],
        "distance_mean_absolute_change": float(
            np.mean(
                np.abs(
                    distance - retrospective_distance
                )
            )
        ),
        "distance_max_absolute_change": float(
            np.max(
                np.abs(
                    distance - retrospective_distance
                )
            )
        ),
        "geometry_sha256": sha256(path),
        "retrospective_geometry_sha256": sha256(
            retrospective_path
        ),
    }

    print(
        f"\n{name}"
        f"\n  Population: {len(rows)}"
        f"\n  Dimension: {vectors.shape[1]}"
        f"\n  Preceding median: "
        f"{preceding_median:.10f}"
        f"\n  Retrospective geometry preceding median: "
        f"{retrospective_preceding_median:.10f}"
        f"\n  Mean distance change: "
        f"{summary['representations'][name]['distance_mean_absolute_change']:.10f}"
    )

assert (
    summary["representations"]["R1-original"][
        "distance_max_absolute_change"
    ] == 0
)

write(OUT / "summary.json", summary)

print("\n" + json.dumps(summary, indent=2))
