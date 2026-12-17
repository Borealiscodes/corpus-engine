#!/usr/bin/env python3

import json
import hashlib
from pathlib import Path
from collections import Counter, defaultdict
from functools import lru_cache

SOURCE = Path(
    "experiments/comprehensive-topic-geometry/registry"
)

DEST = Path(
    "experiments/chronological-abstracts/registry"
)

RECOVERY = SOURCE / "full-latex-recovery-v3.jsonl"
MANUSCRIPTS = SOURCE / "manuscripts-v4.jsonl"

OUTPUT = DEST / "frontier-input-v1.jsonl"
SUMMARY = DEST / "frontier-input-v1-summary.json"

if OUTPUT.exists() or SUMMARY.exists():
    raise SystemExit("Registry already exists; refusing overwrite.")


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


@lru_cache(maxsize=None)
def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def validate(candidate):

    if not candidate:
        return False

    path = candidate.get("path")
    expected = candidate.get("sha256")

    if not path or not expected:
        return False

    p = Path(path)

    return p.is_file() and digest(str(p)) == expected


recovery = load(RECOVERY)
manuscripts = load(MANUSCRIPTS)

assert len(recovery) == 1473

by_artifact = defaultdict(list)

for m in manuscripts:
    for aid in m.get("artifact_ids", []):
        by_artifact[aid].append(m)

results = []
counts = Counter()

for r in recovery:

    matches = {
        m["manuscript_id"]: m
        for aid in r["artifact_ids"]
        for m in by_artifact.get(aid, [])
    }

    m = (
        next(iter(matches.values()))
        if len(matches) == 1
        else {}
    )

    tex = r.get("selected") or {}
    previous = m.get("selected") or {}

    review = r.get("representation_review") or {}

    latex = None
    pdf = None

    if tex:
        latex = {
            "representation": "expanded_latex",
            "artifact_id": tex.get("artifact_id"),
            "path": tex.get("expanded_latex_path"),
            "sha256": tex.get("expanded_latex_sha256"),
            "master_path": tex.get("master_path"),
            "bytes": tex.get("expanded_bytes", 0),
            "missing_dependencies": len(
                tex.get("missing_dependencies", [])
            ),
        }

    if previous.get("representation") == "pdf_fulltext":
        pdf = {
            "representation": "pdf_fulltext",
            "artifact_id": previous.get("artifact_id"),
            "path": previous.get("text_path"),
            "sha256": previous.get("text_sha256"),
            "words": previous.get("words"),
            "pages": previous.get("pages"),
            "quality_flags": previous.get("quality_flags", []),
        }

    latex_valid = validate(latex)
    pdf_valid = validate(pdf)

    selected = None
    status = "pending_review"
    reason = None

    if len(matches) != 1:
        reason = "registry_identity_unresolved"

    elif not r["title"].strip():
        reason = "empty_title"

    elif review.get("status") == "pdf_fallback_recommended":

        if pdf_valid:
            selected = pdf
            reason = "fuller_pdf_representation"
            status = "candidate"
        else:
            reason = "recommended_pdf_unavailable"

    elif latex_valid:

        if latex["bytes"] < 1024:

            if pdf_valid and (pdf.get("words") or 0) >= 200:
                selected = pdf
                reason = "pdf_preferred_over_short_latex"
                status = "candidate"
            else:
                reason = "short_latex_requires_review"

        elif latex["missing_dependencies"]:

            if pdf_valid:
                selected = pdf
                reason = "pdf_preferred_over_partial_latex"
                status = "candidate"
            else:
                reason = "partial_latex_requires_review"

        else:
            selected = latex
            reason = "recovered_latex"
            status = "candidate"

    elif pdf_valid:
        selected = pdf
        reason = "available_pdf_fulltext"
        status = "candidate"

    else:
        reason = "no_verified_input_file"

    # Extremely short PDF texts also require review.

    if (
        selected
        and selected["representation"] == "pdf_fulltext"
        and (selected.get("words") or 0) < 200
    ):
        status = "pending_review"
        reason = "short_pdf_requires_review"

    entry = {
        "version": "frontier-input-v1",
        "chronology_index": r["chronology_index"],
        "chronology_sha256": r["chronology_sha256"],
        "title": r["title"],
        "chronological_start": r.get("chronological_start"),
        "artifact_ids": r["artifact_ids"],
        "manuscript_id": m.get("manuscript_id"),
        "status": status,
        "selection_reason": reason,
        "selected": selected,
        "latex_candidate": latex,
        "pdf_candidate": pdf,
        "latex_hash_verified": latex_valid,
        "pdf_hash_verified": pdf_valid,
        "textual_completeness_verified": False,
        "abstract_status": "not_generated",
    }

    results.append(entry)
    counts[reason] += 1

assert len(results) == 1473
assert sum(counts.values()) == 1473

for a, b in zip(recovery, results):

    for key in (
        "chronology_index",
        "chronology_sha256",
        "title",
        "artifact_ids",
    ):
        assert a[key] == b[key], key

temporary = OUTPUT.with_suffix(".tmp")

with temporary.open("w", encoding="utf-8") as f:
    for r in results:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

temporary.replace(OUTPUT)

summary = {
    "chronological_entries": len(results),
    "chronology_sha256": results[0]["chronology_sha256"],
    "recovery_manifest_sha256": digest(str(RECOVERY)),
    "manuscript_registry_sha256": digest(str(MANUSCRIPTS)),
    "output_sha256": digest(str(OUTPUT)),
    "status_counts": dict(Counter(
        r["status"] for r in results
    )),
    "selection_reasons": dict(counts),
    "selected_representations": dict(Counter(
        (r["selected"] or {}).get("representation", "none")
        for r in results
    )),
}

SUMMARY.write_text(
    json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
)

print(json.dumps(summary, indent=2))

print("\n=== PENDING REVIEW ===")

for r in results:
    if r["status"] == "pending_review":
        print(
            r["chronology_index"],
            r["selection_reason"],
            r["title"]
        )
