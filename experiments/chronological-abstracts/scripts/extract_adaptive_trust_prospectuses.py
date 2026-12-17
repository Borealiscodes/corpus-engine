#!/usr/bin/env python3

import json
import re
import hashlib
import unicodedata
from pathlib import Path
from collections import defaultdict, Counter

BASE = Path("experiments/chronological-abstracts")

RECOVERY = Path(
    "experiments/comprehensive-topic-geometry/"
    "registry/full-latex-recovery-v3.jsonl"
)

INPUT = BASE / "registry/frontier-input-v1.jsonl"
OUTPUT = BASE / "registry/adaptive-trust-prospectuses-v1.jsonl"

if OUTPUT.exists():
    raise SystemExit("Output already exists; refusing overwrite.")


def load(path):
    return [
        json.loads(s)
        for s in path.read_text().splitlines()
        if s.strip()
    ]


def normalize(title):
    title = unicodedata.normalize("NFKC", title)
    title = title.casefold()
    return "".join(c for c in title if c.isalnum())


def sha(data):
    return hashlib.sha256(data).hexdigest()


recovery = load(RECOVERY)
registry = load(INPUT)

assert len(recovery) == len(registry) == 1473

parent = next(
    r for r in recovery
    if r["chronology_index"] == 135
)

source = parent["selected"]
path = Path(source["expanded_latex_path"])

raw = path.read_bytes()

assert sha(raw) == source["expanded_latex_sha256"]

text = raw.decode("utf-8")

heading = re.compile(
    r"\\subsection\{Essay\s+"
    r"(?P<cycle>[12])\.(?P<number>\d+):\s*"
    r"(?P<title>[^{}]+)\}"
)

headings = list(heading.finditer(text))

assert len(headings) == 40

expected = {
    (cycle, number)
    for cycle in (1, 2)
    for number in range(1, 21)
}

observed = {
    (int(h["cycle"]), int(h["number"]))
    for h in headings
}

assert observed == expected

by_title = defaultdict(list)

for r in registry:
    if r["title"].strip():
        by_title[normalize(r["title"])].append(r)

results = []

for h in headings:

    cycle = int(h["cycle"])
    number = int(h["number"])
    title = h["title"]

    # Bound each prospectus by the next section or subsection.

    remainder = text[h.end():]

    boundary = re.search(
        r"(?m)^\s*\\(?:section|subsection)\*?\{",
        remainder
    )

    body = (
        remainder[:boundary.start()]
        if boundary else remainder
    )

    abstract = re.search(
        r"\\textbf\{Abstract:\}\s*(.*?)"
        r"(?=\\textbf\{Outline:\})",
        body,
        re.S
    )

    outline = re.search(
        r"\\textbf\{Outline:\}\s*(.*?)"
        r"(?=\\textbf\{Cross-reference:\})",
        body,
        re.S
    )

    crossref = re.search(
        r"\\textbf\{Cross-reference:\}\s*([^\n]+)",
        body
    )

    assert abstract, (cycle, number, "missing abstract")
    assert outline, (cycle, number, "missing outline")

    matches = by_title.get(normalize(title), [])

    abstract_text = abstract.group(1).strip()
    outline_text = outline.group(1).strip()

    result = {
        "version": "adaptive-trust-prospectuses-v1",
        "essay_id": f"{cycle}.{number}",
        "cycle": cycle,
        "essay_number": number,
        "title_latex": title,
        "normalized_title": normalize(title),
        "authorial_abstract_latex": abstract_text,
        "authorial_outline_latex": outline_text,
        "cross_reference_latex": (
            crossref.group(1).strip()
            if crossref else None
        ),
        "annotation_type": "research_prospectus",
        "source_chronology_index": 135,
        "chronology_sha256": parent["chronology_sha256"],
        "source_artifact_id": source["artifact_id"],
        "source_path": str(path),
        "source_sha256": sha(raw),
        "source_start_line": text.count(
            "\n", 0, h.start()
        ) + 1,
        "abstract_sha256": sha(
            abstract_text.encode("utf-8")
        ),
        "chronology_matches": [
            {
                "chronology_index": r["chronology_index"],
                "title": r["title"],
                "status": r["status"],
                "selection_reason": r["selection_reason"],
            }
            for r in matches
        ],
        "match_status": (
            "unique_title_match"
            if len(matches) == 1
            else "multiple_title_matches"
            if matches
            else "unmatched"
        ),
        "full_manuscript_verified": False,
    }

    results.append(result)

    indices = [
        r["chronology_index"]
        for r in matches
    ]

    print(
        f"{cycle}.{number:02d}  "
        f"{result['match_status']:24s}  "
        f"{indices}  {title}"
    )

assert len(results) == 40

with OUTPUT.open("x", encoding="utf-8") as f:
    for r in results:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print("\n=== PROSPECTUS RECOVERY ===")

for status, count in Counter(
    r["match_status"] for r in results
).items():
    print(status, count)

matched_indices = {
    m["chronology_index"]
    for r in results
    for m in r["chronology_matches"]
}

pending_indices = {
    m["chronology_index"]
    for r in results
    for m in r["chronology_matches"]
    if m["status"] == "pending_review"
}

print("Recovered prospectuses:", len(results))
print("Matched chronological entries:", len(matched_indices))
print("Matched pending entries:", len(pending_indices))
print("Authoritative chronology:", len(registry))
print("Output:", OUTPUT)
