#!/usr/bin/env python3

"""Distinguish programme membership from historical text fidelity."""

import json
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path("experiments/similarity-sensitive-geometry")

OUT = BASE / "results/antigravity-provenance-v1"

manifest = json.loads(
    (OUT / "membership-manifest.json").read_text()
)

inventories = {
    "august": json.loads(
        (OUT / "august_original.json").read_text()
    ),
    "november": json.loads(
        (OUT / "november_development.json").read_text()
    )
}

by_hash = defaultdict(list)
by_subject = defaultdict(list)

for phase, records in inventories.items():
    for record in records:

        entry = {
            **record,
            "phase": phase
        }

        by_hash[record["sha256"]].append(entry)

        by_subject[record["subject"]].append(entry)

results = []

for member in manifest["members"]:

    artifact = member.get("selected_artifact_id") or ""
    digest = artifact.rsplit(":", 1)[-1]

    selected = by_hash.get(digest, [])

    august = [
        r for r in by_subject[member["subject"]]
        if r["phase"] == "august"
    ]

    selected_phases = {
        r["phase"] for r in selected
    }

    selected_layers = {
        r["layer"] for r in selected
    }

    if member["population"] == "A0-original":

        if "august" in selected_phases:
            status = "historically_exact"

        elif "developed" in selected_layers:
            status = "later_developed_artifact"

        elif selected:
            status = "later_artifact_requires_text_comparison"

        else:
            status = "unresolved_selected_artifact"

    else:

        if (
            "november" in selected_phases
            and "august" not in selected_phases
            and "developed" in selected_layers
        ):
            status = "developed_exact"
        else:
            status = "developed_requires_review"

    result = {
        "manuscript_id": member["manuscript_id"],
        "matrix_row": member["matrix_row"],
        "subject": member["subject"],
        "population": member["population"],
        "selected_artifact_id": artifact,
        "status": status,
        "selected_matches": selected,
        "august_artifacts": august
    }

    results.append(result)

    if status in {
        "historically_exact",
        "developed_exact"
    }:
        continue

    print("\nSubject:", member["subject"])
    print("Population:", member["population"])
    print("Status:", status)
    print("Selected artifact:", artifact)

    print("Selected historical paths:")

    for r in selected:
        print(
            " ",
            r["phase"],
            r["path"],
            r["bytes"],
            r["sha256"][:16]
        )

    print("Available August artifacts:")

    for r in august:
        print(
            " ",
            r["path"],
            r["bytes"],
            r["sha256"][:16]
        )

print("\nClassification counts:")

for status, count in Counter(
    r["status"] for r in results
).most_common():
    print(count, status)

(OUT / "artifact-fidelity-audit.json").write_text(
    json.dumps(results, indent=2) + "\n"
)
