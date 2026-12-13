#!/usr/bin/env python3

"""Targeted refinement of unresolved chronological attribution."""

import copy
import hashlib
import json
import time
from pathlib import Path

import numpy as np

import analyze_optimized_diversity as optimizer

from analyze_weight_identifiability import (
    energy,
    energy_bounds,
    maximum_mass_bounds,
    PENALTIES,
)

BASE = Path("experiments/similarity-sensitive-geometry")
RESULTS = BASE / "results"
SOURCE = RESULTS / "programme-attribution-v1"
GEOMETRY = RESULTS / "preceding-geometry-v1"

OUT = RESULTS / "programme-attribution-refinement-v1"
OUT.mkdir(parents=True, exist_ok=True)

CHRONOLOGY = (
    RESULTS / "chronological-enrichment-v1"
    / "chronological-background.json"
)

MEMBERSHIP = (
    RESULTS / "complete-historical-enrichment-v1"
    / "membership-manifest.json"
)

AUDIT = SOURCE / "attribution-resolution-audit.json"

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

CUTOFFS = (
    "2026-08-29",
    "2026-12-13",
)

RELATIVE_GAP = 1e-9
MAX_ITERATIONS = 100000
MAX_REFINEMENTS = 12
ABSOLUTE_TARGET = 5e-5
RELATIVE_TARGET = 0.01

optimizer.RELATIVE_GAP = RELATIVE_GAP
optimizer.MAX_ITERATIONS = MAX_ITERATIONS

solves = 0
iteration_limits = 0


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def optimize(z, spectral, candidates):

    global solves, iteration_limits

    p, certificate, iterations, status = (
        optimizer.optimize(z, spectral, candidates)
    )

    solves += 1
    iteration_limits += int(status == "iteration_limit")

    assert np.min(p) >= -1e-12
    assert abs(p.sum() - 1) < 1e-10

    return p, certificate, iterations, status


def penalty_solution(z, spectral, indicator, mu, starts):

    complement = 1 - indicator

    modified = z + mu * (
        complement[:, None] + complement[None, :]
    ) / 2

    p, _, iterations, status = optimize(
        modified,
        spectral,
        starts
    )

    ordinary = modified @ p
    objective = float(p @ ordinary)

    gap = max(
        0.0,
        2 * (objective - float(ordinary.min()))
    )

    return {
        "mu": float(mu),
        "p": p,
        "objective_lower": objective - gap,
        "objective_upper": objective,
        "gap": gap,
        "energy": energy(z, p),
        "mass": float(indicator @ p),
        "iterations": iterations,
        "status": status,
    }


def directional_sweep(
    z, spectral, p0, indicator,
    e_lower, e_upper, tolerances
):

    cache = {}

    def fit(mu):

        mu = float(mu)

        if mu in cache:
            return cache[mu]

        starts = [p0]

        if cache:

            nearest = min(
                cache,
                key=lambda x: abs(np.log(x / mu))
            )

            starts.append(cache[nearest]["p"])

        result = penalty_solution(
            z, spectral, indicator, mu, starts
        )

        cache[mu] = result

        return result

    for multiplier in PENALTIES:
        fit(multiplier * e_upper)

    refinements = []

    for epsilon in sorted(tolerances):

        inner_budget = (1 + epsilon) * e_lower
        outer_budget = (1 + epsilon) * e_upper

        assert inner_budget >= e_upper

        for step in range(MAX_REFINEMENTS):

            solutions = [
                cache[k] for k in sorted(cache)
            ]

            inner, outer = maximum_mass_bounds(
                z, p0, indicator, solutions,
                inner_budget, outer_budget
            )

            gap = outer - inner

            # This relative scale measures the improvement
            # over the baseline in this direction.
            span = max(
                outer - float(indicator @ p0),
                1e-12
            )

            if (
                gap <= ABSOLUTE_TARGET
                and gap <= RELATIVE_TARGET * span
            ):
                break

            below = [
                r for r in solutions
                if r["energy"] <= inner_budget
            ]

            above = [
                r for r in solutions
                if r["energy"] > inner_budget
            ]

            if not below:

                mu = solutions[0]["mu"] / 3.16227766

            elif not above:

                mu = solutions[-1]["mu"] * 3.16227766

            else:

                left = max(
                    below,
                    key=lambda r: r["mu"]
                )

                right_candidates = [
                    r for r in above
                    if r["mu"] > left["mu"]
                ]

                if not right_candidates:
                    break

                right = min(
                    right_candidates,
                    key=lambda r: r["mu"]
                )

                if right["mu"] / left["mu"] < 1.000001:
                    break

                mu = np.sqrt(
                    left["mu"] * right["mu"]
                )

            if mu in cache:
                break

            fit(mu)

            refinements.append({
                "epsilon": epsilon,
                "step": step + 1,
                "mu": float(mu),
                "previous_endpoint_gap": float(gap),
            })

    solutions = [
        cache[k] for k in sorted(cache)
    ]

    return solutions, refinements


def main():

    started = time.monotonic()

    audit = read(AUDIT)
    chronology = read(CHRONOLOGY)
    membership = read(MEMBERSHIP)

    a0 = {
        int(r["matrix_row"])
        for r in membership["originals"]
    }

    snapshots = {
        r["cutoff"]: set(r["background_matrix_rows"])
        for r in chronology["snapshots"]
    }

    assert len(a0) == 60

    targets = {}

    for r in audit["chronological_width_changes"]:

        if r["classification"] != "unresolved":
            continue

        for cutoff in CUTOFFS:

            key = (
                r["representation"],
                r["scale"],
                cutoff
            )

            targets.setdefault(key, set()).add(
                r["epsilon"]
            )

    assert len(targets) == 6

    refined = {}
    diagnostics = []

    for name in NAMES:

        original_path = (
            SOURCE / f"{name}-attribution.json"
        )

        original = read(original_path)
        records = copy.deepcopy(original)

        geometry_path = GEOMETRY / name / "geometry.npz"

        with np.load(
            geometry_path, allow_pickle=False
        ) as data:

            rows = data["matrix_rows"].astype(int)
            distance = data["distance"].astype(float)

        positions = {
            int(row): i
            for i, row in enumerate(rows)
        }

        for key, tolerances in sorted(targets.items()):

            rep, scale, cutoff = key

            if rep != name:
                continue

            group = [
                r for r in records
                if r["scale"] == scale
                and r["cutoff"] == cutoff
            ]

            assert len(group) == 5

            bandwidth = group[0]["absolute_bandwidth"]

            selected = np.array(
                sorted(snapshots[cutoff] | a0),
                dtype=int
            )

            ix = [
                positions[int(row)]
                for row in selected
            ]

            z = np.exp(
                -np.maximum(
                    distance[np.ix_(ix, ix)],
                    0.0
                ) / bandwidth
            )

            np.fill_diagonal(z, 1.0)

            indicator = np.array([
                float(int(row) in a0)
                for row in selected
            ])

            spectral = float(z.sum(axis=1).max())

            uniform = np.full(
                len(selected), 1 / len(selected)
            )

            p0, _, iterations, status = optimize(
                z, spectral, [uniform]
            )

            e_lower, e_upper = energy_bounds(z, p0)

            relative_gap = e_upper / e_lower - 1

            assert relative_gap < min(tolerances)

            print(
                f"\n{name} {cutoff}"
                f" baseline gap={relative_gap:.3e}"
                f" status={status}",
                flush=True
            )

            witness_data = {
                "matrix_rows": selected,
                "baseline": p0,
                "energy_lower": np.array(e_lower),
                "energy_upper": np.array(e_upper),
            }

            for direction in ("lower", "upper"):

                active = []

                for r in group:

                    if r["epsilon"] not in tolerances:
                        continue

                    if (
                        direction == "lower"
                        and r["exclusion_classification"]
                        == "exclusion_feasible"
                    ):
                        continue

                    active.append(r["epsilon"])

                if not active:
                    continue

                a = (
                    indicator if direction == "upper"
                    else 1 - indicator
                )

                solutions, steps = directional_sweep(
                    z, spectral, p0, a,
                    e_lower, e_upper, active
                )

                witness_data[f"{direction}_mu"] = np.array([
                    r["mu"] for r in solutions
                ])

                witness_data[f"{direction}_p"] = np.stack([
                    r["p"] for r in solutions
                ])

                witness_data[
                    f"{direction}_objective_lower"
                ] = np.array([
                    r["objective_lower"] for r in solutions
                ])

                witness_data[
                    f"{direction}_objective_upper"
                ] = np.array([
                    r["objective_upper"] for r in solutions
                ])

                diagnostics.append({
                    "representation": name,
                    "scale": scale,
                    "cutoff": cutoff,
                    "direction": direction,
                    "target_tolerances": active,
                    "baseline_relative_gap": relative_gap,
                    "penalty_solves": len(solutions),
                    "adaptive_steps": steps,
                    "penalty_diagnostics": [
                        {
                            k: v for k, v in s.items()
                            if k != "p"
                        }
                        for s in solutions
                    ],
                })

                # Reuse the refined sweep at every tolerance,
                # not just those that triggered refinement.

                for r in group:

                    epsilon = r["epsilon"]

                    inner_budget = (1 + epsilon) * e_lower
                    outer_budget = (1 + epsilon) * e_upper

                    if inner_budget < e_upper:
                        continue

                    inner, outer = maximum_mass_bounds(
                        z, p0, a, solutions,
                        inner_budget, outer_budget
                    )

                    if direction == "upper":

                        old_inner, old_outer = (
                            r["maximum_mass_interval"]
                        )

                        r["maximum_mass_interval"] = [
                            max(old_inner, inner),
                            min(old_outer, outer)
                        ]

                    else:

                        old_outer, old_inner = (
                            r["minimum_mass_interval"]
                        )

                        r["minimum_mass_interval"] = [
                            max(old_outer, 1 - outer, 0.0),
                            min(old_inner, 1 - inner)
                        ]

                print(
                    f"  {direction:5s}"
                    f" penalties={len(solutions)}"
                    f" adaptive={len(steps)}"
                    f" total_solves={solves}",
                    flush=True
                )

            witness_path = OUT / (
                f"{name}-{cutoff}-witnesses.npz"
            )

            np.savez_compressed(
                witness_path, **witness_data
            )

            for r in group:

                lo, li = r["minimum_mass_interval"]
                ui, uo = r["maximum_mass_interval"]

                assert lo <= li + 1e-8
                assert li <= ui + 1e-8
                assert ui <= uo + 1e-8

                r["attainable_width"] = ui - li
                r["outer_width"] = uo - lo

                r["minimum_endpoint_uncertainty"] = li - lo
                r["maximum_endpoint_uncertainty"] = uo - ui

                r["refinement_baseline_mass"] = float(
                    indicator @ p0
                )

                r["refinement_baseline_energy"] = [
                    e_lower, e_upper
                ]

                r["refinement_witness_sha256"] = sha256(
                    witness_path
                )

        write(
            OUT / f"{name}-attribution.json",
            records
        )

        refined[name] = records

    changes = []

    for old in audit["chronological_width_changes"]:

        name = old["representation"]

        group = [
            r for r in refined[name]
            if r["scale"] == old["scale"]
            and r["epsilon"] == old["epsilon"]
        ]

        group.sort(key=lambda r: r["cutoff"])

        initial, final = group[0], group[-1]

        lower = (
            final["attainable_width"]
            - initial["outer_width"]
        )

        upper = (
            final["outer_width"]
            - initial["attainable_width"]
        )

        classification = (
            "widening" if lower > 0
            else "narrowing" if upper < 0
            else "unresolved"
        )

        old_lower, old_upper = old["width_change_interval"]

        assert lower >= old_lower - 1e-8
        assert upper <= old_upper + 1e-8

        changes.append({
            "representation": name,
            "scale": old["scale"],
            "epsilon": old["epsilon"],
            "previous_interval": [old_lower, old_upper],
            "refined_interval": [lower, upper],
            "previous_classification": old["classification"],
            "classification": classification,
        })

        if old["classification"] == "unresolved":

            print(
                name,
                f"h={old['scale']:.6f}",
                f"eps={old['epsilon']:g}",
                f"[{lower:+.9f}, {upper:+.9f}]",
                classification
            )

    counts = {
        label: sum(
            r["classification"] == label
            for r in changes
        )
        for label in (
            "widening",
            "narrowing",
            "unresolved"
        )
    }

    summary = {
        "experiment": "programme-attribution-refinement-v1",
        "optimization_solves": solves,
        "iteration_limit_solves": iteration_limits,
        "relative_gap_target": RELATIVE_GAP,
        "maximum_iterations": MAX_ITERATIONS,
        "maximum_adaptive_iterations": MAX_REFINEMENTS,
        "absolute_endpoint_target": ABSOLUTE_TARGET,
        "relative_directional_target": RELATIVE_TARGET,
        "directional_sweeps": len(diagnostics),
        "width_change_classifications": counts,
        "chronological_width_changes": changes,
        "diagnostics": diagnostics,
        "inputs": {
            str(p): sha256(p)
            for p in (
                AUDIT,
                CHRONOLOGY,
                MEMBERSHIP,
                Path(__file__),
                Path(__file__).with_name(
                    "analyze_optimized_diversity.py"
                ),
                Path(__file__).with_name(
                    "analyze_weight_identifiability.py"
                ),
                *[
                    SOURCE / f"{name}-attribution.json"
                    for name in NAMES
                ],
                *[
                    GEOMETRY / name / "geometry.npz"
                    for name in NAMES
                ],
            )
        },
        "elapsed_seconds": time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Refined classification counts ===")
    print(json.dumps(counts, indent=2))

    print("Solves:", solves)
    print("Iteration limits:", iteration_limits)
    print("Seconds:", summary["elapsed_seconds"])


if __name__ == "__main__":
    main()
