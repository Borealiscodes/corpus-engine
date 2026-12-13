#!/usr/bin/env python3

import csv
import json
import re
import unicodedata

from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "metadata/semantic-vocabulary-v1"
OUTPUT = ROOT / "metadata/semantic-reconciliation-v1"

OUTPUT.mkdir(parents=True, exist_ok=True)

FIELDS = [
    "domains",
    "conceptual_families",
    "formal_frameworks",
    "methodologies",
    "distinctive_terminology",
    "document_type",
    "epistemic_status",
]


def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_jsonl(path, records):
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )


def write_json(path, value):
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_tsv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(header)
        writer.writerows(rows)


def orthographic_key(label):
    label = unicodedata.normalize("NFC", label)
    label = label.casefold()

    # Normalize typographic hyphens and dashes.
    label = re.sub(r"[\u2010-\u2015]", "-", label)

    label = re.sub(r"\s+", " ", label).strip()

    return label


# Explicit, field-specific equivalence decisions.
# No automatic stemming or semantic similarity merging.

ALIASES = {
    "methodologies": {
        "mathematical modeling": "mathematical modelling",
        "theoretical modeling": "theoretical modelling",
        "conceptual modeling": "conceptual modelling",
        "computational modeling": "computational modelling",
        "formal modeling": "formal modelling",
        "mathematical proofs": "mathematical proof",
    },

    "formal_frameworks": {
        "variational principles": "variational principle",
    },

    "document_type": {
        "research_paper": "research paper",
        "opening_excerpt": "undetermined",
        "recovered_abstract": "undetermined",
        "outline_excerpt": "undetermined",
        "introduction_excerpt": "undetermined",
        "preface_excerpt": "undetermined",
        "dialogue_excerpt": "undetermined",
    },

    "epistemic_status": {
        "formal_result": "formal result",
        "theoretical_proposal": "theoretical proposal",
    },
}


# Explicit named-programme patterns.
# Membership is not the same as synonymy.

PROGRAMMES = {
    "RSVP": [
        r"\brsvp\b",
        r"\brelativistic scalar[\s-]+vector plenum\b",
    ],

    "Spherepop": [
        r"\bspherepop\b",
    ],

    "Adversaria": [
        r"\badversaria\b",
    ],

    "CLIO": [
        r"\bclio\b",
    ],

    "TARTAN": [
        r"\btartan\b",
        r"\btrajectory-aware recursive tiling with annotated noise\b",
    ],

    "MEM|8": [
        r"\bmem\s*\|\s*8\b",
    ],

    "Polyxan": [
        r"\bpolyxan\b",
    ],

    "Playcosm": [
        r"\bplaycosm\b",
    ],

    "PlenumHub": [
        r"\bplenumhub\b",
        r"\bplenum hub\b",
    ],

    "Praxicon": [
        r"\bpraxicon\b",
    ],

    "Xylomorphic computation": [
        r"\bxylomorphic\b",
    ],
}


def reconcile(field, label):
    key = orthographic_key(label)

    canonical = ALIASES.get(field, {}).get(key, key)

    if canonical != key:
        if canonical == "undetermined":
            basis = "evidence_type_not_document_type"
        else:
            basis = "explicit_equivalence"
    elif key != label:
        basis = "orthographic_normalization"
    else:
        basis = "identity"

    return canonical, basis


documents = load_jsonl(
    SOURCE / "manuscript-semantic-index.jsonl"
)

assert len({
    r["manuscript_id"] for r in documents
}) == len(documents)

ledger = {}

memberships = {
    field: defaultdict(set)
    for field in FIELDS
}

original_memberships = {
    field: defaultdict(set)
    for field in FIELDS
}

programme_memberships = defaultdict(set)
programme_evidence = defaultdict(list)

reconciled_documents = []

for document in documents:

    mid = document["manuscript_id"]

    normalized = {}

    for field in FIELDS:

        labels = document["labels"][field]

        result = set()

        for label in labels:

            original_memberships[field][label].add(mid)

            canonical, basis = reconcile(field, label)

            result.add(canonical)

            memberships[field][canonical].add(mid)

            if label != canonical:

                ledger[(field, label)] = {
                    "field": field,
                    "original_label": label,
                    "canonical_label": canonical,
                    "decision_basis": basis,
                }

        normalized[field] = sorted(result)

    # Named programmes may occur in several fields.
    # Preserve the exact evidence for every membership.

    evidence = defaultdict(list)

    searchable = [
        ("title", document["title"])
    ]

    for field in [
        "conceptual_families",
        "formal_frameworks",
        "distinctive_terminology",
    ]:
        searchable.extend(
            (field, label)
            for label in normalized[field]
        )

    for field, value in searchable:

        for programme, patterns in PROGRAMMES.items():

            if any(
                re.search(pattern, value, flags=re.I)
                for pattern in patterns
            ):

                evidence[programme].append({
                    "field": field,
                    "label": value,
                })

    for programme, matches in evidence.items():

        programme_memberships[programme].add(mid)

        programme_evidence[programme].append({
            "manuscript_id": mid,
            "title": document["title"],
            "evidence": matches,
        })

    reconciled_documents.append({
        **document,
        "reconciled_labels": normalized,
        "research_programmes": sorted(evidence),
        "programme_evidence": dict(evidence),
    })


# Record every non-identity reconciliation.

write_jsonl(
    OUTPUT / "terminology-reconciliation-ledger.jsonl",
    [
        ledger[key]
        for key in sorted(ledger)
    ],
)

write_jsonl(
    OUTPUT / "reconciled-manuscript-index.jsonl",
    reconciled_documents,
)


# Recompute frequencies using set unions, not summed counts.

total = len(documents)

summary = {}

for field in FIELDS:

    before = original_memberships[field]
    after = memberships[field]

    summary[field] = {
        "original_unique_labels": len(before),
        "reconciled_unique_labels": len(after),
        "original_assignments": sum(
            len(ids) for ids in before.values()
        ),
        "reconciled_assignments": sum(
            len(ids) for ids in after.values()
        ),
    }

    rows = sorted(
        after.items(),
        key=lambda item: (-len(item[1]), item[0])
    )

    write_tsv(
        OUTPUT / f"{field.replace('_', '-')}.tsv",
        ["label", "manuscripts", "prevalence_percent"],
        [
            [
                label,
                len(ids),
                f"{100 * len(ids) / total:.4f}",
            ]
            for label, ids in rows
        ],
    )


# Preserve programme membership and supporting evidence.

programme_index = []

for programme in PROGRAMMES:

    ids = programme_memberships[programme]

    programme_index.append({
        "programme": programme,
        "manuscript_count": len(ids),
        "prevalence": len(ids) / total,
        "manuscript_ids": sorted(ids),
        "evidence": programme_evidence[programme],
    })

programme_index.sort(
    key=lambda r: (-r["manuscript_count"], r["programme"])
)

write_json(
    OUTPUT / "research-programme-index.json",
    programme_index,
)

write_tsv(
    OUTPUT / "research-programme-frequencies.tsv",
    ["programme", "manuscripts", "prevalence_percent"],
    [
        [
            r["programme"],
            r["manuscript_count"],
            f"{100 * r['prevalence']:.4f}",
        ]
        for r in programme_index
    ],
)


# Produce a candidate review queue.
# Similar lexical forms are not merged automatically.

candidates = []

for field in FIELDS:

    groups = defaultdict(list)

    for label, ids in memberships[field].items():

        key = re.sub(
            r"[\W_]+", " ", label
        ).strip()

        groups[key].append({
            "label": label,
            "manuscript_count": len(ids),
        })

    for key, entries in groups.items():

        if len(entries) < 2:
            continue

        candidates.append({
            "field": field,
            "comparison_key": key,
            "candidates": entries,
            "decision": "pending_review",
        })

write_jsonl(
    OUTPUT / "lexical-equivalence-candidates.jsonl",
    candidates,
)

report = {
    "version": "semantic-reconciliation-v1",
    "classified_manuscripts": total,
    "reconciliation_decisions": len(ledger),
    "pending_lexical_groups": len(candidates),
    "work_level_deduplication": False,
    "fields": summary,
    "research_programmes": {
        r["programme"]: r["manuscript_count"]
        for r in programme_index
    },
}

write_json(
    OUTPUT / "reconciliation-summary.json",
    report,
)

print("SEMANTIC RECONCILIATION")
print("=" * 72)

print(f"Classified manuscripts: {total:,}")
print(f"Reconciliation decisions: {len(ledger):,}")
print(f"Pending lexical groups: {len(candidates):,}")

print("\nVOCABULARY REDUCTION")

for field, stats in summary.items():

    before = stats["original_unique_labels"]
    after = stats["reconciled_unique_labels"]

    print(
        f"{field:28s} "
        f"{before:6,d} -> {after:6,d} "
        f"({before - after:+,} removed)"
    )

print("\nRESEARCH PROGRAMME MEMBERSHIP")

for r in programme_index:

    print(
        f"{r['programme']:28s} "
        f"{r['manuscript_count']:6,d} "
        f"{100 * r['prevalence']:6.2f}%"
    )

print("\nOutput directory:", OUTPUT)
