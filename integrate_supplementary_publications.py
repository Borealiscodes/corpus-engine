#!/usr/bin/env python3

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
META = ROOT / "metadata"
ACQUISITIONS = ROOT / "acquisitions/december-2026"

SOURCE = META / "classification-inventory-v1.jsonl"
OUTPUT = META / "classification-inventory-v2.jsonl"

PUBLICATIONS = {
    "commercial-attenuation-of-material-utility":
        "Commercial Attenuation of Material Utility",

    "conversion-pathways-in-food-systems":
        "Conversion Pathways in Food Systems",

    "preservation-of-heterogeneity":
        "The Preservation of Heterogeneity",

    "relationally-preservative-compression":
        "Relationally Preservative Compression",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize(title):
    title = unicodedata.normalize("NFKC", title).casefold()
    return re.sub(r"[\W_]+", " ", title).strip()


records = [
    json.loads(line)
    for line in SOURCE.read_text().splitlines()
    if line.strip()
]

# Reuse the existing passage-recovery implementation.
script = ROOT / "recover_classification_passages.py"

prefix, separator, _ = script.read_text().partition(
    "\nold = load(ORIGINAL)"
)

assert separator, "Recovery script structure has changed"

namespace = {"__file__": str(script)}

exec(compile(prefix, "recovery_functions", "exec"), namespace)

recover = namespace["recover"]

titles = {
    normalize(r["title"]): r
    for r in records
}

added = 0

for slug, title in PUBLICATIONS.items():

    key = normalize(title)

    # Also check for existing titles with subtitles.
    matches = [
        r for r in records
        if normalize(r["title"]) == key
        or normalize(r["title"]).startswith(key + " ")
        or key.startswith(normalize(r["title"]) + " ")
    ]

    if matches:
        print("POSSIBLE EXISTING MANUSCRIPT:", title)

        for match in matches:
            print("   ", match["title"])

        continue

    pdf = ACQUISITIONS / f"{slug}.pdf"
    txt = ACQUISITIONS / f"{slug}.txt"

    assert pdf.is_file(), pdf
    assert txt.is_file(), txt

    pdf_hash = digest(pdf.read_bytes())
    text_bytes = txt.read_bytes()
    text_hash = digest(text_bytes)

    kind, passage, status = recover(
        text_bytes.decode("utf-8", errors="replace")
    )

    mid = digest(
        ("supplementary-publication:" + slug).encode()
    )

    record = {
        "manuscript_id": mid,
        "title": title,
        "date": "2026-12",
        "date_precision": "month",
        "date_basis": "publication_month",
        "registry_status": "supplementary_acquisition",
        "representation": "pdf_fulltext",
        "pdf_path": str(pdf.relative_to(ROOT)),
        "pdf_sha256": pdf_hash,
        "text_path": str(txt.relative_to(ROOT)),
        "text_sha256": text_hash,
        "publication_url": (
            "https://standardgalactic.github.io/"
            f"research/{slug}.pdf"
        ),
        "candidate_abstract_ids": [],
        "source_type": kind,
        "passage": passage,
        "passage_words": len(passage.split()),
        "passage_sha256": (
            digest(passage.encode()) if passage else None
        ),
        "status": status,
        "identity_status": "supplementary_publication",
        "reuse_classification": False,
        "disposition": (
            "new_classification_required"
            if passage else "insufficient_text"
        ),
    }

    records.append(record)
    added += 1

    print("\nADDED:", title)
    print("Source:", kind)
    print("Words:", len(passage.split()))
    print("Passage:", passage[:1000])

assert len(records) == len({
    r["manuscript_id"] for r in records
})

with OUTPUT.open("w", encoding="utf-8") as out:
    for record in records:
        out.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

print("\nSUPPLEMENTARY INTEGRATION")
print("=" * 60)
print("Added:", added)
print("Total manuscripts:", len(records))

for key, count in Counter(
    r["disposition"] for r in records
).most_common():
    print(f"{key:45s} {count:6,d}")

print("\nOutput:", OUTPUT)
