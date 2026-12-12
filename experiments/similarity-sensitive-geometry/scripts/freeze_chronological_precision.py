#!/usr/bin/env python3

"""Construct alternative chronological membership policies."""

import calendar
import hashlib
import json

from datetime import date
from pathlib import Path

BASE = Path("experiments/similarity-sensitive-geometry")

OUT = BASE / "results/chronological-enrichment-v1"
SOURCE = OUT / "chronological-background.json"

data = json.loads(SOURCE.read_text())


def date_interval(record):

    value = record["date"]
    precision = record["date_precision"]

    assert value is not None

    if precision == "day":

        d = date.fromisoformat(value)
        return d, d

    if precision == "month":

        year, month = map(int, value[:7].split("-"))

        last = calendar.monthrange(year, month)[1]

        return (
            date(year, month, 1),
            date(year, month, last),
        )

    if precision == "year":

        year = int(value[:4])

        return (
            date(year, 1, 1),
            date(year, 12, 31),
        )

    raise ValueError(
        f"Unsupported date precision: {precision}"
    )


background = data["background"]

assert len(background) == 1344

intervals = {}

for r in background:

    row = int(r["matrix_row"])
    lower, upper = date_interval(r)

    assert lower <= upper

    intervals[row] = (lower, upper)

assert len(intervals) == 1344

result = {
    "experiment": "chronological-precision-v1",
    "source_sha256": hashlib.sha256(
        SOURCE.read_bytes()
    ).hexdigest(),
    "date_intervals": [
        {
            "matrix_row": row,
            "earliest": lower.isoformat(),
            "latest": upper.isoformat(),
        }
        for row, (lower, upper)
        in sorted(intervals.items())
    ],
    "snapshots": [],
}

print(
    f"{'Cutoff':12s}"
    f"{'Day':>7s}"
    f"{'Certain':>10s}"
    f"{'Possible':>10s}"
    f"{'Ambiguous':>11s}"
)

previous = {
    "day": set(),
    "certain": set(),
    "possible": set(),
}

for snapshot in data["snapshots"]:

    cutoff = date.fromisoformat(snapshot["cutoff"])

    day = set(snapshot["background_matrix_rows"])

    certain = {
        row
        for row, (_, upper) in intervals.items()
        if upper < cutoff
    }

    possible = {
        row
        for row, (lower, _) in intervals.items()
        if lower < cutoff
    }

    reconstructed_day = {
        int(r["matrix_row"])
        for r in background
        if r["date_precision"] == "day"
        and intervals[int(r["matrix_row"])][0] < cutoff
    }

    assert day == reconstructed_day
    assert day <= certain <= possible

    policies = {
        "day": day,
        "certain": certain,
        "possible": possible,
    }

    for label, population in policies.items():

        assert previous[label] <= population
        previous[label] = population

    record = {
        "cutoff": cutoff.isoformat(),
        "populations": {
            label: {
                "population": len(population),
                "matrix_rows": sorted(population),
            }
            for label, population in policies.items()
        },
        "ambiguous_rows": sorted(possible - certain),
        "certain_additions": sorted(certain - day),
        "possible_additions": sorted(possible - day),
    }

    result["snapshots"].append(record)

    print(
        f"{cutoff.isoformat():12s}"
        f"{len(day):7d}"
        f"{len(certain):10d}"
        f"{len(possible):10d}"
        f"{len(possible-certain):11d}"
    )

path = OUT / "chronological-precision.json"

path.write_text(
    json.dumps(result, indent=2, allow_nan=False)
    + "\n"
)

print("\nOutput:", path)
print("SHA256:", hashlib.sha256(path.read_bytes()).hexdigest())
