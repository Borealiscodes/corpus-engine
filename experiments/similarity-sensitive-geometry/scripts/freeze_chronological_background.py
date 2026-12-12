#!/usr/bin/env python3

"""Freeze the dated background for historical enrichment."""

import json
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np

from analyze_similarity_geometry import sha256

BASE = Path("experiments/similarity-sensitive-geometry")

RUN = Path(
    "experiments/comprehensive-topic-geometry/embeddings/"
    "comprehensive-fulltext-geometry-v1/"
    "a57dfb4a3a984491/full"
)

INDEX = RUN / "manuscript-index.json"

MEMBERSHIP = (
    BASE / "results/complete-historical-enrichment-v1/"
    "membership-manifest.json"
)

GEOMETRY = (
    BASE / "results/historical-geometry-v1/"
    "R1-original/geometry.npz"
)

OUT = BASE / "results/chronological-enrichment-v1"

OUT.mkdir(parents=True, exist_ok=True)

index = json.loads(INDEX.read_text())
membership = json.loads(MEMBERSHIP.read_text())

assert isinstance(index, list)

by_row = {
    int(r["matrix_row"]): r
    for r in index
}

assert len(by_row) == len(index)

with np.load(GEOMETRY, allow_pickle=False) as data:
    rows = data["matrix_rows"].astype(int)

assert len(rows) == 1425

programme_rows = {
    int(r["matrix_row"])
    for population in ("originals", "developed")
    for r in membership[population]
}

assert len(programme_rows) == 81
assert programme_rows <= set(rows)

background_rows = set(rows) - programme_rows

assert len(background_rows) == 1344
assert background_rows <= set(by_row)

background = []

for row in sorted(background_rows):

    r = by_row[row]

    recorded_date = r.get("date")
    precision = r.get("date_precision")

    if precision == "day":
        date.fromisoformat(recorded_date)

    background.append({
        "matrix_row": int(row),
        "manuscript_id": r["manuscript_id"],
        "title": r["title"],
        "date": recorded_date,
        "date_precision": precision,
        "date_basis": r.get("date_basis"),
        "source_tokens": r["source_tokens"],
        "representation": r.get("representation"),
    })

precisions = Counter(
    r["date_precision"] or "unknown"
    for r in background
)

bases = Counter(
    r["date_basis"] or "unknown"
    for r in background
)

day_dated = sorted(
    [
        r for r in background
        if r["date_precision"] == "day"
    ],
    key=lambda r: (
        r["date"],
        r["manuscript_id"]
    )
)

cutoffs = [
    "2026-08-29",
    "2026-08-30",
    "2026-09-01",
    "2026-10-01",
    "2026-11-01",
    "2026-11-02",
    "2026-11-03",
    "2026-12-01",
    "2026-12-13",
]

snapshots = []

for cutoff in cutoffs:

    eligible = [
        r for r in day_dated
        if r["date"] < cutoff
    ]

    snapshots.append({
        "cutoff": cutoff,
        "background_population": len(eligible),
        "background_matrix_rows": [
            r["matrix_row"] for r in eligible
        ],
        "background_source_tokens": sum(
            r["source_tokens"] for r in eligible
        ),
    })

for earlier, later in zip(
    snapshots, snapshots[1:]
):
    assert set(
        earlier["background_matrix_rows"]
    ) <= set(
        later["background_matrix_rows"]
    )

same_day = [
    r for r in day_dated
    if r["date"] == "2026-08-29"
]

result = {
    "experiment": "chronological-background-v1",
    "date_policy": "strictly_preceding_day_dated",
    "background_population": len(background),
    "day_dated_population": len(day_dated),
    "excluded_imprecise_population": (
        len(background) - len(day_dated)
    ),
    "date_precision_counts": dict(precisions),
    "date_basis_counts": dict(bases),
    "inputs": {
        str(p): sha256(p)
        for p in (INDEX, MEMBERSHIP, GEOMETRY)
    },
    "same_day_background": same_day,
    "snapshots": snapshots,
    "background": background,
}

path = OUT / "chronological-background.json"

path.write_text(
    json.dumps(result, indent=2, allow_nan=False)
    + "\n"
)

print("Background population:", len(background))
print("Date precisions:", dict(precisions))
print("Date bases:", dict(bases))

print("\nStrictly preceding populations:")

for r in snapshots:
    print(
        r["cutoff"],
        f"{r['background_population']:5d}",
        f"{r['background_source_tokens']:12d} tokens"
    )

print("\nUnrelated manuscripts dated August 29:")

for r in same_day:
    print(
        r["matrix_row"],
        r["source_tokens"],
        r["title"]
    )

print("\nManifest SHA256:", sha256(path))
print("Output:", path)
