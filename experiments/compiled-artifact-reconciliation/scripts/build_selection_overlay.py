import json
import hashlib

from pathlib import Path

ROOT = Path("experiments/compiled-artifact-reconciliation")

SOURCE = ROOT / "registry/source-replacement-proposals-v1.jsonl"
OUTPUT = ROOT / "registry/source-selection-overlay-v1.jsonl"

EXPECTED = {98, 103, 356, 498, 518, 931}

assert not OUTPUT.exists()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


records = [
    json.loads(line)
    for line in SOURCE.read_text().splitlines()
    if line.strip()
]

assert len(records) == 1473

proposals = [
    r for r in records
    if r["disposition"] == "strong_replacement_proposal"
]

assert len(proposals) == len(EXPECTED)
assert {r["chronology_index"] for r in proposals} == EXPECTED

output = []

for r in proposals:
    p = r["proposal"]

    old = p["previous"]
    new = p["proposed"]

    assert old["pdf_artifact_id"] == new["pdf_artifact_id"]

    assert sha256(old["latex_path"]) == old["latex_sha256"]
    assert sha256(new["latex_path"]) == new["latex_sha256"]

    assert new["latex_structure"] == "closed_document"
    assert not new["latex_missing_dependencies"]

    output.append({
        "version": "source-selection-overlay-v1",
        "chronology_index": r["chronology_index"],
        "chronology_sha256": r["chronology_sha256"],
        "title": r["title"],
        "artifact_ids": r["artifact_ids"],
        "decision": "prefer_compiled_artifact_concordant_source",
        "decision_status": "provisional",
        "previous_source": {
            "representation": "expanded_latex",
            "artifact_id": old["latex_artifact_id"],
            "path": old["latex_path"],
            "sha256": old["latex_sha256"],
            "master_path": old["latex_master_path"],
        },
        "preferred_source": {
            "representation": "expanded_latex",
            "artifact_id": new["latex_artifact_id"],
            "path": new["latex_path"],
            "sha256": new["latex_sha256"],
            "master_path": new["latex_master_path"],
            "bytes": Path(new["latex_path"]).stat().st_size,
            "missing_dependencies": 0,
        },
        "compiled_witness": {
            "artifact_id": new["pdf_artifact_id"],
            "text_sha256": new["pdf_text_sha256"],
        },
        "previous_concordance": old["fivegram"],
        "preferred_concordance": new["fivegram"],
        "same_pdf_jaccard_gain": p["same_pdf_jaccard_gain"],
        "proposal_registry_sha256": sha256(SOURCE),
        "revision_identity_verified": False,
        "textual_completeness_verified": False,
        "historical_chronology_modified": False,
    })

with OUTPUT.open("x") as f:
    for r in output:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(json.dumps({
    "version": "source-selection-overlay-v1",
    "historical_entries": len(records),
    "provisional_replacements": len(output),
    "indices": sorted(EXPECTED),
    "output_sha256": sha256(OUTPUT),
    "historical_entries_removed": 0,
    "historical_entries_added": 0,
}, indent=2))

