#!/usr/bin/env python3

"""Certified diversity contrasts for frozen textual interventions."""

import time
from collections import Counter

import numpy as np

from analyze_chronological_enrichment import (
    BASE,
    NAMES,
    read,
    write,
    sha256,
    solve,
    difference,
    enrichment,
)

SOURCE = BASE / "results/programme-ablations-v1"
GEOMETRY = BASE / "results/preceding-geometry-v1"
ABLATION_GEOMETRY = BASE / "results/programme-ablation-geometry-v1"

OUT = BASE / "results/programme-ablation-diversity-v1"
OUT.mkdir(parents=True, exist_ok=True)

CHRONOLOGY = (
    BASE / "results/chronological-enrichment-v1"
    / "chronological-background.json"
)

CONDITIONS = ("S1", "S3", "S5", "T1")
FAMILIES = ("contiguous", "distributed")
SEEDS = (42, 137, 271, 577, 997)
SCALES = (0.1, 10**-0.5)
CUTOFFS = ("2026-08-29", "2026-12-13")

EXPECTED = {
    "S1": 60,
    "S3": 60,
    "S5": 56,
    "T1": 53,
}


def normalize(x):

    x = np.asarray(x, dtype=np.float64)
    norms = np.linalg.norm(x, axis=1, keepdims=True)

    assert np.isfinite(norms).all()
    assert norms.min() > 1e-12

    return x / norms


def kernel(x, bandwidth):

    d = 1.0 - np.clip(x @ x.T, -1.0, 1.0)
    z = np.exp(-d / bandwidth)

    z = (z + z.T) / 2
    np.fill_diagonal(z, 1.0)

    return z


def classify(interval):

    if interval["lower"] > 0:
        return "positive"

    if interval["upper"] < 0:
        return "negative"

    return "unresolved"


def mean_solution(solutions):

    return {
        key: float(np.mean([
            r[key] for r in solutions
        ]))
        for key in ("estimate", "lower", "upper")
    }


def contrast(target, controls):

    result = difference(
        target,
        mean_solution(controls)
    )

    result["classification"] = classify(result)

    result["above_all_controls_certified"] = bool(
        target["lower"] >
        max(c["upper"] for c in controls)
    )

    result["below_all_controls_certified"] = bool(
        target["upper"] <
        min(c["lower"] for c in controls)
    )

    return result


def main():

    started = time.monotonic()

    manifest_path = SOURCE / "variant-manifest.json"
    manifest = read(manifest_path)

    assert len(manifest) == 3239

    geometry_summary = read(GEOMETRY / "summary.json")
    analysis_summary = read(
        ABLATION_GEOMETRY / "summary.json"
    )

    vector_path = (
        ABLATION_GEOMETRY
        / "transformed-ablation-vectors.npz"
    )

    assert sha256(vector_path) == (
        analysis_summary["outputs"][str(vector_path)]
    )

    runs = sorted(
        (SOURCE / "embeddings"
         / "programme-ablations-fulltext-v1")
        .glob("*/full/manuscript-index.json")
    )

    assert len(runs) == 1

    index_path = runs[0]
    index = read(index_path)

    assert sha256(index_path) == (
        analysis_summary["inputs"][str(index_path)]
    )

    embedding_rows = {
        r["manuscript_id"]: r["matrix_row"]
        for r in index
    }

    lookup = {
        (
            r["subject"],
            r["condition"],
            r["family"],
            r["seed"],
        ): r
        for r in manifest
    }

    assert len(lookup) == 3239

    chronology = read(CHRONOLOGY)

    snapshots = {
        r["cutoff"]: r
        for r in chronology["snapshots"]
    }

    assert len(
        snapshots[CUTOFFS[0]]["background_matrix_rows"]
    ) == 863

    assert len(
        snapshots[CUTOFFS[1]]["background_matrix_rows"]
    ) == 1299

    subjects = sorted({
        r["subject"] for r in manifest
    })

    historical_programme_rows = {
        int(lookup[
            s, "S0", "baseline", 0
        ]["historical_matrix_row"])
        for s in subjects
    }

    for cutoff in CUTOFFS:

        assert not (
            historical_programme_rows
            & set(snapshots[cutoff][
                "background_matrix_rows"
            ])
        )

    def rows_for(members, condition, family, seed):

        return tuple(
            embedding_rows[
                lookup[
                    s, condition, family, seed
                ]["embedding_id"]
            ]
            for s in members
        )

    records = []
    solve_count = 0
    uncertified = 0
    violations = 0
    reused = 0
    inputs = {}

    with np.load(
        vector_path, allow_pickle=False
    ) as transformed:

        for name in NAMES:

            x = normalize(transformed[name])

            historical_path = (
                GEOMETRY / name / "geometry.npz"
            )

            assert sha256(historical_path) == (
                geometry_summary["representations"]
                [name]["geometry_sha256"]
            )

            inputs[str(historical_path)] = sha256(
                historical_path
            )

            with np.load(
                historical_path, allow_pickle=False
            ) as d:

                historical_rows = d["matrix_rows"]
                historical_vectors = normalize(d["vectors"])

            positions = {
                int(row): i
                for i, row in enumerate(historical_rows)
            }

            backgrounds = {
                cutoff: historical_vectors[[
                    positions[int(row)]
                    for row in snapshots[cutoff][
                        "background_matrix_rows"
                    ]
                ]]
                for cutoff in CUTOFFS
            }

            median = (
                geometry_summary["representations"]
                [name]["preceding_median"]
            )

            for scale in SCALES:

                bandwidth = scale * median

                print(
                    f"\n{name} scale={scale:.8f}"
                    f" h={bandwidth:.9f}",
                    flush=True
                )

                cache = {}

                def certified_solve(z, candidates=None):

                    nonlocal solve_count, uncertified

                    result, p = solve(z, candidates)

                    solve_count += 1
                    uncertified += int(
                        not result["certified"]
                    )

                    return result, p

                background_solutions = {}

                for cutoff, b in backgrounds.items():

                    z = kernel(b, bandwidth)

                    result, p = certified_solve(z)

                    background_solutions[cutoff] = {
                        "solution": result,
                        "weights": p,
                        "kernel": z,
                    }

                def evaluate(rows):

                    nonlocal reused, violations

                    if rows in cache:

                        reused += 1
                        return cache[rows]

                    a = x[list(rows)]
                    za = kernel(a, bandwidth)

                    standalone, pa = certified_solve(za)

                    result = {
                        "standalone": standalone,
                        "contextual": {},
                    }

                    for cutoff, b in backgrounds.items():

                        background = (
                            background_solutions[cutoff]
                        )

                        zb = background["kernel"]

                        cross = np.exp(
                            -(1.0 - np.clip(
                                b @ a.T, -1.0, 1.0
                            )) / bandwidth
                        )

                        z = np.block([
                            [zb, cross],
                            [cross.T, za],
                        ])

                        pb = background["weights"]

                        candidates = [
                            np.concatenate([
                                pb,
                                np.zeros(len(a))
                            ]),
                            np.concatenate([
                                np.zeros(len(b)),
                                pa
                            ]),
                        ]

                        union, _ = certified_solve(
                            z, candidates
                        )

                        gain = enrichment(
                            union,
                            background["solution"]
                        )

                        violations += int(
                            gain["monotonicity_violation"]
                        )

                        violations += int(
                            gain["lower"] >
                            standalone["upper"] + 1e-9
                        )

                        result["contextual"][cutoff] = {
                            "background":
                                background["solution"],
                            "union": union,
                            "enrichment": gain,
                        }

                    cache[rows] = result

                    return result

                for condition in CONDITIONS:

                    members = [
                        s for s in subjects
                        if (
                            s, condition, "targeted", 0
                        ) in lookup
                    ]

                    assert len(members) == (
                        EXPECTED[condition]
                    )

                    baseline = evaluate(rows_for(
                        members, "S0", "baseline", 0
                    ))

                    target = evaluate(rows_for(
                        members, condition, "targeted", 0
                    ))

                    result = {
                        "representation": name,
                        "scale": scale,
                        "absolute_bandwidth": bandwidth,
                        "condition": condition,
                        "population": len(members),
                        "subjects": members,
                        "baseline": baseline,
                        "targeted": target,
                        "standalone_change": difference(
                            target["standalone"],
                            baseline["standalone"]
                        ),
                        "controls": {},
                        "contrasts": {},
                    }

                    for family in FAMILIES:

                        controls = [
                            {
                                "seed": seed,
                                **evaluate(rows_for(
                                    members,
                                    condition,
                                    family,
                                    seed
                                ))
                            }
                            for seed in SEEDS
                        ]

                        result["controls"][family] = controls

                        comparisons = {
                            "standalone": contrast(
                                target["standalone"],
                                [
                                    c["standalone"]
                                    for c in controls
                                ]
                            ),
                            "contextual": {},
                        }

                        for cutoff in CUTOFFS:

                            t = target["contextual"][cutoff]

                            b = baseline["contextual"][cutoff]

                            comparisons["contextual"][cutoff] = {
                                "targeted_change": difference(
                                    t["union"],
                                    b["union"]
                                ),
                                "excess": contrast(
                                    t["union"],
                                    [
                                        c["contextual"]
                                        [cutoff]["union"]
                                        for c in controls
                                    ]
                                )
                            }

                        result["contrasts"][family] = (
                            comparisons
                        )

                        ds = comparisons["standalone"]

                        early = comparisons["contextual"][
                            CUTOFFS[0]
                        ]["excess"]

                        late = comparisons["contextual"][
                            CUTOFFS[1]
                        ]["excess"]

                        print(
                            f"{condition:3s}"
                            f" {family:12s}"
                            f" standalone={ds['estimate']:+.8f}"
                            f" initial={early['estimate']:+.8f}"
                            f" final={late['estimate']:+.8f}"
                            f" signs="
                            f"{ds['classification'][0]}/"
                            f"{early['classification'][0]}/"
                            f"{late['classification'][0]}",
                            flush=True
                        )

                    records.append(result)

                # Checkpoint after each bandwidth.
                write(
                    OUT / "checkpoint.json",
                    {
                        "records": records,
                        "optimization_solves": solve_count,
                        "uncertified_solves": uncertified,
                        "bound_violations": violations,
                    }
                )

    assert len(records) == 24

    # The nominal budget is 858 solves.
    # Additional exact population reuse is permissible.
    assert solve_count <= 858

    counts = Counter()

    for r in records:

        for family, c in r["contrasts"].items():

            counts[
                r["condition"],
                family,
                "standalone",
                c["standalone"]["classification"]
            ] += 1

            for cutoff, comparison in (
                c["contextual"].items()
            ):

                counts[
                    r["condition"],
                    family,
                    cutoff,
                    comparison["excess"]["classification"]
                ] += 1

    result_path = OUT / "diversity-comparisons.json"

    write(result_path, records)

    summary = {
        "experiment": "programme-ablation-diversity-v1",
        "embedding_calls": 0,
        "optimization_solves": solve_count,
        "uncertified_solves": uncertified,
        "bound_violations": violations,
        "reused_population_evaluations": reused,
        "records": len(records),
        "contrasts": 144,
        "scales": list(SCALES),
        "cutoffs": list(CUTOFFS),
        "classifications": [
            {
                "condition": condition,
                "family": family,
                "context": context,
                "classification": classification,
                "count": count,
            }
            for (
                condition,
                family,
                context,
                classification
            ), count in sorted(counts.items())
        ],
        "inputs": {
            str(p): sha256(p)
            for p in (
                manifest_path,
                index_path,
                vector_path,
                CHRONOLOGY,
                GEOMETRY / "summary.json",
                ABLATION_GEOMETRY / "summary.json",
            )
        } | inputs,
        "results_sha256": sha256(result_path),
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Final summary ===")

    import json
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
