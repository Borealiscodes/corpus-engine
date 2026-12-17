import json
import hashlib

from pathlib import Path
from collections import Counter

ROOT = Path("experiments/compiled-artifact-reconciliation")
REGISTRY = ROOT / "registry"

FRONTIER = Path(
    "experiments/chronological-abstracts/"
    "registry/frontier-input-v2.jsonl"
)

CONCORDANCE = REGISTRY / "latex-concordance-v1.jsonl"
PREVIOUS = REGISTRY / "source-selection-overlay-v1.jsonl"

OUTPUT = REGISTRY / "substantive-expansion-overlay-v1.jsonl"
SUMMARY = ROOT / "reports/substantive-expansion-overlay-v1-summary.json"

assert not OUTPUT.exists()
assert not SUMMARY.exists()


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def sha256(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


frontier = load(FRONTIER)
concordance = load(CONCORDANCE)
previous = load(PREVIOUS)

assert len(frontier) == len(concordance) == 1473
assert len(previous) == 6

frontier_index = {
    r["chronology_index"]: r
    for r in frontier
}

previous_indices = {
    r["chronology_index"]
    for r in previous
}

output = []
counts = Counter()

for r in concordance:
    index = r["chronology_index"]

    if index in previous_indices:
        continue

    candidates = []

    for c in r["comparisons"]:
        m = c["metrics"]
        a = c["alternative"]

        if a["structure"] != "closed_document":
            continue

        if a["missing_dependencies"]:
            continue

        if m["selected_containment"] < 0.80:
            continue

        if m["word_ratio"] < 1.25:
            continue

        candidates.append(c)

    if not candidates:
        continue

    best = max(
        candidates,
        key=lambda c: (
            c["metrics"]["selected_containment"],
            c["metrics"]["alternative_words"]
        )
    )

    m = best["metrics"]
    alternative = best["alternative"]

    f = frontier_index[index]
    selected = f.get("selected") or {}

    assert (
        f["chronology_sha256"]
        == r["chronology_sha256"]
    )

    assert f["artifact_ids"] == r["artifact_ids"]

    baseline_matches = (
        selected.get("sha256")
        == r["selected"]["sha256"]
    )

    if not f["abstract_generation_eligible"]:
        decision = "not_generation_eligible"

    elif selected.get("representation") != "expanded_latex":
        decision = "frontier_representation_differs"

    elif not baseline_matches:
        decision = "frontier_baseline_mismatch"

    elif (
        index == 85
        and r["selected"]["structure"] == "unclosed_document"
    ):
        decision = "prefer_closed_substantive_expansion"

    elif m["selected_containment"] >= 0.95:
        decision = "prefer_high_containment_expansion"

    elif m["selected_containment"] >= 0.90:
        decision = "targeted_revision_review"

    else:
        decision = "substantive_revision_review"

    assert sha256(alternative["path"]) == alternative["sha256"]

    if selected.get("path"):
        assert sha256(selected["path"]) == selected["sha256"]

    preferred = {
        "representation": "expanded_latex",
        "artifact_id": alternative["artifact_id"],
        "path": alternative["path"],
        "sha256": alternative["sha256"],
        "master_path": alternative["master_path"],
        "bytes": alternative["bytes"],
        "missing_dependencies": alternative[
            "missing_dependencies"
        ],
    }

    output.append({
        "version": "substantive-expansion-overlay-v1",
        "chronology_index": index,
        "chronology_sha256": f["chronology_sha256"],
        "title": f["title"],
        "artifact_ids": f["artifact_ids"],
        "decision": decision,
        "decision_status": "provisional",
        "frontier_baseline_matches": baseline_matches,
        "previous_source": selected,
        "proposed_source": preferred,
        "concordance_metrics": m,
        "approximate_additional_words": (
            m["alternative_words"]
            - m["selected_words"]
        ),
        "previous_structure": r["selected"]["structure"],
        "proposed_structure": alternative["structure"],
        "proposed_chapters": alternative["chapters"],
        "proposed_sections": alternative["sections"],
        "proposed_appendix_commands":
            alternative["appendix_commands"],
        "revision_identity_verified": False,
        "textual_completeness_verified": False,
        "historical_chronology_modified": False,
    })

    counts[decision] += 1

assert len(output) == 26

assert sum(
    r["approximate_additional_words"]
    for r in output
) == 267394

preferred = [
    r for r in output
    if r["decision"].startswith("prefer_")
]

with OUTPUT.open("x") as f:
    for r in output:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

summary = {
    "version": "substantive-expansion-overlay-v1",
    "historical_entries": len(frontier),
    "generation_eligible_entries": sum(
        r["abstract_generation_eligible"]
        for r in frontier
    ),
    "frontier_registry_sha256": sha256(FRONTIER),
    "concordance_registry_sha256": sha256(CONCORDANCE),
    "previous_overlay_sha256": sha256(PREVIOUS),
    "output_sha256": sha256(OUTPUT),
    "expansion_candidates": len(output),
    "decisions": dict(counts),
    "provisionally_preferred_expansions": len(preferred),
    "approximate_potential_additional_words": sum(
        r["approximate_additional_words"]
        for r in output
    ),
    "approximate_preferred_additional_words": sum(
        r["approximate_additional_words"]
        for r in preferred
    ),
    "historical_entries_added": 0,
    "historical_entries_removed": 0,
    "frontier_registry_modified": False,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

for r in sorted(
    output,
    key=lambda r: r["approximate_additional_words"],
    reverse=True
):
    print(
        f'{r["chronology_index"]:4d} | '
        f'{r["approximate_additional_words"]:8,} words | '
        f'{r["decision"]} | '
        f'{r["title"]}'
    )

