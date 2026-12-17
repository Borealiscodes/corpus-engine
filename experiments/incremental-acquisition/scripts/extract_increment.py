
import hashlib
import json
import subprocess
import sys

from pathlib import Path
from collections import Counter

HOME = Path.home()
ENGINE = HOME / "corpus-engine"
CORPUS = HOME / "flyxion-corpus"

ROOT = ENGINE / "experiments/incremental-acquisition"
CACHE = ROOT / "extraction-cache"

MANIFEST = CORPUS / "metadata/incremental-acquisition-v1.jsonl"

HISTORICAL = (
    ENGINE / "experiments/representational-sufficiency"
    / "inventory-v4/documents.jsonl"
)

OUTPUT = ROOT / "registry/documents-increment-v1.jsonl"
SUMMARY = ROOT / "reports/extraction-increment-v1.json"

WORKER = ENGINE / "extract_document_worker.py"
PARSER = ENGINE / "extract_documents.py"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]

def excluded(path):
    return any(
        "quarantine" in part.casefold()
        or "quaranteen" in part.casefold()
        for part in path.resolve().parts
    )

assert not OUTPUT.exists()
assert not SUMMARY.exists()

acquisitions = load(MANIFEST)
historical = load(HISTORICAL)

assert len(acquisitions) == 9
assert len(historical) == 3880

assert {
    d["parser_version"] for d in historical
} == {"1.2"}

historical_ids = {d["id"] for d in historical}
historical_hashes = {
    d["file_sha256"] for d in historical
}

historical_sha = digest(HISTORICAL)

documents = []

for acquisition in acquisitions:
    source = CORPUS / acquisition["corpus_path"]
    sha = acquisition["file_sha256"]

    assert source.resolve().is_relative_to(CORPUS.resolve())
    assert not excluded(source)
    assert digest(source) == sha
    assert sha not in historical_hashes

    cache = CACHE / f"{sha}.json"

    if not cache.exists():
        subprocess.run(
            [
                sys.executable,
                str(WORKER),
                "--source", str(source),
                "--sha256", sha,
                "--output", str(cache),
            ],
            check=True,
            timeout=120,
        )

    result = json.loads(cache.read_text())

    assert result["file_sha256"] == sha
    assert result["parser_version"] == "1.2"
    assert len(result["documents"]) == 1

    doc = result["documents"][0]

    assert doc["id"] not in historical_ids
    assert doc["file_sha256"] == sha
    assert doc["title"]

    doc["paths"] = [acquisition["corpus_path"]]

    doc["source_provenance"] = [{
        "acquisition_version": acquisition["version"],
        "repository": acquisition["repository"],
        "repository_relative_path":
            acquisition["repository_relative_path"],
        "original_source_path": acquisition["source_path"],
        "acquisition_manifest_sha256": digest(MANIFEST),
    }]

    documents.append(doc)

    print("\n" + doc["title"])
    print("  ID:", doc["id"])
    print("  Author:", doc["author"])
    print("  Date:", doc["date"])
    print("  Abstract words:", doc["word_counts"]["abstract"])
    print("  Body words:", doc["word_counts"]["body"])
    print("  Structural flags:", doc["exclusion_reasons"])

assert len(documents) == 9
assert len({d["id"] for d in documents}) == 9
assert digest(HISTORICAL) == historical_sha

with OUTPUT.open("x") as f:
    for doc in documents:
        f.write(json.dumps(doc, ensure_ascii=False) + "\n")

summary = {
    "version": "documents-increment-v1",
    "parser_version": "1.2",
    "parser_sha256": digest(PARSER),
    "worker_sha256": digest(WORKER),
    "historical_documents": len(historical),
    "historical_inventory_sha256": historical_sha,
    "acquisition_manifest_sha256": digest(MANIFEST),
    "incremental_documents": len(documents),
    "combined_document_population": (
        len(historical) + len(documents)
    ),
    "structurally_eligible": sum(
        d["structurally_eligible"] for d in documents
    ),
    "structural_flags": dict(Counter(
        flag
        for d in documents
        for flag in d["exclusion_reasons"]
    )),
    "output_sha256": digest(OUTPUT),
    "historical_inventory_modified": False,
    "bibliographic_identity_verified": False,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)
    f.write("\n")

print("\n" + json.dumps(summary, indent=2))

