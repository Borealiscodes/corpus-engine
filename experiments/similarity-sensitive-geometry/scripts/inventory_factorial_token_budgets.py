#!/usr/bin/env python3

"""Inventory exact token budgets for controlled component sufficiency."""

import json
import time

from collections import Counter
from pathlib import Path

import numpy as np

from analyze_programme_ablations import (
    BASE,
    read,
    write,
    sha256,
)

SOURCE = BASE / "results/programme-factorial-v1"

OUT = BASE / "results/programme-length-feasibility-v1"
OUT.mkdir(parents=True, exist_ok=True)

COMPONENTS = ("I", "T", "O")

COMBINATIONS = (
    "I", "T", "O",
    "IT", "IO", "TO",
    "ITO",
)

BUDGETS = (
    16, 24, 32, 48, 64, 80,
    96, 112, 128, 160, 192,
    224, 256, 320, 384, 448, 512,
)


def statistics(values):

    x = np.asarray(values, dtype=float)

    assert len(x) > 0

    return {
        "population": len(x),
        "minimum": float(x.min()),
        "p05": float(np.quantile(x, 0.05)),
        "p10": float(np.quantile(x, 0.10)),
        "p25": float(np.quantile(x, 0.25)),
        "median": float(np.median(x)),
        "mean": float(x.mean()),
        "p75": float(np.quantile(x, 0.75)),
        "p90": float(np.quantile(x, 0.90)),
        "p95": float(np.quantile(x, 0.95)),
        "maximum": float(x.max()),
        "std": float(x.std()),
        "total": float(x.sum()),
    }


def retention(records, budget, key):

    eligible = [
        r for r in records
        if r[key] >= budget
    ]

    return {
        "budget": budget,
        "population": len(eligible),
        "population_fraction":
            len(eligible) / len(records),
        "subjects": [
            r["subject"] for r in eligible
        ],
        "excluded_subjects": [
            r["subject"] for r in records
            if r[key] < budget
        ],
        "total_tokens_per_component":
            budget * len(eligible),
    }


def main():

    started = time.monotonic()

    manifest_path = SOURCE / "factorial-manifest.json"
    construction_path = SOURCE / "construction-summary.json"
    registry_path = SOURCE / "factorial-registry.jsonl"

    construction = read(construction_path)
    manifest = read(manifest_path)

    assert construction["population"] == 53
    assert construction["constructed_variants"] == 371

    assert sha256(registry_path) == (
        construction["registry_sha256"]
    )

    assert len(manifest) == 371

    lookup = {
        (r["subject"], r["combination"]): r
        for r in manifest
    }

    assert len(lookup) == 371

    subjects = sorted({
        r["subject"] for r in manifest
    })

    assert len(subjects) == 53

    records = []

    limiting_counts = Counter()
    unique_limiting_counts = Counter()

    for subject in subjects:

        lengths = {
            c: int(
                lookup[subject, c]["source_tokens"]
            )
            for c in COMBINATIONS
        }

        assert all(
            value > 0 for value in lengths.values()
        )

        baseline_tokens = lengths["ITO"]

        assert all(
            lookup[subject, c]["baseline_tokens"]
            == baseline_tokens
            for c in COMBINATIONS
        )

        common_budget = min(
            lengths[c] for c in COMPONENTS
        )

        limiting = [
            c for c in COMPONENTS
            if lengths[c] == common_budget
        ]

        for c in limiting:

            limiting_counts[c] += 1

        if len(limiting) == 1:

            unique_limiting_counts[limiting[0]] += 1

        # Standalone component token counts need not
        # add exactly after concatenation and retokenization.

        boundary_residuals = {
            "IT": (
                lengths["IT"]
                - lengths["I"]
                - lengths["T"]
            ),
            "IO": (
                lengths["IO"]
                - lengths["I"]
                - lengths["O"]
            ),
            "TO": (
                lengths["TO"]
                - lengths["T"]
                - lengths["O"]
            ),
            "ITO": (
                lengths["ITO"]
                - lengths["I"]
                - lengths["T"]
                - lengths["O"]
            ),
        }

        # The exact increase in complete representation
        # length associated with theoretical augmentation.

        theoretical_increment = (
            lengths["IT"] - lengths["I"]
        )

        assert theoretical_increment > 0

        # Preliminary feasibility only. This does not
        # guarantee that an exact matched O excerpt
        # can be rendered with the required token count.

        augmentation_budget = min(
            lengths["T"],
            lengths["O"],
        )

        record = {
            "subject": subject,
            "historical_matrix_row":
                lookup[subject, "ITO"][
                    "historical_matrix_row"
                ],
            "source_tokens": lengths,
            "common_budget": common_budget,
            "limiting_components": limiting,
            "matched_component_retention": {
                c: common_budget / lengths[c]
                for c in COMPONENTS
            },
            "component_fraction_of_complete": {
                c: lengths[c] / baseline_tokens
                for c in COMPONENTS
            },
            "augmentation_budget":
                augmentation_budget,
            "theoretical_increment":
                theoretical_increment,
            "full_theory_control_nominally_feasible":
                lengths["O"] >= lengths["T"],
            "boundary_residuals":
                boundary_residuals,
        }

        records.append(record)

    print("=== Exact component token distributions ===")

    distributions = {}

    for c in COMBINATIONS:

        stats = statistics([
            r["source_tokens"][c]
            for r in records
        ])

        distributions[c] = stats

        print(
            f"{c:3s}"
            f" min={stats['minimum']:7.1f}"
            f" p10={stats['p10']:7.1f}"
            f" median={stats['median']:7.1f}"
            f" mean={stats['mean']:8.2f}"
            f" p90={stats['p90']:7.1f}"
            f" max={stats['maximum']:7.1f}"
            f" total={stats['total']:9.0f}"
        )

    print("\n=== Limiting components ===")

    for c in COMPONENTS:

        print(
            c,
            "limiting=", limiting_counts[c],
            "uniquely_limiting=",
            unique_limiting_counts[c],
        )

    budget_stats = statistics([
        r["common_budget"]
        for r in records
    ])

    print("\n=== Common manuscript-specific budget ===")
    print(json.dumps(budget_stats, indent=2))

    retention_stats = {}

    print("\n=== Manuscript-specific retained fractions ===")

    for c in COMPONENTS:

        stats = statistics([
            r["matched_component_retention"][c]
            for r in records
        ])

        total_retained = sum(
            r["common_budget"] for r in records
        )

        total_available = sum(
            r["source_tokens"][c] for r in records
        )

        stats["aggregate_token_retention"] = (
            total_retained / total_available
        )

        retention_stats[c] = stats

        print(
            f"{c}"
            f" mean={stats['mean']:.6f}"
            f" median={stats['median']:.6f}"
            f" aggregate="
            f"{stats['aggregate_token_retention']:.6f}"
        )

    fixed_budgets = []
    capped_budgets = []

    print("\n=== Fixed and capped budget feasibility ===")

    print(
        "Budget  Fixed n  Retention"
        "   Capped mean   Capped total"
        "   Capped unique"
    )

    for budget in BUDGETS:

        fixed = retention(
            records,
            budget,
            "common_budget",
        )

        fixed_budgets.append(fixed)

        capped = [
            min(budget, r["common_budget"])
            for r in records
        ]

        capped_stats = statistics(capped)

        capped_record = {
            "cap": budget,
            "population": len(records),
            "budget_statistics": capped_stats,
            "distinct_budgets": len(set(capped)),
            "population_at_cap": sum(
                x == budget for x in capped
            ),
            "subjects_below_cap": [
                r["subject"]
                for r in records
                if r["common_budget"] < budget
            ],
            "aggregate_token_retention": {
                c: sum(capped) / sum(
                    r["source_tokens"][c]
                    for r in records
                )
                for c in COMPONENTS
            },
        }

        capped_budgets.append(capped_record)

        print(
            f"{budget:6d}"
            f" {fixed['population']:8d}"
            f" {fixed['population_fraction']:10.4f}"
            f" {capped_stats['mean']:13.3f}"
            f" {capped_stats['total']:14.0f}"
            f" {len(set(capped)):15d}"
        )

    print("\n=== Maximum fixed budgets by population ===")

    ordered = sorted(
        (
            r["common_budget"]
            for r in records
        ),
        reverse=True,
    )

    retention_thresholds = []

    for n in (53, 52, 50, 48, 45, 40, 35, 30):

        budget = ordered[n - 1]

        result = retention(
            records,
            budget,
            "common_budget",
        )

        retention_thresholds.append({
            "minimum_population": n,
            "maximum_budget": budget,
            "actual_population":
                result["population"],
        })

        print(
            f"n >= {n:2d}"
            f" maximum_budget={budget:4d}"
            f" actual_n={result['population']:2d}"
        )

    print("\n=== Augmentation feasibility ===")

    augmentation_stats = statistics([
        r["augmentation_budget"]
        for r in records
    ])

    increment_stats = statistics([
        r["theoretical_increment"]
        for r in records
    ])

    full_theory_feasible = sum(
        r["full_theory_control_nominally_feasible"]
        for r in records
    )

    print(
        "Full theoretical augmentation nominally "
        "matchable from O:",
        full_theory_feasible,
        "/ 53",
    )

    print(
        "Augmentation budget:",
        json.dumps(augmentation_stats, indent=2),
    )

    print(
        "Actual IT minus I token increment:",
        json.dumps(increment_stats, indent=2),
    )

    print("\n=== Token boundary residuals ===")

    boundary_stats = {}

    for c in ("IT", "IO", "TO", "ITO"):

        stats = statistics([
            r["boundary_residuals"][c]
            for r in records
        ])

        boundary_stats[c] = stats

        print(
            c,
            "min=", stats["minimum"],
            "median=", stats["median"],
            "max=", stats["maximum"],
        )

    print("\n=== Shortest common budgets ===")

    for r in sorted(
        records,
        key=lambda r: (
            r["common_budget"],
            r["subject"],
        ),
    )[:12]:

        print(
            f"{r['subject']:32s}"
            f" I={r['source_tokens']['I']:5d}"
            f" T={r['source_tokens']['T']:5d}"
            f" O={r['source_tokens']['O']:5d}"
            f" m={r['common_budget']:4d}"
            f" limiting={','.join(r['limiting_components'])}"
        )

    records_path = OUT / "manuscript-token-budgets.json"

    write(records_path, records)

    feasibility_path = OUT / "budget-feasibility.json"

    write(
        feasibility_path,
        {
            "fixed_budgets": fixed_budgets,
            "capped_budgets": capped_budgets,
            "population_thresholds":
                retention_thresholds,
        }
    )

    summary = {
        "experiment":
            "programme-length-feasibility-v1",
        "population": len(records),
        "embedding_calls": 0,
        "optimization_solves": 0,
        "new_tokenization_calls": 0,
        "component_distributions": distributions,
        "limiting_components":
            dict(limiting_counts),
        "unique_limiting_components":
            dict(unique_limiting_counts),
        "common_budget_statistics":
            budget_stats,
        "matched_component_retention":
            retention_stats,
        "augmentation_budget_statistics":
            augmentation_stats,
        "theoretical_increment_statistics":
            increment_stats,
        "full_theory_nominally_matchable":
            full_theory_feasible,
        "boundary_residual_statistics":
            boundary_stats,
        "tokenizer_sha256":
            construction["tokenizer_sha256"],
        "inputs": {
            str(p): sha256(p)
            for p in (
                manifest_path,
                construction_path,
                registry_path,
                Path(__file__),
            )
        },
        "outputs": {
            str(p): sha256(p)
            for p in (
                records_path,
                feasibility_path,
            )
        },
        "elapsed_seconds":
            time.monotonic() - started,
    }

    write(OUT / "summary.json", summary)

    print("\n=== Final summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
