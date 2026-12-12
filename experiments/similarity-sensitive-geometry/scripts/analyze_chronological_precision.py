#!/usr/bin/env python3

"""Sensitivity of historical enrichment to date precision."""

import time
from pathlib import Path

import numpy as np

from analyze_chronological_enrichment import (
    read,
    write,
    sha256,
    solve,
    difference,
    enrichment,
    realization,
    lift_weights,
    NAMES,
    SCALES,
)

BASE = Path("experiments/similarity-sensitive-geometry")

PRIMARY = BASE / "results/chronological-enrichment-v1"
GEOMETRY = BASE / "results/historical-geometry-v1"
ORIGINAL = BASE / "results/similarity-geometry-v1"

OUT = BASE / "results/chronological-precision-v1"

OUT.mkdir(parents=True, exist_ok=True)

PRECISION = PRIMARY / "chronological-precision.json"
CORRESPONDENCE = PRIMARY / "programme-correspondence.json"
CHRONOLOGY = PRIMARY / "chronological-background.json"

started = time.monotonic()

precision = read(PRECISION)
correspondence = read(CORRESPONDENCE)
chronology = read(CHRONOLOGY)

assert precision["source_sha256"] == sha256(CHRONOLOGY)

assert (
    correspondence["chronology_sha256"]
    == sha256(CHRONOLOGY)
)

a0 = set(correspondence["historical_original_rows"])
mixed = set(correspondence["mixed_original_rows"])
a1 = set(correspondence["developed_rows"])

background = {
    int(r["matrix_row"])
    for r in chronology["background"]
}

assert len(a0) == len(mixed) == 60
assert len(a1) == 21
assert len(background) == 1344

assert not background & (a0 | mixed | a1)

snapshots = precision["snapshots"]

assert len(snapshots) == 9

total_solves = 0
reused_solves = 0
uncertified = 0
violations = 0

outputs = []

for name in NAMES:

    geometry_path = GEOMETRY / name / "geometry.npz"
    original_path = ORIGINAL / name / "geometry.npz"

    primary_path = PRIMARY / f"{name}.json"
    primary = read(primary_path)

    primary_lookup = {
        (r["scale"], r["cutoff"]): r
        for r in primary
    }

    with np.load(
        geometry_path,
        allow_pickle=False
    ) as data:

        rows = data["matrix_rows"].astype(int)
        distance = data["distance"].astype(np.float64)

    with np.load(
        original_path,
        allow_pickle=False
    ) as data:

        old_distance = data["distance"].astype(np.float64)
        old_rows = data["matrix_rows"].astype(int)

    assert len(rows) == 1425
    assert set(rows) == background | a0 | a1

    positions = {
        int(row): i
        for i, row in enumerate(rows)
    }

    old_positions = [
        positions[int(row)]
        for row in old_rows
    ]

    assert np.array_equal(
        distance[np.ix_(old_positions, old_positions)],
        old_distance
    )

    median = float(np.median(
        old_distance[
            np.triu_indices(len(old_rows), k=1)
        ]
    ))

    records = []

    for scale in SCALES:

        bandwidth = scale * median

        z = np.exp(
            -np.maximum(distance, 0.0) / bandwidth
        )

        np.fill_diagonal(z, 1.0)

        cache = {}
        previous = {}

        def fit(population, label, candidates=()):

            global total_solves
            global reused_solves
            global uncertified

            key = tuple(sorted(population))

            if key in cache:

                reused_solves += 1
                return cache[key]

            selected = np.asarray(key, dtype=int)

            indices = [
                positions[int(row)]
                for row in selected
            ]

            kernel = z[np.ix_(indices, indices)]

            starts = []

            if label in previous:

                old_selected, old_p = previous[label]

                starts.append(
                    lift_weights(
                        old_selected,
                        old_p,
                        selected
                    )
                )

            for old_selected, old_p in candidates:

                starts.append(
                    lift_weights(
                        old_selected,
                        old_p,
                        selected
                    )
                )

            result, p = solve(kernel, starts)

            total_solves += 1

            uncertified += int(
                not result["certified"]
            )

            entry = (result, selected, p)

            cache[key] = entry

            previous[label] = (selected, p)

            return entry

        print(
            f"\n{name} scale={scale:.6f}",
            flush=True
        )

        for snapshot in snapshots:

            cutoff = snapshot["cutoff"]

            reference = primary_lookup[(scale, cutoff)]

            assert np.isclose(
                reference["absolute_bandwidth"],
                bandwidth,
                rtol=1e-12,
                atol=0
            )

            standalone = reference["standalone"]

            policies = {
                label: set(
                    r["matrix_rows"]
                )
                for label, r
                in snapshot["populations"].items()
            }

            assert (
                policies["day"]
                <= policies["certain"]
                <= policies["possible"]
                <= background
            )

            assert (
                len(policies["day"])
                == reference["background_population"]
            )

            results = {}

            # Reuse the already certified primary result.
            results["day"] = {
                "background_population": len(
                    policies["day"]
                ),
                "historical_enrichment": reference[
                    "historical_enrichment"
                ],
                "mixed_enrichment": reference[
                    "mixed_enrichment"
                ],
                "substitution_distortion": reference[
                    "substitution_distortion"
                ],
                "historical_realization": reference[
                    "historical_realization"
                ],
                "solutions": reference["solutions"],
                "reused_primary": True,
            }

            for policy in ("certain", "possible"):

                bt = policies[policy]

                # Identical memberships have identical
                # optimization problems.
                identical = next(
                    (
                        label
                        for label in results
                        if policies[label] == bt
                    ),
                    None
                )

                if identical is not None:

                    results[policy] = {
                        **results[identical],
                        "identical_to": identical,
                    }

                    reused_solves += 3
                    continue

                b, br, bp = fit(
                    bt,
                    "B"
                )

                historical, hr, hp = fit(
                    bt | a0,
                    "historical",
                    [(br, bp)]
                )

                substituted, mr, mp = fit(
                    bt | mixed,
                    "mixed",
                    [(br, bp), (hr, hp)]
                )

                gh = enrichment(historical, b)
                gm = enrichment(substituted, b)

                leakage = difference(
                    substituted,
                    historical
                )

                eta = realization(
                    gh,
                    standalone["historical"]
                )

                violations += int(
                    gh["monotonicity_violation"]
                )

                violations += int(
                    gm["monotonicity_violation"]
                )

                violations += int(
                    eta["lower"] > 1.0 + 1e-9
                )

                results[policy] = {
                    "background_population": len(bt),
                    "historical_enrichment": gh,
                    "mixed_enrichment": gm,
                    "substitution_distortion": leakage,
                    "historical_realization": eta,
                    "solutions": {
                        "B": b,
                        "historical": historical,
                        "mixed": substituted,
                    },
                    "reused_primary": False,
                }

            sensitivity = {}

            for policy in ("certain", "possible"):

                sensitivity[policy] = {}

                for metric in (
                    "historical_enrichment",
                    "mixed_enrichment",
                    "substitution_distortion",
                    "historical_realization",
                ):

                    if policies[policy] == policies["day"]:

                        change = {
                            "estimate": 0.0,
                            "lower": 0.0,
                            "upper": 0.0,
                        }

                    else:

                        change = difference(
                            results[policy][metric],
                            results["day"][metric]
                        )

                    sensitivity[policy][metric] = change

            record = {
                "representation": name,
                "scale": scale,
                "absolute_bandwidth": bandwidth,
                "cutoff": cutoff,
                "ambiguous_population": len(
                    snapshot["ambiguous_rows"]
                ),
                "policies": results,
                "sensitivity": sensitivity,
            }

            records.append(record)

            values = [
                results[label]["historical_enrichment"][
                    "estimate"
                ]
                for label in (
                    "day",
                    "certain",
                    "possible",
                )
            ]

            print(
                f"{cutoff} "
                f"N={len(policies['day']):4d}/"
                f"{len(policies['certain']):4d}/"
                f"{len(policies['possible']):4d} "
                f"G={values[0]:12.8f}/"
                f"{values[1]:12.8f}/"
                f"{values[2]:12.8f}",
                flush=True
            )

        write(OUT / f"{name}.json", records)

    assert len(records) == 36

    outputs.append({
        "representation": name,
        "records": len(records),
        "geometry_sha256": sha256(geometry_path),
        "primary_sha256": sha256(primary_path),
        "output_sha256": sha256(OUT / f"{name}.json"),
    })

summary = {
    "experiment": "chronological-precision-v1",
    "geometry_policy": "frozen_retrospective",
    "bandwidth_policy": "original_absolute_bandwidth",
    "precision_manifest_sha256": sha256(PRECISION),
    "chronology_sha256": sha256(CHRONOLOGY),
    "correspondence_sha256": sha256(CORRESPONDENCE),
    "records": sum(r["records"] for r in outputs),
    "new_optimization_solves": total_solves,
    "reused_optimization_solves": reused_solves,
    "uncertified": uncertified,
    "bound_violations": violations,
    "outputs": outputs,
    "elapsed_seconds": time.monotonic() - started,
}

assert total_solves + reused_solves == 648

write(OUT / "summary.json", summary)

import json

print("\n" + json.dumps(summary, indent=2))

assert uncertified == 0
assert violations == 0
