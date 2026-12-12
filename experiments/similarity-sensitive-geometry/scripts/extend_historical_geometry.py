#!/usr/bin/env python3

"""Extend the frozen geometry with recovered historical versions."""

import json
from pathlib import Path

import numpy as np

from analyze_similarity_geometry import (
    normalize,
    sha256,
    MATRIX,
    PREPROCESSING,
)

BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/similarity-geometry-v1"
HIST = BASE / "results/historical-embeddings-v1"
OUT = BASE / "results/historical-geometry-v1"

OUT.mkdir(parents=True, exist_ok=True)

SCALES = [0.01, 0.1, 10**-0.5, 1.0]

def read_json(path):
    return json.loads(path.read_text())

def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )

reconstruction = read_json(
    HIST / "reconstruction-summary.json"
)

supplementary_run = Path(
    reconstruction["supplementary_run"]
)

supplementary_matrix = (
    supplementary_run / "full/manuscript-embeddings.npz"
)

supplementary_index = (
    supplementary_run / "full/manuscript-index.json"
)

execution = reconstruction["embedding_execution"]

assert sha256(supplementary_matrix) == execution["matrix_sha256"]
assert sha256(supplementary_index) == execution["index_sha256"]

mapping = read_json(HIST / "population-mapping.json")

new_index = {
    r["manuscript_id"]: r
    for r in read_json(supplementary_index)
}

recoveries = sorted(
    [
        r for r in mapping
        if r["role"] == "historical_recovery"
    ],
    key=lambda r: r["subject"]
)

assert len(recoveries) == 11

with np.load(MATRIX, allow_pickle=False) as data:
    original = data["normalized_mean"].astype(np.float64)

with np.load(
    supplementary_matrix,
    allow_pickle=False
) as data:
    supplementary = data["normalized_mean"].astype(np.float64)

with np.load(
    PREPROCESSING,
    allow_pickle=False
) as data:

    rows = data["matrix_rows"].copy()
    global_mean = data["global_mean"].copy()
    pca_mean = data["pca_mean"].copy()
    components = data["pca_components"].copy()

assert original.shape == (1419, 768)
assert supplementary.shape == (14, 768)
assert rows.shape == (1414,)
assert components.shape == (200, 768)

recovered_rows = np.array([
    new_index[r["supplementary_id"]]["matrix_row"]
    for r in recoveries
])

assert len(np.unique(recovered_rows)) == 11

recovered = supplementary[recovered_rows]

selected = original[rows]

centred = selected - global_mean

raw_error = np.linalg.norm(
    selected.mean(axis=0) - pca_mean
)

centred_error = np.linalg.norm(
    centred.mean(axis=0) - pca_mean
)

assert min(raw_error, centred_error) <= 1e-5

if raw_error <= centred_error:

    convention = "raw-selected-vectors"

    def project(x):
        return normalize(
            (x - pca_mean) @ components.T
        )

else:

    convention = "globally-centred-vectors"

    def project(x):
        return normalize(
            (x - global_mean - pca_mean) @ components.T
        )

source_summary = read_json(SOURCE / "summary.json")

assert convention == source_summary["pca_convention"]

for path, expected in source_summary["inputs"].items():
    assert sha256(Path(path)) == expected, path

# Matrix-row identifiers are distinct from positions
# within the analytical geometry.

new_rows = np.arange(
    len(original),
    len(original) + len(recovered),
    dtype=rows.dtype
)

extended_rows = np.concatenate([rows, new_rows])

assert len(extended_rows) == 1425
assert len(np.unique(extended_rows)) == 1425

for entry, row in zip(recoveries, new_rows):

    entry["extended_matrix_row"] = int(row)

    entry["historical_version"] = "2026-08-29"

    entry["source_tokens"] = new_index[
        entry["supplementary_id"]
    ]["source_tokens"]

write_json(
    OUT / "recovered-row-mapping.json",
    recoveries
)

transforms = {
    "R1-original": normalize,
    "R2-centred": lambda x: normalize(x - global_mean),
    "R3-pca200": project,
}

summary = {
    "experiment": "historical-geometry-v1",
    "original_population": len(rows),
    "recovered_population": len(recovered),
    "extended_population": len(extended_rows),
    "pca_convention": convention,
    "preprocessing_refitted": False,
    "bandwidth_policy": "frozen_original_pairwise_median",
    "inputs": {
        str(MATRIX): sha256(MATRIX),
        str(PREPROCESSING): sha256(PREPROCESSING),
        str(supplementary_matrix): sha256(supplementary_matrix),
        str(supplementary_index): sha256(supplementary_index),
        str(HIST / "population-mapping.json"): sha256(
            HIST / "population-mapping.json"
        ),
    },
    "representations": {},
}

for name, transform in transforms.items():

    print(f"\n{name}")

    source_path = SOURCE / name / "geometry.npz"

    with np.load(
        source_path,
        allow_pickle=False
    ) as data:

        old_rows = data["matrix_rows"].copy()
        old_vectors = data["vectors"].copy()
        old_cosine = data["cosine"].copy()
        old_distance = data["distance"].copy()

    assert np.array_equal(old_rows, rows)

    reconstructed = transform(selected)

    reconstruction_error = float(
        np.max(np.abs(reconstructed - old_vectors))
    )

    assert reconstruction_error <= 1e-10

    # Preserve the original coordinates exactly.

    added = transform(recovered)

    vectors = np.concatenate(
        [old_vectors, added],
        axis=0
    )

    assert np.array_equal(
        vectors[:len(rows)],
        old_vectors
    )

    cosine = np.clip(
        vectors @ vectors.T,
        -1.0, 1.0
    )

    cosine = (cosine + cosine.T) / 2

    np.fill_diagonal(cosine, 1.0)

    distance = np.maximum(0.0, 1.0 - cosine)

    np.fill_diagonal(distance, 0.0)

    n = len(rows)

    cosine_error = float(np.max(
        np.abs(cosine[:n, :n] - old_cosine)
    ))

    distance_error = float(np.max(
        np.abs(distance[:n, :n] - old_distance)
    ))

    assert cosine_error <= 1e-10
    assert distance_error <= 1e-10

    # Retain the original block bitwise.
    # Differences before restoration must be numerical only.

    cosine[:n, :n] = old_cosine
    distance[:n, :n] = old_distance

    assert np.array_equal(
        distance[:n, :n],
        old_distance
    )

    median = float(np.median(
        old_distance[np.triu_indices(n, k=1)]
    ))

    extended_median = float(np.median(
        distance[np.triu_indices(len(vectors), k=1)]
    ))

    neighbour_cosine = cosine.copy()

    np.fill_diagonal(neighbour_cosine, -np.inf)

    nearest_index = neighbour_cosine.argmax(axis=1)

    destination = OUT / name

    destination.mkdir(exist_ok=True)

    geometry_path = destination / "geometry.npz"

    np.savez_compressed(
        geometry_path,
        matrix_rows=extended_rows,
        vectors=vectors,
        cosine=cosine,
        distance=distance,
        nearest_index=nearest_index,
        nearest_matrix_row=extended_rows[nearest_index],
        nearest_similarity=neighbour_cosine.max(axis=1)
    )

    row_positions = {
        int(row): i
        for i, row in enumerate(extended_rows)
    }

    revision_distances = []

    for entry in recoveries:

        i = row_positions[
            entry["extended_matrix_row"]
        ]

        j = row_positions[
            entry["original_matrix_row"]
        ]

        d = float(distance[i, j])

        revision_distances.append({
            "subject": entry["subject"],
            "historical_matrix_row":
                entry["extended_matrix_row"],
            "developed_matrix_row":
                entry["original_matrix_row"],
            "cosine_distance": d,
            "relative_distance": d / median,
            "kernel_similarities": {
                str(scale): float(
                    np.exp(-d / (scale * median))
                )
                for scale in SCALES
            }
        })

    result = {
        "population": len(vectors),
        "dimension": vectors.shape[1],
        "coordinate_reconstruction_max_error":
            reconstruction_error,
        "cosine_block_max_error_before_restoration":
            cosine_error,
        "distance_block_max_error_before_restoration":
            distance_error,
        "original_coordinate_block_bitwise_preserved": True,
        "original_distance_block_bitwise_preserved": True,
        "original_pairwise_median": median,
        "extended_pairwise_median": extended_median,
        "absolute_bandwidths": {
            str(scale): scale * median
            for scale in SCALES
        },
        "source_geometry_sha256": sha256(source_path),
        "extended_geometry_sha256": sha256(geometry_path),
        "revision_distances": revision_distances,
    }

    summary["representations"][name] = result

    write_json(
        destination / "summary.json",
        result
    )

    print(f"  Population: {len(vectors)}")
    print(f"  Dimensions: {vectors.shape[1]}")
    print(f"  Coordinate error: {reconstruction_error:.3e}")
    print(f"  Distance error: {distance_error:.3e}")
    print(f"  Original median: {median:.9f}")
    print(f"  Extended median: {extended_median:.9f}")

    print("\n  Historical revision displacements:")

    for r in revision_distances:

        print(
            f"  {r['subject']:32s}"
            f" d={r['cosine_distance']:.9f}"
            f" relative={r['relative_distance']:.9f}"
        )

write_json(OUT / "summary.json", summary)

print(f"\nPCA convention: {convention}")
print("All original coordinate and distance blocks preserved.")
print(f"Output: {OUT}")
