#!/usr/bin/env python3

"""Certify chronological interactions of textual interventions."""

import hashlib
import json

from collections import Counter, defaultdict
from pathlib import Path

BASE = Path("experiments/similarity-sensitive-geometry")
SOURCE = BASE / "results/programme-ablation-diversity-v1"

INITIAL = "2026-08-29"
FINAL = "2026-12-13"


def read(path):
    return json.loads(path.read_text())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def difference(a, b):

    return {
        "estimate": a["estimate"] - b["estimate"],
        "lower": a["lower"] - b["upper"],
        "upper": a["upper"] - b["lower"],
    }


def classify(r):

    if r["lower"] > 0:
        return "positive"

    if r["upper"] < 0:
        return "negative"

    return "unresolved"


def certified(r):

    return {
        **r,
        "classification": classify(r),
    }


def sign_transition(a, b):

    return (
        classify(a)
        + "->"
        + classify(b)
    )


path = SOURCE / "diversity-comparisons.json"
summary_path = SOURCE / "summary.json"

source_summary = read(summary_path)

assert sha256(path) == source_summary["results_sha256"]
assert source_summary["uncertified_solves"] == 0
assert source_summary["bound_violations"] == 0

source = read(path)

assert len(source) == 24

records = []
counts = defaultdict(Counter)
transitions = defaultdict(Counter)
absolute_counts = defaultdict(Counter)

for r in source:

    condition = r["condition"]

    standalone_absolute = certified(
        r["standalone_change"]
    )

    initial_absolute = certified(difference(
        r["targeted"]["contextual"][INITIAL]["union"],
        r["baseline"]["contextual"][INITIAL]["union"]
    ))

    final_absolute = certified(difference(
        r["targeted"]["contextual"][FINAL]["union"],
        r["baseline"]["contextual"][FINAL]["union"]
    ))

    absolute_interaction = certified(difference(
        final_absolute,
        initial_absolute
    ))

    for label, value in (
        ("standalone", standalone_absolute),
        ("initial", initial_absolute),
        ("final", final_absolute),
        ("interaction", absolute_interaction),
    ):

        absolute_counts[condition][
            label + ":" + value["classification"]
        ] += 1

    for family, c in r["contrasts"].items():

        standalone = c["standalone"]

        initial = c["contextual"][INITIAL]["excess"]
        final = c["contextual"][FINAL]["excess"]

        interaction = certified(
            difference(final, initial)
        )

        initial_context_effect = certified(
            difference(initial, standalone)
        )

        final_context_effect = certified(
            difference(final, standalone)
        )

        relative_change = None

        if classify(initial) != "unresolved":

            relative_change = (
                interaction["estimate"]
                / abs(initial["estimate"])
            )

        transition = sign_transition(initial, final)

        record = {
            "representation": r["representation"],
            "condition": condition,
            "scale": r["scale"],
            "family": family,
            "population": r["population"],

            "absolute_targeted_effect": {
                "standalone": standalone_absolute,
                "initial": initial_absolute,
                "final": final_absolute,
                "chronological_interaction":
                    absolute_interaction,
            },

            "control_relative_effect": {
                "standalone": standalone,
                "initial": initial,
                "final": final,
            },

            "initial_context_interaction":
                initial_context_effect,

            "final_context_interaction":
                final_context_effect,

            "chronological_interaction":
                interaction,

            "relative_chronological_change":
                relative_change,

            "sign_transition": transition,
        }

        records.append(record)

        counts[condition][
            interaction["classification"]
        ] += 1

        transitions[condition][transition] += 1

        print(
            f"{r['representation']:14s}"
            f" {r['scale']:.6f}"
            f" {condition:3s}"
            f" {family:12s}"
            f" omega={interaction['estimate']:+.9f}"
            f" [{interaction['lower']:+.9f},"
            f"{interaction['upper']:+.9f}]"
            f" {interaction['classification']}"
            f" {transition}"
        )

assert len(records) == 48

print("\n=== Certified chronological interactions ===")

for condition, values in sorted(counts.items()):
    print(condition, dict(values))

print("\n=== Contextual sign transitions ===")

for condition, values in sorted(transitions.items()):
    print(condition, dict(values))

print("\n=== Absolute targeted effects ===")
print("Six configurations per condition and context.")

for condition, values in sorted(absolute_counts.items()):
    print(condition, dict(values))

result = {
    "experiment": "ablation-contextual-interactions-v1",
    "embedding_calls": 0,
    "optimization_solves": 0,
    "records": records,
    "interaction_classifications": {
        k: dict(v) for k, v in counts.items()
    },
    "sign_transitions": {
        k: dict(v) for k, v in transitions.items()
    },
    "absolute_effect_classifications": {
        k: dict(v) for k, v in absolute_counts.items()
    },
    "inputs": {
        str(path): sha256(path),
        str(summary_path): sha256(summary_path),
        str(Path(__file__)): sha256(Path(__file__)),
    },
}

destination = SOURCE / "contextual-interaction-audit.json"

destination.write_text(
    json.dumps(
        result,
        indent=2,
        allow_nan=False
    ) + "\n"
)

print("\nSaved:", destination)
