
import json
import hashlib
from pathlib import Path
from collections import Counter

ROOT = Path.home() / "corpus-engine"
A = ROOT / "experiments/chronological-abstracts"

REGISTRY = A / "registry/frontier-input-v3.jsonl"
OUT = A / "registry/abstract-source-reconciliation-v1.jsonl"
REPORT = A / "registry/abstract-source-reconciliation-v1-summary.json"

assert not OUT.exists()
assert not REPORT.exists()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

registry = [
    json.loads(line)
    for line in REGISTRY.read_text().splitlines()
    if line.strip()
]

assert len(registry) == 1482

registry_sha = digest(REGISTRY)

by_old_index = {
    r["previous_chronology_index"]: r
    for r in registry
    if r["previous_chronology_index"] is not None
}

assert len(by_old_index) == 1473

records = []
counts = Counter()

for path in sorted(
    (A / "abstracts").glob("*/results/*.json")
):
    result = json.loads(path.read_text())

    index = result["chronology_index"]
    row = by_old_index.get(index)

    assert row is not None, path

    assert result["chronology_sha256"] == (
        row["previous_chronology_sha256"]
    ), path

    selected = row.get("selected") or {}

    unchanged = (
        result["source_sha256"] == selected.get("sha256")
    )

    status = (
        "source_unchanged"
        if unchanged
        else "source_superseded_requires_review"
    )

    records.append({
        "version": "abstract-source-reconciliation-v1",
        "previous_chronology_index": index,
        "chronology_index": row["chronology_index"],
        "previous_chronology_sha256": (
            result["chronology_sha256"]
        ),
        "chronology_sha256": row["chronology_sha256"],
        "title": row["title"],
        "display_title": row["display_title"],
        "artifact_ids": row["artifact_ids"],
        "abstract_result_path": str(path.relative_to(ROOT)),
        "abstract_result_sha256": digest(path),
        "abstract_source_sha256": result["source_sha256"],
        "selected_source_sha256": selected.get("sha256"),
        "prompt_sha256": result.get("prompt_sha256"),
        "requested_model": result.get("requested_model"),
        "response_model": result.get("response_model"),
        "source_assessment": result.get("source_assessment"),
        "abstract_present": bool(result.get("abstract")),
        "source_continuity_verified": unchanged,
        "semantic_adequacy_verified": False,
        "supplement_adequacy_reviewed": False,
        "reconciliation_status": status,
        "original_result_modified": False,
        "successor_registry_sha256": registry_sha,
    })

    counts[status] += 1

assert len(records) == 144
assert counts["source_unchanged"] == 141
assert counts["source_superseded_requires_review"] == 3

assert {
    r["previous_chronology_index"]
    for r in records
    if not r["source_continuity_verified"]
} == {85, 98, 103}

with OUT.open("x") as f:
    for row in records:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

report = {
    "version": "abstract-source-reconciliation-v1",
    "observations": len(records),
    "reconciliation_counts": dict(counts),
    "abstracts_present": sum(
        r["abstract_present"] for r in records
    ),
    "original_results_modified": 0,
    "paid_inference_requests": 0,
    "successor_registry_sha256": registry_sha,
    "output_sha256": digest(OUT),
}

with REPORT.open("x") as f:
    json.dump(report, f, indent=2)
    f.write("\n")

print(json.dumps(report, indent=2))

