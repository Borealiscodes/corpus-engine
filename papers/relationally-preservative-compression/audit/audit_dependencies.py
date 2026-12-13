#!/usr/bin/env python3

import hashlib
import json
import re
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

RESULTS = (
    ROOT
    / "experiments"
    / "similarity-sensitive-geometry"
    / "results"
)

OUT = Path(__file__).resolve().parent

SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")

NAMES = {
    "summary.json",
    "construction-summary.json",
    "augmentation-summary.json",
}

references = defaultdict(list)
summaries = []
unresolved = []


def digest(path):
    h = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            h.update(block)

    return h.hexdigest()


def normalize(value):
    path = Path(value)

    if not path.is_absolute():
        return path.as_posix()

    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        pass

    marker = "/corpus-engine/"

    if marker in value:
        return value.split(marker, 1)[1]

    return value


def scan_hashes(node, source, trail=()):
    if isinstance(node, dict):
        for key, value in node.items():
            current = trail + (str(key),)

            if isinstance(value, str) and SHA256.fullmatch(value):
                if "/" in key or Path(key).suffix in {
                    ".json", ".jsonl", ".npy", ".npz",
                    ".csv", ".tsv", ".txt", ".parquet",
                }:
                    references[normalize(key)].append({
                        "summary": source,
                        "field": ".".join(current),
                        "expected_sha256": value.lower(),
                    })
                else:
                    unresolved.append({
                        "summary": source,
                        "field": ".".join(current),
                        "sha256": value.lower(),
                    })
            else:
                scan_hashes(value, source, current)

    elif isinstance(node, list):
        for i, value in enumerate(node):
            scan_hashes(value, source, trail + (str(i),))


assert RESULTS.is_dir(), RESULTS

for path in sorted(RESULTS.rglob("*.json")):
    if path.name not in NAMES:
        continue

    stage = path.parent.name

    if not (
        stage.startswith("programme-")
        or stage.startswith("preceding-geometry")
        or "chronological-factorial" in stage
    ):
        continue

    source = path.relative_to(ROOT).as_posix()

    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)

    summaries.append({
        "path": source,
        "sha256": digest(path),
    })

    scan_hashes(data, source)


ledger = []

for name, refs in sorted(references.items()):
    path = ROOT / name

    expected = sorted({
        ref["expected_sha256"]
        for ref in refs
    })

    actual = digest(path) if path.is_file() else None

    if len(expected) > 1:
        status = "conflicting-recorded-hashes"
    elif actual is None:
        status = "missing"
    elif actual == expected[0]:
        status = "verified"
    else:
        status = "hash-mismatch"

    ledger.append({
        "path": name,
        "status": status,
        "expected_sha256": expected,
        "actual_sha256": actual,
        "reference_count": len(refs),
        "references": refs,
    })


report = {
    "summary_files": len(summaries),
    "unique_artifact_paths": len(ledger),
    "recorded_dependency_references": sum(
        item["reference_count"]
        for item in ledger
    ),
    "unresolved_hash_fields": len(unresolved),
    "status_counts": dict(
        Counter(item["status"] for item in ledger)
    ),
    "summaries": summaries,
    "artifacts": ledger,
    "unresolved_hashes": unresolved,
}

destination = OUT / "dependency-ledger.json"

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

print(json.dumps({
    key: value
    for key, value in report.items()
    if key not in {
        "summaries",
        "artifacts",
        "unresolved_hashes",
    }
}, indent=2))

print("\n=== DISCOVERED SUMMARIES ===")

for item in summaries:
    print(item["path"])

print("\n=== NONVERIFIED ARTIFACTS ===")

for item in ledger:
    if item["status"] != "verified":
        print(
            item["status"],
            item["path"],
            sep="\t",
        )

print("\n=== UNRESOLVED HASH FIELD TYPES ===")

for field, count in sorted(Counter(
    item["field"]
    for item in unresolved
).items()):
    print(count, field)

print("\nLedger:", destination)
