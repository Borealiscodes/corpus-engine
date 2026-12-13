#!/usr/bin/env python3

import json
from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parent
META = ROOT / "metadata"
OUTPUT = ROOT / "catalogue"

OUTPUT.mkdir(parents=True, exist_ok=True)


def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]


inventory = load_jsonl(
    META / "classification-inventory-v3.jsonl"
)

semantic = {
    r["manuscript_id"]: r
    for r in load_jsonl(
        META / "semantic-reconciliation-v1"
        / "reconciled-manuscript-index.jsonl"
    )
}

propositions = {
    r["manuscript_id"]: r
    for r in load_jsonl(
        META / "semantic-vocabulary-v1"
        / "propositional-index.jsonl"
    )
}

concept_memberships = json.loads(
    (
        META / "semantic-incidence-v1"
        / "structural-concept-memberships.json"
    ).read_text(encoding="utf-8")
)

concepts_by_manuscript = defaultdict(list)

for concept, ids in concept_memberships.items():

    for mid in ids:
        concepts_by_manuscript[mid].append(concept)


FIELDS = [
    "domains",
    "conceptual_families",
    "formal_frameworks",
    "methodologies",
    "distinctive_terminology",
    "document_type",
    "epistemic_status",
]

records = []
counts = Counter()

for r in inventory:

    mid = r["manuscript_id"]

    s = semantic.get(mid, {})
    p = propositions.get(mid, {})

    bibliographic_date = (
        r.get("bibliographic_date") or {}
    )

    date = (
        bibliographic_date.get("start")
        or r.get("date")
        or ""
    )

    summary_path = (
        ROOT / "classification-summaries/v1"
        / "granite4.1-3b"
        / f"{mid}.json"
    )

    summary = ""

    if summary_path.is_file():

        summary_record = json.loads(
            summary_path.read_text(encoding="utf-8")
        )

        summary = summary_record.get("summary", "")

        if not isinstance(summary, str):
            summary = ""

    classified = mid in semantic

    counts[
        "classified" if classified else "unclassified"
    ] += 1

    labels = s.get("reconciled_labels", {})

    record = {
        "id": mid,
        "title": r.get("canonical_title", r["title"]),
        "original_title": r["title"],
        "date": date,
        "date_basis": bibliographic_date.get("basis"),
        "date_precision": bibliographic_date.get(
            "precision"
        ),
        "composition_date_verified":
            bibliographic_date.get(
                "composition_date_verified", False
            ),
        "classified": classified,
        "source_type": r.get("source_type"),
        "classification_origin":
            s.get("classification_origin"),
        "identity_status": r.get("identity_status"),
        "representation": r.get("representation"),
        "publication_url": r.get("publication_url"),
        "summary": summary,
        "passage": r.get("passage", ""),
        "programmes": s.get("research_programmes", []),
        "structural_concepts": sorted(
            concepts_by_manuscript[mid]
        ),
        "research_questions":
            p.get("research_questions", []),
        "central_claims":
            p.get("central_claims", []),
        "labels": {
            field: labels.get(field, [])
            for field in FIELDS
        },
        "programme_evidence":
            s.get("programme_evidence", {}),
    }

    records.append(record)


assert len({r["id"] for r in records}) == len(records)

assert set(semantic) <= {r["id"] for r in records}

records.sort(
    key=lambda r: (r["date"], r["title"].casefold()),
    reverse=True
)

facets = defaultdict(Counter)

for r in records:

    for key in [
        "programmes",
        "structural_concepts",
    ]:
        facets[key].update(set(r[key]))

    for field in FIELDS:
        facets[field].update(set(r["labels"][field]))

    facets["year"][r["date"][:4] or "unknown"] += 1

    facets["source_type"][
        r["source_type"] or "unknown"
    ] += 1


dataset = {
    "version": "conceptual-catalogue-v1",
    "author": "Flyxion",
    "manuscripts": len(records),
    "classified": counts["classified"],
    "unclassified": counts["unclassified"],
    "work_level_deduplication": False,
    "facets": {
        key: [
            {"label": label, "count": count}
            for label, count in sorted(
                counter.items(),
                key=lambda item: (-item[1], item[0])
            )
        ]
        for key, counter in facets.items()
    },
    "records": records,
}

path = OUTPUT / "catalogue-data.json"

path.write_text(
    json.dumps(
        dataset,
        ensure_ascii=False,
        separators=(",", ":")
    ) + "\n",
    encoding="utf-8",
)

print("CONCEPTUAL CATALOGUE")
print("=" * 60)
print("Manuscripts:", len(records))
print("Classified:", counts["classified"])
print("Unclassified:", counts["unclassified"])
print("Facets:", len(facets))
print("Dataset:", path)
print(f"Size: {path.stat().st_size / 1048576:.2f} MiB")
