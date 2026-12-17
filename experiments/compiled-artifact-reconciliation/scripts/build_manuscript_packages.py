
import json
import hashlib
from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path.home() / "corpus-engine"
EX = ROOT / "experiments"

A = EX / "chronological-abstracts/registry"
R = EX / "compiled-artifact-reconciliation/registry"
I = EX / "incremental-acquisition/registry"

INPUTS = {
    "frontier": A / "frontier-input-v3.jsonl",
    "associations": R / "bibliography-associations-v3.jsonl",
    "recovery": R / "compiled-bibliography-recovery-v2.jsonl",
    "boundaries": R / "bibliography-boundary-overlay-v2.jsonl",
    "annotations": A / "abstract-source-reconciliation-v1.jsonl",
    "compiled": R / "compiled-concordance-v1.jsonl",
    "incremental": I / "representations-increment-v1.jsonl",
}

OUT = R / "manuscript-packages-v1.jsonl"
REPORT = R / "manuscript-packages-v1-summary.json"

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
        Path(path).read_bytes()
    ).hexdigest()

def indexed(rows):
    result = {
        r["chronology_index"]: r
        for r in rows
    }

    assert len(result) == len(rows)
    return result

def identity(row):
    return tuple(sorted(row["artifact_ids"]))

def verify(path, expected):
    path = ROOT / path

    assert path.is_file(), path

    assert not any(
        "quarantine" in p.casefold()
        or "quaranteen" in p.casefold()
        for p in path.resolve().parts
    ), path

    assert digest(path) == expected, path

    return path

data = {
    name: load(path)
    for name, path in INPUTS.items()
}

input_hashes = {
    name: digest(path)
    for name, path in INPUTS.items()
}

frontier = data["frontier"]

assert len(frontier) == 1482
assert len(data["associations"]) == 1482
assert len(data["recovery"]) == 1482
assert len(data["compiled"]) == 1473
assert len(data["boundaries"]) == 6
assert len(data["annotations"]) == 144
assert len(data["incremental"]) == 9

associations = indexed(data["associations"])
recovery = indexed(data["recovery"])
compiled = indexed(data["compiled"])
boundaries = indexed(data["boundaries"])

incremental = {
    identity(r): r
    for r in data["incremental"]
}

annotations = defaultdict(list)

for row in data["annotations"]:
    annotations[row["chronology_index"]].append(row)

records = []
counts = Counter()
boundary_counts = Counter()

for f in frontier:
    index = f["chronology_index"]
    old_index = f["previous_chronology_index"]

    a = associations[index]
    b = recovery[index]

    for row in (a, b):
        assert identity(row) == identity(f)

        assert (
            row["chronology_sha256"]
            == f["chronology_sha256"]
        )

    selected = f.get("selected")
    source_sha = (selected or {}).get("sha256")

    assert (
        (a.get("selected_source") or {}).get("sha256")
        == source_sha
    )

    assert b["selected_source_sha256"] == source_sha

    eligible = f["abstract_generation_eligible"]

    if eligible:
        assert selected is not None

        verify(
            selected["path"],
            selected["sha256"]
        )

    # Preserve compiled witnesses without duplicating
    # their complete extracted texts.

    witnesses = []

    if old_index is not None:
        c = compiled[old_index]

        assert identity(c) == identity(f)

        assert (
            c["chronology_sha256"]
            == f["previous_chronology_sha256"]
        )

        for pdf in c["pdf_candidates"]:
            comparisons = [
                comparison
                for comparison in c["comparisons"]
                if (
                    comparison["latex_sha256"] == source_sha
                    and comparison["pdf_artifact_id"]
                    == pdf["artifact_id"]
                )
            ]

            witnesses.append({
                "pdf": pdf,
                "primary_source_comparisons": comparisons,
                "exact_revision_verified": False,
            })

    else:
        inc = incremental[identity(f)]

        witnesses.append({
            "pdf": inc["pdf_candidate"],
            "primary_source_comparisons": [
                inc["concordance"]
            ],
            "exact_revision_verified": False,
        })

    # Bibliography resources remain distinct from
    # manuscript body text.

    resources = []

    for association in a["associations"]:
        resource = association["resource"]

        verify(
            resource["cache_path"],
            resource["sha256"]
        )

        resources.append({
            **association,
            "supplement_status": (
                "citation_corroborated_candidate"
                if association["citation_key_corroborated"]
                else "path_associated_candidate"
            ),
            "automatically_append": False,
        })

    passages = []

    correction = boundaries.get(old_index)
    correction_applied = False

    if correction:
        assert (
            correction["chronology_sha256"]
            == f["previous_chronology_sha256"]
        )

        boundary_counts["encountered"] += 1

    for passage in b["recovered_passages"]:
        verify(
            passage["path"],
            passage["sha256"]
        )

        verify(
            passage["pdf_text_path"],
            passage["pdf_text_sha256"]
        )

        item = {
            **passage,
            "supplement_status":
                "unreviewed_compiled_bibliography_candidate",
            "automatically_append": False,
        }

        # Apply only a correction belonging to the
        # current source and the exact compiled witness.

        if correction:
            matching_source = (
                correction["selected_source_sha256"]
                == source_sha
            )

            matching_witness = (
                correction["pdf_artifact_id"]
                == passage["pdf_artifact_id"]
                and correction["pdf_text_sha256"]
                == passage["pdf_text_sha256"]
            )

            matching_passage = (
                passage["sha256"]
                in correction["superseded_passage_hashes"]
            )

            if (
                matching_source
                and matching_witness
                and matching_passage
            ):
                verify(
                    correction["corrected_path"],
                    correction["corrected_sha256"]
                )

                item.update({
                    "path": correction["corrected_path"],
                    "sha256": correction["corrected_sha256"],
                    "bytes": correction["corrected_bytes"],
                    "superseded_passage": passage,
                    "boundary_correction": correction,
                    "supplement_status":
                        "boundary_corrected_candidate",
                    "extraction_boundary_verified": False,
                    "automatically_append": False,
                })

                correction_applied = True

        passages.append(item)

    if correction:
        boundary_counts[
            "applied_to_candidate"
            if correction_applied
            else "retained_as_historical_evidence"
        ] += 1

    # Annotation history is immutable.

    history = annotations.get(index, [])

    for observation in history:
        assert identity(observation) == identity(f)

        assert (
            observation["selected_source_sha256"]
            == source_sha
        )

        verify(
            observation["abstract_result_path"],
            observation["abstract_result_sha256"]
        )

    # Representation adequacy is not manuscript
    # completeness.

    limitations = []

    if not eligible:
        adequacy = "not_generation_eligible"

    else:
        representation = selected["representation"]

        if representation == "pdf_fulltext":
            adequacy = "compiled_text_candidate"

            limitations.append(
                "Mathematical notation and layout may be "
                "degraded by PDF text extraction."
            )

        elif representation == "markdown_fulltext_candidate":
            adequacy = "recovered_markdown_candidate"

        elif representation in {
            "expanded_latex",
            "original_latex"
        }:
            missing = selected.get("missing_dependencies")

            if missing:
                adequacy = "partial_source_candidate"

                limitations.append(
                    "Unresolved source dependencies detected."
                )

            elif f.get("pending_expansion_review"):
                adequacy = "source_revision_review_pending"

            else:
                adequacy = "latex_source_candidate"

        else:
            adequacy = "representation_review_required"

        if a.get("unresolved_citation_keys"):
            limitations.append(
                "Some detected citation keys remain unresolved."
            )

        if a["disposition"] == "declared_resources_not_recovered":
            limitations.append(
                "Declared bibliography resources not recovered."
            )

        if b["disposition"] == "bibliography_boundary_unresolved":
            limitations.append(
                "Compiled bibliography extraction boundary "
                "requires review."
            )

    record = {
        "version": "manuscript-package-v1",
        "chronology_index": index,
        "previous_chronology_index": old_index,
        "chronology_sha256": f["chronology_sha256"],
        "title": f["title"],
        "display_title": f["display_title"],
        "chronological_start": f["chronological_start"],
        "artifact_ids": f["artifact_ids"],
        "manuscript_id": f.get("manuscript_id"),
        "catalogue_eligible": f["catalogue_eligible"],
        "abstract_generation_eligible": eligible,
        "processing_disposition": f["processing_disposition"],
        "primary_representation": selected,
        "primary_source_sha256": source_sha,
        "previous_primary_representation":
            f.get("previous_selected"),
        "source_selection_changed":
            f["source_selection_changed"],
        "selection_reason": f["selection_reason"],
        "selection_evidence": f.get("selection_evidence"),
        "pending_expansion_review":
            f.get("pending_expansion_review"),
        "alternative_representations": {
            "latex": f.get("latex_candidate"),
            "pdf": f.get("pdf_candidate"),
        },
        "compiled_witnesses": witnesses,
        "bibliography": {
            "association_disposition": a["disposition"],
            "compiled_recovery_disposition": b["disposition"],
            "inline_bibliography": a.get("inline_bibliography"),
            "inline_bibliography_keys":
                a.get("inline_bibliography_keys", []),
            "declarations":
                a.get("bibliography_declarations", []),
            "citation_keys": a.get("citation_keys", []),
            "unresolved_citation_keys":
                a.get("unresolved_citation_keys", []),
            "associated_resources": resources,
            "compiled_passage_candidates": passages,
            "boundary_correction_applied_to_candidate":
                correction_applied,
            "historical_boundary_correction": correction,
            "bibliographic_completeness_verified": False,
        },
        "annotation_history": history,
        "representation_adequacy": adequacy,
        "representation_limitations": limitations,
        "textual_completeness_verified": False,
        "underlying_manuscript_incomplete_inferred": False,
        "supplementary_text_appended": False,
        "ready_for_paid_inference": False,
        "input_registry_hashes": input_hashes,
    }

    records.append(record)

    counts[adequacy] += 1

assert len(records) == 1482

assert [
    identity(r) for r in records
] == [
    identity(r) for r in frontier
]

assert sum(
    r["catalogue_eligible"]
    for r in records
) == 1474

assert sum(
    r["abstract_generation_eligible"]
    for r in records
) == 1413

assert sum(
    len(r["annotation_history"])
    for r in records
) == 144

assert sum(
    r["source_selection_changed"]
    for r in records
) == 22

assert boundary_counts["encountered"] == 6

for name, path in INPUTS.items():
    assert digest(path) == input_hashes[name]

with OUT.open("x") as f:
    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

report = {
    "version": "manuscript-packages-v1",
    "packages": len(records),
    "catalogue_eligible": 1474,
    "abstract_generation_eligible": 1413,
    "representation_adequacy": dict(counts),
    "packages_with_compiled_witnesses": sum(
        bool(r["compiled_witnesses"])
        for r in records
    ),
    "packages_with_associated_bibliography_resources": sum(
        bool(r["bibliography"]["associated_resources"])
        for r in records
    ),
    "packages_with_compiled_bibliography_candidates": sum(
        bool(r["bibliography"]["compiled_passage_candidates"])
        for r in records
    ),
    "boundary_corrections": dict(boundary_counts),
    "annotation_observations_preserved": 144,
    "historical_primary_sources_changed": 22,
    "supplementary_texts_appended": 0,
    "historical_records_removed": 0,
    "paid_inference_requests": 0,
    "input_registry_hashes": input_hashes,
    "output_sha256": digest(OUT),
}

with REPORT.open("x") as f:
    json.dump(report, f, indent=2)
    f.write("\n")

print(json.dumps(report, indent=2))

