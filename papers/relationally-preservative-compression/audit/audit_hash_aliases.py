#!/usr/bin/env python3

import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent

ledger = json.loads(
    (HERE / "dependency-ledger.json").read_text(
        encoding="utf-8"
    )
)

index = defaultdict(list)

for artifact in ledger["artifacts"]:
    if artifact["status"] == "verified":
        index[artifact["actual_sha256"]].append(
            artifact["path"]
        )

resolved = []
remaining = []

for reference in ledger["unresolved_hashes"]:
    record = dict(reference)

    matches = sorted(
        index.get(reference["sha256"], [])
    )

    record["matching_verified_paths"] = matches

    if matches:
        resolved.append(record)
    else:
        remaining.append(record)

report = {
    "resolved_hash_aliases": len(resolved),
    "remaining_unresolved_hashes": len(remaining),
    "distinct_remaining_digests": len({
        record["sha256"]
        for record in remaining
    }),
    "resolved": resolved,
    "remaining": remaining,
}

destination = HERE / "hash-alias-audit.json"

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

print(json.dumps({
    key: value
    for key, value in report.items()
    if key not in {"resolved", "remaining"}
}, indent=2))

print("Report:", destination)
