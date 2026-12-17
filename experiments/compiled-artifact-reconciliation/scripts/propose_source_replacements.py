import json
import hashlib

from pathlib import Path
from collections import Counter

ROOT = Path("experiments/compiled-artifact-reconciliation")

SOURCE = ROOT / "registry/compiled-concordance-v1.jsonl"
OUTPUT = ROOT / "registry/source-replacement-proposals-v1.jsonl"

assert not OUTPUT.exists()

records = [
    json.loads(line)
    for line in SOURCE.read_text().splitlines()
    if line.strip()
]

assert len(records) == 1473

proposals = []
counts = Counter()

for r in records:
    selected_hash = r["selected_latex_sha256"]

    selected = [
        c for c in r["comparisons"]
        if c["latex_sha256"] == selected_hash
    ]

    alternatives = [
        c for c in r["comparisons"]
        if c["latex_sha256"] != selected_hash
    ]

    selected_by_pdf = {}

    for c in selected:
        key = c["pdf_artifact_id"]
        score = c["fivegram"]["jaccard"] or 0

        previous = selected_by_pdf.get(key)

        if previous is None or score > (
            previous["fivegram"]["jaccard"] or 0
        ):
            selected_by_pdf[key] = c

    selected_best = max(
        (c["fivegram"]["jaccard"] or 0 for c in selected),
        default=0
    )

    candidates = []

    for c in alternatives:
        baseline = selected_by_pdf.get(c["pdf_artifact_id"])

        if baseline is None:
            continue

        metrics = c["fivegram"]

        score = metrics["jaccard"] or 0
        previous_score = baseline["fivegram"]["jaccard"] or 0

        gain = score - previous_score
        global_gain = score - selected_best

        if c["latex_structure"] != "closed_document":
            continue

        if c["latex_missing_dependencies"]:
            continue

        if score < 0.50:
            continue

        if (metrics["latex_in_pdf"] or 0) < 0.65:
            continue

        if (metrics["pdf_in_latex"] or 0) < 0.65:
            continue

        if gain < 0.20 or global_gain < 0.15:
            continue

        candidates.append({
            "previous": baseline,
            "proposed": c,
            "same_pdf_jaccard_gain": gain,
            "best_selected_jaccard": selected_best,
            "global_jaccard_gain": global_gain,
        })

    candidates.sort(
        key=lambda c: (
            c["global_jaccard_gain"],
            c["same_pdf_jaccard_gain"],
            c["proposed"]["fivegram"]["jaccard"]
        ),
        reverse=True
    )

    if candidates:
        disposition = "strong_replacement_proposal"
    elif not selected:
        disposition = "no_selected_pdf_comparison"
    else:
        disposition = "retain_pending_revision_review"

    counts[disposition] += 1

    proposals.append({
        "version": "source-replacement-proposals-v1",
        "chronology_index": r["chronology_index"],
        "chronology_sha256": r["chronology_sha256"],
        "title": r["title"],
        "artifact_ids": r["artifact_ids"],
        "selected_latex_sha256": selected_hash,
        "disposition": disposition,
        "proposal": candidates[0] if candidates else None,
        "qualifying_comparisons": len(candidates),
        "selection_changed": False,
        "revision_identity_verified": False,
        "textual_completeness_verified": False,
    })

assert len(proposals) == 1473

for a, b in zip(records, proposals):
    for key in (
        "chronology_index",
        "chronology_sha256",
        "title",
        "artifact_ids",
    ):
        assert a[key] == b[key]

with OUTPUT.open("x") as f:
    for r in proposals:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(json.dumps({
    "historical_entries": len(proposals),
    "input_sha256": hashlib.sha256(
        SOURCE.read_bytes()
    ).hexdigest(),
    "output_sha256": hashlib.sha256(
        OUTPUT.read_bytes()
    ).hexdigest(),
    "dispositions": dict(counts),
    "selection_changes": 0,
}, indent=2))

print("\nStrong replacement proposals:\n")

for r in proposals:
    p = r["proposal"]

    if not p:
        continue

    old = p["previous"]
    new = p["proposed"]

    print(f'{r["chronology_index"]}: {r["title"]}')

    print(
        f'  Jaccard: '
        f'{old["fivegram"]["jaccard"]:.3f}'
        f' -> {new["fivegram"]["jaccard"]:.3f}'
    )

    print(f'  OLD: {old["latex_master_path"]}')
    print(f'  NEW: {new["latex_master_path"]}')
    print(f'  PDF: {new["pdf_artifact_id"]}')
    print()

