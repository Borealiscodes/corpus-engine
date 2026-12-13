#!/usr/bin/env python3

import json
from pathlib import Path
from collections import Counter

PAPER = Path(__file__).resolve().parent.parent
ROOT = PAPER.parents[1]

RESULTS = (
    ROOT
    / "experiments"
    / "similarity-sensitive-geometry"
    / "results"
)

OUT = PAPER / "audit"

ledger = json.loads(
    (OUT / "dependency-ledger.json").read_text()
)

records = []
counts = Counter()


def walk(node, trail, source):
    if isinstance(node, bool):
        return

    if isinstance(node, (int, float)):
        records.append({
            "file": source,
            "field": ".".join(trail),
            "value": node,
        })

        counts[source] += 1

    elif isinstance(node, dict):
        for key, value in node.items():
            walk(value, trail + [str(key)], source)

    elif isinstance(node, list):
        for i, value in enumerate(node):
            walk(value, trail + [str(i)], source)


paths = {
    item["path"]
    for item in ledger["summaries"]
}

for item in ledger["artifacts"]:
    if (
        item["status"] == "verified"
        and item["path"].endswith(".json")
        and "/results/" in item["path"]
    ):
        paths.add(item["path"])

for source in sorted(paths):
    path = ROOT / source

    if not path.is_file():
        continue

    data = json.loads(
        path.read_text(encoding="utf-8")
    )

    walk(data, [], source)

destination = OUT / "experimental-values.json"

destination.write_text(
    json.dumps(records, indent=2) + "\n",
    encoding="utf-8",
)

print("=== EXPERIMENTAL NUMERICAL INVENTORY ===")
print("JSON artifacts inspected:", len(paths))
print("Artifacts with numerical values:", len(counts))
print("Numerical fields extracted:", len(records))
print("Inventory:", destination)

print("\n=== LARGEST NUMERICAL ARTIFACTS ===")

for file, count in counts.most_common(20):
    print(f"{count:8d}  {file}")
