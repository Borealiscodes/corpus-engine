
import json
import hashlib
from copy import deepcopy
from pathlib import Path
from collections import Counter

ROOT = Path.home() / "corpus-engine"
EX = ROOT / "experiments"

A = EX / "chronological-abstracts/registry"
R = EX / "compiled-artifact-reconciliation/registry"
I = EX / "incremental-acquisition/registry"

C = Path.home() / "corpus-inventory/chronology/derived"

BASE = A / "frontier-input-v2.jsonl"
OUT = A / "frontier-input-v3.jsonl"
REPORT = A / "frontier-input-v3-summary.json"

assert not OUT.exists()
assert not REPORT.exists()

def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]

def digest(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

def indexed(rows, key="chronology_index"):
    result = {r[key]: r for r in rows}
    assert len(result) == len(rows)
    return result

def identity(row):
    return tuple(sorted(row["artifact_ids"]))

def verify_source(source):
    path = ROOT / source["path"]

    assert path.is_file(), path

    assert not any(
        p.casefold() in {"quarantine", "quaranteen"}
        for p in path.resolve().parts
    ), path

    assert digest(path) == source["sha256"], path

    return path

def source_hash(source):
    return (source or {}).get("sha256")

base = load(BASE)

old_chronology_path = C / "augmented-chronology-v11.jsonl"
new_chronology_path = C / "augmented-chronology-v12.jsonl"

old_chronology = load(old_chronology_path)
new_chronology = load(new_chronology_path)

old_sha = digest(old_chronology_path)
new_sha = digest(new_chronology_path)

crosswalk = indexed(
    load(C / "chronology-index-crosswalk-v11-v12.jsonl"),
    "v11_index"
)

replacement_path = R / "source-selection-overlay-v1.jsonl"
expansion_path = R / "substantive-expansion-overlay-v1.jsonl"

replacements = indexed(load(replacement_path))
expansions = indexed(load(expansion_path))

structures = indexed(
    load(R / "latex-structure-v1.jsonl")
)

compiled = indexed(
    load(R / "compiled-concordance-v1.jsonl")
)

increment_path = I / "representations-increment-v1.jsonl"
increment = load(increment_path)

assert len(base) == len(old_chronology) == 1473
assert len(new_chronology) == 1482
assert len(crosswalk) == 1473
assert len(replacements) == 6
assert len(expansions) == 26
assert len(increment) == 9

assert not set(replacements) & set(expansions)

assert new_chronology[:1472] == old_chronology[:1472]
assert new_chronology[-1] == old_chronology[-1]

PREFERRED = {
    "prefer_closed_substantive_expansion",
    "prefer_high_containment_expansion",
}

assert sum(
    r["decision"] in PREFERRED
    for r in expansions.values()
) == 16

# Explicit evidence-based refinement for record 865.

special_index = 865

special_sha = (
    "cd9446e38f2fde2a9c2b113bdaa3162a8"
    "d211e42e597426d7a1afde5cf441cfc"
)

special_pdf = (
    "pdf:39ea402530600d33f226569006c2aaea"
    "20547a4a2d79ff43a9776f0ecd6954d3"
)

special_candidates = [
    c for c in structures[special_index]["candidates"]
    if c["sha256"] == special_sha
]

assert len(special_candidates) == 1

special = special_candidates[0]

assert special["structure"] == "closed_document"
assert special["missing_dependencies"] == 0
assert special["chapters"] == 79
assert special["bibitems"] == 93

special_witnesses = [
    c for c in compiled[special_index]["comparisons"]
    if c["latex_sha256"] == special_sha
    and c["pdf_artifact_id"] == special_pdf
]

assert len(special_witnesses) == 1

special_witness = special_witnesses[0]

assert special_witness["fivegram"]["jaccard"] >= 0.60
assert special_witness["fivegram"]["pdf_in_latex"] >= 0.70

special_source = {
    "representation": "expanded_latex",
    **{
        k: special[k]
        for k in (
            "artifact_id",
            "path",
            "sha256",
            "master_path",
            "bytes",
            "missing_dependencies",
        )
    }
}

# Historical records are transferred through the crosswalk.

records = []
changes = []
counts = Counter()

for old in base:
    row = deepcopy(old)

    index = old["chronology_index"]
    mapping = crosswalk[index]
    successor = mapping["v12_index"]

    assert old["chronology_sha256"] == old_sha
    assert mapping["v11_chronology_sha256"] == old_sha
    assert mapping["v12_chronology_sha256"] == new_sha

    assert identity(old) == identity(mapping)
    assert identity(old) == identity(old_chronology[index - 1])
    assert identity(old) == identity(new_chronology[successor - 1])

    row["version"] = "frontier-input-v3"
    row["previous_chronology_index"] = index
    row["previous_chronology_sha256"] = old_sha
    row["chronology_index"] = successor
    row["chronology_sha256"] = new_sha
    row["previous_input_registry_sha256"] = digest(BASE)

    row["previous_selected"] = deepcopy(old.get("selected"))
    row["previous_selection_reason"] = old.get("selection_reason")

    row["source_selection_changed"] = False
    row["bibliography_reassociation_required"] = False

    decision = "historical_selection_retained"
    evidence = None

    if index in replacements:
        overlay = replacements[index]

        assert identity(overlay) == identity(old)
        assert overlay["chronology_sha256"] == old_sha

        assert row["abstract_generation_eligible"]

        assert source_hash(row["selected"]) == (
            overlay["previous_source"]["sha256"]
        )

        row["selected"] = deepcopy(
            overlay["preferred_source"]
        )

        decision = overlay["decision"]
        evidence = overlay

    elif index in expansions:
        overlay = expansions[index]

        assert identity(overlay) == identity(old)
        assert overlay["chronology_sha256"] == old_sha

        if overlay["decision"] in PREFERRED:
            assert row["abstract_generation_eligible"]

            assert source_hash(row["selected"]) == (
                overlay["previous_source"]["sha256"]
            )

            row["selected"] = deepcopy(
                overlay["proposed_source"]
            )

            decision = overlay["decision"]
            evidence = overlay

            if index == special_index:
                row["selected"] = deepcopy(special_source)

                decision = (
                    "prefer_expanded_source_with_compiled_witness"
                )

                evidence = {
                    "original_expansion_proposal": overlay,
                    "selected_structural_candidate": special,
                    "compiled_witness": special_witness,
                    "decision_status": "provisional",
                    "revision_identity_verified": False,
                    "internal_duplication_review_complete": False,
                }

        else:
            row["pending_expansion_review"] = overlay
            counts["expansion_review_retained"] += 1

    if source_hash(row.get("selected")) != source_hash(
        old.get("selected")
    ):
        row["source_selection_changed"] = True
        row["bibliography_reassociation_required"] = True
        row["selection_reason"] = decision
        row["selection_evidence"] = evidence

        row["annotation_status"] = (
            "source_changed_annotation_review_required"
        )

        if row["selected"]["representation"] == "expanded_latex":
            row["latex_candidate"] = deepcopy(row["selected"])
            row["latex_hash_verified"] = True

        changes.append({
            "chronology_index": successor,
            "previous_chronology_index": index,
            "title": row["title"],
            "previous_sha256": source_hash(old["selected"]),
            "selected_sha256": source_hash(row["selected"]),
            "decision": decision,
        })

    if row["abstract_generation_eligible"]:
        assert row["selected"] is not None
        verify_source(row["selected"])

    row["textual_completeness_verified"] = False

    counts[decision] += 1
    records.append(row)

# Incorporate the nine incremental manuscripts.

increment_by_identity = {
    identity(r): r for r in increment
}

assert len(increment_by_identity) == 9

for index in range(1473, 1482):
    group = new_chronology[index - 1]
    source = increment_by_identity[identity(group)]

    assert source["chronology_sha256"] == old_sha
    assert source["title"] == group["title"]

    selected = deepcopy(source["selected"])

    verify_source(selected)
    verify_source(source["latex_candidate"])
    verify_source(source["pdf_candidate"])

    assert selected["artifact_id"] in group["artifact_ids"]

    row = {
        "version": "frontier-input-v3",
        "chronology_index": index,
        "chronology_sha256": new_sha,
        "previous_chronology_index": None,
        "previous_chronology_sha256": None,
        "title": group["title"],
        "display_title": group["title"],
        "chronological_start": group["chronological_start"],
        "artifact_ids": group["artifact_ids"],
        "manuscript_id": source["document_id"],
        "status": "candidate",
        "selection_reason": source["selection_reason"],
        "selected": selected,
        "latex_candidate": source["latex_candidate"],
        "pdf_candidate": source["pdf_candidate"],
        "latex_hash_verified": True,
        "pdf_hash_verified": True,
        "catalogue_eligible": True,
        "abstract_generation_eligible": True,
        "processing_disposition": "incremental_fulltext_candidate",
        "annotation_status": "not_generated",
        "abstract_status": "not_generated",
        "previous_selected": None,
        "source_selection_changed": False,
        "bibliography_reassociation_required": False,
        "textual_completeness_verified": False,
        "bibliographic_identity_verified": False,
        "incremental_representation_evidence": source,
    }

    records.append(row)
    counts["incremental_manuscript_added"] += 1

records.sort(key=lambda r: r["chronology_index"])

# Validate the complete successor population.

assert len(records) == 1482

assert [
    r["chronology_index"] for r in records
] == list(range(1, 1483))

assert [
    identity(r) for r in records
] == [
    identity(r) for r in new_chronology
]

assert len(changes) == 22

assert sum(
    r["catalogue_eligible"] for r in records
) == 1474

assert sum(
    r["abstract_generation_eligible"] for r in records
) == 1413

assert counts["expansion_review_retained"] == 10

assert digest(old_chronology_path) == old_sha
assert digest(new_chronology_path) == new_sha

# Write only after successful validation.

with OUT.open("x") as f:
    for row in records:
        f.write(
            json.dumps(row, ensure_ascii=False) + "\n"
        )

report = {
    "version": "frontier-input-v3",
    "historical_records": len(base),
    "incremental_records": len(increment),
    "successor_records": len(records),
    "catalogue_eligible": sum(
        r["catalogue_eligible"] for r in records
    ),
    "abstract_generation_eligible": sum(
        r["abstract_generation_eligible"] for r in records
    ),
    "historical_primary_sources_changed": len(changes),
    "selection_counts": dict(counts),
    "generation_representations": dict(Counter(
        r["selected"]["representation"]
        for r in records
        if r["abstract_generation_eligible"]
    )),
    "source_changes": changes,
    "historical_records_removed": 0,
    "bibliography_supplements_applied": 0,
    "paid_inference_requests": 0,
    "previous_registry_sha256": digest(BASE),
    "source_selection_overlay_sha256": digest(replacement_path),
    "substantive_expansion_overlay_sha256": digest(expansion_path),
    "incremental_representation_sha256": digest(increment_path),
    "chronology_sha256": new_sha,
    "output_sha256": digest(OUT),
}

with REPORT.open("x") as f:
    json.dump(
        report,
        f,
        indent=2,
        ensure_ascii=False
    )
    f.write("\n")

print(json.dumps(
    report,
    indent=2,
    ensure_ascii=False
))

