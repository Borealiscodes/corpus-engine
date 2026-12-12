#!/usr/bin/env python3

"""Locate and validate cached historical manuscript texts."""

import hashlib
import json
from collections import Counter
from pathlib import Path

BASE = Path("experiments/similarity-sensitive-geometry")

PROVENANCE = BASE / "results/antigravity-provenance-v1"

REGISTRY = Path(
    "experiments/comprehensive-topic-geometry/"
    "registry/pdf-text-registry.jsonl"
)

audit = json.loads(
    (PROVENANCE / "artifact-fidelity-audit.json").read_text()
)

registry = {}

with REGISTRY.open() as f:
    for line in f:
        r = json.loads(line)
        registry.setdefault(r["pdf_sha256"], []).append(r)

results = []

for member in audit:

    if member["status"] != "later_developed_artifact":
        continue

    matches = []

    for artifact in member["august_artifacts"]:

        if artifact["format"] != ".pdf":
            continue

        for record in registry.get(artifact["sha256"], []):

            text_path = Path(record.get("text_path") or "")

            exists = text_path.is_file()

            observed_hash = (
                hashlib.sha256(text_path.read_bytes()).hexdigest()
                if exists else None
            )

            verified = (
                exists
                and observed_hash == record.get("text_sha256")
                and record.get("status") == "extracted"
            )

            matches.append({
                "historical_path": artifact["path"],
                "pdf_sha256": artifact["sha256"],
                "text_path": str(text_path),
                "expected_text_sha256": record.get("text_sha256"),
                "observed_text_sha256": observed_hash,
                "verified": verified,
                "words": record.get("words"),
                "characters": record.get("characters"),
                "pages": record.get("pages"),
                "replacement_characters": record.get(
                    "replacement_characters"
                )
            })

    verified = [r for r in matches if r["verified"]]

    distinct_texts = {
        r["observed_text_sha256"] for r in verified
    }

    if not verified:
        status = "requires_extraction"
    elif len(distinct_texts) == 1:
        status = "verified_cached_text"
    else:
        status = "multiple_historical_text_variants"

    result = {
        "subject": member["subject"],
        "manuscript_id": member["manuscript_id"],
        "matrix_row": member["matrix_row"],
        "status": status,
        "distinct_verified_texts": len(distinct_texts),
        "matches": matches
    }

    results.append(result)

    print(
        f"{member['subject']:32s}",
        f"matches={len(matches):2d}",
        f"verified={len(verified):2d}",
        f"texts={len(distinct_texts):2d}",
        status
    )

    for r in verified:
        print(
            " ",
            r["historical_path"],
            r["words"],
            r["observed_text_sha256"][:16]
        )

assert len(results) == 11

print("\nClassification counts:")

for status, count in Counter(
    r["status"] for r in results
).most_common():
    print(count, status)

output = PROVENANCE / "historical-text-cache-audit.json"

output.write_text(
    json.dumps(results, indent=2) + "\n"
)

print("\nOutput:", output)
