#!/usr/bin/env python3

import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent

INVENTORY = ROOT / "metadata/classification-inventory-v2.jsonl"
CACHE = ROOT / "manuscript-categories/v1/granite4.1-3b"
OUTPUT = ROOT / "metadata/classification-audit-v1.json"

ARRAY_FIELDS = [
    "domains",
    "conceptual_families",
    "formal_frameworks",
    "methodologies",
    "distinctive_terminology",
    "research_questions",
    "central_claims",
]

SCALAR_FIELDS = [
    "document_type",
    "epistemic_status",
]

inventory = [
    json.loads(line)
    for line in INVENTORY.read_text().splitlines()
    if line.strip()
]

ids = {r["manuscript_id"] for r in inventory}
assert len(ids) == len(inventory)

counts = Counter()
origins = Counter()
sources = Counter()
issues = []

for record in inventory:

    mid = record["manuscript_id"]
    path = CACHE / f"{mid}.json"

    if not record.get("passage", "").strip():
        counts["insufficient_text"] += 1

        if path.exists():
            issues.append({
                "manuscript_id": mid,
                "issue": "unexpected_classification",
            })

        continue

    counts["eligible"] += 1

    if not path.is_file():
        counts["missing"] += 1
        issues.append({
            "manuscript_id": mid,
            "title": record["title"],
            "issue": "missing_classification",
        })
        continue

    try:
        category = json.loads(path.read_text())
    except Exception as exc:
        counts["invalid_json"] += 1
        issues.append({
            "manuscript_id": mid,
            "issue": str(exc),
        })
        continue

    errors = []

    if category.get("manuscript_id") != mid:
        errors.append("manuscript_id_mismatch")

    if category.get("passage_sha256") != record.get("passage_sha256"):
        errors.append("passage_hash_mismatch")

    if category.get("title") != record["title"]:
        errors.append("inference_title_mismatch")

    if category.get("model") != "granite4.1:3b":
        errors.append("model_mismatch")

    for field in ARRAY_FIELDS:
        value = category.get(field)

        if not isinstance(value, list) or not all(
            isinstance(item, str) for item in value
        ):
            errors.append(f"invalid_field:{field}")

    for field in SCALAR_FIELDS:
        if not isinstance(category.get(field), str):
            errors.append(f"invalid_field:{field}")

    if errors:
        counts["invalid_classification"] += 1
        issues.append({
            "manuscript_id": mid,
            "title": record["title"],
            "errors": errors,
        })
        continue

    counts["valid"] += 1

    origins[category.get("classification_origin", "unknown")] += 1
    sources[record.get("source_type", "unknown")] += 1

cache_ids = {p.stem for p in CACHE.glob("*.json")}
orphans = sorted(cache_ids - ids)

report = {
    "inventory_records": len(inventory),
    "cache_files": len(cache_ids),
    "counts": dict(counts),
    "classification_origins": dict(origins),
    "source_types": dict(sources),
    "orphaned_cache_records": orphans,
    "issues": issues,
}

OUTPUT.write_text(
    json.dumps(report, indent=2, ensure_ascii=False) + "\n"
)

print("CLASSIFICATION AUDIT")
print("=" * 60)

for key, value in report.items():
    print(f"\n{key}:")
    print(json.dumps(value, indent=2, ensure_ascii=False))

print("\nReport:", OUTPUT)

if issues or counts["valid"] != counts["eligible"]:
    raise SystemExit(1)
