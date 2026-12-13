#!/usr/bin/env python3

"""Consolidate paired enrichment and differentiation crossovers."""

import json
import hashlib
from pathlib import Path

import numpy as np

BASE = Path("experiments/similarity-sensitive-geometry")
OUT = BASE / "results/paired-control-enrichment-v1"

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

CONDITIONS = (
    "cardinality",
    "length_tight",
    "length_relaxed",
    "geometry_length",
)

SCALES = (0.1, 10**-0.5)


def read(path):
    return json.loads(path.read_text())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quantiles(values):

    if not values:
        return None

    x = np.quantile(
        values,
        [0.05, 0.25, 0.5, 0.75, 0.95]
    )

    return {
        k: float(v)
        for k, v in zip(
            ("q05", "q25", "median", "q75", "q95"),
            x
        )
    }


def sign(x):

    if x is None:
        return "unresolved"

    if x["lower"] > 0:
        return "positive"

    if x["upper"] < 0:
        return "negative"

    return "unresolved"


def summarize_intervals(values):

    valid = [x for x in values if x is not None]

    return {
        "population": len(values),
        "valid": len(valid),
        "missing": len(values) - len(valid),
        "estimate_quantiles": quantiles([
            x["estimate"] for x in valid
        ]),
        "certified_positive": sum(
            sign(x) == "positive" for x in valid
        ),
        "certified_negative": sum(
            sign(x) == "negative" for x in valid
        ),
        "unresolved": sum(
            sign(x) == "unresolved" for x in values
        ),
    }


execution = read(OUT / "summary.json")

assert execution["optimization_solves"] == 5808
assert execution["uncertified"] == 0
assert execution["bound_violations"] == 0

groups = []
inputs = {}

for name in NAMES:

    path = OUT / f"{name}.json"

    records = read(path)
    inputs[str(path)] = sha256(path)

    assert len(records) == 240

    for scale in SCALES:

        for condition in CONDITIONS:

            g = [
                r for r in records
                if r["condition"] == condition
                and np.isclose(r["scale"], scale)
            ]

            assert len(g) == 30

            initial = [
                r["trajectory"][0]["paired_difference"]
                for r in g
            ]

            final = [
                r["trajectory"][-1]["paired_difference"]
                for r in g
            ]

            transitions = {
                f"{a}_to_{b}": 0
                for a in (
                    "positive", "negative", "unresolved"
                )
                for b in (
                    "positive", "negative", "unresolved"
                )
            }

            for a, b in zip(initial, final):

                transitions[
                    f"{sign(a)}_to_{sign(b)}"
                ] += 1

            record = {
                "representation": name,
                "scale": scale,
                "condition": condition,
                "families": len(g),
                "programme_absorption": summarize_intervals([
                    r["programme"]["absorption_percent"]
                    for r in g
                ]),
                "control_absorption": summarize_intervals([
                    r["control"]["absorption_percent"]
                    for r in g
                ]),
                "absorption_difference_pp": summarize_intervals([
                    r["absorption_difference_pp"]
                    for r in g
                ]),
                "initial_absolute_advantage":
                    summarize_intervals(initial),
                "final_absolute_advantage":
                    summarize_intervals(final),
                "advantage_change": summarize_intervals([
                    r["paired_difference_change"]
                    for r in g
                ]),
                "programme_september_share": summarize_intervals([
                    r["programme"]["september_share_percent"]
                    for r in g
                ]),
                "control_september_share": summarize_intervals([
                    r["control"]["september_share_percent"]
                    for r in g
                ]),
                "endpoint_sign_transitions": transitions,
            }

            groups.append(record)

            print(
                name,
                f"{scale:.6f}",
                condition,
                "positive->negative:",
                transitions["positive_to_negative"],
                "negative->positive:",
                transitions["negative_to_positive"]
            )

assert len(groups) == 24

positive = sum(
    g["absorption_difference_pp"]["certified_positive"]
    for g in groups
)

negative = sum(
    g["absorption_difference_pp"]["certified_negative"]
    for g in groups
)

unresolved = sum(
    g["absorption_difference_pp"]["unresolved"]
    for g in groups
)

assert positive + negative + unresolved == 720

output = {
    "experiment": "paired-control-comparative-summary-v1",
    "groups": groups,
    "total_trajectories": 720,
    "absorption_sign_counts": {
        "positive": positive,
        "negative": negative,
        "unresolved": unresolved,
    },
    "execution_summary_sha256": sha256(
        OUT / "summary.json"
    ),
    "inputs": inputs,
}

path = OUT / "comparative-summary.json"

path.write_text(
    json.dumps(
        output,
        indent=2,
        allow_nan=False
    ) + "\n"
)

print("\nAbsorption sign counts:")
print(json.dumps(
    output["absorption_sign_counts"],
    indent=2
))

print("\nSaved:", path)
