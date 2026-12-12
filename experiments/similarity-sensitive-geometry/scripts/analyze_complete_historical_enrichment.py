#!/usr/bin/env python3

"""Complete version-preserving enrichment and revision analysis."""

import json
import time
from pathlib import Path

import numpy as np

from analyze_historical_enrichment import (
    solve,
    difference,
    enrichment,
    exclusion_threshold,
    sha256,
    NAMES,
    SCALES,
)

BASE = Path("experiments/similarity-sensitive-geometry")
PROV = BASE / "results/antigravity-provenance-v1"
SOURCE = BASE / "results/historical-geometry-v1"
OPT = BASE / "results/optimized-diversity-v1"
OUT = BASE / "results/complete-historical-enrichment-v1"

OUT.mkdir(parents=True, exist_ok=True)

def read(path):
    return json.loads(path.read_text())

def write(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, allow_nan=False) + "\n"
    )

started = time.monotonic()

manifest = read(PROV / "membership-manifest.json")
fidelity = read(PROV / "artifact-fidelity-audit.json")
recovered = read(SOURCE / "recovered-row-mapping.json")
geometry = read(SOURCE / "summary.json")

august = read(PROV / "august_original.json")
november = read(PROV / "november_development.json")

members = {
    r["matrix_row"]: r
    for r in manifest["members"]
}

assert len(members) == 70

# Verify exact historical artifact membership.

august_artifacts = {
    (
        r["subject"],
        r["format"].lstrip(".") + ":" + r["sha256"]
    )
    for r in august
    if r["format"] in (".pdf", ".tex")
}

developed_artifacts = {
    (
        r["subject"],
        r["format"].lstrip(".") + ":" + r["sha256"]
    )
    for r in november
    if r["format"] in (".pdf", ".tex")
    and r["layer"] == "developed"
}

originals = {}
developed = {}

for r in fidelity:

    row = r["matrix_row"]
    subject = r["subject"]
    artifact = r["selected_artifact_id"]

    member = members[row]

    assert member["subject"] == subject
    assert member["selected_artifact_id"] == artifact

    entry = {
        "subject": subject,
        "matrix_row": row,
        "manuscript_id": member["manuscript_id"],
        "artifact_id": artifact,
        "source_tokens": member["source_tokens"],
    }

    if r["status"] == "historically_exact":

        assert (subject, artifact) in august_artifacts
        assert subject not in originals

        originals[subject] = entry

    elif r["status"] in (
        "later_developed_artifact",
        "developed_exact"
    ):

        assert (subject, artifact) in developed_artifacts
        assert subject not in developed

        developed[subject] = entry

    else:
        raise RuntimeError(r["status"])

assert len(originals) == 49
assert len(developed) == 21

for r in recovered:

    subject = r["subject"]
    artifact = r["historical_artifact_id"]

    assert subject not in originals
    assert subject in developed
    assert (subject, artifact) in august_artifacts

    assert developed[subject]["matrix_row"] == (
        r["original_matrix_row"]
    )

    originals[subject] = {
        "subject": subject,
        "matrix_row": r["extended_matrix_row"],
        "manuscript_id": r["supplementary_id"],
        "artifact_id": artifact,
        "source_tokens": r["source_tokens"],
    }

assert len(originals) == 60
assert len(developed) == 21
assert set(developed) <= set(originals)

all_versions = [
    *originals.values(),
    *developed.values()
]

assert len({
    r["matrix_row"] for r in all_versions
}) == 81

assert len({
    r["artifact_id"] for r in all_versions
}) == 81

# Check completeness against the historical inventories.

assert set(originals) == {
    r["subject"] for r in august
    if r["format"] == ".pdf"
    and r["layer"] == "full-series"
}

assert set(developed) == {
    r["subject"] for r in november
    if r["format"] == ".tex"
    and r["layer"] == "developed"
}

pairs = []

for subject in sorted(developed):

    a = originals[subject]
    b = developed[subject]

    assert a["artifact_id"] != b["artifact_id"]

    pairs.append({
        "subject": subject,
        "original_matrix_row": a["matrix_row"],
        "developed_matrix_row": b["matrix_row"],
        "original_artifact_id": a["artifact_id"],
        "developed_artifact_id": b["artifact_id"],
        "original_tokens": a["source_tokens"],
        "developed_tokens": b["source_tokens"],
    })

assert len(pairs) == 21

# Confirm all ten previously identified pairs.

pair_lookup = {
    r["subject"]: r for r in pairs
}

for old in manifest["version_pairs"]:

    new = pair_lookup[old["subject"]]

    for key in (
        "original_matrix_row",
        "developed_matrix_row",
        "original_tokens",
        "developed_tokens",
    ):
        assert old[key] == new[key]

membership = {
    "experiment": "complete-historical-membership-v1",
    "originals": list(originals.values()),
    "developed": list(developed.values()),
    "version_pairs": pairs,
    "population_counts": {
        "B": 1344,
        "A0": 60,
        "A1": 21,
        "A": 81,
        "X": 1425,
    },
    "inputs": {
        str(path): sha256(path)
        for path in (
            PROV / "membership-manifest.json",
            PROV / "artifact-fidelity-audit.json",
            PROV / "august_original.json",
            PROV / "november_development.json",
            SOURCE / "recovered-row-mapping.json",
            SOURCE / "summary.json",
        )
    }
}

write(OUT / "membership-manifest.json", membership)

print("Complete version correspondence verified.")
print("Original subjects:", len(originals))
print("Developed subjects:", len(developed))
print("Distinct artifacts:", len(all_versions))
print("Revision pairs:", len(pairs))

summary = {
    "experiment": "complete-historical-enrichment-v1",
    "membership_sha256": sha256(
        OUT / "membership-manifest.json"
    ),
    "representations": {},
}

for name in NAMES:

    path = SOURCE / name / "geometry.npz"

    geo = geometry["representations"][name]

    assert sha256(path) == geo["extended_geometry_sha256"]

    with np.load(path, allow_pickle=False) as data:
        rows = data["matrix_rows"].astype(int)
        distance = data["distance"].astype(float)

    n = len(rows)

    assert n == 1425

    positions = {
        int(row): i for i, row in enumerate(rows)
    }

    assert len(positions) == n

    a0 = np.isin(rows, [
        r["matrix_row"] for r in originals.values()
    ])

    a1 = np.isin(rows, [
        r["matrix_row"] for r in developed.values()
    ])

    a = a0 | a1
    b = ~a

    paired = np.isin(rows, [
        r["original_matrix_row"] for r in pairs
    ])

    assert a0.sum() == 60
    assert a1.sum() == 21
    assert not np.any(a0 & a1)
    assert b.sum() == 1344
    assert paired.sum() == 21
    assert np.all(~paired | a0)

    masks = {
        "X": np.ones(n, dtype=bool),
        "B": b,
        "A0": a0,
        "A1": a1,
        "A": a,
        "B+A0": ~a1,
        "B+A1": ~a0,
        "replacement": ~paired,
    }

    expected_counts = {
        "X": 1425,
        "B": 1344,
        "A0": 60,
        "A1": 21,
        "A": 81,
        "B+A0": 1404,
        "B+A1": 1365,
        "replacement": 1404,
    }

    for label, mask in masks.items():
        assert mask.sum() == expected_counts[label]

    median = geo["original_pairwise_median"]

    with np.load(
        OPT / name / "pairwise_median-probabilities.npz",
        allow_pickle=False
    ) as data:

        old_rows = data["matrix_rows"].copy()
        baseline_p = data["probabilities"].copy()
        bandwidths = data["bandwidths"].copy()

    assert np.array_equal(rows[:1414], old_rows)

    records = []
    witnesses = {}

    for scale_index, scale in enumerate(SCALES):

        h = scale * median

        j = int(np.argmin(
            np.abs(np.log(bandwidths / h))
        ))

        assert np.isclose(
            bandwidths[j], h,
            rtol=1e-8, atol=1e-12
        )

        z = np.exp(-distance / h)

        np.fill_diagonal(z, 1.0)

        baseline = np.zeros(n)
        baseline[:1414] = baseline_p[j]

        results = {}
        probabilities = {}

        def fit(label, mask, starts):

            candidates = []

            for start in starts:

                p = start[mask].copy()

                if p.sum() > 0:
                    candidates.append(p / p.sum())

            result, p = solve(
                z[np.ix_(mask, mask)],
                candidates
            )

            full = np.zeros(n)
            full[mask] = p

            witnesses[
                f"s{scale_index}_{label}"
            ] = full

            return result, full

        # Collective populations.

        for label, mask in masks.items():

            starts = [baseline]

            if "X" in probabilities:
                starts.append(probabilities["X"])

            result, p = fit(label, mask, starts)

            results[label] = result
            probabilities[label] = p

        effects = {
            "original_given_background": enrichment(
                results["B+A0"], results["B"]
            ),
            "developed_given_background": enrichment(
                results["B+A1"], results["B"]
            ),
            "complete_given_background": enrichment(
                results["X"], results["B"]
            ),
            "developed_given_originals": enrichment(
                results["X"], results["B+A0"]
            ),
            "originals_given_developed": enrichment(
                results["X"], results["B+A1"]
            ),
            "replacement_effect": difference(
                results["replacement"], results["B+A0"]
            ),
            "preservation_effect": enrichment(
                results["X"], results["replacement"]
            ),
        }

        residual = (
            effects["developed_given_originals"]["estimate"]
            - effects["replacement_effect"]["estimate"]
            - effects["preservation_effect"]["estimate"]
        )

        assert abs(residual) < 1e-9

        p_full = probabilities["X"]

        masses = {
            "A0": float(p_full[a0].sum()),
            "A1": float(p_full[a1].sum()),
            "A": float(p_full[a].sum()),
            "paired_originals": float(p_full[paired].sum()),
        }

        thresholds = {
            "A0": exclusion_threshold(
                results["X"], results["B+A1"]
            ),
            "A1": exclusion_threshold(
                results["X"], results["B+A0"]
            ),
            "A": exclusion_threshold(
                results["X"], results["B"]
            ),
        }

        # Individual revision interventions.

        y = masks["B+A0"]
        y_result = results["B+A0"]
        y_p = probabilities["B+A0"]

        individual = []

        for pair in pairs:

            subject = pair["subject"]

            i = positions[pair["original_matrix_row"]]
            k = positions[pair["developed_matrix_row"]]

            assert y[i] and not y[k]

            add_mask = y.copy()
            add_mask[k] = True

            replace_mask = add_mask.copy()
            replace_mask[i] = False

            assert add_mask.sum() == 1405
            assert replace_mask.sum() == 1404

            add_result, add_p = fit(
                f"{subject}_addition",
                add_mask,
                [y_p, p_full]
            )

            # Transfer the original manuscript's mass
            # to its developed counterpart as a warm start.

            transferred = y_p.copy()
            transferred[k] += transferred[i]
            transferred[i] = 0.0

            replace_result, replace_p = fit(
                f"{subject}_replacement",
                replace_mask,
                [transferred, add_p, p_full]
            )

            gain = enrichment(add_result, y_result)

            replacement = difference(
                replace_result, y_result
            )

            preservation = enrichment(
                add_result, replace_result
            )

            identity_residual = (
                gain["estimate"]
                - replacement["estimate"]
                - preservation["estimate"]
            )

            assert abs(identity_residual) < 1e-9

            individual.append({
                **pair,
                "cosine_distance": float(distance[i, k]),
                "relative_distance": float(
                    distance[i, k] / median
                ),
                "kernel_similarity": float(z[i, k]),
                "length_ratio": (
                    pair["developed_tokens"]
                    / pair["original_tokens"]
                ),
                "addition": gain,
                "replacement": replacement,
                "preservation": preservation,
                "addition_solution": add_result,
                "replacement_solution": replace_result,
                "original_mass_in_full": float(p_full[i]),
                "developed_mass_in_full": float(p_full[k]),
                "developed_mass_in_addition": float(add_p[k]),
                "developed_mass_in_replacement": float(
                    replace_p[k]
                ),
                "revision_identity_residual": identity_residual,
            })

        # Interaction residual with shared-baseline
        # cancellation accounted for explicitly.
        #
        # I = D(X) - sum D(Y+b_j) + (m-1) D(Y).

        m = len(individual)

        added = [
            r["addition_solution"] for r in individual
        ]

        interaction = {
            "estimate": (
                results["X"]["diversity"]
                - sum(r["diversity"] for r in added)
                + (m - 1) * y_result["diversity"]
            ),
            "lower": (
                results["X"]["lower"]
                - sum(r["upper"] for r in added)
                + (m - 1) * y_result["lower"]
            ),
            "upper": (
                results["X"]["upper"]
                - sum(r["lower"] for r in added)
                + (m - 1) * y_result["upper"]
            ),
        }

        collective_gain = effects[
            "developed_given_originals"
        ]["estimate"]

        summed_gain = sum(
            r["addition"]["estimate"]
            for r in individual
        )

        assert abs(
            interaction["estimate"]
            - (collective_gain - summed_gain)
        ) < 1e-9

        # Marginal realization of standalone diversity.

        def realization(effect, standalone):

            return {
                "estimate": (
                    effect["estimate"]
                    / standalone["diversity"]
                ),
                "lower": max(
                    0.0,
                    effect["lower"] / standalone["upper"]
                ),
                "upper": min(
                    1.0,
                    effect["upper"] / standalone["lower"]
                ),
            }

        realizations = {
            "A0_given_B": realization(
                effects["original_given_background"],
                results["A0"]
            ),
            "A1_given_B": realization(
                effects["developed_given_background"],
                results["A1"]
            ),
            "A_given_B": realization(
                effects["complete_given_background"],
                results["A"]
            ),
            "A1_given_B+A0": realization(
                effects["developed_given_originals"],
                results["A1"]
            ),
        }

        all_solutions = [
            *results.values(),
            *[
                r[key]
                for r in individual
                for key in (
                    "addition_solution",
                    "replacement_solution"
                )
            ]
        ]

        all_effects = [
            *effects.values(),
            *[
                r[key]
                for r in individual
                for key in (
                    "addition",
                    "replacement",
                    "preservation"
                )
            ]
        ]

        uncertified = sum(
            not r["certified"] for r in all_solutions
        )

        violations = sum(
            r.get("monotonicity_violation", False)
            for r in all_effects
        )

        record = {
            "scale": scale,
            "bandwidth": h,
            "populations": results,
            "effects": effects,
            "programme_masses": masses,
            "exclusion_thresholds": thresholds,
            "marginal_realizations": realizations,
            "individual_revisions": individual,
            "collective_revision_gain": collective_gain,
            "summed_individual_revision_gain": summed_gain,
            "revision_interaction": interaction,
            "revision_identity_residual": residual,
            "solves": len(all_solutions),
            "uncertified": uncertified,
            "monotonicity_violations": violations,
        }

        records.append(record)

        print(f"\n{name} scale={scale:.6f}", flush=True)

        for label, r in results.items():
            print(
                f"  {label:14s}"
                f" n={r['n']:4d}"
                f" D+={r['diversity']:.8f}"
            )

        for label, r in effects.items():
            print(
                f"  {label:30s}"
                f" {r['estimate']:12.8f}"
                f" [{r['lower']:.8f}, {r['upper']:.8f}]"
            )

        print(
            f"  Individual additions: {summed_gain:.8f}"
        )

        print(
            f"  Collective addition:  {collective_gain:.8f}"
        )

        print(
            f"  Interaction residual: "
            f"{interaction['estimate']:.8f}"
            f" [{interaction['lower']:.8f},"
            f" {interaction['upper']:.8f}]"
        )

        negative = sum(
            r["replacement"]["upper"] < 0
            for r in individual
        )

        positive = sum(
            r["replacement"]["lower"] > 0
            for r in individual
        )

        print(
            "  Certified replacement signs:",
            f"negative={negative}",
            f"positive={positive}",
            f"unresolved={m-negative-positive}"
        )

        print("  Marginal realizations:", {
            k: round(v["estimate"], 8)
            for k, v in realizations.items()
        })

        print(
            f"  Solves={len(all_solutions)}"
            f" uncertified={uncertified}"
            f" violations={violations}",
            flush=True
        )

        # Save progress after every bandwidth.

        write(OUT / f"{name}.json", records)

    witness_path = OUT / f"{name}-probabilities.npz"

    np.savez_compressed(
        witness_path,
        matrix_rows=rows,
        **witnesses
    )

    summary["representations"][name] = {
        "geometry_sha256": sha256(path),
        "results_sha256": sha256(OUT / f"{name}.json"),
        "witness_sha256": sha256(witness_path),
        "pairwise_median": median,
        "records": len(records),
        "solves": sum(r["solves"] for r in records),
        "uncertified": sum(
            r["uncertified"] for r in records
        ),
        "monotonicity_violations": sum(
            r["monotonicity_violations"] for r in records
        ),
    }

    write(OUT / "summary.json", summary)

summary["total_solves"] = sum(
    r["solves"]
    for r in summary["representations"].values()
)

summary["total_uncertified"] = sum(
    r["uncertified"]
    for r in summary["representations"].values()
)

summary["total_monotonicity_violations"] = sum(
    r["monotonicity_violations"]
    for r in summary["representations"].values()
)

summary["elapsed_seconds"] = time.monotonic() - started

assert summary["total_solves"] == 600

write(OUT / "summary.json", summary)

print("\nFinal summary:")
print(json.dumps(summary, indent=2))
