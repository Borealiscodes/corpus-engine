#!/usr/bin/env python3

"""Certified displacement and deformation of attribution intervals."""

import json
import hashlib
from pathlib import Path
from collections import Counter

BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = (
    BASE / "results/programme-attribution-refinement-v1"
)

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

SCALES = (0.1, 10**-0.5)
EPSILONS = (1e-5, 1e-4, 1e-3, 1e-2, 1e-1)


def read(path):
    return json.loads(path.read_text())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def difference(final, initial):
    return [
        final[0] - initial[1],
        final[1] - initial[0]
    ]


def midpoint(r):

    lo, li = r["minimum_mass_interval"]
    ui, uo = r["maximum_mass_interval"]

    return [
        (lo + ui) / 2,
        (li + uo) / 2
    ]


def width(r):

    lo, li = r["minimum_mass_interval"]
    ui, uo = r["maximum_mass_interval"]

    return [ui - li, uo - lo]


def classify(interval):

    if interval[0] > 0:
        return "increase"

    if interval[1] < 0:
        return "decrease"

    return "unresolved"


def format_interval(interval):
    return (
        f"[{interval[0]:+.8f},"
        f"{interval[1]:+.8f}]"
    )


records = []
inputs = {}

print(
    f"{'Rep':4s}"
    f"{'Scale':>7s}"
    f"{'Epsilon':>10s}"
    f"{'Minimum change':>27s}"
    f"{'Maximum change':>27s}"
    f"{'Midpoint change':>27s}"
    f"  Width"
)

for name in NAMES:

    path = SOURCE / f"{name}-attribution.json"

    inputs[str(path)] = sha256(path)

    data = read(path)

    for scale in SCALES:

        for epsilon in EPSILONS:

            group = sorted(
                [
                    r for r in data
                    if r["scale"] == scale
                    and r["epsilon"] == epsilon
                ],
                key=lambda r: r["cutoff"]
            )

            assert len(group) == 4

            initial, final = group[0], group[-1]

            changes = {
                "minimum": difference(
                    final["minimum_mass_interval"],
                    initial["minimum_mass_interval"]
                ),
                "maximum": difference(
                    final["maximum_mass_interval"],
                    initial["maximum_mass_interval"]
                ),
                "midpoint": difference(
                    midpoint(final),
                    midpoint(initial)
                ),
                "width": difference(
                    width(final),
                    width(initial)
                )
            }

            classifications = {
                k: classify(v)
                for k, v in changes.items()
            }

            records.append({
                "representation": name,
                "scale": scale,
                "epsilon": epsilon,
                "initial_cutoff": initial["cutoff"],
                "final_cutoff": final["cutoff"],
                "initial_midpoint_interval": midpoint(initial),
                "final_midpoint_interval": midpoint(final),
                "changes": changes,
                "classifications": classifications
            })

            print(
                f"{name[:2]:4s}"
                f"{scale:7.3f}"
                f"{epsilon:10g}"
                f"{format_interval(changes['minimum']):>27s}"
                f"{format_interval(changes['maximum']):>27s}"
                f"{format_interval(changes['midpoint']):>27s}"
                f"  {classifications['width']}"
            )

assert len(records) == 30

counts = {
    key: dict(Counter(
        r["classifications"][key]
        for r in records
    ))
    for key in (
        "minimum",
        "maximum",
        "midpoint",
        "width"
    )
}

assert counts["width"] == {
    "decrease": 26,
    "increase": 4
}

joint = Counter(
    (
        r["classifications"]["midpoint"],
        r["classifications"]["width"]
    )
    for r in records
)

joint_counts = [
    {
        "midpoint": midpoint_direction,
        "width": width_direction,
        "configurations": count
    }
    for (
        midpoint_direction,
        width_direction
    ), count in sorted(joint.items())
]

summary = {
    "experiment": "attribution-displacement-v1",
    "optimization_solves": 0,
    "records": records,
    "classification_counts": counts,
    "joint_classifications": joint_counts,
    "inputs": inputs
}

path = SOURCE / "attribution-displacement.json"

path.write_text(
    json.dumps(summary, indent=2, allow_nan=False)
    + "\n"
)

print("\n=== Classification counts ===")
print(json.dumps(counts, indent=2))

print("\n=== Joint displacement and deformation ===")
print(json.dumps(joint_counts, indent=2))

print("\nSaved:", path)
