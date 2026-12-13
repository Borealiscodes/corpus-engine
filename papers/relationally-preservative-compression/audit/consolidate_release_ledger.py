#!/usr/bin/env python3

import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

PAPER = Path(__file__).resolve().parent.parent
AUDIT = PAPER / "audit"


def load(name):
    return json.loads(
        (AUDIT / name).read_text(encoding="utf-8")
    )


def digest(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            h.update(block)

    return h.hexdigest()


bibliography = load("bibliography-audit.json")
uniformity = load("uniformity-identity-verification.json")
spherical = load("spherical-counterexample.json")
provenance = load("final-provenance-reconciliation.json")

assert bibliography["bibliography_entries"] == 16
assert bibliography["distinct_cited_keys"] == 16
assert not bibliography["duplicate_bibliography_keys"]
assert not bibliography["undefined_citation_keys"]
assert not bibliography["uncited_bibliography_keys"]

assert uniformity["evaluations"] == 90
assert spherical["negative_contrasts"] == 0

assert max(
    uniformity["maximum_residuals"].values()
) < 1e-10

assert provenance["total_reference_occurrences"] == 229

sources = [
    PAPER / "main.tex",
    PAPER / "references.bib",
    PAPER / "Makefile",
    PAPER / "main.pdf",
]

sources += sorted((PAPER / "sections").glob("*.tex"))
sources += sorted((PAPER / "appendices").glob("*.tex"))

sources = [p for p in sources if p.is_file()]

evidence_names = [
    "publication-ledger.json",
    "publication-checks.json",
    "dependency-ledger.json",
    "hash-alias-audit.json",
    "remaining-digest-resolution.json",
    "final-provenance-reconciliation.json",
    "spherical-counterexample.json",
    "uniformity-identity-verification.json",
    "bibliography-audit.json",
    "bibliography-metadata.json",
]

evidence = []
missing = []

for name in evidence_names:
    path = AUDIT / name

    if path.is_file():
        evidence.append({
            "path": str(path.relative_to(PAPER)),
            "sha256": digest(path),
            "bytes": path.stat().st_size,
        })
    else:
        missing.append(name)

report = {
    "title": (
        "Relationally Preservative Compression: "
        "Organizational Complementarity and the Limits "
        "of Similarity-Sensitive Diversity"
    ),
    "author": "Flyxion",
    "generated_utc": datetime.now(
        timezone.utc
    ).isoformat(),
    "release_status": "publication-candidate",
    "experimental_inventory": {
        "principal_optimization_solves": 1488,
        "spherical_regression_solves": (
            2 * len(spherical["records"])
        ),
        "uniformity_regression_solves": (
            uniformity["evaluations"]
        ),
        "principal_experiments_independently_replicated": False,
    },
    "bibliography": {
        "entries": bibliography["bibliography_entries"],
        "cited_keys": bibliography["distinct_cited_keys"],
        "citation_occurrences": (
            bibliography["citation_occurrences"]
        ),
        "static_consistency": "passed",
    },
    "mathematical_verification": {
        "spherical_preference_reversal": {
            "analytical_status": "established",
            "bandwidth_evaluations": len(
                spherical["records"]
            ),
            "negative_contrasts": (
                spherical["negative_contrasts"]
            ),
            "unresolved_contrasts": (
                spherical["unresolved_contrasts"]
            ),
        },
        "uniformity_identities": {
            "analytical_status": "established",
            "regression_evaluations": (
                uniformity["evaluations"]
            ),
            "maximum_residuals": (
                uniformity["maximum_residuals"]
            ),
        },
    },
    "provenance": {
        "resolved_occurrences": (
            provenance["resolved_occurrences"]
        ),
        "total_occurrences": (
            provenance["total_reference_occurrences"]
        ),
        "unresolved_occurrences": (
            provenance["unresolved_occurrences"]
        ),
        "unresolved_distinct_digests": (
            provenance["remaining_distinct_digests"]
        ),
    },
    "source_inventory": [
        {
            "path": str(p.relative_to(PAPER)),
            "sha256": digest(p),
            "bytes": p.stat().st_size,
        }
        for p in sources
    ],
    "evidence_inventory": evidence,
    "missing_evidence_reports": missing,
    "limitations": [
        "Single historically situated textual corpus.",
        "Endogenous complete-manuscript reference.",
        "No independent semantic ground truth.",
        "Floating-point numerical certification.",
        "Incomplete historical dependency resolution.",
        "Independent experimental replication not performed.",
        "Bibliographic metadata review is separate from key consistency.",
    ],
}

destination = AUDIT / "release-ledger.json"

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

print("Release status:", report["release_status"])
print("Source artifacts:", len(sources))
print("Evidence reports:", len(evidence))
print("Missing evidence reports:", missing)
print("Provenance:", report["provenance"])
print("Output:", destination)
