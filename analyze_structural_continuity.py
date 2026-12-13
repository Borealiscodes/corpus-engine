#!/usr/bin/env python3

import csv
import json
import math
import re

from pathlib import Path
from collections import Counter, defaultdict
from itertools import combinations

ROOT = Path(__file__).resolve().parent
META = ROOT / "metadata"

SOURCE = META / "semantic-incidence-v1"
RECONCILED = META / "semantic-reconciliation-v1"
OUTPUT = META / "structural-continuity-v1"

OUTPUT.mkdir(parents=True, exist_ok=True)


def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]


def write_tsv(name, header, rows):
    with (OUTPUT / name).open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(header)
        writer.writerows(rows)


def cosine(a, b):
    numerator = sum(x*y for x, y in zip(a, b))
    denominator = math.sqrt(
        sum(x*x for x in a)
        * sum(y*y for y in b)
    )

    return (
        numerator / denominator
        if denominator else None
    )


documents = load_jsonl(
    RECONCILED / "reconciled-manuscript-index.jsonl"
)

N = len(documents)

programme_members = defaultdict(set)
year_members = defaultdict(set)
document_index = {}

for d in documents:

    mid = d["manuscript_id"]
    document_index[mid] = d

    for p in d["research_programmes"]:
        programme_members[p].add(mid)

    date = (
        (d.get("bibliographic_date") or {}).get("start")
        or d.get("date")
        or ""
    )

    match = re.match(r"^(\d{4})", str(date))
    year = match.group(1) if match else "unknown"

    year_members[year].add(mid)


concept_members = {
    key: set(value)
    for key, value in json.loads(
        (
            SOURCE / "structural-concept-memberships.json"
        ).read_text()
    ).items()
}

programmes = sorted(
    programme_members,
    key=lambda p: (-len(programme_members[p]), p)
)

concepts = sorted(
    concept_members,
    key=lambda c: (-len(concept_members[c]), c)
)

assert all(
    ids <= set(document_index)
    for ids in concept_members.values()
)


# Structural profiles of named programmes.

profiles = {}

for p in programmes:

    members = programme_members[p]

    profiles[p] = [
        len(members & concept_members[c]) / len(members)
        for c in concepts
    ]


write_tsv(
    "programme-structural-profiles.tsv",
    ["programme", "manuscripts", *concepts],
    [
        [
            p,
            len(programme_members[p]),
            *[f"{v:.6f}" for v in profiles[p]],
        ]
        for p in programmes
    ],
)


# Similarity of structural profiles.

pairs = []

for a, b in combinations(programmes, 2):

    similarity = cosine(profiles[a], profiles[b])

    shared_concepts = [
        c for c in concepts
        if programme_members[a] & concept_members[c]
        and programme_members[b] & concept_members[c]
    ]

    pairs.append({
        "programme_a": a,
        "programme_b": b,
        "size_a": len(programme_members[a]),
        "size_b": len(programme_members[b]),
        "shared_manuscripts": len(
            programme_members[a] & programme_members[b]
        ),
        "structural_cosine": similarity,
        "shared_concepts": shared_concepts,
    })


pairs.sort(
    key=lambda r: (
        r["structural_cosine"] is None,
        -(r["structural_cosine"] or 0),
        r["programme_a"],
        r["programme_b"],
    )
)

write_tsv(
    "programme-structural-similarity.tsv",
    [
        "programme_a",
        "programme_b",
        "size_a",
        "size_b",
        "shared_manuscripts",
        "structural_cosine",
        "shared_concepts",
    ],
    [
        [
            r["programme_a"],
            r["programme_b"],
            r["size_a"],
            r["size_b"],
            r["shared_manuscripts"],
            (
                f"{r['structural_cosine']:.6f}"
                if r["structural_cosine"] is not None
                else ""
            ),
            "; ".join(r["shared_concepts"]),
        ]
        for r in pairs
    ],
)


# Structural concept intersection matrix.

write_tsv(
    "structural-concept-intersection.tsv",
    ["concept", *concepts],
    [
        [
            a,
            *[
                len(concept_members[a] & concept_members[b])
                for b in concepts
            ],
        ]
        for a in concepts
    ],
)


# Structural concept prevalence over time.

write_tsv(
    "structural-concept-chronology.tsv",
    ["year", "manuscripts", *concepts],
    [
        [
            year,
            len(ids),
            *[
                len(ids & concept_members[c])
                for c in concepts
            ],
        ]
        for year, ids in sorted(year_members.items())
    ],
)

write_tsv(
    "structural-concept-chronology-prevalence.tsv",
    ["year", "manuscripts", *concepts],
    [
        [
            year,
            len(ids),
            *[
                f"{100 * len(ids & concept_members[c]) / len(ids):.4f}"
                for c in concepts
            ],
        ]
        for year, ids in sorted(year_members.items())
    ],
)


# Conceptual continuity outside named programmes.

associated = set().union(*programme_members.values())
unassociated = set(document_index) - associated

continuity = []

for c in concepts:

    members = concept_members[c]

    inside = len(members & associated)
    outside = len(members & unassociated)

    continuity.append({
        "concept": c,
        "total": len(members),
        "programme_associated": inside,
        "programme_unassociated": outside,
        "associated_prevalence": inside / len(associated),
        "unassociated_prevalence": outside / len(unassociated),
        "outside_fraction": (
            outside / len(members) if members else 0
        ),
    })


write_tsv(
    "transprogrammatic-concepts.tsv",
    [
        "concept",
        "total",
        "programme_associated",
        "programme_unassociated",
        "associated_prevalence_percent",
        "unassociated_prevalence_percent",
        "outside_fraction_percent",
    ],
    [
        [
            r["concept"],
            r["total"],
            r["programme_associated"],
            r["programme_unassociated"],
            f"{100*r['associated_prevalence']:.4f}",
            f"{100*r['unassociated_prevalence']:.4f}",
            f"{100*r['outside_fraction']:.4f}",
        ]
        for r in continuity
    ],
)


# Year-specific continuity outside named programmes.

write_tsv(
    "transprogrammatic-chronology.tsv",
    [
        "year",
        "concept",
        "associated_population",
        "unassociated_population",
        "associated_count",
        "unassociated_count",
        "associated_prevalence_percent",
        "unassociated_prevalence_percent",
    ],
    [
        [
            year,
            c,
            len(ids & associated),
            len(ids & unassociated),
            len(ids & associated & concept_members[c]),
            len(ids & unassociated & concept_members[c]),
            (
                f"{100 * len(ids & associated & concept_members[c]) / len(ids & associated):.4f}"
                if ids & associated else ""
            ),
            (
                f"{100 * len(ids & unassociated & concept_members[c]) / len(ids & unassociated):.4f}"
                if ids & unassociated else ""
            ),
        ]
        for year, ids in sorted(year_members.items())
        for c in concepts
    ],
)


# Human-readable report.

lines = [
    "STRUCTURAL CONTINUITY ANALYSIS",
    "=" * 72,
    f"Classified manuscripts: {N:,}",
    f"Programme-associated: {len(associated):,}",
    f"Programme-unassociated: {len(unassociated):,}",
    "",
    "PROGRAMME STRUCTURAL SIMILARITY",
    "=" * 72,
]

for r in pairs:

    if r["structural_cosine"] is None:
        continue

    lines.append(
        f"{r['programme_a']:24s} "
        f"{r['programme_b']:24s} "
        f"cos={r['structural_cosine']:.3f} "
        f"shared={r['shared_manuscripts']:3d}"
    )


lines.extend([
    "",
    "STRUCTURAL CONCEPTS OUTSIDE NAMED PROGRAMMES",
    "=" * 72,
])

for r in continuity:

    lines.append(
        f"{r['concept']:26s} "
        f"inside={r['programme_associated']:4d} "
        f"outside={r['programme_unassociated']:4d} "
        f"outside_fraction={100*r['outside_fraction']:6.2f}%"
    )


lines.extend([
    "",
    "ADVERSARIA STRUCTURAL PROFILE",
    "=" * 72,
])

if "Adversaria" in programme_members:

    for c, prevalence in zip(
        concepts, profiles["Adversaria"]
    ):

        if prevalence:

            lines.append(
                f"{c:28s} {100*prevalence:6.2f}%"
            )


report = "\n".join(lines) + "\n"

(OUTPUT / "structural-continuity-report.txt").write_text(
    report, encoding="utf-8"
)

print(report)
print("Output directory:", OUTPUT)
