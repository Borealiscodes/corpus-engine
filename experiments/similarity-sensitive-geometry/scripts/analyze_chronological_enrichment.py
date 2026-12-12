#!/usr/bin/env python3

"""Chronological enrichment under frozen semantic geometry."""

import json
import hashlib
import time
from pathlib import Path

import numpy as np

from analyze_optimized_diversity import optimize

BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/historical-geometry-v1"
ORIGINAL = BASE / "results/similarity-geometry-v1"
OUT = BASE / "results/chronological-enrichment-v1"

CHRONOLOGY = OUT / "chronological-background.json"

MEMBERSHIP = (
    BASE / "results/complete-historical-enrichment-v1/"
    "membership-manifest.json"
)

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

SCALES = (0.01, 0.1, 10**-0.5, 1.0)

TOLERANCE = 1.01e-6

OUT.mkdir(parents=True, exist_ok=True)


def read(path):
    return json.loads(path.read_text())


def write(path, obj):
    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(obj, indent=2, allow_nan=False) + "\n"
    )

    temporary.replace(path)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def solve(z, candidates=None):

    n = len(z)

    starts = [
        np.full(n, 1.0 / n, dtype=np.float64)
    ]

    if candidates:
        starts.extend(candidates)

    # For a symmetric nonnegative matrix, the maximum
    # row sum bounds the largest eigenvalue.
    spectral_bound = float(z.sum(axis=1).max())

    p, _, iterations, status = optimize(
        z,
        spectral_bound,
        starts
    )

    p = np.asarray(p, dtype=np.float64)

    assert np.isfinite(p).all()
    assert p.min() >= -1e-12

    p = np.maximum(p, 0.0)
    p /= p.sum()

    ordinary = z @ p
    energy = float(p @ ordinary)

    gap = max(
        0.0,
        2.0 * (energy - float(ordinary.min()))
    )

    lower_energy = max(
        1.0 / n,
        energy - gap
    )

    lower_energy = min(lower_energy, energy)

    lower = 1.0 / energy
    upper = 1.0 / lower_energy

    relative_width = (upper - lower) / lower

    result = {
        "population": n,
        "estimate": lower,
        "lower": lower,
        "upper": upper,
        "energy": energy,
        "energy_lower": lower_energy,
        "frank_wolfe_gap": gap,
        "relative_width": relative_width,
        "iterations": int(iterations),
        "status": str(status),
        "certified": bool(
            relative_width <= TOLERANCE
        ),
        "support": int(np.count_nonzero(p > 1e-10)),
        "effective_support": float(1.0 / (p @ p)),
    }

    return result, p


def difference(a, b):

    return {
        "estimate": a["estimate"] - b["estimate"],
        "lower": a["lower"] - b["upper"],
        "upper": a["upper"] - b["lower"],
    }


def enrichment(a, b):

    result = difference(a, b)

    result["monotonicity_violation"] = (
        result["upper"] < -1e-9
    )

    result["lower"] = max(0.0, result["lower"])

    return result


def realization(gain, standalone):

    return {
        "estimate": (
            gain["estimate"] / standalone["estimate"]
        ),
        "lower": (
            max(0.0, gain["lower"])
            / standalone["upper"]
        ),
        "upper": (
            gain["upper"] / standalone["lower"]
        ),
    }


def lift_weights(old_rows, old_p, new_rows):

    lookup = {
        int(row): float(weight)
        for row, weight in zip(old_rows, old_p)
    }

    result = np.array(
        [lookup.get(int(row), 0.0) for row in new_rows],
        dtype=np.float64
    )

    total = result.sum()

    if total <= 0:
        return np.full(len(new_rows), 1.0 / len(new_rows))

    return result / total


def interval_string(record):

    return (
        f"{record['estimate']:12.8f} "
        f"[{record['lower']:.8f}, "
        f"{record['upper']:.8f}]"
    )


def main():

    started = time.monotonic()

    chronology = read(CHRONOLOGY)
    membership = read(MEMBERSHIP)

    originals = membership["originals"]
    developed = membership["developed"]

    a0 = {
        int(r["matrix_row"])
        for r in originals
    }

    a1 = {
        int(r["matrix_row"])
        for r in developed
    }

    background = {
        int(r["matrix_row"])
        for r in chronology["background"]
    }

    assert len(a0) == 60
    assert len(a1) == 21
    assert len(background) == 1344

    assert not (a0 & a1)
    assert not (a0 & background)
    assert not (a1 & background)

    with np.load(
        ORIGINAL / "R1-original/geometry.npz",
        allow_pickle=False
    ) as data:

        original_rows = set(
            data["matrix_rows"].astype(int)
        )

    assert len(original_rows) == 1414

    recovered = a0 - original_rows

    assert len(recovered) == 11

    # Reconstruct the earlier mixed original population:
    # retain the 49 historical originals already present,
    # and substitute the later versions for the 11
    # recovered historical originals.

    developed_by_subject = {
        r["subject"]: int(r["matrix_row"])
        for r in developed
    }

    assert len(developed_by_subject) == 21

    substitutions = []

    for r in originals:

        historical_row = int(r["matrix_row"])

        if historical_row not in recovered:
            continue

        subject = r["subject"]

        substitutions.append({
            "subject": subject,
            "historical_row": historical_row,
            "mixed_row": developed_by_subject[subject],
        })

    substituted_rows = {
        r["mixed_row"]
        for r in substitutions
    }

    assert len(substituted_rows) == 11
    assert substituted_rows <= a1

    mixed = (a0 - recovered) | substituted_rows

    assert len(mixed) == 60
    assert mixed <= original_rows

    assert (
        background | mixed | a1
    ) == original_rows

    assert (
        background | a0 | a1
    ) == original_rows | recovered

    snapshots = list(chronology["snapshots"])

    snapshots.append({
        "cutoff": "retrospective-complete",
        "background_population": len(background),
        "background_matrix_rows": sorted(background),
        "background_source_tokens": sum(
            r["source_tokens"]
            for r in chronology["background"]
        ),
    })

    write(
        OUT / "programme-correspondence.json",
        {
            "historical_original_rows": sorted(a0),
            "mixed_original_rows": sorted(mixed),
            "developed_rows": sorted(a1),
            "substitutions": substitutions,
            "chronology_sha256": sha256(CHRONOLOGY),
            "membership_sha256": sha256(MEMBERSHIP),
        }
    )

    print("Programme correspondence verified.")
    print("Historical originals:", len(a0))
    print("Mixed originals:", len(mixed))
    print("Recovered originals:", len(recovered))
    print("Background:", len(background))
    print("Snapshots:", len(snapshots))

    total_solves = 0
    uncertified = 0
    violations = 0
    outputs = []

    for name in NAMES:

        geometry_path = SOURCE / name / "geometry.npz"
        original_path = ORIGINAL / name / "geometry.npz"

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

            old_distance = data["distance"].astype(
                np.float64
            )

            old_rows = data["matrix_rows"].astype(int)

        assert set(rows) == background | a0 | a1
        assert set(old_rows) == original_rows

        assert distance.shape == (1425, 1425)

        positions = {
            int(row): i
            for i, row in enumerate(rows)
        }

        # Validate the frozen distance correspondence.

        old_positions = [
            positions[int(row)]
            for row in old_rows
        ]

        reconstructed = distance[
            np.ix_(old_positions, old_positions)
        ]

        assert np.allclose(
            reconstructed,
            old_distance,
            rtol=0,
            atol=1e-12
        )

        median = float(np.median(
            old_distance[
                np.triu_indices(len(old_rows), k=1)
            ]
        ))

        assert median > 0

        records = []

        for scale in SCALES:

            bandwidth = scale * median

            z = np.exp(
                -np.maximum(distance, 0.0) / bandwidth
            )

            np.fill_diagonal(z, 1.0)

            def subset(row_set):

                selected = np.array(
                    sorted(row_set),
                    dtype=int
                )

                indices = [
                    positions[int(row)]
                    for row in selected
                ]

                return selected, z[np.ix_(indices, indices)]

            standalone = {}

            for label, population in (
                ("historical", a0),
                ("mixed", mixed),
            ):

                _, kernel = subset(population)

                result, _ = solve(kernel)

                standalone[label] = result

                total_solves += 1
                uncertified += int(not result["certified"])

            previous = {}
            previous_gains = {}

            print(
                f"\n{name} scale={scale:.6f} "
                f"h={bandwidth:.9f}",
                flush=True
            )

            for snapshot in snapshots:

                cutoff = snapshot["cutoff"]

                bt = set(
                    snapshot["background_matrix_rows"]
                )

                assert bt <= background
                assert len(bt) == snapshot[
                    "background_population"
                ]

                populations = {
                    "B": bt,
                    "historical": bt | a0,
                    "mixed": bt | mixed,
                }

                solutions = {}
                weights = {}

                for label, population in populations.items():

                    selected, kernel = subset(population)

                    candidates = []

                    if label in previous:

                        old_selected, old_p = previous[label]

                        candidates.append(
                            lift_weights(
                                old_selected,
                                old_p,
                                selected
                            )
                        )

                    if label != "B":

                        b_rows, b_p = weights["B"]

                        candidates.append(
                            lift_weights(
                                b_rows,
                                b_p,
                                selected
                            )
                        )

                    result, p = solve(kernel, candidates)

                    solutions[label] = result
                    weights[label] = (selected, p)

                    total_solves += 1
                    uncertified += int(
                        not result["certified"]
                    )

                historical_gain = enrichment(
                    solutions["historical"],
                    solutions["B"]
                )

                mixed_gain = enrichment(
                    solutions["mixed"],
                    solutions["B"]
                )

                leakage = difference(
                    solutions["mixed"],
                    solutions["historical"]
                )

                eta_historical = realization(
                    historical_gain,
                    standalone["historical"]
                )

                eta_mixed = realization(
                    mixed_gain,
                    standalone["mixed"]
                )

                for gain in (historical_gain, mixed_gain):

                    violations += int(
                        gain["monotonicity_violation"]
                    )

                violations += int(
                    eta_historical["lower"] > 1.0 + 1e-9
                )

                violations += int(
                    eta_mixed["lower"] > 1.0 + 1e-9
                )

                changes = {}

                for label, gain in (
                    ("historical", historical_gain),
                    ("mixed", mixed_gain),
                ):

                    if label in previous_gains:

                        changes[label] = difference(
                            gain,
                            previous_gains[label]
                        )

                    previous_gains[label] = gain

                record = {
                    "representation": name,
                    "scale": scale,
                    "absolute_bandwidth": bandwidth,
                    "cutoff": cutoff,
                    "background_population": len(bt),
                    "background_source_tokens": snapshot[
                        "background_source_tokens"
                    ],
                    "solutions": solutions,
                    "standalone": standalone,
                    "historical_enrichment": historical_gain,
                    "mixed_enrichment": mixed_gain,
                    "substitution_distortion": leakage,
                    "historical_realization": eta_historical,
                    "mixed_realization": eta_mixed,
                    "change_from_previous": changes,
                }

                records.append(record)

                previous = weights

                print(
                    f"{cutoff:24s} "
                    f"n={len(bt):4d} "
                    f"G={historical_gain['estimate']:12.8f} "
                    f"L={leakage['estimate']:+12.8f} "
                    f"eta={eta_historical['estimate']:.8f}",
                    flush=True
                )

            # Save after each bandwidth.

            write(OUT / f"{name}.json", records)

        outputs.append({
            "representation": name,
            "records": len(records),
            "original_median_distance": median,
            "geometry_sha256": sha256(geometry_path),
            "original_geometry_sha256": sha256(original_path),
            "output_sha256": sha256(OUT / f"{name}.json"),
        })

    assert total_solves == 384

    summary = {
        "experiment": "chronological-enrichment-v1",
        "geometry_policy": "frozen_retrospective",
        "bandwidth_policy": "original_absolute_bandwidth",
        "date_policy": chronology["date_policy"],
        "chronology_sha256": sha256(CHRONOLOGY),
        "membership_sha256": sha256(MEMBERSHIP),
        "snapshots": len(snapshots),
        "representations": len(NAMES),
        "scales": list(SCALES),
        "optimization_solves": total_solves,
        "uncertified": uncertified,
        "bound_violations": violations,
        "outputs": outputs,
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n" + json.dumps(summary, indent=2))

    assert uncertified == 0
    assert violations == 0


if __name__ == "__main__":
    main()
