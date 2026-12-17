import json
import hashlib
import copy
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/chronological-abstracts")
BASE = ROOT / "registry"
REC = Path(
    "experiments/comprehensive-topic-geometry/registry"
)

INPUT = BASE / "frontier-input-v1.jsonl"
OUTPUT = BASE / "frontier-input-v2.jsonl"
SUMMARY = BASE / "frontier-input-v2-summary.json"

SOURCES = ROOT / "sources"
SOURCES.mkdir(exist_ok=True)

if OUTPUT.exists() or SUMMARY.exists():
    raise SystemExit("Refusing to overwrite frozen v2 registry")

def load(path):
    return [
        json.loads(s)
        for s in path.read_text().splitlines()
        if s.strip()
    ]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

paths = {
    "input": INPUT,
    "prospectuses": BASE / "adaptive-trust-prospectuses-v1.jsonl",
    "exclusions": BASE / "bibliographic-exclusion-overlay-v1.jsonl",
    "consolidations": BASE / "representation-consolidation-overlay-v1.jsonl",
    "identity_review": BASE / "identity-review-v1.jsonl",
    "latex_recovery": REC / "full-latex-recovery-v3.jsonl",
}

digests = {
    name: sha(path)
    for name, path in paths.items()
}

original = load(INPUT)
records = copy.deepcopy(original)

registry = {
    r["chronology_index"]: r
    for r in records
}

recovery = {
    r["chronology_index"]: r
    for r in load(paths["latex_recovery"])
}

assert len(records) == len(registry) == len(recovery) == 1473

chronology_hashes = {
    r["chronology_sha256"] for r in records
}

assert len(chronology_hashes) == 1
chronology_sha = next(iter(chronology_hashes))

for name in (
    "prospectuses",
    "exclusions",
    "consolidations",
    "identity_review",
):
    for r in load(paths[name]):
        assert r["chronology_sha256"] == chronology_sha

        if "input_registry_sha256" in r:
            assert r["input_registry_sha256"] == digests["input"]

def verified(candidate):
    if not candidate:
        return False

    path = candidate.get("path") or candidate.get("text_path")
    digest = candidate.get("sha256") or candidate.get("text_sha256")

    return bool(
        path and digest
        and Path(path).is_file()
        and sha(Path(path)) == digest
    )

def latex(index):
    s = recovery[index].get("selected")

    if not s:
        return None

    candidate = {
        "representation": "expanded_latex",
        "artifact_id": s["artifact_id"],
        "path": s["expanded_latex_path"],
        "sha256": s["expanded_latex_sha256"],
        "master_path": s["master_path"],
        "bytes": s["expanded_bytes"],
        "missing_dependencies": len(
            s.get("missing_dependencies") or []
        ),
        "source_chronology_index": index,
    }

    assert verified(candidate), index
    return candidate

def annotate(index, disposition, eligible=False, **extra):
    r = registry[index]

    r["processing_disposition"] = disposition
    r["abstract_generation_eligible"] = eligible
    r.update(extra)

def consolidate(source, target, reason, prefer_latex=False):

    a = registry[source]
    b = registry[target]

    assert source != target

    b["associated_chronology_indices"] = sorted(set(
        b.get("associated_chronology_indices", []) + [source]
    ))

    b["associated_artifact_ids"] = sorted(set(
        b.get("associated_artifact_ids", b["artifact_ids"])
        + a["artifact_ids"]
    ))

    candidate = latex(source)

    if candidate:
        b.setdefault("additional_representations", []).append(
            candidate
        )

        if (
            prefer_latex
            and candidate["missing_dependencies"] == 0
        ):
            b["previous_selected"] = b.get("selected")
            b["selected"] = candidate

    annotate(
        source,
        "consolidated_representation",
        catalogue_eligible=False,
        canonical_chronology_index=target,
        consolidation_reason=reason,
    )

# ------------------------------------------------------------
# Initial processing states
# ------------------------------------------------------------

for r in records:

    r["version"] = "frontier-input-v2"
    r["previous_status"] = r["status"]
    r["previous_selection_reason"] = r["selection_reason"]

    r["display_title"] = r["title"]
    r["catalogue_eligible"] = True
    r["abstract_generation_eligible"] = False
    r["annotation_status"] = "not_generated"

    r["processing_disposition"] = "pending_review"

    if r["status"] == "candidate":

        assert verified(r["selected"]), r["chronology_index"]

        r["processing_disposition"] = "fulltext_candidate"
        r["abstract_generation_eligible"] = True

# ------------------------------------------------------------
# Restore manually recovered titles
# ------------------------------------------------------------

review = load(paths["identity_review"])

for item in review:

    if item["record_type"] != "title_recovery":
        continue

    index = item["chronology_index"]
    r = registry[index]

    assert not r["title"]

    r["display_title"] = item["recovered_title"]
    r["display_title_basis"] = item["title_basis"]

    candidate = latex(index)

    assert candidate
    assert candidate["missing_dependencies"] == 0

    annotate(
        index,
        "fulltext_candidate",
        eligible=True,
        selected=candidate,
    )

# ------------------------------------------------------------
# Existing author-confirmed exclusions
# ------------------------------------------------------------

for item in load(paths["exclusions"]):

    index = item["chronology_index"]

    assert item["authorial_confirmation"] is True

    annotate(
        index,
        "authorial_bibliographic_exclusion",
        catalogue_eligible=False,
        exclusion_evidence=item["exclusion_evidence"],
    )

# ------------------------------------------------------------
# Previously established canonical consolidation
# ------------------------------------------------------------

for item in load(paths["consolidations"]):

    target = item["retained_chronology_index"]

    for source in item["alternative_chronology_indices"]:

        consolidate(
            source,
            target,
            "existing_canonical_manuscript_reconciliation",
            prefer_latex=True,
        )

# ------------------------------------------------------------
# Newly reviewed representation relationships
# ------------------------------------------------------------

for item in review:

    if item["record_type"] != "representation_relationship":
        continue

    a = item["source_chronology_index"]
    b = item["related_chronology_index"]
    decision = item["decision"]

    registry[a].setdefault(
        "reviewed_relationships", []
    ).append(item)

    if decision in (
        "consolidate",
        "consolidate_typographical",
    ):

        consolidate(
            a,
            b,
            decision,
            prefer_latex=(
                decision != "consolidate_typographical"
            ),
        )

        if registry[a]["display_title"]:
            registry[b]["display_title"] = (
                registry[a]["display_title"]
            )

    elif decision == "probable_representation":

        annotate(
            a,
            "probable_alternative_representation",
            probable_canonical_chronology_index=b,
            identity_review_required=True,
        )

        registry[b].setdefault(
            "probable_alternative_indices", []
        ).append(a)

    elif decision == "identity_unresolved":

        annotate(
            a,
            "unresolved_representation_identity",
            possible_related_chronology_index=b,
        )

# ------------------------------------------------------------
# Conflicting LaTeX/PDF association: The Incoherence
# ------------------------------------------------------------

r = registry[450]
candidate = r.get("pdf_candidate")

assert verified(candidate)

r["previous_selected"] = r.get("selected")
r["selected"] = candidate
r["representation_warning"] = (
    "Associated LaTeX has low overlap with the "
    "corresponding manually titled manuscript."
)

# ------------------------------------------------------------
# Adaptive Trust prospectuses
# ------------------------------------------------------------

prospectuses = load(paths["prospectuses"])

assert len(prospectuses) == 40

prospectus_indices = set()

for p in prospectuses:

    for match in p["chronology_matches"]:

        index = match["chronology_index"]
        prospectus_indices.add(index)

        annotate(
            index,
            "authorial_research_prospectus",
            annotation_status="authorial_abstract_available",
            authorial_abstract_latex=p["authorial_abstract_latex"],
            authorial_outline_latex=p["authorial_outline_latex"],
            prospectus_id=p["essay_id"],
            prospectus_source_index=p["source_chronology_index"],
            prospectus_source_sha256=p["source_sha256"],
            prospectus_match_status=p["match_status"],
            full_manuscript_verified=False,
        )

assert len(prospectus_indices) == 44

# The parent documents are not forty completed essays.

annotate(
    133,
    "template_compilation",
    annotation_status="descriptive_annotation_required",
)

annotate(
    135,
    "research_prospectus_compilation",
    annotation_status="descriptive_annotation_required",
)

# ------------------------------------------------------------
# Genuine short technical documents
# ------------------------------------------------------------

for index in (307, 308, 309):

    candidate = latex(index)

    assert candidate
    assert candidate["missing_dependencies"] == 0

    annotate(
        index,
        "short_technical_document",
        eligible=True,
        selected=candidate,
    )

# ------------------------------------------------------------
# Recover Mem8 Markdown with exact source verification
# ------------------------------------------------------------

source = (
    Path.home()
    / "abraxas/projects/mem8-rebuttal/Mem8_Rebuttal.md"
)

expected = (
    "53989a46ab6e7e8522997e678290391216"
    "bee60b0938424a5fcc3178a7511799"
)

assert source.is_file()
assert sha(source) == expected

snapshot = SOURCES / (expected + ".md")

if not snapshot.exists():
    with snapshot.open("xb") as f:
        f.write(source.read_bytes())

assert sha(snapshot) == expected

annotate(
    96,
    "recovered_markdown_manuscript",
    eligible=True,
    selected={
        "representation": "markdown_fulltext_candidate",
        "path": str(snapshot),
        "sha256": expected,
        "original_source_path": str(source),
        "bytes": snapshot.stat().st_size,
        "source_chronology_index": 96,
    },
    textual_completeness_verified=False,
)

# ------------------------------------------------------------
# Placeholder representations
# ------------------------------------------------------------

annotate(
    848,
    "placeholder_related_to_substantive_manuscript",
    related_chronology_index=849,
    annotation_status="descriptive_annotation_required",
)

annotate(
    221,
    "placeholder_manuscript",
    related_chronology_index=229,
    exact_identity_verified=False,
)

# ------------------------------------------------------------
# Incomplete monographs
# ------------------------------------------------------------

annotate(
    128,
    "partial_substantive_manuscript",
    eligible=True,
    selected=latex(128),
    qualified_abstract_required=True,
)

for index in (12, 392, 858):

    annotate(
        index,
        "incomplete_modular_manuscript",
        available_partial_representation=latex(index),
        annotation_status="fulltext_abstract_deferred",
    )

# ------------------------------------------------------------
# Non-substantive artifacts
# ------------------------------------------------------------

annotate(
    852,
    "cover_only_artifact",
    annotation_status="bibliographic_notation_required",
)

annotate(
    1469,
    "bibliographic_compilation",
    annotation_status="descriptive_annotation_required",
)

annotate(
    1473,
    "supporting_latex_component",
    catalogue_eligible=False,
)

# ------------------------------------------------------------
# Final validation
# ------------------------------------------------------------

for old, new in zip(original, records):

    for field in (
        "chronology_index",
        "chronology_sha256",
        "title",
        "artifact_ids",
    ):
        assert old[field] == new[field], (
            old["chronology_index"], field
        )

    if new["abstract_generation_eligible"]:

        assert new["catalogue_eligible"]
        assert new["display_title"]
        assert verified(new["selected"])

    assert new["processing_disposition"] != "pending_review", (
        new["chronology_index"],
        new["title"],
    )

    new["status"] = (
        "candidate"
        if new["abstract_generation_eligible"]
        else "disposed_without_generation"
    )

    new["input_registry_sha256"] = digests["input"]

assert len(records) == 1473

with OUTPUT.open("x", encoding="utf-8") as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

summary = {
    "version": "frontier-input-v2",
    "historical_chronological_entries": len(records),
    "chronology_sha256": chronology_sha,
    "source_registry_sha256": digests,
    "output_sha256": sha(OUTPUT),
    "catalogue_eligible": sum(
        r["catalogue_eligible"] for r in records
    ),
    "abstract_generation_eligible": sum(
        r["abstract_generation_eligible"] for r in records
    ),
    "processing_dispositions": dict(Counter(
        r["processing_disposition"] for r in records
    )),
    "generation_representations": dict(Counter(
        r["selected"]["representation"]
        for r in records
        if r["abstract_generation_eligible"]
    )),
    "frontier_abstracts_generated": 0,
    "textual_completeness_verified": False,
}

with SUMMARY.open("x", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)
    f.write("\n")

print(json.dumps(summary, indent=2, ensure_ascii=False))
