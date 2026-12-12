#!/usr/bin/env python3

"""Chronological enrichment under preceding-only calibration."""

import json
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
RETRO = BASE / "results/historical-geometry-v1"
PRECEDING = BASE / "results/preceding-geometry-v1"
OUT = BASE / "results/preceding-enrichment-v1"

OUT.mkdir(parents=True, exist_ok=True)

started = time.monotonic()

chronology = read(
    PRIMARY / "chronological-background.json"
)

correspondence = read(
    PRIMARY / "programme-correspondence.json"
)

calibration = read(PRECEDING / "summary.json")

assert calibration["chronology_sha256"] == sha256(
    PRIMARY / "chronological-background.json"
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

snapshots = list(chronology["snapshots"])

snapshots.append({
    "cutoff": "retrospective-complete",
    "background_matrix_rows": sorted(background),
    "background_population": len(background),
})

total_solves = 0
uncertified = 0
violations = 0
outputs = []

for name in NAMES:

    reference_path = PRIMARY / f"{name}.json"
    reference = read(reference_path)

    reference_lookup = {
        (r["scale"], r["cutoff"]): r
        for r in reference
    }

    config = calibration["representations"][name]

    conditions = {
        "preceding_bandwidth": (
            RETRO / name / "geometry.npz",
            config["retrospective_preceding_median"],
            config["retrospective_geometry_sha256"],
        ),
        "fully_preceding": (
            PRECEDING / name / "geometry.npz",
            config["preceding_median"],
            config["geometry_sha256"],
        ),
    }

    records = []

    for condition, (
        geometry_path,
        median,
        expected_hash,
    ) in conditions.items():

        if (
            name == "R1-original"
            and condition == "fully_preceding"
        ):

            assert np.isclose(
                config["preceding_median"],
                config["retrospective_preceding_median"],
                rtol=0,
                atol=1e-15
            )

            copies = [
                {
                    **r,
                    "condition": "fully_preceding",
                    "identical_to": "preceding_bandwidth",
                }
                for r in records
                if r["condition"] == "preceding_bandwidth"
            ]

            records.extend(copies)

            continue

        assert sha256(geometry_path) == expected_hash

        with np.load(
            geometry_path,
            allow_pickle=False
        ) as d:

            rows = d["matrix_rows"].astype(int)
            distance = d["distance"].astype(np.float64)

        assert set(rows) == background | a0 | a1

        positions = {
            int(row): i
            for i, row in enumerate(rows)
        }

        for scale in SCALES:

            bandwidth = scale * median

            z = np.exp(
                -np.maximum(distance, 0.0)
                / bandwidth
            )

            np.fill_diagonal(z, 1.0)

            previous = {}

            def fit(population, label, candidates=()):

                global total_solves
                global uncertified

                selected = np.asarray(
                    sorted(population),
                    dtype=int
                )

                indices = [
                    positions[int(row)]
                    for row in selected
                ]

                kernel = z[np.ix_(indices, indices)]

                starts = []

                if label in previous:

                    old_rows, old_p = previous[label]

                    starts.append(
                        lift_weights(
                            old_rows,
                            old_p,
                            selected
                        )
                    )

                for old_rows, old_p in candidates:

                    starts.append(
                        lift_weights(
                            old_rows,
                            old_p,
                            selected
                        )
                    )

                result, p = solve(kernel, starts)

                total_solves += 1
                uncertified += int(
                    not result["certified"]
                )

                previous[label] = (selected, p)

                return result, selected, p

            standalone_h, _, _ = fit(
                a0,
                "standalone_historical"
            )

            standalone_m, _, _ = fit(
                mixed,
                "standalone_mixed"
            )

            print(
                f"\n{name} {condition} "
                f"scale={scale:.6f}",
                flush=True
            )

            for snapshot in snapshots:

                cutoff = snapshot["cutoff"]

                bt = set(
                    snapshot["background_matrix_rows"]
                )

                assert bt <= background

                b, br, bp = fit(
                    bt,
                    "B"
                )

                h, hr, hp = fit(
                    bt | a0,
                    "historical",
                    [(br, bp)]
                )

                m, mr, mp = fit(
                    bt | mixed,
                    "mixed",
                    [(br, bp), (hr, hp)]
                )

                gh = enrichment(h, b)
                gm = enrichment(m, b)

                leakage = difference(m, h)

                eta_h = realization(
                    gh,
                    standalone_h
                )

                eta_m = realization(
                    gm,
                    standalone_m
                )

                violations += int(
                    gh["monotonicity_violation"]
                )

                violations += int(
                    gm["monotonicity_violation"]
                )

                violations += int(
                    eta_h["lower"] > 1.0 + 1e-9
                )

                violations += int(
                    eta_m["lower"] > 1.0 + 1e-9
                )

                original = reference_lookup[
                    (scale, cutoff)
                ]

                record = {
                    "representation": name,
                    "condition": condition,
                    "scale": scale,
                    "absolute_bandwidth": bandwidth,
                    "cutoff": cutoff,
                    "background_population": len(bt),
                    "solutions": {
                        "B": b,
                        "historical": h,
                        "mixed": m,
                    },
                    "standalone": {
                        "historical": standalone_h,
                        "mixed": standalone_m,
                    },
                    "historical_enrichment": gh,
                    "mixed_enrichment": gm,
                    "substitution_distortion": leakage,
                    "historical_realization": eta_h,
                    "mixed_realization": eta_m,
                    "change_from_retrospective": {
                        "historical_enrichment": difference(
                            gh,
                            original["historical_enrichment"]
                        ),
                        "substitution_distortion": difference(
                            leakage,
                            original["substitution_distortion"]
                        ),
                        "historical_realization": difference(
                            eta_h,
                            original["historical_realization"]
                        ),
                    },
                }

                records.append(record)

                print(
                    f"{cutoff:24s} "
                    f"G={gh['estimate']:12.8f} "
                    f"L={leakage['estimate']:+12.8f} "
                    f"eta={eta_h['estimate']:.8f}",
                    flush=True
                )

            write(OUT / f"{name}.json", records)

    assert len(records) == 80

    write(OUT / f"{name}.json", records)

    outputs.append({
        "representation": name,
        "records": len(records),
        "primary_sha256": sha256(reference_path),
        "output_sha256": sha256(OUT / f"{name}.json"),
    })

summary = {
    "experiment": "preceding-enrichment-v1",
    "training_population": calibration["training_population"],
    "training_cutoff": calibration["training_cutoff"],
    "calibration_sha256": sha256(
        PRECEDING / "summary.json"
    ),
    "chronology_sha256": sha256(
        PRIMARY / "chronological-background.json"
    ),
    "correspondence_sha256": sha256(
        PRIMARY / "programme-correspondence.json"
    ),
    "optimization_solves": total_solves,
    "reused_solves": 128,
    "uncertified": uncertified,
    "bound_violations": violations,
    "records": sum(r["records"] for r in outputs),
    "outputs": outputs,
    "elapsed_seconds": time.monotonic() - started,
}

assert total_solves == 640

write(OUT / "summary.json", summary)

print("\n" + json.dumps(summary, indent=2))

assert uncertified == 0
assert violations == 0
