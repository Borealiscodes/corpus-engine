#!/usr/bin/env python3

import json
import re
import unicodedata
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent

PASSAGES = ROOT / "metadata/classification-passages-v1.jsonl"
ABSTRACTS = ROOT / "metadata/abstracts-clean.jsonl"
OUTPUT = ROOT / "metadata/abstract-identity-reconciliation-v1.jsonl"

SHINGLE_SIZE = 5
SEARCH_CHARS = 100000


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def tokens(text):
    text = unicodedata.normalize("NFKC", text).casefold()

    text = re.sub(
        r"(?<=\w)-\s*\n\s*(?=\w)", "", text
    )

    return re.findall(r"\w+", text)


def shingles(text):
    words = tokens(text)

    return {
        tuple(words[i:i + SHINGLE_SIZE])
        for i in range(len(words) - SHINGLE_SIZE + 1)
    }


abstracts = {
    r["id"]: r
    for r in load(ABSTRACTS)
}

counts = Counter()
results = []

for r in load(PASSAGES):

    if r["source_type"] not in {
        "original_abstract",
        "unresolved_identity"
    }:
        continue

    path = r.get("text_path")
    scores = []

    if path and (ROOT / path).is_file():

        with (ROOT / path).open(
            encoding="utf-8", errors="replace"
        ) as f:
            manuscript = shingles(f.read(SEARCH_CHARS))

        for aid in r["candidate_abstract_ids"]:
            candidate = abstracts.get(aid, {})

            abstract = (
                candidate.get("abstract_clean")
                or candidate.get("abstract")
                or ""
            )

            a = shingles(abstract)

            if not a:
                continue

            score = len(a & manuscript) / len(a)

            scores.append({
                "abstract_id": aid,
                "containment": score,
                "shingles": len(a),
            })

    scores.sort(
        key=lambda x: x["containment"],
        reverse=True
    )

    best = scores[0]["containment"] if scores else 0

    second = (
        scores[1]["containment"]
        if len(scores) > 1 else 0
    )

    margin = best - second

    if not scores:
        status = "no_comparison"

    elif scores[0]["shingles"] < 20:
        status = "insufficient_evidence"

    elif best >= 0.90 and margin >= 0.15:
        status = "strong_text_match"

    elif best >= 0.90:
        status = "multiple_strong_matches"

    elif best >= 0.50 and margin >= 0.20:
        status = "probable_text_match"

    else:
        status = "unresolved"

    results.append({
        "manuscript_id": r["manuscript_id"],
        "title": r["title"],
        "previous_source_type": r["source_type"],
        "status": status,
        "best_score": best,
        "margin": margin,
        "candidates": scores,
    })

    counts[(r["source_type"], status)] += 1


with OUTPUT.open("w", encoding="utf-8") as out:
    for r in results:
        out.write(
            json.dumps(r, ensure_ascii=False) + "\n"
        )

print("ABSTRACT IDENTITY RECONCILIATION")
print("=" * 72)

for (source, status), count in sorted(counts.items()):
    print(f"{source:25s} {status:30s} {count:6,d}")

print("\nOutput:", OUTPUT)
