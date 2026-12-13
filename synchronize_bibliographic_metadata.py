#!/usr/bin/env python3

import hashlib
import json
import subprocess
import unicodedata
import re

from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parent
BIB = ROOT.parent / "corpus-inventory"
META = ROOT / "metadata"

REGISTRY = (
    ROOT / "experiments/comprehensive-topic-geometry"
    / "registry/manuscripts-v4.jsonl"
)

INVENTORY = META / "classification-inventory-v2.jsonl"

CHRONOLOGY = (
    BIB / "chronology/derived/augmented-chronology-v11.jsonl"
)

CORRECTIONS = (
    BIB / "chronology/artifacts/authorial-title-corrections.jsonl"
)

OUTPUT = META / "classification-inventory-v3.jsonl"
CROSSWALK = META / "bibliographic-crosswalk-v1.jsonl"
REPORT = META / "bibliographic-synchronization-report.txt"
DUPLICATES = META / "bibliographic-duplicate-candidates-v1.jsonl"


def load(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_jsonl(path, records):
    temporary = path.with_suffix(path.suffix + ".tmp")

    with temporary.open("w", encoding="utf-8") as out:
        for record in records:
            out.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )

    temporary.replace(path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(title):
    title = unicodedata.normalize("NFKC", title).casefold()
    return " ".join(re.findall(r"\w+", title))


def duplicate_key(title):
    # Remove obvious typographical dimension contamination.
    title = re.sub(
        r"\b\d+(?:\.\d+)?\s*(?:pt|em|ex|cm|mm)\b",
        "",
        title,
        flags=re.I
    )
    return normalize(title)


revision = subprocess.check_output(
    ["git", "-C", str(BIB), "rev-parse", "HEAD"],
    text=True
).strip()

registry = {
    r["manuscript_id"]: r
    for r in load(REGISTRY)
}

inventory = load(INVENTORY)
chronology = load(CHRONOLOGY)
corrections = load(CORRECTIONS)

artifact_index = defaultdict(set)

for index, group in enumerate(chronology):
    for aid in group.get("artifact_ids", []):
        artifact_index[aid].add(index)


def correction_matches(correction, mid, artifacts):

    prefix = correction.get("manuscript_id_prefix")

    if prefix and mid.startswith(prefix):
        return True

    if correction.get("manuscript_id") == mid:
        return True

    for occurrence in correction.get("occurrences", []):

        if occurrence.get("manuscript_id") == mid:
            return True

        ids = set(occurrence.get("artifact_ids", []))

        if occurrence.get("artifact_id"):
            ids.add(occurrence["artifact_id"])

        if ids & artifacts:
            return True

    return False


counts = Counter()
crosswalk = []
results = []
report = []

for record in inventory:

    mid = record["manuscript_id"]
    original_title = record["title"]

    source = registry.get(mid, {})
    artifacts = set(source.get("artifact_ids", []))

    if record.get("pdf_sha256"):
        artifacts.add("pdf:" + record["pdf_sha256"])

    matches = set()

    for aid in artifacts:
        matches.update(artifact_index.get(aid, set()))

    groups = [chronology[i] for i in sorted(matches)]

    matched_corrections = [
        c for c in corrections
        if correction_matches(c, mid, artifacts)
    ]

    corrected_titles = {
        c["corrected_title"]
        for c in matched_corrections
        if c.get("corrected_title")
    }

    chronology_titles = {
        g["title"]
        for g in groups
        if g.get("title")
    }

    canonical_title = original_title
    title_basis = "original_registry"

    if len(corrected_titles) == 1:
        canonical_title = next(iter(corrected_titles))
        title_basis = "explicit_authorial_correction"

    elif len(corrected_titles) > 1:
        title_basis = "conflicting_authorial_corrections"

    elif len(chronology_titles) == 1:
        canonical_title = next(iter(chronology_titles))
        title_basis = "shared_artifact_chronology"

    elif len(chronology_titles) > 1:
        title_basis = "conflicting_chronology_titles"

    if len(groups) == 1:
        match_status = "unique_chronology_match"
    elif len(groups) > 1:
        match_status = "multiple_chronology_matches"
    else:
        match_status = "no_artifact_match"

    counts[match_status] += 1
    counts[title_basis] += 1

    entry = {
        "manuscript_id": mid,
        "original_title": original_title,
        "canonical_title": canonical_title,
        "title_basis": title_basis,
        "match_status": match_status,
        "artifact_ids": sorted(artifacts),
        "chronology_matches": [
            {
                "title": g.get("title"),
                "artifact_ids": g.get("artifact_ids", []),
                "chronological_start":
                    g.get("chronological_start"),
                "chronological_end":
                    g.get("chronological_end"),
                "chronological_precision":
                    g.get("chronological_precision"),
                "chronological_basis":
                    g.get("chronological_basis"),
                "composition_date_verified":
                    g.get("composition_date_verified"),
            }
            for g in groups
        ],
        "authorial_corrections": matched_corrections,
        "bibliography_revision": revision,
    }

    crosswalk.append(entry)

    # Preserve the actual inference title and passage.
    # Canonical bibliographic metadata is supplementary.

    updated = {
        **record,
        "canonical_title": canonical_title,
        "canonical_title_basis": title_basis,
        "bibliographic_match_status": match_status,
        "bibliography_revision": revision,
    }

    if len(groups) == 1:
        g = groups[0]

        updated["bibliographic_date"] = {
            "start": g.get("chronological_start"),
            "end": g.get("chronological_end"),
            "precision": g.get("chronological_precision"),
            "basis": g.get("chronological_basis"),
            "composition_date_verified":
                g.get("composition_date_verified"),
        }

    results.append(updated)

    if canonical_title != original_title:

        counts["titles_changed"] += 1

        report.append(
            f"TITLE CORRECTION [{title_basis}]\n"
            f"  ID: {mid}\n"
            f"  OLD: {original_title}\n"
            f"  NEW: {canonical_title}\n"
        )


# Identify possible duplicate identities without merging them.

title_groups = defaultdict(list)

for record in results:
    key = duplicate_key(record["canonical_title"])

    if key:
        title_groups[key].append(record)

duplicates = []

for key, members in sorted(title_groups.items()):

    if len(members) < 2:
        continue

    candidate = {
        "normalized_title": key,
        "status": "requires_identity_review",
        "members": [
            {
                "manuscript_id": r["manuscript_id"],
                "original_title": r["title"],
                "canonical_title": r["canonical_title"],
                "date": r.get("date"),
                "bibliographic_date": r.get("bibliographic_date"),
                "text_path": r.get("text_path"),
                "text_sha256": r.get("text_sha256"),
                "source_type": r.get("source_type"),
            }
            for r in members
        ],
    }

    duplicates.append(candidate)

    report.append(
        "POSSIBLE DUPLICATE\n"
        + "\n".join(
            f"  {r['manuscript_id'][:16]}: "
            f"{r['canonical_title']}"
            for r in members
        )
        + "\n"
    )

assert len(results) == len(inventory)

assert len({
    r["manuscript_id"] for r in results
}) == len(inventory)

for old, new in zip(inventory, results):
    assert old["manuscript_id"] == new["manuscript_id"]
    assert old["title"] == new["title"]
    assert old.get("passage") == new.get("passage")
    assert old.get("passage_sha256") == new.get("passage_sha256")

write_jsonl(OUTPUT, results)
write_jsonl(CROSSWALK, crosswalk)
write_jsonl(DUPLICATES, duplicates)

summary = [
    "BIBLIOGRAPHIC SYNCHRONIZATION",
    "=" * 72,
    f"Bibliography revision: {revision}",
    f"Chronology SHA256: {digest(CHRONOLOGY)}",
    f"Correction ledger SHA256: {digest(CORRECTIONS)}",
    f"Source inventory SHA256: {digest(INVENTORY)}",
    f"Chronology records: {len(chronology)}",
    f"Classification records: {len(inventory)}",
    f"Authorial corrections: {len(corrections)}",
    "",
]

for key, count in counts.most_common():
    summary.append(f"{key:45s} {count:6,d}")

summary.extend([
    "",
    f"Duplicate candidate groups: {len(duplicates)}",
    "Manuscripts removed: 0",
    "Inference passages modified: 0",
    "",
])

REPORT.write_text(
    "\n".join(summary + report),
    encoding="utf-8"
)

print("\n".join(summary))

print("Inventory:", OUTPUT)
print("Crosswalk:", CROSSWALK)
print("Duplicate candidates:", DUPLICATES)
print("Report:", REPORT)
