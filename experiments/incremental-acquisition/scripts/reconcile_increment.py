
import json
import hashlib
import unicodedata
import re

from pathlib import Path
from collections import Counter

HOME = Path.home()
ENGINE = HOME / "corpus-engine"
INVENTORY = HOME / "corpus-inventory"

ROOT = ENGINE / "experiments/incremental-acquisition"

DOCS = ROOT / "registry/documents-increment-v1.jsonl"
PDFS = ROOT / "registry/pdf-increment-v1.jsonl"

CHRONOLOGY = (
    INVENTORY / "chronology/derived"
    / "augmented-chronology-v11.jsonl"
)

ARTIFACTS = (
    INVENTORY / "chronology/derived"
    / "unified-chronology-v7.jsonl"
)

OUTPUT = ROOT / "registry/identity-reconciliation-v1.jsonl"

def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def normalize(value):
    return "".join(
        c for c in unicodedata.normalize(
            "NFKC", value or ""
        ).casefold()
        if c.isalnum()
    )

def words(value):
    return set(re.findall(
        r"\w+",
        unicodedata.normalize(
            "NFKC", value or ""
        ).casefold()
    ))

assert not OUTPUT.exists()

docs = load(DOCS)
pdfs = load(PDFS)
chronology = load(CHRONOLOGY)
artifacts = load(ARTIFACTS)

assert len(docs) == 9
assert len(pdfs) == 9
assert len(chronology) == 1473
assert len(artifacts) == 3219

historical_sha = digest(CHRONOLOGY)

artifact_ids = {
    a["artifact_id"] for a in artifacts
}

physical_hashes = {
    a.get("file_sha256")
    for a in artifacts
    if a.get("file_sha256")
}

pdf_by_source = {
    p["associated_source_sha256"]: p
    for p in pdfs
}

records = []

for doc in docs:
    pdf = pdf_by_source[doc["file_sha256"]]

    tex_id = "tex:" + doc["id"]
    pdf_id = pdf["artifact_id"]

    title = doc["title"]
    key = normalize(title)

    exact_matches = []
    prefix_matches = []
    similar_titles = []

    for index, group in enumerate(chronology, 1):
        variants = [
            group.get("title"),
            group.get("normalized_title"),
            *group.get("title_variants", []),
        ]

        variants = [
            v for v in variants
            if isinstance(v, str) and v.strip()
        ]

        keys = [normalize(v) for v in variants]

        match = {
            "chronology_index": index,
            "title": group.get("title"),
            "artifact_ids": group["artifact_ids"],
        }

        if key in keys:
            exact_matches.append(match)
            continue

        if any(
            min(len(k), len(key)) >= 20
            and (k.startswith(key) or key.startswith(k))
            for k in keys
        ):
            prefix_matches.append(match)
            continue

        a = words(title)
        b = words(group.get("title"))

        similarity = (
            len(a & b) / len(a | b)
            if a | b else 0
        )

        if similarity >= 0.60:
            similar_titles.append({
                **match,
                "title_word_jaccard": similarity,
            })

    existing_tex = tex_id in artifact_ids
    existing_pdf = pdf_id in artifact_ids
    existing_hash = doc["file_sha256"] in physical_hashes

    authorial = bool(re.match(
        r"^Flyxion\b",
        doc.get("author") or "",
        re.I
    ))

    if (
        existing_tex
        or existing_pdf
        or existing_hash
        or exact_matches
        or prefix_matches
    ):
        disposition = "existing_identity_review"

    elif not authorial:
        disposition = "authorial_attribution_review"

    elif similar_titles:
        disposition = "similar_title_review"

    else:
        disposition = "distinct_new_work_candidate"

    record = {
        "version": "identity-reconciliation-v1",
        "title": title,
        "document_id": doc["id"],
        "tex_artifact_id": tex_id,
        "pdf_artifact_id": pdf_id,
        "file_sha256": doc["file_sha256"],
        "pdf_sha256": pdf["pdf_sha256"],
        "author": doc["author"],
        "declared_date": doc["date"],
        "primary_authorial_attribution": authorial,
        "existing_tex_artifact": existing_tex,
        "existing_pdf_artifact": existing_pdf,
        "existing_physical_source_hash": existing_hash,
        "exact_title_matches": exact_matches,
        "prefix_title_matches": prefix_matches,
        "similar_titles": similar_titles,
        "disposition": disposition,
        "chronology_sha256": historical_sha,
        "bibliographic_identity_verified": False,
        "historical_chronology_modified": False,
    }

    records.append(record)

    print("\n" + title)
    print("  Disposition:", disposition)

    for match in (
        exact_matches + prefix_matches + similar_titles
    ):
        print(
            "  Historical candidate:",
            match["chronology_index"],
            match["title"],
        )

assert len(records) == 9
assert digest(CHRONOLOGY) == historical_sha

with OUTPUT.open("x") as f:
    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

print("\nDispositions:")
print(json.dumps(dict(Counter(
    r["disposition"] for r in records
)), indent=2))

print("Registry SHA256:", digest(OUTPUT))
print("Historical chronology unchanged:", len(chronology))

