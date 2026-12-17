
import json
import re
import hashlib
import unicodedata

from pathlib import Path
from collections import Counter

HOME = Path.home()
ENGINE = HOME / "corpus-engine"
CORPUS = HOME / "flyxion-corpus"
ROOT = ENGINE / "experiments/incremental-acquisition"

OUTPUT = ROOT / "registry/representations-increment-v1.jsonl"

def load(name):
    return [
        json.loads(line)
        for line in (ROOT / "registry" / name)
        .read_text().splitlines()
        if line.strip()
    ]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def excluded(path):
    return any(
        "quarantine" in part.casefold()
        or "quaranteen" in part.casefold()
        for part in path.resolve().parts
    )

def shingles(text, n=5):
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00ad", "")
    text = re.sub(
        r"(?<=\w)-\s*\n\s*(?=\w)", "", text
    )

    tokens = re.findall(r"\w+", text.casefold())

    return {
        tuple(tokens[i:i+n])
        for i in range(len(tokens)-n+1)
    }

assert not OUTPUT.exists()

docs = load("documents-increment-v1.jsonl")

pdfs = {
    r["associated_source_sha256"]: r
    for r in load("pdf-increment-v1.jsonl")
}

identities = {
    r["document_id"]: r
    for r in load("identity-reconciliation-v1.jsonl")
}

assert len(docs) == len(pdfs) == len(identities) == 9

records = []

for doc in docs:
    identity = identities[doc["id"]]
    pdf = pdfs[doc["file_sha256"]]

    assert identity["disposition"] == (
        "distinct_new_work_candidate"
    )

    assert len(doc["paths"]) == 1

    tex_path = CORPUS / doc["paths"][0]
    pdf_path = ROOT / pdf["text_path"]

    assert not excluded(tex_path)
    assert not excluded(pdf_path)
    assert tex_path.resolve().is_relative_to(CORPUS.resolve())
    assert pdf_path.resolve().is_relative_to(ROOT.resolve())

    assert digest(tex_path) == doc["file_sha256"]
    assert digest(pdf_path) == pdf["text_sha256"]

    a = shingles(doc["document_text"])
    b = shingles(pdf_path.read_text())

    shared = len(a & b)

    metrics = {
        "latex_in_pdf": shared / max(1, len(a)),
        "pdf_in_latex": shared / max(1, len(b)),
        "jaccard": shared / max(1, len(a | b)),
        "shared_shingles": shared,
        "latex_shingles": len(a),
        "pdf_shingles": len(b),
    }

    latex = {
        "representation": "original_latex",
        "artifact_id": identity["tex_artifact_id"],
        "path": str(tex_path),
        "sha256": doc["file_sha256"],
        "bytes": tex_path.stat().st_size,
        "external_dependencies":
            doc["external_dependencies"],
    }

    compiled = {
        "representation": "pdf_fulltext",
        "artifact_id": identity["pdf_artifact_id"],
        "path": str(pdf_path),
        "sha256": pdf["text_sha256"],
        "pdf_sha256": pdf["pdf_sha256"],
        "words": pdf["words"],
        "pages": pdf["pages"],
    }

    if (
        doc["title"].startswith(
            "Relationally Preservative Compression:"
        )
    ):
        assert metrics["latex_in_pdf"] > 0.95
        assert metrics["pdf_in_latex"] < 0.02

        selected = compiled
        disposition = "compiled_substantive_recovery"

    elif metrics["jaccard"] >= 0.70:
        selected = latex
        disposition = "strong_compiled_concordance"

    else:
        assert metrics["jaccard"] >= 0.50

        selected = latex
        disposition = "retain_latex_with_compiled_review"

    record = {
        "version": "representations-increment-v1",
        "title": doc["title"],
        "document_id": doc["id"],
        "artifact_ids": [
            identity["tex_artifact_id"],
            identity["pdf_artifact_id"],
        ],
        "chronology_sha256":
            identity["chronology_sha256"],
        "latex_candidate": latex,
        "pdf_candidate": compiled,
        "concordance": metrics,
        "selected": selected,
        "selection_reason": disposition,
        "selection_status": "provisional",
        "exact_compilation_verified": False,
        "textual_completeness_verified": False,
        "bibliographic_identity_verified": False,
        "abstract_status": "not_generated",
    }

    records.append(record)

    print(doc["title"])
    print(" ", disposition)
    print(" ", selected["representation"])

counts = Counter(
    r["selection_reason"] for r in records
)

assert counts == {
    "strong_compiled_concordance": 6,
    "retain_latex_with_compiled_review": 2,
    "compiled_substantive_recovery": 1,
}

assert len(records) == 9

with OUTPUT.open("x") as f:
    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

print("\nSelection counts:")
print(json.dumps(dict(counts), indent=2))

print("Registry SHA256:", digest(OUTPUT))
print("Historical records modified: 0")

