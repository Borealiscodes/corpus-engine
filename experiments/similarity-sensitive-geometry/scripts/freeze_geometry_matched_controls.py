#!/usr/bin/env python3

"""Construct jointly length- and geometry-matched controls."""

import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

BASE = Path("experiments/similarity-sensitive-geometry")
RESULTS = BASE / "results"
OUT = RESULTS / "matched-population-controls-v1"

CHRONOLOGY = (
    RESULTS / "chronological-enrichment-v1"
    / "chronological-background.json"
)

MEMBERSHIP = (
    RESULTS / "complete-historical-enrichment-v1"
    / "membership-manifest.json"
)

CONTROLS = OUT / "control-populations.json"
REFERENCE = OUT / "cardinality-matched-geometry.json"

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

SEED = 271
DRAWS = 30
STEPS = 10000
CALIPER = 3.0
REUSE_WEIGHT = 1.0

rng = np.random.default_rng(SEED)
started = time.perf_counter()

def read(path):
    return json.loads(path.read_text())

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

chronology = read(CHRONOLOGY)
membership = read(MEMBERSHIP)
controls = read(CONTROLS)
reference = read(REFERENCE)

preceding = set(
    chronology["snapshots"][0]["background_matrix_rows"]
)

originals = sorted(
    membership["originals"],
    key=lambda r: r["matrix_row"]
)

background = sorted(
    [
        r for r in chronology["background"]
        if r["matrix_row"] in preceding
    ],
    key=lambda r: r["matrix_row"]
)

a_rows = np.array([
    r["matrix_row"] for r in originals
], dtype=int)

b_rows = np.array([
    r["matrix_row"] for r in background
], dtype=int)

a = np.array([
    r["source_tokens"] for r in originals
], dtype=float)

b = np.array([
    r["source_tokens"] for r in background
], dtype=float)

assert len(a) == 60
assert len(b) == 863
assert np.all(a > 0)
assert np.all(b > 0)
assert not set(a_rows) & set(b_rows)

log_a = np.sort(np.log(a))
log_b = np.log(b)
log_caliper = np.log(CALIPER)

cost = np.abs(
    np.log(a[:, None]) - log_b[None, :]
)

allowed = cost <= log_caliper

pool = np.flatnonzero(
    allowed.any(axis=0)
)

positions = {
    int(row): i
    for i, row in enumerate(b_rows)
}

triangle = np.triu_indices(60, k=1)

def profile(d):

    pairs = d[triangle]

    nearest = d.copy()
    np.fill_diagonal(nearest, np.inf)

    return np.array([
        pairs.mean(),
        pairs.std(),
        np.median(nearest.min(axis=1)),
    ])

matrices = []
targets = []
scales = []
geometry_hashes = {}

print("=== Preceding-calibrated reference profiles ===")

for name in NAMES:

    path = (
        RESULTS / "preceding-geometry-v1"
        / name / "geometry.npz"
    )

    with np.load(path, allow_pickle=False) as d:

        rows = d["matrix_rows"]
        distance = d["distance"]

    ix = {
        int(row): i
        for i, row in enumerate(rows)
    }

    ai = [ix[int(row)] for row in a_rows]
    bi = [ix[int(row)] for row in b_rows]

    target = profile(
        distance[np.ix_(ai, ai)]
    )

    matrix = distance[np.ix_(bi, bi)]

    profiles = []

    for draw in reference["control_rows"]:

        j = [
            positions[int(row)]
            for row in draw
        ]

        profiles.append(
            profile(matrix[np.ix_(j, j)])
        )

    profiles = np.asarray(profiles)

    scale = np.maximum(
        profiles.std(axis=0),
        1e-12
    )

    matrices.append(matrix)
    targets.append(target)
    scales.append(scale)

    geometry_hashes[name] = sha256(path)

    print(name)
    print("  Target:", target)
    print("  Reference median:",
          np.median(profiles, axis=0))
    print("  Reference SD:", scale)

targets = np.asarray(targets)
scales = np.asarray(scales)

frequency = np.zeros(len(b), dtype=int)

def length_errors(selected):

    return np.abs(
        np.sort(log_b[selected]) - log_a
    )

def feasible(selected):

    return (
        length_errors(selected).max()
        <= log_caliper + 1e-12
    )

def evaluate(selected, previous_count):

    errors = length_errors(selected)

    if errors.max() > log_caliper + 1e-12:
        return np.inf, None

    profiles = np.array([
        profile(m[np.ix_(selected, selected)])
        for m in matrices
    ])

    residuals = (
        (profiles - targets) / scales
    )

    geometry_loss = float(
        np.mean(residuals ** 2)
    )

    length_loss = float(
        np.mean(
            (errors / log_caliper) ** 2
        )
    )

    reuse_loss = float(
        np.mean(
            frequency[selected]
            / max(1, previous_count)
        )
    )

    total = (
        geometry_loss
        + length_loss
        + REUSE_WEIGHT * reuse_loss
    )

    return total, {
        "geometry_loss": geometry_loss,
        "length_loss": length_loss,
        "reuse_loss": reuse_loss,
        "profiles": profiles.tolist(),
        "standardized_residuals": residuals.tolist(),
        "maximum_length_factor": float(
            np.exp(errors.max())
        ),
        "mean_log_length_error": float(
            errors.mean()
        ),
    }

families = []
seen = set()

print("\n=== Joint subset optimization ===")

for draw in range(DRAWS):

    # Strong randomization for the initial feasible assignment.
    # Length remains a hard constraint.

    randomized = np.where(
        allowed,
        rng.gumbel(
            loc=0,
            scale=1,
            size=cost.shape
        ),
        np.inf
    )

    ii, jj = linear_sum_assignment(randomized)

    selected = np.sort(jj)

    assert len(selected) == 60
    assert feasible(selected)

    current, detail = evaluate(selected, draw)

    initial_loss = current

    best = selected.copy()
    best_loss = current
    best_detail = detail

    selected_set = set(selected.tolist())

    accepted = 0
    feasible_proposals = 0

    for step in range(STEPS):

        fraction = step / max(1, STEPS - 1)

        temperature = (
            0.5 * (0.002 / 0.5) ** fraction
        )

        remove = int(rng.integers(60))
        insert = int(rng.choice(pool))

        if insert in selected_set:
            continue

        proposal = selected.copy()
        proposal[remove] = insert

        if not feasible(proposal):
            continue

        feasible_proposals += 1

        value, info = evaluate(proposal, draw)

        delta = value - current

        if (
            delta <= 0
            or rng.random() < np.exp(
                -delta / temperature
            )
        ):

            selected_set.remove(
                int(selected[remove])
            )

            selected_set.add(insert)

            selected = proposal
            current = value
            accepted += 1

            key = tuple(sorted(selected.tolist()))

            if (
                current < best_loss
                and key not in seen
            ):

                best = selected.copy()
                best_loss = current
                best_detail = info

    key = tuple(sorted(best.tolist()))

    if key in seen:
        raise RuntimeError(
            "Duplicate optimized family; "
            "increase search budget or reuse penalty."
        )

    seen.add(key)

    assert len(key) == 60
    assert feasible(best)

    record = {
        "family_id": f"geometry_length-{draw:03d}",
        "condition": "geometry_length",
        "matrix_rows": sorted(
            b_rows[best].tolist()
        ),
        "population": 60,
        "source_tokens": int(b[best].sum()),
        "token_ratio": float(
            b[best].sum() / a.sum()
        ),
        "caliper": CALIPER,
        "initial_loss": float(initial_loss),
        "final_loss": float(best_loss),
        "accepted_exchanges": accepted,
        "feasible_proposals": feasible_proposals,
        **best_detail,
    }

    families.append(record)
    frequency[best] += 1

    print(
        f"{draw + 1:02d}/{DRAWS} "
        f"geometry={record['geometry_loss']:.6f} "
        f"length={record['length_loss']:.6f} "
        f"tokens={record['token_ratio']:.4f} "
        f"accepted={accepted}"
    )

    # Checkpoint after every completed family.

    checkpoint = {
        "completed": len(families),
        "families": families,
    }

    (OUT / "geometry-matching-checkpoint.json").write_text(
        json.dumps(
            checkpoint,
            indent=2,
            allow_nan=False
        ) + "\n"
    )

sets = [
    set(r["matrix_rows"])
    for r in families
]

overlaps = np.array([
    len(sets[i] & sets[j])
    for i in range(len(sets))
    for j in range(i)
], dtype=float)

summary = {
    "families": len(families),
    "candidate_pool": len(pool),
    "unique_manuscripts": int(
        np.count_nonzero(frequency)
    ),
    "effective_participating_pool": float(
        frequency.sum() ** 2
        / np.sum(frequency ** 2)
    ),
    "mean_pairwise_overlap": float(
        overlaps.mean()
    ),
    "minimum_pairwise_overlap": int(
        overlaps.min()
    ),
    "maximum_pairwise_overlap": int(
        overlaps.max()
    ),
    "mean_jaccard": float(
        np.mean(overlaps / (120 - overlaps))
    ),
    "mean_token_ratio": float(
        np.mean([
            r["token_ratio"] for r in families
        ])
    ),
    "mean_geometry_loss": float(
        np.mean([
            r["geometry_loss"] for r in families
        ])
    ),
    "minimum_geometry_loss": float(
        min(r["geometry_loss"] for r in families)
    ),
    "maximum_geometry_loss": float(
        max(r["geometry_loss"] for r in families)
    ),
    "elapsed_seconds": time.perf_counter() - started,
}

output = {
    "experiment": "geometry-matched-controls-v1",
    "seed": SEED,
    "steps_per_family": STEPS,
    "caliper": CALIPER,
    "reuse_weight": REUSE_WEIGHT,
    "calibration": "preceding",
    "representations": list(NAMES),
    "profile_metrics": [
        "pairwise_mean",
        "pairwise_std",
        "nearest_median",
    ],
    "programme_profiles": targets.tolist(),
    "reference_scales": scales.tolist(),
    "programme_rows": a_rows.tolist(),
    "families": families,
    "ensemble_statistics": summary,
    "geometry_sha256": geometry_hashes,
    "inputs": {
        str(p): sha256(p)
        for p in (
            CHRONOLOGY,
            MEMBERSHIP,
            CONTROLS,
            REFERENCE,
        )
    },
}

path = OUT / "geometry-matched-controls.json"

path.write_text(
    json.dumps(
        output,
        indent=2,
        allow_nan=False
    ) + "\n"
)

print("\n=== Ensemble summary ===")
print(json.dumps(summary, indent=2))
print("\nSaved:", path)
print("SHA256:", sha256(path))
