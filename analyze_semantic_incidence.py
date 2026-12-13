#!/usr/bin/env python3

import csv
import json
import re

from pathlib import Path
from collections import Counter, defaultdict
from itertools import combinations

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "metadata/semantic-reconciliation-v1"
OUTPUT = ROOT / "metadata/semantic-incidence-v1"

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

STRUCTURAL_CONCEPTS = {
    "Admissibility": [
        r"\badmissib(?:ility|le)\b",
    ],
    "Continuation": [
        r"\bcontinuation\b",
        r"\bcontinuations\b",
    ],
    "Distinction": [
        r"\bdistinctions?\b",
    ],
    "Reachability": [
        r"\breachability\b",
        r"\breachable\b",
    ],
    "Constraint closure": [
        r"\bconstraint[- ]closure\b",
    ],
    "Provenance": [
        r"\bprovenance\b",
    ],
    "Verification": [
        r"\bverification\b",
        r"\bverifiability\b",
    ],
    "Persistence": [
        r"\bpersistence\b",
    ],
    "Compression": [
        r"\bcompression\b",
    ],
    "Structural compression": [
        r"\bstructural compression\b",
    ],
    "Projection": [
        r"\bprojection\b",
        r"\bprojections\b",
    ],
    "Irreversibility": [
        r"\birreversibility\b",
        r"\birreversible\b",
    ],
    "Repair": [
        r"\brepair\b",
        r"\brepairability\b",
    ],
    "Retention": [
        r"\bretention\b",
    ],
    "Semantic geometry": [
        r"\bsemantic geometry\b",
    ],
    "Degeneracy": [
        r"\bdegeneracy\b",
    ],
    "Heterogeneity": [
        r"\bheterogeneity\b",
    ],
    "Category theory": [
        r"\bcategory theory\b",
        r"\bcategorical theory\b",
    ],
    "Sheaf theory": [
        r"\bsheaf theory\b",
        r"\bsheaf cohomology\b",
    ],
}


def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]


def write_tsv(path, header, rows):
    with path.open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(header)
        writer.writerows(rows)


def write_json(path, value):
    path.write_text(
        json.dumps(
            value, indent=2, ensure_ascii=False
        ) + "\n",
        encoding="utf-8",
    )


def write_jsonl(path, records):
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(
                json.dumps(
                    record, ensure_ascii=False
                ) + "\n"
            )


documents = load_jsonl(
    SOURCE / "reconciled-manuscript-index.jsonl"
)

N = len(documents)

assert len({
    d["manuscript_id"] for d in documents
}) == N

programme_members = defaultdict(set)
concept_members = defaultdict(set)
label_members = defaultdict(set)

concept_evidence = []

document_year = {}
document_origin = {}

programme_years = defaultdict(Counter)
year_totals = Counter()

programme_origins = defaultdict(Counter)
origin_totals = Counter()

pair_counts = Counter()

for document in documents:

    mid = document["manuscript_id"]
    labels = document["reconciled_labels"]

    origin = document["classification_origin"]

    document_origin[mid] = origin
    origin_totals[origin] += 1

    bibliographic_date = (
        document.get("bibliographic_date") or {}
    )

    date = (
        bibliographic_date.get("start")
        or document.get("date")
        or ""
    )

    match = re.match(r"^(\d{4})", str(date))

    year = match.group(1) if match else "unknown"

    document_year[mid] = year
    year_totals[year] += 1

    programmes = set(
        document["research_programmes"]
    )

    for programme in programmes:

        programme_members[programme].add(mid)
        programme_years[programme][year] += 1
        programme_origins[programme][origin] += 1

    # Typed semantic labels.
    # Identical strings in different fields remain distinct.

    typed_labels = set()

    for field in FIELDS:

        for label in labels[field]:

            key = (field, label)

            typed_labels.add(key)
            label_members[key].add(mid)

    # Sparse co-occurrence accumulation.

    for a, b in combinations(
        sorted(typed_labels), 2
    ):
        pair_counts[(a, b)] += 1

    # Structural concept membership is separate from
    # named research programme membership.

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
            for label in labels[field]
        )

    for concept, patterns in STRUCTURAL_CONCEPTS.items():

        matches = [
            {
                "field": field,
                "label": value,
            }
            for field, value in searchable
            if any(
                re.search(pattern, value, re.I)
                for pattern in patterns
            )
        ]

        if matches:

            concept_members[concept].add(mid)

            concept_evidence.append({
                "manuscript_id": mid,
                "title": document["title"],
                "concept": concept,
                "evidence": matches,
            })


def measures(a, b):

    na = len(a)
    nb = len(b)

    intersection = len(a & b)
    union = len(a | b)

    return {
        "intersection": intersection,
        "jaccard": (
            intersection / union if union else 0
        ),
        "containment_a_in_b": (
            intersection / na if na else 0
        ),
        "containment_b_in_a": (
            intersection / nb if nb else 0
        ),
        "expected_intersection": na * nb / N,
        "lift": (
            N * intersection / (na * nb)
            if na and nb else 0
        ),
    }


programmes = sorted(
    programme_members,
    key=lambda p: (-len(programme_members[p]), p)
)

concepts = sorted(
    STRUCTURAL_CONCEPTS,
    key=lambda c: (-len(concept_members[c]), c)
)


# Programme intersection matrices.

for metric in [
    "intersection",
    "jaccard",
    "containment_a_in_b",
    "lift",
]:

    rows = []

    for a in programmes:

        row = [a]

        for b in programmes:

            value = measures(
                programme_members[a],
                programme_members[b],
            )[metric]

            row.append(
                value if metric == "intersection"
                else f"{value:.6f}"
            )

        rows.append(row)

    write_tsv(
        OUTPUT / f"programme-{metric}.tsv",
        ["programme", *programmes],
        rows,
    )


programme_pairs = []

for a, b in combinations(programmes, 2):

    stats = measures(
        programme_members[a],
        programme_members[b],
    )

    programme_pairs.append({
        "programme_a": a,
        "programme_b": b,
        "size_a": len(programme_members[a]),
        "size_b": len(programme_members[b]),
        **stats,
        "shared_manuscript_ids": sorted(
            programme_members[a]
            & programme_members[b]
        ),
    })

programme_pairs.sort(
    key=lambda r: (
        -r["intersection"],
        -r["jaccard"],
        r["programme_a"],
        r["programme_b"],
    )
)

write_jsonl(
    OUTPUT / "programme-pairs.jsonl",
    programme_pairs,
)


# Structural concept frequencies and evidence.

write_jsonl(
    OUTPUT / "structural-concept-evidence.jsonl",
    concept_evidence,
)

write_tsv(
    OUTPUT / "structural-concept-frequencies.tsv",
    ["concept", "manuscripts", "prevalence_percent"],
    [
        [
            c,
            len(concept_members[c]),
            f"{100 * len(concept_members[c]) / N:.4f}",
        ]
        for c in concepts
    ],
)

write_json(
    OUTPUT / "structural-concept-memberships.json",
    {
        c: sorted(concept_members[c])
        for c in concepts
    },
)


# Programme by structural concept incidence.

write_tsv(
    OUTPUT / "programme-structural-concept-matrix.tsv",
    ["programme", *concepts],
    [
        [
            p,
            *[
                len(
                    programme_members[p]
                    & concept_members[c]
                )
                for c in concepts
            ],
        ]
        for p in programmes
    ],
)

write_tsv(
    OUTPUT / "programme-structural-concept-containment.tsv",
    ["programme", *concepts],
    [
        [
            p,
            *[
                f"{100 * len(programme_members[p] & concept_members[c]) / len(programme_members[p]):.4f}"
                for c in concepts
            ],
        ]
        for p in programmes
    ],
)


# Programme-specific disciplinary and formal profiles.

profile_rows = []

for programme in programmes:

    members = programme_members[programme]

    for (field, label), ids in label_members.items():

        stats = measures(members, ids)

        if not stats["intersection"]:
            continue

        profile_rows.append({
            "programme": programme,
            "field": field,
            "label": label,
            "programme_size": len(members),
            "global_frequency": len(ids),
            **stats,
        })

profile_rows.sort(
    key=lambda r: (
        r["programme"],
        r["field"],
        -r["intersection"],
        r["label"],
    )
)

write_jsonl(
    OUTPUT / "programme-semantic-profiles.jsonl",
    profile_rows,
)

write_tsv(
    OUTPUT / "programme-semantic-profiles.tsv",
    [
        "programme",
        "field",
        "label",
        "shared_manuscripts",
        "programme_size",
        "global_frequency",
        "programme_prevalence_percent",
        "lift",
    ],
    [
        [
            r["programme"],
            r["field"],
            r["label"],
            r["intersection"],
            r["programme_size"],
            r["global_frequency"],
            f"{100 * r['containment_a_in_b']:.4f}",
            f"{r['lift']:.6f}",
        ]
        for r in profile_rows
    ],
)


# Chronological distribution.

write_tsv(
    OUTPUT / "programme-chronology.tsv",
    ["year", "classified_manuscripts", *programmes],
    [
        [
            year,
            year_totals[year],
            *[
                programme_years[p][year]
                for p in programmes
            ],
        ]
        for year in sorted(year_totals)
    ],
)

write_tsv(
    OUTPUT / "programme-chronology-prevalence.tsv",
    ["year", *programmes],
    [
        [
            year,
            *[
                f"{100 * programme_years[p][year] / year_totals[year]:.4f}"
                for p in programmes
            ],
        ]
        for year in sorted(year_totals)
    ],
)


# Classification-origin stratification.

write_tsv(
    OUTPUT / "programme-origin-comparison.tsv",
    [
        "programme",
        "classification_origin",
        "manuscripts",
        "population",
        "prevalence_percent",
    ],
    [
        [
            p,
            origin,
            programme_origins[p][origin],
            total,
            f"{100 * programme_origins[p][origin] / total:.4f}",
        ]
        for p in programmes
        for origin, total in sorted(origin_totals.items())
    ],
)


# Sparse cross-field and within-field co-occurrence.

edges = []

for (a, b), count in pair_counts.items():

    na = len(label_members[a])
    nb = len(label_members[b])

    edges.append({
        "field_a": a[0],
        "label_a": a[1],
        "field_b": b[0],
        "label_b": b[1],
        "frequency_a": na,
        "frequency_b": nb,
        "intersection": count,
        "jaccard": count / (na + nb - count),
        "lift": N * count / (na * nb),
    })

edges.sort(
    key=lambda r: (
        -r["intersection"],
        r["field_a"],
        r["label_a"],
        r["field_b"],
        r["label_b"],
    )
)

write_jsonl(
    OUTPUT / "semantic-cooccurrence-edges.jsonl",
    edges,
)

# A smaller review table for recurrent relationships.

recurrent_edges = [
    r for r in edges
    if r["intersection"] >= 3
]

write_tsv(
    OUTPUT / "recurrent-semantic-cooccurrences.tsv",
    [
        "field_a",
        "label_a",
        "field_b",
        "label_b",
        "intersection",
        "jaccard",
        "lift",
    ],
    [
        [
            r["field_a"],
            r["label_a"],
            r["field_b"],
            r["label_b"],
            r["intersection"],
            f"{r['jaccard']:.6f}",
            f"{r['lift']:.6f}",
        ]
        for r in recurrent_edges
    ],
)


# Population-level summary.

associated = set().union(
    *programme_members.values()
)

membership_multiplicity = Counter(
    len(d["research_programmes"])
    for d in documents
)

report = {
    "version": "semantic-incidence-v1",
    "classified_manuscripts": N,
    "named_programmes": len(programmes),
    "programme_associated_manuscripts": len(associated),
    "programme_membership_assignments": sum(
        len(ids) for ids in programme_members.values()
    ),
    "programme_membership_multiplicity": dict(
        sorted(membership_multiplicity.items())
    ),
    "structural_concepts": len(concepts),
    "typed_semantic_labels": len(label_members),
    "observed_cooccurrence_edges": len(edges),
    "recurrent_edges_at_least_3": len(recurrent_edges),
    "work_level_deduplication": False,
}

write_json(
    OUTPUT / "incidence-summary.json",
    report,
)


# Human-readable analytical report.

lines = [
    "SEMANTIC INCIDENCE ANALYSIS",
    "=" * 72,
]

for key, value in report.items():
    lines.append(f"{key}: {value}")

lines.extend([
    "",
    "PROGRAMME INTERSECTIONS",
    "=" * 72,
])

for r in programme_pairs:

    if not r["intersection"]:
        continue

    lines.append(
        f"{r['programme_a']:24s} "
        f"{r['programme_b']:24s} "
        f"n={r['intersection']:4d} "
        f"J={r['jaccard']:.3f} "
        f"lift={r['lift']:.2f}"
    )

lines.extend([
    "",
    "STRUCTURAL CONCEPT FREQUENCIES",
    "=" * 72,
])

for c in concepts:

    n = len(concept_members[c])

    lines.append(
        f"{c:28s} {n:5d} "
        f"{100 * n / N:6.2f}%"
    )

lines.extend([
    "",
    "PROGRAMME DISCIPLINARY PROFILES",
    "=" * 72,
])

for p in programmes:

    lines.append(
        f"\n{p} ({len(programme_members[p])} manuscripts)"
    )

    rows = [
        r for r in profile_rows
        if r["programme"] == p
        and r["field"] == "domains"
    ]

    for r in rows[:10]:

        lines.append(
            f"  {r['intersection']:4d} "
            f"{100 * r['containment_a_in_b']:6.2f}% "
            f"{r['label']}"
        )

lines.extend([
    "",
    "CHRONOLOGICAL DISTRIBUTION",
    "=" * 72,
])

for year in sorted(year_totals):

    lines.append(
        f"\n{year}: {year_totals[year]} manuscripts"
    )

    for p in programmes:

        count = programme_years[p][year]

        if count:
            lines.append(f"  {p:24s} {count:5d}")

text = "\n".join(lines) + "\n"

(OUTPUT / "incidence-report.txt").write_text(
    text, encoding="utf-8"
)

print(text)
print("Output directory:", OUTPUT)
