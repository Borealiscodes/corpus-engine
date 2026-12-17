import json
import re
import hashlib
import unicodedata

from pathlib import Path
from collections import Counter
from functools import lru_cache

ROOT = Path("experiments/compiled-artifact-reconciliation")

STRUCTURE = ROOT / "registry/latex-structure-v1.jsonl"

PDF_REGISTRY = Path(
    "experiments/comprehensive-topic-geometry/"
    "registry/pdf-text-registry.jsonl"
)

OUTPUT = ROOT / "registry/compiled-concordance-v1.jsonl"
SUMMARY = ROOT / "reports/compiled-concordance-v1-summary.json"

assert not OUTPUT.exists()
assert not SUMMARY.exists()


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verified_text(path, digest):
    data = Path(path).read_bytes()
    assert sha256(data) == digest, path
    return data.decode("utf-8", errors="replace")


def normalize(text):
    text = unicodedata.normalize("NFKC", text)

    text = text.replace("\u00ad", "")
    text = text.replace("\u200b", "")

    # Rejoin words hyphenated across line boundaries.
    text = re.sub(
        r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)",
        "",
        text
    )

    return text.casefold()


def latex_body(text):
    text = re.sub(r"(?<!\\)%[^\n]*", "", text)

    parts = re.split(
        r"\\begin\s*\{document\}",
        text,
        maxsplit=1
    )

    if len(parts) == 2:
        text = parts[1]

    text = re.split(
        r"\\end\s*\{document\}",
        text,
        maxsplit=1
    )[0]

    text = re.sub(
        r"\\(?:cite\w*|label|ref|eqref|pageref)"
        r"\*?(?:\s*\[[^\]]*\])*\s*\{[^}]*\}",
        " ",
        text
    )

    text = re.sub(
        r"\\(?:begin|end)\s*\{[^}]*\}",
        " ",
        text
    )

    text = re.sub(r"\\[A-Za-z@]+\*?", " ", text)

    return text


def pdf_body(text):
    # Remove isolated page numbers.
    text = re.sub(
        r"(?m)^[ \t]*\d+[ \t]*$",
        "",
        text
    )

    return text


@lru_cache(maxsize=16)
def features(path, digest, representation):
    text = verified_text(path, digest)

    if representation == "latex":
        body = latex_body(text)
    else:
        body = pdf_body(text)

    tokens = re.findall(
        r"[^\W_]+",
        normalize(body),
        flags=re.UNICODE
    )

    result = {
        "words": len(tokens),
        "shingles": {}
    }

    for n in (3, 5):
        result["shingles"][n] = {
            tuple(tokens[i:i+n])
            for i in range(len(tokens)-n+1)
        }

    return result


def containment(a, b):
    shared = len(a & b)

    return {
        "latex_in_pdf": shared / len(a) if a else None,
        "pdf_in_latex": shared / len(b) if b else None,
        "jaccard": shared / len(a | b) if a or b else None,
        "shared_shingles": shared,
        "latex_shingles": len(a),
        "pdf_shingles": len(b),
    }


def bibliography_evidence(text):
    matches = list(re.finditer(
        r"(?im)^[ \t]*"
        r"(?:\d+(?:\.\d+)*[ \t]+)?"
        r"(?:references|bibliography|works cited)"
        r"[ \t]*$",
        text
    ))

    return [
        {
            "heading": m.group().strip(),
            "character_offset": m.start(),
            "relative_position":
                m.start() / max(len(text), 1),
            "characters_after_heading":
                len(text) - m.end(),
        }
        for m in matches
    ]


def pdf_metadata(pdf):
    text = verified_text(
        pdf["text_path"],
        pdf["text_sha256"]
    )

    pages = int(pdf.get("pages") or 0)
    extracted = int(
        pdf.get("extracted_page_segments") or 0
    )
    nonempty = int(
        pdf.get("nonempty_page_segments") or 0
    )

    return {
        "artifact_id": pdf["artifact_id"],
        "pdf_sha256": pdf["pdf_sha256"],
        "text_path": pdf["text_path"],
        "text_sha256": pdf["text_sha256"],
        "verified_source_path":
            pdf.get("verified_source_path"),
        "status": pdf.get("status"),
        "pages": pages,
        "words": pdf.get("words"),
        "extracted_page_segments": extracted,
        "nonempty_page_segments": nonempty,
        "page_segment_coverage":
            extracted / pages if pages else None,
        "nonempty_page_coverage":
            nonempty / pages if pages else None,
        "replacement_characters":
            pdf.get("replacement_characters"),
        "bibliography_headings":
            bibliography_evidence(text),
        "text_hash_verified": True,
        "textual_completeness_verified": False,
    }


def compare(latex, pdf):
    a = features(
        latex["path"],
        latex["sha256"],
        "latex"
    )

    b = features(
        pdf["text_path"],
        pdf["text_sha256"],
        "pdf"
    )

    return {
        "latex_sha256": latex["sha256"],
        "latex_artifact_id": latex["artifact_id"],
        "latex_path": latex["path"],
        "latex_master_path": latex["master_path"],
        "latex_structure": latex["structure"],
        "latex_missing_dependencies":
            latex["missing_dependencies"],
        "pdf_artifact_id": pdf["artifact_id"],
        "pdf_text_sha256": pdf["text_sha256"],
        "latex_words": a["words"],
        "pdf_words": b["words"],
        "word_ratio":
            a["words"] / b["words"]
            if b["words"] else None,
        "trigram": containment(
            a["shingles"][3],
            b["shingles"][3]
        ),
        "fivegram": containment(
            a["shingles"][5],
            b["shingles"][5]
        ),
        "external_bibliography_declared":
            bool(latex["bibliography_resources"]),
        "inline_bibliography":
            latex["inline_bibliography"],
        "pdf_bibliography_heading_detected":
            bool(pdf["bibliography_headings"]),
        "revision_identity_verified": False,
    }


records = load(STRUCTURE)
pdf_records = load(PDF_REGISTRY)

assert len(records) == 1473
assert len(pdf_records) == 1588

pdf_index = {
    r["artifact_id"]: r
    for r in pdf_records
}

assert len(pdf_index) == len(pdf_records)

output = []
coverage = Counter()
comparison_count = 0
bibliography_opportunities = 0

for r in records:
    latex_candidates = r["candidates"]

    pdfs = [
        pdf_metadata(pdf_index[artifact_id])
        for artifact_id in sorted(set(r["artifact_ids"]))
        if artifact_id in pdf_index
    ]

    comparisons = []

    for latex in latex_candidates:
        for pdf in pdfs:
            comparison = compare(latex, pdf)
            comparisons.append(comparison)

    comparison_count += len(comparisons)

    if latex_candidates and pdfs:
        disposition = "latex_and_pdf"
    elif latex_candidates:
        disposition = "latex_only"
    elif pdfs:
        disposition = "pdf_only"
    else:
        disposition = "neither"

    coverage[disposition] += 1

    bibliography_opportunity = any(
        c["external_bibliography_declared"]
        and not c["inline_bibliography"]
        and c["pdf_bibliography_heading_detected"]
        for c in comparisons
    )

    bibliography_opportunities += bibliography_opportunity

    selected = r.get("selected") or {}

    output.append({
        "version": "compiled-concordance-v1",
        "chronology_index": r["chronology_index"],
        "chronology_sha256": r["chronology_sha256"],
        "title": r["title"],
        "artifact_ids": r["artifact_ids"],
        "selected_latex_sha256": selected.get("sha256"),
        "structural_disposition": r["disposition"],
        "representation_coverage": disposition,
        "latex_candidate_count": len(latex_candidates),
        "pdf_candidate_count": len(pdfs),
        "pdf_candidates": pdfs,
        "comparisons": comparisons,
        "possible_bibliography_recovery":
            bibliography_opportunity,
        "selection_changed": False,
        "textual_completeness_verified": False,
    })

    if len(output) % 100 == 0:
        print(
            f"Processed {len(output)}/{len(records)}",
            flush=True
        )

assert len(output) == len(records)

for a, b in zip(records, output):
    assert a["chronology_index"] == b["chronology_index"]
    assert a["chronology_sha256"] == b["chronology_sha256"]
    assert a["artifact_ids"] == b["artifact_ids"]
    assert a["title"] == b["title"]

with OUTPUT.open("x") as f:
    for r in output:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

summary = {
    "version": "compiled-concordance-v1",
    "historical_entries": len(output),
    "structure_registry_sha256":
        sha256(STRUCTURE.read_bytes()),
    "pdf_registry_sha256":
        sha256(PDF_REGISTRY.read_bytes()),
    "output_sha256": sha256(OUTPUT.read_bytes()),
    "representation_coverage": dict(coverage),
    "pairwise_comparisons": comparison_count,
    "possible_bibliography_recovery_entries":
        bibliography_opportunities,
    "selection_changes": 0,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

