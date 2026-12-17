#!/usr/bin/env python3

import json
import re
import math
import hashlib
from pathlib import Path
from collections import defaultdict, Counter
from functools import lru_cache

BASE = Path("experiments/comprehensive-topic-geometry")
REG = BASE / "registry"

INPUT = REG / "full-latex-recovery-v2.jsonl"
OUTPUT = REG / "full-latex-recovery-v3.jsonl"
SUMMARY = REG / "full-latex-recovery-v3-summary.json"

if OUTPUT.exists() or SUMMARY.exists():
    raise SystemExit("Version 3 already exists; refusing overwrite.")


def load(path):
    return [
        json.loads(s)
        for s in path.read_text().splitlines()
        if s.strip()
    ]


@lru_cache(maxsize=None)
def word_count(path):
    text = Path(path).read_text(errors="replace")
    text = re.sub(r"(?<!\\)%[^\n]*", "", text)
    text = re.sub(r"\\[A-Za-z@]+\*?", " ", text)
    return len(re.findall(r"\b\w+\b", text))


recovery = load(INPUT)
manuscripts = load(REG / "manuscripts-v4.jsonl")

assert len(recovery) == 1473

by_artifact = defaultdict(list)

for m in manuscripts:
    for aid in m.get("artifact_ids", []):
        by_artifact[aid].append(m)

counts = Counter()
changes = []
fallbacks = []

for r in recovery:

    r["version"] = "full-latex-recovery-v3"

    selected = r.get("selected")

    if not selected:
        counts["pdf_only"] += 1
        continue

    matches = {
        m["manuscript_id"]: m
        for aid in r["artifact_ids"]
        for m in by_artifact.get(aid, [])
    }

    if len(matches) != 1:
        counts["registry_match_unresolved"] += 1
        continue

    m = next(iter(matches.values()))
    pdf = m.get("selected") or {}

    if pdf.get("representation") != "pdf_fulltext":
        counts["no_pdf_comparison"] += 1
        continue

    pdf_words = pdf.get("words") or 0

    if pdf_words < 100:
        counts["insufficient_pdf_comparison"] += 1
        continue

    before = word_count(
        selected["expanded_latex_path"]
    )

    ratio = before / pdf_words

    if ratio >= 0.5:
        counts["existing_selection_retained"] += 1
        continue

    candidates = []

    for a in r["attempts"]:

        path = a.get("expanded_latex_path")

        if not path:
            continue

        if a.get("missing_dependencies"):
            continue

        words = word_count(path)
        candidate_ratio = words / pdf_words

        if candidate_ratio < 0.5:
            continue

        distance = abs(math.log(candidate_ratio))

        candidates.append((
            distance,
            -words,
            a["master_path"],
            a,
            words
        ))

    if not candidates:

        r["representation_review"] = {
            "status": "pdf_fallback_recommended",
            "latex_words": before,
            "pdf_words": pdf_words,
            "latex_pdf_ratio": ratio,
            "pdf_candidate": pdf,
        }

        counts["pdf_fallback_recommended"] += 1
        fallbacks.append(r["title"])
        continue

    best = min(
        candidates,
        key=lambda c: c[:3]
    )

    replacement = best[3]
    after = best[4]

    r["previous_selected"] = selected
    r["selected"] = replacement
    r["status"] = replacement["status"]

    r["representation_review"] = {
        "status": "alternative_selected",
        "selection_basis": (
            "associated_pdf_word_count_agreement"
        ),
        "previous_words": before,
        "selected_words": after,
        "pdf_words": pdf_words,
        "previous_ratio": ratio,
        "selected_ratio": after / pdf_words,
        "textual_completeness_verified": False,
        "exact_pdf_revision_verified": False,
    }

    counts["alternative_selected"] += 1

    changes.append({
        "chronology_index": r["chronology_index"],
        "title": r["title"],
        "previous_words": before,
        "selected_words": after,
        "pdf_words": pdf_words,
        "previous_master": selected["master_path"],
        "selected_master": replacement["master_path"],
    })

    print("\n" + r["title"])
    print(f"  Words: {before} -> {after}")
    print(f"  PDF words: {pdf_words}")
    print(f"  Ratio: {ratio:.3f} -> {after/pdf_words:.3f}")
    print("  Selected:", replacement["master_path"])


# Verify chronological identity and order.

original = load(INPUT)

assert len(original) == len(recovery) == 1473

for a, b in zip(original, recovery):

    for key in (
        "chronology_index",
        "chronology_sha256",
        "title",
        "artifact_ids",
    ):
        assert a[key] == b[key], key


# Verify the expected correction population before writing.

assert len(changes) == 22, (
    "Unexpected replacement count", len(changes)
)

assert len(fallbacks) == 6, (
    "Unexpected fallback count", len(fallbacks)
)

assert sum(counts.values()) == 1473

temporary = OUTPUT.with_suffix(".tmp")

with temporary.open("w", encoding="utf-8") as f:
    for r in recovery:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

temporary.replace(OUTPUT)

summary = {
    "version": "full-latex-recovery-v3",
    "chronological_entries": len(recovery),
    "chronology_sha256": recovery[0]["chronology_sha256"],
    "input_sha256": hashlib.sha256(
        INPUT.read_bytes()
    ).hexdigest(),
    "output_sha256": hashlib.sha256(
        OUTPUT.read_bytes()
    ).hexdigest(),
    "selection_counts": dict(counts),
    "approximate_words_gained": sum(
        c["selected_words"] - c["previous_words"]
        for c in changes
    ),
    "changes": changes,
    "pdf_fallback_recommendations": fallbacks,
}

SUMMARY.write_text(
    json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
)

print("\n=== REPRESENTATION SELECTION V3 ===")
print(json.dumps(dict(counts), indent=2))

print(
    "Approximate words gained:",
    summary["approximate_words_gained"]
)

print("Chronological entries:", len(recovery))
print("Manifest:", OUTPUT)
print("Summary:", SUMMARY)
