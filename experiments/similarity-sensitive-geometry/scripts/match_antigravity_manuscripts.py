#!/usr/bin/env python3

"""Match historical programme artifacts to corpus manuscripts."""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HOME = Path.home()

BASE = Path("experiments/similarity-sensitive-geometry")

OUT = BASE / "results/antigravity-provenance-v1"

RUN = Path(
    "experiments/comprehensive-topic-geometry/"
    "embeddings/comprehensive-fulltext-geometry-v1/"
    "a57dfb4a3a984491/full"
)

INDEX = (
    RUN / "corrected-metadata-v1/manuscript-index.json"
)

PROVENANCE = (
    HOME / "corpus-inventory/chronology/artifacts/"
    "manuscript-provenance-v5.jsonl"
)


def normalize_title(title):
    title = unicodedata.normalize("NFKC", title)
    title = title.casefold()
    title = re.sub(r"[\W_]+", " ", title)
    return " ".join(title.split())


def load_jsonl(path):
    with path.open() as f:
        return [
            json.loads(line)
            for line in f
            if line.strip()
        ]


def main():
    original = json.loads(
        (OUT / "august_original.json").read_text()
    )

    developed = json.loads(
        (OUT / "november_development.json").read_text()
    )

    provenance = load_jsonl(PROVENANCE)
    manuscripts = json.loads(INDEX.read_text())

    historical_hashes = defaultdict(list)

    for phase, records in [
        ("august", original),
        ("november", developed)
    ]:
        for r in records:
            historical_hashes[r["sha256"]].append({
                "phase": phase,
                "path": r["path"],
                "subject": r["subject"],
                "volume": r["volume"],
                "format": r["format"]
            })

    titles = defaultdict(list)
    source_hashes = defaultdict(list)

    programme_provenance = []

    for r in provenance:
        occurrences = [
            o for o in r.get("source_occurrences", [])
            if "antigravity" in Path(
                o.get("path", "")
            ).parts
        ]

        if not occurrences:
            continue

        hashes = {
            r.get("document_id", "")
        }

        for o in occurrences:
            if o.get("exact_source_match"):
                hashes.add(o.get("observed_sha256", ""))

        evidence = []

        for h in sorted(hashes):
            evidence.extend(historical_hashes.get(h, []))

        entry = {
            "document_id": r.get("document_id"),
            "title": r.get("title", ""),
            "source_paths": [
                o.get("path") for o in occurrences
            ],
            "historical_source_matches": evidence
        }

        programme_provenance.append(entry)

        titles[
            normalize_title(entry["title"])
        ].append(entry)

        for h in hashes:
            if h:
                source_hashes[h].append(entry)

    candidates = []

    for r in manuscripts:
        artifacts = set(r.get("artifact_ids", []))

        if r.get("selected_artifact_id"):
            artifacts.add(r["selected_artifact_id"])

        exact_matches = []

        for artifact in sorted(artifacts):
            digest = artifact.rsplit(":", 1)[-1]
            exact_matches.extend(
                historical_hashes.get(digest, [])
            )

        title_matches = titles.get(
            normalize_title(r.get("title", "")), []
        )

        if not exact_matches and not title_matches:
            continue

        if exact_matches:
            classification = "exact_artifact_hash"
        elif len(title_matches) == 1:
            classification = "unique_provenance_title"
        else:
            classification = "ambiguous_provenance_title"

        candidates.append({
            "manuscript_id": r["manuscript_id"],
            "matrix_row": r.get("matrix_row"),
            "title": r.get("title"),
            "date": r.get("date"),
            "date_basis": r.get("date_basis"),
            "date_precision": r.get("date_precision"),
            "source_status": r.get("source_status"),
            "source_tokens": r.get("source_tokens"),
            "representation": r.get("representation"),
            "classification": classification,
            "exact_artifact_matches": exact_matches,
            "title_provenance_matches": title_matches
        })

    print("Programme provenance records:",
          len(programme_provenance))

    print("Corpus candidates:", len(candidates))

    print("\nClassification frequencies:")

    for key, count in Counter(
        r["classification"] for r in candidates
    ).most_common():
        print(count, key)

    print("\nCandidate dates:")

    for key, count in Counter(
        r["date"] for r in candidates
    ).most_common():
        print(count, key)

    print("\nCandidate source statuses:")

    for key, count in Counter(
        r["source_status"] for r in candidates
    ).most_common():
        print(count, key)

    print("\nCandidate manuscripts:")

    for r in candidates:
        phases = sorted({
            e["phase"]
            for e in r["exact_artifact_matches"]
        })

        print(
            r["date"],
            r["classification"],
            ",".join(phases) or "title-only",
            r["title"]
        )

    print("\nAugust 29 manuscripts without programme matches:")

    matched = {
        r["manuscript_id"] for r in candidates
    }

    for r in manuscripts:
        if (
            r.get("date") == "2026-08-29"
            and r["manuscript_id"] not in matched
        ):
            print(
                r.get("source_tokens"),
                r["title"]
            )

    (OUT / "programme-provenance.json").write_text(
        json.dumps(programme_provenance, indent=2) + "\n"
    )

    (OUT / "membership-candidates.json").write_text(
        json.dumps(candidates, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
