#!/usr/bin/env python3

import json
import hashlib
from pathlib import Path

PAPER = Path(__file__).resolve().parent.parent
AUDIT = PAPER / "audit"
OUT = AUDIT / "publication-ledger.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


records = []


def record(identifier, subject, status, method,
           evidence, limitations=None):
    records.append({
        "id": identifier,
        "subject": subject,
        "status": status,
        "verification_method": method,
        "evidence": evidence,
        "limitations": limitations or [],
    })


record(
    "TAB-002",
    "Structural population inventory",
    "verified",
    "Source count comparison and percentage reconstruction",
    ["programme-text-components-v1/summary.json"],
)

record(
    "TAB-005",
    "Invariant ablation signatures",
    "verified",
    "Reconstruction of 54 control-relative signs",
    ["programme-ablation-geometry-v1/geometric-comparisons.json"],
)

record(
    "TAB-006",
    "Factorial dispersion",
    "verified",
    "21 configuration-indexed numerical comparisons",
    ["programme-factorial-geometry-v1/component-geometries.json"],
)

record(
    "TAB-007",
    "Factorial relational sufficiency",
    "verified",
    "21 configuration-indexed numerical comparisons",
    ["programme-factorial-geometry-v1/component-geometries.json"],
)

record(
    "TAB-014",
    "Chronological percentage reductions",
    "verified",
    "36 reconstructed aggregate values from 60 paired observations",
    ["programme-length-context-v1/contextual-comparisons.json"],
    [
        "Mean of seed-specific percentage reductions",
        "Not percentage reduction between aggregate means",
    ],
)

record(
    "PROV-001",
    "Path-addressable dependency integrity",
    "verified",
    "SHA-256 comparison",
    ["audit/dependency-ledger.json"],
    [
        "106 verified artifact paths",
        "210 recorded dependency references",
        "17 discovered summary files",
        "Does not establish independent reproducibility",
    ],
)

record(
    "PROV-002",
    "Non-path hash alias resolution",
    "partially-verified",
    "Hash alias resolution",
    ["audit/hash-alias-audit.json"],
    [
        "19 original alias occurrences",
        "9 resolved occurrences",
        "10 unresolved occurrences",
    ],
)

record(
    "PROSE-001",
    "Numerical assertions in manuscript prose",
    "pending",
    "Context-sensitive claim reconciliation",
    ["audit/numerical-claims.json"],
)

record(
    "BIB-001",
    "Bibliographic and citation integrity",
    "pending",
    "Citation-key and bibliographic verification",
    ["references.bib"],
)

record(
    "REP-001",
    "Independent experimental replication",
    "not-performed",
    "Independent execution",
    [],
    [
        "Recorded result reconciliation is not replication",
        "Embeddings and optimizations were not rerun",
    ],
)

files = [PAPER / "main.tex", PAPER / "references.bib"]
files += sorted((PAPER / "sections").glob("*.tex"))
files += sorted((PAPER / "appendices").glob("*.tex"))

ledger = {
    "schema_version": "1.0",
    "manuscript": "Relationally Preservative Compression",
    "author": "Flyxion",
    "status": "audit-in-progress",
    "source_snapshot": [
        {
            "path": str(path.relative_to(PAPER)),
            "sha256": digest(path),
        }
        for path in files
    ],
    "records": records,
}

if OUT.exists():
    raise SystemExit(
        f"Refusing to overwrite existing ledger: {OUT}"
    )

OUT.write_text(
    json.dumps(ledger, indent=2) + "\n",
    encoding="utf-8",
)

print("Publication ledger:", OUT)
print("Initial verification records:", len(records))
print("Source files fingerprinted:", len(files))
