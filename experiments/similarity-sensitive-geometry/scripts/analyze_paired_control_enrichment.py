#!/usr/bin/env python3

"""Paired chronological enrichment of frozen reference families."""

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
    lift_weights,
    NAMES,
)

BASE = Path("experiments/similarity-sensitive-geometry")
RESULTS = BASE / "results"

SOURCE = RESULTS / "preceding-geometry-v1"
CONTROLS = RESULTS / "matched-population-controls-v1"
OUT = RESULTS / "paired-control-enrichment-v1"

CHRONOLOGY = (
    RESULTS / "chronological-enrichment-v1"
    / "chronological-background.json"
)

MEMBERSHIP = (
    RESULTS / "complete-historical-enrichment-v1"
    / "membership-manifest.json"
)

LENGTH_CONTROLS = CONTROLS / "control-populations.json"
GEOMETRY_CONTROLS = CONTROLS / "geometry-matched-controls.json"

CUTOFFS = (
    "2026-08-29",
    "2026-09-01",
    "2026-10-01",
    "2026-12-13",
)

SCALES = (0.1, 10**-0.5)

OUT.mkdir(parents=True, exist_ok=True)


def absorption(initial, final):

    # A ratio is unresolved if the denominator
    # cannot be certified strictly positive.

    if initial["lower"] <= 0:
        return None

    return {
        "estimate": 100 * (
            1 - final["estimate"] / initial["estimate"]
        ),
        "lower": 100 * (
            1 - final["upper"] / initial["lower"]
        ),
        "upper": 100 * (
            1 - final["lower"] / initial["upper"]
        ),
    }


def september_share(initial, before, after, final):

    total = difference(initial, final)
    september = difference(before, after)

    if total["lower"] <= 0:
        return None

    endpoints = [
        100 * x / y
        for x in (
            september["lower"],
            september["upper"],
        )
        for y in (
            total["lower"],
            total["upper"],
        )
    ]

    return {
        "estimate": (
            100 * september["estimate"]
            / total["estimate"]
        ),
        "lower": min(endpoints),
        "upper": max(endpoints),
    }


def trajectory_summary(gains):

    initial, before, after, final = gains

    return {
        "initial": initial,
        "final": final,
        "total_change": difference(final, initial),
        "absorption_percent": absorption(
            initial, final
        ),
        "september_share_percent": september_share(
            initial, before, after, final
        ),
    }


def main():

    started = time.monotonic()

    chronology = read(CHRONOLOGY)
    membership = read(MEMBERSHIP)

    a0 = {
        int(r["matrix_row"])
        for r in membership["originals"]
    }

    snapshots = {
        s["cutoff"]: set(s["background_matrix_rows"])
        for s in chronology["snapshots"]
    }

    backgrounds = [
        snapshots[cutoff]
        for cutoff in CUTOFFS
    ]

    b0 = backgrounds[0]

    assert len(a0) == 60
    assert len(b0) == 863

    for i, bt in enumerate(backgrounds):

        assert b0 <= bt
        assert not (a0 & bt)

        if i:
            assert backgrounds[i - 1] <= bt

    families = (
        read(LENGTH_CONTROLS)["families"]
        + read(GEOMETRY_CONTROLS)["families"]
    )

    assert len(families) == 120
    assert len({
        f["family_id"] for f in families
    }) == 120

    for f in families:

        c = set(f["matrix_rows"])

        assert len(c) == 60
        assert c <= b0

    total_solves = 0
    uncertified = 0
    violations = 0
    outputs = []

    for name in NAMES:

        geometry_path = SOURCE / name / "geometry.npz"

        with np.load(
            geometry_path,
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

        assert median > 0

        records = []
        ordinary = []

        for scale in SCALES:

            bandwidth = scale * median

            z = np.exp(
                -np.maximum(distance, 0.0) / bandwidth
            )

            np.fill_diagonal(z, 1.0)

            def fit(population, starts=()):

                nonlocal total_solves, uncertified

                selected = np.array(
                    sorted(population),
                    dtype=int
                )

                ix = [
                    positions[int(row)]
                    for row in selected
                ]

                kernel = z[np.ix_(ix, ix)]

                candidates = [
                    lift_weights(
                        old_rows,
                        old_p,
                        selected
                    )
                    for old_rows, old_p in starts
                ]

                result, p = solve(
                    kernel,
                    candidates
                )

                total_solves += 1

                uncertified += int(
                    not result["certified"]
                )

                return result, (selected, p)

            print(
                f"\n{name} scale={scale:.6f} "
                f"h={bandwidth:.9f}",
                flush=True
            )

            # Shared background solutions.

            shared = []
            previous_b = ()
            previous_a = ()

            for cutoff, bt in zip(
                CUTOFFS, backgrounds
            ):

                b_result, b_weights = fit(
                    bt,
                    previous_b
                )

                a_result, a_weights = fit(
                    bt | a0,
                    previous_a + (b_weights,)
                )

                gain = enrichment(
                    a_result,
                    b_result
                )

                violations += int(
                    gain["monotonicity_violation"]
                )

                shared.append({
                    "cutoff": cutoff,
                    "B": b_result,
                    "B_weights": b_weights,
                    "BA": a_result,
                    "BA_weights": a_weights,
                    "ordinary_gain": gain,
                })

                previous_b = (b_weights,)
                previous_a = (a_weights,)

            ordinary.append({
                "representation": name,
                "scale": scale,
                "absolute_bandwidth": bandwidth,
                "trajectory": [
                    {
                        "cutoff": r["cutoff"],
                        "gain": r["ordinary_gain"],
                        "B": r["B"],
                        "BA": r["BA"],
                    }
                    for r in shared
                ],
                "summary": trajectory_summary([
                    r["ordinary_gain"]
                    for r in shared
                ]),
            })

            # Paired reference-family trajectories.

            for j, family in enumerate(families):

                c = set(family["matrix_rows"])

                trajectory = []

                previous_q = ()
                previous_qa = ()

                for cutoff, bt, common in zip(
                    CUTOFFS,
                    backgrounds,
                    shared
                ):

                    q = bt - c

                    assert len(q) == len(bt) - 60
                    assert q | c == bt
                    assert not (q & c)
                    assert not (q & a0)

                    q_result, q_weights = fit(
                        q,
                        previous_q
                        + (common["B_weights"],)
                    )

                    qa_result, qa_weights = fit(
                        q | a0,
                        previous_qa
                        + (
                            q_weights,
                            common["BA_weights"],
                        )
                    )

                    programme_gain = enrichment(
                        qa_result,
                        q_result
                    )

                    control_gain = enrichment(
                        common["B"],
                        q_result
                    )

                    # Cancel the common Q term.

                    paired_difference = difference(
                        qa_result,
                        common["B"]
                    )

                    for gain in (
                        programme_gain,
                        control_gain,
                    ):

                        violations += int(
                            gain["monotonicity_violation"]
                        )

                    identity_error = abs(
                        paired_difference["estimate"]
                        - (
                            programme_gain["estimate"]
                            - control_gain["estimate"]
                        )
                    )

                    assert identity_error < 1e-9

                    trajectory.append({
                        "cutoff": cutoff,
                        "background_population": len(bt),
                        "comparison_population": len(q),
                        "programme_gain": programme_gain,
                        "control_gain": control_gain,
                        "paired_difference": paired_difference,
                        "solutions": {
                            "Q": q_result,
                            "QA": qa_result,
                            "B": common["B"],
                        },
                        "identity_error": identity_error,
                    })

                    previous_q = (q_weights,)
                    previous_qa = (qa_weights,)

                programme_summary = trajectory_summary([
                    r["programme_gain"]
                    for r in trajectory
                ])

                control_summary = trajectory_summary([
                    r["control_gain"]
                    for r in trajectory
                ])

                pa = programme_summary[
                    "absorption_percent"
                ]

                ca = control_summary[
                    "absorption_percent"
                ]

                absorption_difference = (
                    difference(pa, ca)
                    if pa is not None and ca is not None
                    else None
                )

                record = {
                    "family_id": family["family_id"],
                    "condition": family["condition"],
                    "representation": name,
                    "scale": scale,
                    "absolute_bandwidth": bandwidth,
                    "control_rows": sorted(c),
                    "control_token_ratio": family["token_ratio"],
                    "trajectory": trajectory,
                    "programme": programme_summary,
                    "control": control_summary,
                    "absorption_difference_pp": (
                        absorption_difference
                    ),
                    "paired_difference_change": difference(
                        trajectory[-1]["paired_difference"],
                        trajectory[0]["paired_difference"]
                    ),
                }

                records.append(record)

                if (j + 1) % 10 == 0:

                    print(
                        f"  {j + 1:3d}/120 families "
                        f"solves={total_solves} "
                        f"uncertified={uncertified}",
                        flush=True
                    )

                    write(
                        OUT / f"{name}.json",
                        records
                    )

            write(
                OUT / f"{name}.json",
                records
            )

            write(
                OUT / f"{name}-ordinary.json",
                ordinary
            )

        assert len(records) == 240

        outputs.append({
            "representation": name,
            "records": len(records),
            "preceding_median_distance": median,
            "geometry_sha256": sha256(geometry_path),
            "output_sha256": sha256(
                OUT / f"{name}.json"
            ),
            "ordinary_sha256": sha256(
                OUT / f"{name}-ordinary.json"
            ),
        })

    # 5760 paired contextual solves
    # + 24 ordinary background solves
    # + 24 ordinary programme-union solves.

    assert total_solves == 5808

    summary = {
        "experiment": "paired-control-enrichment-v1",
        "geometry_policy": "preceding_calibrated",
        "bandwidth_policy": "preceding_pairwise_median",
        "families": len(families),
        "cutoffs": list(CUTOFFS),
        "scales": list(SCALES),
        "representations": list(NAMES),
        "optimization_solves": total_solves,
        "uncertified": uncertified,
        "bound_violations": violations,
        "outputs": outputs,
        "inputs": {
            str(p): sha256(p)
            for p in (
                CHRONOLOGY,
                MEMBERSHIP,
                LENGTH_CONTROLS,
                GEOMETRY_CONTROLS,
            )
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    import json

    print("\n" + json.dumps(summary, indent=2))

    assert uncertified == 0
    assert violations == 0


if __name__ == "__main__":
    main()
