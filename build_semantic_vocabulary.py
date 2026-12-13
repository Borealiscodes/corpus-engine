#!/usr/bin/env python3

import csv
import json
import re
import unicodedata

from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parent
META = ROOT / "metadata"

INVENTORY = META / "classification-inventory-v3.jsonl"
CACHE = ROOT / "manuscript-categories/v1/granite4.1-3b"
OUTPUT = META / "semantic-vocabulary-v1"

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

PROPOSITIONAL_FIELDS = [
    "research_questions",
    "central_claims",
]


def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8"
    )


def write_jsonl(path, records):
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )


def write_tsv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(header)
        writer.writerows(rows)


def normalize(label):
    label = unicodedata.normalize("NFC", label)
    label = re.sub(r"\s+", " ", label).strip()
    return label.casefold()


inventory = load_jsonl(INVENTORY)

assert len({
    r["manuscript_id"] for r in inventory
}) == len(inventory)

frequencies = {
    field: Counter()
    for field in FIELDS
}

variants = {
    field: defaultdict(Counter)
    for field in FIELDS
}

memberships = {
    field: defaultdict(set)
    for field in FIELDS
}

origin_counts = Counter()
source_counts = Counter()

origin_frequencies = defaultdict(
    lambda: defaultdict(Counter)
)

source_frequencies = defaultdict(
    lambda: defaultdict(Counter)
)

document_records = []
propositional_records = []

missing = []
insufficient = []
empty_fields = Counter()

for record in inventory:

    mid = record["manuscript_id"]

    if not record.get("passage", "").strip():
        insufficient.append(mid)
        continue

    path = CACHE / f"{mid}.json"

    if not path.is_file():
        missing.append(mid)
        continue

    category = json.loads(
        path.read_text(encoding="utf-8")
    )

    assert category["manuscript_id"] == mid
    assert category["title"] == record["title"]
    assert (
        category["passage_sha256"]
        == record["passage_sha256"]
    )

    origin = category.get(
        "classification_origin", "unknown"
    )

    source = record.get("source_type", "unknown")

    origin_counts[origin] += 1
    source_counts[source] += 1

    document = {
        "manuscript_id": mid,
        "title": record.get(
            "canonical_title", record["title"]
        ),
        "inference_title": record["title"],
        "date": record.get("date"),
        "bibliographic_date":
            record.get("bibliographic_date"),
        "classification_origin": origin,
        "source_type": source,
        "identity_status":
            record.get("identity_status"),
        "labels": {},
        "raw_labels": {},
    }

    for field in FIELDS:

        values = category[field]

        if isinstance(values, str):
            values = [values]

        assert isinstance(values, list)
        assert all(isinstance(v, str) for v in values)

        document["raw_labels"][field] = values

        seen = set()

        for value in values:

            key = normalize(value)

            if not key:
                continue

            variants[field][key][value.strip()] += 1
            seen.add(key)

        if not seen:
            empty_fields[field] += 1

        document["labels"][field] = sorted(seen)

        for key in seen:

            frequencies[field][key] += 1

            memberships[field][key].add(mid)

            origin_frequencies[origin][field][key] += 1

            source_frequencies[source][field][key] += 1

    document_records.append(document)

    propositional_records.append({
        "manuscript_id": mid,
        "title": document["title"],
        "classification_origin": origin,
        "source_type": source,
        **{
            field: category[field]
            for field in PROPOSITIONAL_FIELDS
        },
    })


if missing:
    raise RuntimeError(
        f"Missing classifications: {len(missing)}"
    )


total = len(document_records)

vocabulary = []
summary = {}

for field in FIELDS:

    counter = frequencies[field]

    rows = sorted(
        counter.items(),
        key=lambda item: (-item[1], item[0])
    )

    summary[field] = {
        "unique_labels": len(counter),
        "total_assignments": sum(counter.values()),
        "singleton_labels": sum(
            n == 1 for n in counter.values()
        ),
        "labels_at_least_5": sum(
            n >= 5 for n in counter.values()
        ),
        "labels_at_least_10": sum(
            n >= 10 for n in counter.values()
        ),
        "mean_labels_per_manuscript":
            sum(counter.values()) / total,
        "manuscripts_without_labels":
            empty_fields[field],
    }

    field_rows = []

    for key, count in rows:

        preferred = sorted(
            variants[field][key].items(),
            key=lambda item: (-item[1], item[0])
        )[0][0]

        entry = {
            "field": field,
            "normalized_label": key,
            "display_label": preferred,
            "manuscript_count": count,
            "prevalence": count / total,
            "raw_variants": dict(variants[field][key]),
            "manuscript_ids": sorted(
                memberships[field][key]
            ),
        }

        vocabulary.append(entry)

        field_rows.append([
            preferred,
            key,
            count,
            f"{100 * count / total:.4f}",
            len(variants[field][key]),
        ])

    write_tsv(
        OUTPUT / f"{field.replace('_', '-')}.tsv",
        [
            "label",
            "normalized_label",
            "manuscripts",
            "prevalence_percent",
            "surface_variants",
        ],
        field_rows,
    )


# Compare the historical and new classification populations.

origin_rows = []

for field in FIELDS:

    for key, count in frequencies[field].most_common():

        for origin, denominator in sorted(
            origin_counts.items()
        ):

            n = origin_frequencies[origin][field][key]

            origin_rows.append([
                field,
                key,
                origin,
                n,
                denominator,
                f"{100 * n / denominator:.4f}",
            ])

write_tsv(
    OUTPUT / "classification-origin-comparison.tsv",
    [
        "field",
        "label",
        "classification_origin",
        "manuscripts",
        "population",
        "prevalence_percent",
    ],
    origin_rows,
)


source_rows = []

for field in FIELDS:

    for key, count in frequencies[field].most_common():

        for source, denominator in sorted(
            source_counts.items()
        ):

            n = source_frequencies[source][field][key]

            if not n:
                continue

            source_rows.append([
                field,
                key,
                source,
                n,
                denominator,
                f"{100 * n / denominator:.4f}",
            ])

write_tsv(
    OUTPUT / "source-type-comparison.tsv",
    [
        "field",
        "label",
        "source_type",
        "manuscripts",
        "population",
        "prevalence_percent",
    ],
    source_rows,
)


write_jsonl(
    OUTPUT / "semantic-vocabulary.jsonl",
    vocabulary
)

write_jsonl(
    OUTPUT / "manuscript-semantic-index.jsonl",
    document_records
)

write_jsonl(
    OUTPUT / "propositional-index.jsonl",
    propositional_records
)

report = {
    "version": "semantic-vocabulary-v1",
    "inventory_records": len(inventory),
    "classified_manuscripts": total,
    "insufficient_text": len(insufficient),
    "classification_origins": dict(origin_counts),
    "source_types": dict(source_counts),
    "normalization": "NFC, whitespace, casefold",
    "synonym_consolidation": False,
    "work_level_deduplication": False,
    "fields": summary,
}

write_json(
    OUTPUT / "vocabulary-summary.json",
    report
)

lines = [
    "COMPREHENSIVE SEMANTIC VOCABULARY",
    "=" * 72,
    f"Inventory: {len(inventory):,}",
    f"Classified manuscripts: {total:,}",
    f"Insufficient text: {len(insufficient):,}",
    "",
    "CLASSIFICATION ORIGINS",
]

for origin, count in origin_counts.most_common():
    lines.append(f"  {origin:40s} {count:6,d}")

for field in FIELDS:

    stats = summary[field]

    lines.extend([
        "",
        "=" * 72,
        field.upper().replace("_", " "),
        "",
        f"Unique labels: {stats['unique_labels']:,}",
        f"Total assignments: {stats['total_assignments']:,}",
        f"Singleton labels: {stats['singleton_labels']:,}",
        f"Labels occurring >= 5 times: "
        f"{stats['labels_at_least_5']:,}",
        f"Labels occurring >= 10 times: "
        f"{stats['labels_at_least_10']:,}",
        f"Mean labels per manuscript: "
        f"{stats['mean_labels_per_manuscript']:.2f}",
        "",
        "MOST FREQUENT LABELS",
        "",
    ])

    for key, count in frequencies[field].most_common(30):

        lines.append(
            f"{count:6,d}  "
            f"{100 * count / total:6.2f}%  "
            f"{key}"
        )

text = "\n".join(lines) + "\n"

(OUTPUT / "vocabulary-report.txt").write_text(
    text,
    encoding="utf-8"
)

print(text)
print("Output directory:", OUTPUT)
