#!/usr/bin/env python3

"""Chronological attainable programme attribution intervals."""

import time
from pathlib import Path

import numpy as np

from analyze_chronological_enrichment import (
    read,
    write,
    sha256,
    solve,
    lift_weights,
    NAMES,
)

from analyze_weight_identifiability import (
    energy,
    penalized_sweep,
    maximum_mass_bounds,
    PENALTIES,
)

BASE = Path("experiments/similarity-sensitive-geometry")
RESULTS = BASE / "results"

SOURCE = RESULTS / "preceding-geometry-v1"
OUT = RESULTS / "programme-attribution-v1"

CHRONOLOGY = (
    RESULTS / "chronological-enrichment-v1"
    / "chronological-background.json"
)

MEMBERSHIP = (
    RESULTS / "complete-historical-enrichment-v1"
    / "membership-manifest.json"
)

EXCLUSION = OUT / "exclusion-thresholds.json"

CUTOFFS = (
    "2026-08-29",
    "2026-09-01",
    "2026-10-01",
    "2026-12-13",
)

SCALES = (0.1, 10**-0.5)

EPSILONS = (
    1e-5,
    1e-4,
    1e-3,
    1e-2,
    1e-1,
)

OUT.mkdir(parents=True, exist_ok=True)


def main():

    started = time.monotonic()

    chronology = read(CHRONOLOGY)
    membership = read(MEMBERSHIP)
    exclusion = read(EXCLUSION)

    a0 = {
        int(r["matrix_row"])
        for r in membership["originals"]
    }

    snapshots = {
        s["cutoff"]: set(s["background_matrix_rows"])
        for s in chronology["snapshots"]
    }

    b0 = snapshots[CUTOFFS[0]]

    assert len(a0) == 60
    assert len(b0) == 863

    exclusion_lookup = {
        (
            r["representation"],
            r["scale"],
            r["cutoff"],
        ): r
        for r in exclusion["records"]
    }

    total_solves = 0
    uncertified = 0
    violations = 0
    outputs = []

    for name in NAMES:

        path = SOURCE / name / "geometry.npz"

        with np.load(
            path,
            allow_pickle=False
        ) as data:

            rows = data["matrix_rows"].astype(int)

            distance = data["distance"].astype(
                np.float64
            )

        positions = {
            int(row): i
            for i, row in enumerate(rows)
        }

        bi = [
            positions[row]
            for row in sorted(b0)
        ]

        preceding_distance = distance[np.ix_(bi, bi)]

        median = float(np.median(
            preceding_distance[
                np.triu_indices(len(bi), k=1)
            ]
        ))

        records = []

        for scale in SCALES:

            bandwidth = scale * median

            full_kernel = np.exp(
                -np.maximum(distance, 0.0)
                / bandwidth
            )

            np.fill_diagonal(full_kernel, 1.0)

            previous = None
            previous_b = None

            print(
                f"\n{name} scale={scale:.6f}",
                flush=True
            )

            for cutoff in CUTOFFS:

                bt = snapshots[cutoff]

                assert b0 <= bt
                assert not (bt & a0)

                selected = np.array(
                    sorted(bt | a0),
                    dtype=int
                )

                ix = [
                    positions[int(row)]
                    for row in selected
                ]

                z = full_kernel[np.ix_(ix, ix)]

                indicator = np.array([
                    float(int(row) in a0)
                    for row in selected
                ])

                assert indicator.sum() == 60

                background_mask = indicator == 0

                background_rows = selected[
                    background_mask
                ]

                zb = z[np.ix_(
                    background_mask,
                    background_mask
                )]

                background_starts = []

                if previous_b is not None:

                    background_starts.append(
                        lift_weights(
                            previous_b[0],
                            previous_b[1],
                            background_rows
                        )
                    )

                b_result, pb = solve(
                    zb,
                    background_starts
                )

                total_solves += 1

                uncertified += int(
                    not b_result["certified"]
                )

                previous_b = (
                    background_rows,
                    pb
                )

                # Explicit programme-exclusion witness.

                excluded = np.zeros(len(selected))

                excluded[background_mask] = pb

                assert np.isclose(
                    excluded.sum(), 1.0
                )

                assert indicator @ excluded == 0

                starts = [excluded]

                if previous is not None:

                    starts.append(
                        lift_weights(
                            previous[0],
                            previous[1],
                            selected
                        )
                    )

                result, p0 = solve(z, starts)

                total_solves += 1

                uncertified += int(
                    not result["certified"]
                )

                previous = (selected, p0)

                e_lower = result["energy_lower"]
                e_upper = result["energy"]

                assert e_lower > 0

                assert (
                    e_upper / e_lower - 1
                    <= 1.01e-6
                )

                exclusion_energy = energy(
                    z, excluded
                )

                baseline_mass = float(
                    indicator @ p0
                )

                forward = penalized_sweep(
                    z,
                    p0,
                    indicator,
                    e_upper
                )

                backward = penalized_sweep(
                    z,
                    p0,
                    1.0 - indicator,
                    e_upper
                )

                total_solves += (
                    len(forward) + len(backward)
                )

                threshold_record = exclusion_lookup[
                    (name, scale, cutoff)
                ]

                threshold = threshold_record[
                    "exclusion_threshold"
                ]

                assert np.isclose(
                    bandwidth,
                    threshold_record["absolute_bandwidth"],
                    rtol=1e-12,
                    atol=0
                )

                for epsilon in EPSILONS:

                    inner_budget = (
                        (1 + epsilon) * e_lower
                    )

                    outer_budget = (
                        (1 + epsilon) * e_upper
                    )

                    assert inner_budget >= e_upper

                    max_inner, max_outer = (
                        maximum_mass_bounds(
                            z,
                            p0,
                            indicator,
                            forward,
                            inner_budget,
                            outer_budget
                        )
                    )

                    comp_inner, comp_outer = (
                        maximum_mass_bounds(
                            z,
                            p0,
                            1.0 - indicator,
                            backward,
                            inner_budget,
                            outer_budget
                        )
                    )

                    min_outer = max(
                        0.0,
                        1.0 - comp_outer
                    )

                    min_inner = max(
                        0.0,
                        1.0 - comp_inner
                    )

                    classification = (
                        threshold_record[
                            "tolerance_classification"
                        ][str(epsilon)]
                    )

                    exclusion_witness_feasible = (
                        exclusion_energy <= inner_budget
                    )

                    # The analytical threshold provides
                    # an exact zero minimum when certified.

                    if classification == "exclusion_feasible":

                        min_outer = 0.0
                        min_inner = 0.0

                    elif exclusion_witness_feasible:

                        assert (
                            classification
                            != "exclusion_infeasible"
                        )

                        min_outer = 0.0
                        min_inner = 0.0

                    violation = not (
                        -1e-8 <= min_outer
                        <= min_inner + 1e-8
                        and min_inner
                        <= baseline_mass + 1e-8
                        and baseline_mass
                        <= max_inner + 1e-8
                        and max_inner
                        <= max_outer + 1e-8
                        and max_outer <= 1.0 + 1e-8
                    )

                    if (
                        classification
                        == "exclusion_infeasible"
                        and min_inner == 0.0
                    ):
                        violation = True

                    violations += int(violation)

                    records.append({
                        "representation": name,
                        "scale": scale,
                        "absolute_bandwidth": bandwidth,
                        "cutoff": cutoff,
                        "epsilon": epsilon,
                        "population": len(selected),
                        "programme_population": 60,
                        "baseline_mass": baseline_mass,
                        "baseline_solution": result,
                        "background_solution": b_result,
                        "minimum_mass_interval": [
                            min_outer,
                            min_inner
                        ],
                        "maximum_mass_interval": [
                            max_inner,
                            max_outer
                        ],
                        "attainable_width": max(
                            0.0,
                            max_inner - min_inner
                        ),
                        "outer_width": max(
                            0.0,
                            max_outer - min_outer
                        ),
                        "minimum_endpoint_uncertainty": (
                            min_inner - min_outer
                        ),
                        "maximum_endpoint_uncertainty": (
                            max_outer - max_inner
                        ),
                        "exclusion_threshold": threshold,
                        "exclusion_classification": (
                            classification
                        ),
                        "exclusion_witness_feasible": (
                            exclusion_witness_feasible
                        ),
                        "bound_violation": violation,
                    })

                print(
                    f"  {cutoff}"
                    f" mass={baseline_mass:.8f}"
                    f" solves={total_solves}"
                    f" violations={violations}",
                    flush=True
                )

                write(
                    OUT / f"{name}-attribution.json",
                    records
                )

        assert len(records) == 40

        outputs.append({
            "representation": name,
            "records": len(records),
            "geometry_sha256": sha256(path),
            "output_sha256": sha256(
                OUT / f"{name}-attribution.json"
            ),
        })

    assert total_solves == 672

    summary = {
        "experiment": "programme-attribution-v1",
        "geometry_policy": "preceding_calibrated",
        "scales": list(SCALES),
        "cutoffs": list(CUTOFFS),
        "relative_energy_tolerances": list(EPSILONS),
        "penalty_multipliers": PENALTIES.tolist(),
        "optimization_solves": total_solves,
        "uncertified_baseline_solves": uncertified,
        "bound_violations": violations,
        "records": 120,
        "outputs": outputs,
        "inputs": {
            str(p): sha256(p)
            for p in (
                CHRONOLOGY,
                MEMBERSHIP,
                EXCLUSION,
                Path(__file__),
                Path(__file__).with_name(
                    "analyze_weight_identifiability.py"
                ),
                Path(__file__).with_name(
                    "analyze_chronological_enrichment.py"
                ),
                Path(__file__).with_name(
                    "analyze_optimized_diversity.py"
                ),
            )
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(
        OUT / "attribution-summary.json",
        summary
    )

    import json

    print("\n" + json.dumps(summary, indent=2))

    assert uncertified == 0
    assert violations == 0


if __name__ == "__main__":
    main()
