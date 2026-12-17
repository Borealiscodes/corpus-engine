
import json
import re
import hashlib
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/compiled-artifact-reconciliation")

SOURCE = Path(
    "experiments/comprehensive-topic-geometry/"
    "registry/full-latex-recovery-v3.jsonl"
)

OUTPUT = ROOT / "registry/latex-structure-v1.jsonl"
SUMMARY = ROOT / "reports/latex-structure-v1-summary.json"

assert not OUTPUT.exists(), "Output already exists"
assert not SUMMARY.exists(), "Summary already exists"

records = [
    json.loads(line)
    for line in SOURCE.read_text().splitlines()
    if line.strip()
]

assert len(records) == 1473


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def count_command(text, command):
    return len(re.findall(
        rf"\\{command}\*?\s*(?:\[[^\]]*\]\s*)?\{{",
        text
    ))


def inspect(attempt):
    path = Path(attempt["expanded_latex_path"])
    data = path.read_bytes()
    digest = sha256(data)

    assert digest == attempt["expanded_latex_sha256"], path

    text = data.decode("utf-8", errors="replace")

    # Approximate removal of ordinary LaTeX comments.
    clean = re.sub(r"(?<!\\)%[^\n]*", "", text)

    openings = len(re.findall(
        r"\\begin\s*\{document\}", clean
    ))

    endings = len(re.findall(
        r"\\end\s*\{document\}", clean
    ))

    if openings == 1 and endings == 1:
        structure = "closed_document"
    elif openings > endings:
        structure = "unclosed_document"
    elif openings == 0 and endings == 0:
        structure = "fragment_or_component"
    else:
        structure = "irregular_document_boundaries"

    bibliography_resources = re.findall(
        r"\\(?:bibliography|addbibresource)"
        r"\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}",
        clean
    )

    inline_bibliography = bool(re.search(
        r"\\begin\s*\{thebibliography\}", clean
    ))

    return {
        "artifact_id": attempt["artifact_id"],
        "path": str(path),
        "sha256": digest,
        "master_path": attempt.get("master_path"),
        "bytes": len(data),
        "structure": structure,
        "document_openings": openings,
        "document_endings": endings,
        "parts": count_command(clean, "part"),
        "chapters": count_command(clean, "chapter"),
        "sections": count_command(clean, "section"),
        "subsections": count_command(clean, "subsection"),
        "appendix_commands": len(re.findall(
            r"\\appendix\b", clean
        )),
        "bibliography_resources": bibliography_resources,
        "inline_bibliography": inline_bibliography,
        "bibitems": count_command(clean, "bibitem"),
        "printbibliography": bool(re.search(
            r"\\printbibliography\b", clean
        )),
        "missing_dependencies": len(
            attempt.get("missing_dependencies", [])
        ),
        "final_excerpt": clean.rstrip()[-300:],
        "textual_completeness_verified": False,
    }


output = []
dispositions = Counter()
structures = Counter()
selected_structures = Counter()
unique_sources = set()

for record in records:
    candidates = {}

    for attempt in record.get("attempts", []):
        if not attempt.get("expanded_latex_path"):
            continue

        candidate = inspect(attempt)
        digest = candidate["sha256"]

        if digest not in candidates:
            candidate["source_locations"] = []
            candidates[digest] = candidate

        candidates[digest]["source_locations"].append({
            "artifact_id": attempt["artifact_id"],
            "master_path": attempt.get("master_path"),
        })

    alternatives = list(candidates.values())
    unique_sources.update(candidates)

    for candidate in alternatives:
        structures[candidate["structure"]] += 1

    previous = record.get("selected") or {}
    selected_hash = previous.get("expanded_latex_sha256")
    selected = candidates.get(selected_hash)

    closed = [
        candidate for candidate in alternatives
        if candidate["structure"] == "closed_document"
        and candidate["missing_dependencies"] == 0
    ]

    closed.sort(
        key=lambda candidate: candidate["bytes"],
        reverse=True
    )

    largest_closed = closed[0] if closed else None

    if not alternatives:
        disposition = "no_latex_representation"

    elif not selected:
        disposition = "selected_representation_unresolved"

    else:
        selected_structures[selected["structure"]] += 1

        if (
            selected["structure"] != "closed_document"
            and largest_closed
        ):
            disposition = "closed_alternative_available"

        elif (
            largest_closed
            and largest_closed["bytes"] >
                selected["bytes"] * 1.25
        ):
            disposition = "substantially_larger_closed_alternative"

        elif selected["structure"] != "closed_document":
            disposition = "selected_structure_requires_review"

        else:
            disposition = "no_immediate_structural_replacement"

    dispositions[disposition] += 1

    output.append({
        "version": "latex-structure-v1",
        "chronology_index": record["chronology_index"],
        "chronology_sha256": record["chronology_sha256"],
        "title": record["title"],
        "artifact_ids": record["artifact_ids"],
        "candidate_count": len(alternatives),
        "closed_candidate_count": len(closed),
        "selected": selected,
        "largest_closed_candidate": largest_closed,
        "candidates": alternatives,
        "disposition": disposition,
        "selection_changed": False,
        "textual_completeness_verified": False,
    })

assert len(output) == len(records)

for original, audited in zip(records, output):
    assert original["chronology_index"] == audited["chronology_index"]
    assert original["artifact_ids"] == audited["artifact_ids"]
    assert original["title"] == audited["title"]

with OUTPUT.open("x") as f:
    for record in output:
        f.write(json.dumps(
            record, ensure_ascii=False
        ) + "\n")

summary = {
    "version": "latex-structure-v1",
    "historical_entries": len(output),
    "input_sha256": sha256(SOURCE.read_bytes()),
    "output_sha256": sha256(OUTPUT.read_bytes()),
    "unique_expanded_source_hashes": len(unique_sources),
    "candidate_structures": dict(structures),
    "selected_structures": dict(selected_structures),
    "dispositions": dict(dispositions),
    "selection_changes": 0,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

print("\nManuscripts with promising structural alternatives:\n")

for record in output:
    if record["disposition"] not in (
        "closed_alternative_available",
        "substantially_larger_closed_alternative",
    ):
        continue

    old = record["selected"]
    new = record["largest_closed_candidate"]

    print(
        f'{record["chronology_index"]:4d} | '
        f'{old["bytes"]/1024:8.1f} KiB -> '
        f'{new["bytes"]/1024:8.1f} KiB | '
        f'{record["title"]}'
    )

