import json
import re
import hashlib

from pathlib import Path
from collections import Counter

ROOT = Path("experiments/compiled-artifact-reconciliation")
REGISTRY = ROOT / "registry"

ASSOCIATIONS = REGISTRY / "bibliography-associations-v3.jsonl"
COMPILED = REGISTRY / "compiled-concordance-v1.jsonl"

OUTPUT = REGISTRY / "compiled-bibliography-recovery-v2.jsonl"
SUMMARY = ROOT / "reports/compiled-bibliography-recovery-v2-summary.json"
CACHE = ROOT / "texts/compiled-bibliographies"

assert not OUTPUT.exists()
assert not SUMMARY.exists()

CACHE.mkdir(parents=True, exist_ok=True)


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    return sha256(Path(path).read_bytes())


HEADING = re.compile(
    r"(?im)^[ \t]*"
    r"(?:\d+(?:\.\d+)*[.)]?[ \t]+)?"
    r"(?:References|Bibliography|Works Cited)"
    r"[ \t]*$"
)

NEXT_SECTION = re.compile(
    r"(?im)^[ \t]*"
    r"(?:Appendix(?:[ \t]+[A-Z0-9]+)?"
    r"|Acknowledg(?:e)?ments"
    r"|Supplementary Materials?"
    r"|Index|Glossary|About the Author)"
    r"(?:[ \t]*[:.][^\n]*)?[ \t]*$"
)

YEAR = re.compile(r"\b(?:18|19|20)\d{2}[a-z]?\b")

NUMBERED_REFERENCE = re.compile(
    r"(?m)^[ \t]*(?:\[\d+\]|\d+\.)[ \t]+"
)


def extract_candidates(text):
    results = []

    for heading in HEADING.finditer(text):
        start = heading.start()

        relative_position = start / max(len(text), 1)

        # Reject most table-of-contents occurrences.
        if relative_position < 0.50:
            continue

        next_section = NEXT_SECTION.search(
            text, heading.end()
        )

        end = (
            next_section.start()
            if next_section
            else len(text)
        )

        passage = text[start:end].strip()

        if len(passage) < 200:
            continue

        years = len(YEAR.findall(passage))
        numbered = len(
            NUMBERED_REFERENCE.findall(passage)
        )

        if years < 2 and numbered < 2:
            continue

        results.append({
            "heading": heading.group().strip(),
            "start_character": start,
            "end_character": end,
            "relative_position": relative_position,
            "characters": len(passage),
            "year_occurrences": years,
            "numbered_reference_markers": numbered,
            "terminated_by_section_heading":
                bool(next_section),
            "text": passage,
        })

    return results


associations = load(ASSOCIATIONS)
compiled = load(COMPILED)

assert len(associations) == 1482
assert len(compiled) == 1473

compiled_index = {
    r["chronology_index"]: r
    for r in compiled
}

output = []
counts = Counter()

for a in associations:
    index = a["chronology_index"]
    old_index = a["previous_chronology_index"]
    c = compiled_index.get(old_index)

    if old_index is not None:
        assert c is not None

        assert (
            a["previous_chronology_sha256"]
            == c["chronology_sha256"]
        )

        assert sorted(a["artifact_ids"]) == sorted(
            c["artifact_ids"]
        )

    selected = a.get("selected_source") or {}

    record = {
        "version": "compiled-bibliography-recovery-v2",
        "chronology_index": index,
        "chronology_sha256": a["chronology_sha256"],
        "title": a["title"],
        "artifact_ids": a["artifact_ids"],
        "selected_source_sha256": selected.get("sha256"),
        "previous_chronology_index": old_index,
        "previous_chronology_sha256":
            a["previous_chronology_sha256"],
        "recovered_passages": [],
        "bibliographic_completeness_verified": False,
        "historical_revision_verified": False,
        "supplement_applied": False,
    }

    if not a["generation_eligible"]:
        disposition = "not_generation_eligible"

    elif selected.get("representation") not in {"expanded_latex", "original_latex"}:
        disposition = "not_selected_latex"

    elif a["disposition"] == "structural_candidate_unresolved":
        disposition = "structural_candidate_unresolved"

    elif (
        a.get("inline_bibliography")
        and not a.get("unresolved_citation_keys")
        and not a.get("bibliography_declarations")
    ):
        disposition = "inline_bibliography_available"

    elif any(
        b["resource"]["extension"] == ".bbl"
        and b["citation_coverage"] == 1.0
        and b["bibliography_key_count"] > 0
        for b in a["associations"]
    ):
        disposition = "complete_detected_bbl_coverage"

    elif c is None:
        disposition = "incremental_compiled_review_required"

    else:
        pdfs = [
            p for p in c["pdf_candidates"]
            if p["bibliography_headings"]
        ]

        comparisons = {
            p["pdf_artifact_id"]: p
            for p in c["comparisons"]
            if p["latex_sha256"] == selected["sha256"]
        }

        recovered = []
        concordant_pdfs = 0

        for pdf in pdfs:
            comparison = comparisons.get(
                pdf["artifact_id"]
            )

            if not comparison:
                continue

            metrics = comparison["fivegram"]

            if (metrics["jaccard"] or 0) < 0.50:
                continue

            if (metrics["latex_in_pdf"] or 0) < 0.65:
                continue

            concordant_pdfs += 1

            data = Path(pdf["text_path"]).read_bytes()

            assert sha256(data) == pdf["text_sha256"]

            text = data.decode(
                "utf-8", errors="replace"
            )

            for passage in extract_candidates(text):
                body = passage.pop("text")
                payload = body.encode("utf-8")
                digest = sha256(payload)

                path = CACHE / f"{digest}.txt"

                if not path.exists():
                    path.write_bytes(payload)

                assert file_sha256(path) == digest

                recovered.append({
                    **passage,
                    "path": str(path),
                    "sha256": digest,
                    "bytes": len(payload),
                    "pdf_artifact_id": pdf["artifact_id"],
                    "pdf_text_sha256": pdf["text_sha256"],
                    "pdf_text_path": pdf["text_path"],
                    "pdf_source_path":
                        pdf["verified_source_path"],
                    "source_concordance": metrics,
                    "review_status": "unreviewed",
                    "extraction_boundary_verified": False,
                })

        record["recovered_passages"] = recovered
        record["pdf_candidates_with_headings"] = len(pdfs)
        record["concordant_pdf_candidates"] = concordant_pdfs

        if recovered:
            disposition = "compiled_bibliography_recovered"

        elif not pdfs:
            disposition = "no_detected_pdf_bibliography"

        elif not concordant_pdfs:
            disposition = "no_sufficiently_concordant_pdf"

        else:
            disposition = "bibliography_boundary_unresolved"

    record["disposition"] = disposition

    counts[disposition] += 1
    output.append(record)


assert len(output) == 1482

for a, b in zip(associations, output):
    for key in (
        "chronology_index",
        "chronology_sha256",
        "title",
        "artifact_ids",
    ):
        assert a[key] == b[key]

with OUTPUT.open("x") as f:
    for r in output:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

passages = [
    p
    for r in output
    for p in r["recovered_passages"]
]

summary = {
    "version": "compiled-bibliography-recovery-v2",
    "total_entries": len(output),
    "historical_entries": 1473,
    "incremental_entries": 9,
    "association_registry_sha256":
        file_sha256(ASSOCIATIONS),
    "compiled_registry_sha256":
        file_sha256(COMPILED),
    "output_sha256": file_sha256(OUTPUT),
    "dispositions": dict(counts),
    "entries_with_recovered_passages": sum(
        bool(r["recovered_passages"])
        for r in output
    ),
    "recovered_passage_observations": len(passages),
    "unique_recovered_passages": len({
        p["sha256"] for p in passages
    }),
    "supplements_applied": 0,
    "historical_entries_added": 0,
    "historical_entries_removed": 0,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

