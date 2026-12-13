#!/usr/bin/env python3

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
META = ROOT / "metadata"

PASSAGES = META / "classification-passages-v1.jsonl"
ABSTRACTS = META / "abstracts-clean.jsonl"
RECONCILIATION = META / "abstract-identity-reconciliation-v1.jsonl"

OUTPUT = META / "classification-inventory-v1.jsonl"

CATEGORY_CACHE = ROOT / "categories/v1/granite4.1-3b"


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.findall(r"\w+", text))


def abstract_text(record):
    return (
        record.get("abstract_clean")
        or record.get("abstract")
        or ""
    )


abstracts = {
    r["id"]: r for r in load(ABSTRACTS)
}

reconciliation = {
    r["manuscript_id"]: r
    for r in load(RECONCILIATION)
}

cached = {
    p.stem for p in CATEGORY_CACHE.glob("*.json")
}

# Load the recovery functions without executing the
# inventory-generation portion of the original script.
source = (
    ROOT / "recover_classification_passages.py"
).read_text()

prefix, separator, remainder = source.partition(
    "\nold = load(ORIGINAL)"
)

assert separator, "Recovery script structure has changed"

namespace = {"__file__": str(
    ROOT / "recover_classification_passages.py"
)}

exec(compile(prefix, "recovery_functions", "exec"), namespace)

recover = namespace["recover"]

counts = Counter()
results = []


def adopt_abstract(record, aid, status):
    candidate = abstracts[aid]

    record.update({
        "source_type": "original_abstract",
        "passage": abstract_text(candidate),
        "original_abstract_id": aid,
        "identity_status": status,
        "reuse_classification": aid in cached,
    })


def recover_fresh(record, reason):
    path = record.get("text_path")

    record.pop("original_abstract_id", None)

    if path and (ROOT / path).is_file():
        text = (ROOT / path).read_text(
            encoding="utf-8", errors="replace"
        )

        kind, passage, status = recover(text)

    else:
        kind, passage, status = (
            "unavailable", "", "missing_text"
        )

    record.update({
        "source_type": kind,
        "passage": passage,
        "status": status,
        "identity_status": reason,
        "reuse_classification": False,
    })


for record in load(PASSAGES):
    mid = record["manuscript_id"]
    evidence = reconciliation.get(mid)

    record["reuse_classification"] = False

    if evidence:
        status = evidence["status"]
        candidates = evidence["candidates"]

        if status in {
            "strong_text_match",
            "probable_text_match"
        }:
            adopt_abstract(
                record,
                candidates[0]["abstract_id"],
                status
            )

        elif status == "multiple_strong_matches":
            strong = [
                c for c in candidates
                if c["containment"] >= 0.90
            ]

            distinct = {
                normalized(abstract_text(
                    abstracts[c["abstract_id"]]
                ))
                for c in strong
            }

            if len(distinct) == 1 and strong:
                preferred = sorted(
                    strong,
                    key=lambda c: (
                        c["abstract_id"] not in cached,
                        -c["containment"],
                        c["abstract_id"]
                    )
                )[0]

                adopt_abstract(
                    record,
                    preferred["abstract_id"],
                    "equivalent_abstract_matches"
                )

            else:
                recover_fresh(
                    record,
                    "multiple_nonidentical_matches"
                )

        elif (
            status == "no_comparison"
            and record.get("original_abstract_id")
        ):
            record["identity_status"] = (
                "provisional_title_only"
            )

        else:
            recover_fresh(record, status)

    else:
        record["identity_status"] = (
            "registry_native_passage"
        )

    passage = record.get("passage") or ""

    record["passage_words"] = len(passage.split())

    record["passage_sha256"] = (
        hashlib.sha256(passage.encode()).hexdigest()
        if passage else None
    )

    if record["reuse_classification"]:
        disposition = "reuse_existing_classification"

    elif passage:
        disposition = "new_classification_required"

    else:
        disposition = "insufficient_text"

    record["disposition"] = disposition

    counts[disposition] += 1
    results.append(record)


assert len(results) == len({
    r["manuscript_id"] for r in results
}), "Duplicate manuscript identifiers"

with OUTPUT.open("w", encoding="utf-8") as out:
    for record in results:
        out.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

print("FINAL CLASSIFICATION INVENTORY")
print("=" * 72)

for key, count in counts.most_common():
    print(f"{key:45s} {count:6,d}")

print("\nSOURCE TYPES")

for key, count in Counter(
    r["source_type"] for r in results
).most_common():
    print(f"{key:45s} {count:6,d}")

print("\nIDENTITY STATUS")

for key, count in Counter(
    r["identity_status"] for r in results
).most_common():
    print(f"{key:45s} {count:6,d}")

print("\nTotal manuscripts:", len(results))
print("Output:", OUTPUT)
