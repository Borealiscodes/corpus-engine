#!/usr/bin/env python3

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

PAPER = Path(__file__).resolve().parent.parent
AUDIT = PAPER / "audit"

records = []


def check(identifier, subject, actual, expected,
          tolerance=0.0, evidence=None):

    if isinstance(actual, (int, float)):
        passed = math.isclose(
            actual,
            expected,
            rel_tol=0.0,
            abs_tol=tolerance,
        )
    else:
        passed = actual == expected

    records.append({
        "id": identifier,
        "subject": subject,
        "actual": actual,
        "expected": expected,
        "absolute_tolerance": tolerance,
        "status": "passed" if passed else "failed",
        "evidence": evidence or [],
    })


# Arithmetic reconstruction of recorded quantities.

check("AR-001", "Ablation construction count",
      60 + 289 + 2890, 3239)

check("AR-002", "Exact ablation matching percentage",
      100 * 2328 / 2890, 80.55, 0.005)

check("AR-003", "Factorial construction count",
      53 * (2**3 - 1), 371)

check("AR-004", "Factorial embedding inventory",
      106 + 265, 371)

check("AR-005", "Matched construction count",
      4 * 2 * 5 * 53, 2120)

check("AR-006", "Matched embedding inventory",
      1590 + 530, 2120)

check("AR-007", "Mean matched source-token budget",
      6084 / 53, 114.79, 0.005)

check("AR-008", "Matched investigative retention",
      100 * 6084 / 26462, 22.99, 0.005)

check("AR-009", "Matched theoretical retention",
      100 * 6084 / 6110, 99.57, 0.005)

check("AR-010", "Matched remaining retention",
      100 * 6084 / 30239, 20.12, 0.005)

check("AR-011", "Uniform construction count",
      3 * 2 * 5 * 53, 1590)

check("AR-012", "Uniform logical source tokens",
      1590 * 68, 108120)

check("AR-013", "Uniform embedding inventory",
      1580 + 10, 1590)

check("AR-014", "Uniform investigative retention",
      3604 / 26462, 0.136195, 0.0000005)

check("AR-015", "Uniform theoretical retention",
      3604 / 6110, 0.589853, 0.0000005)

check("AR-016", "Uniform remaining retention",
      3604 / 30239, 0.119184, 0.0000005)

check("AR-017", "Absolute attenuation percentage",
      100 * 50 / 60, 83.33, 0.005)

check("AR-018", "Normalized attenuation percentage",
      100 * 42 / 60, 70)

check("AR-019", "Joint chronological classifications",
      42 + 7 + 1 + 10, 60)

check("AR-020", "Uniform diversity increases",
      58 + 60 + 53, 171)

check("AR-021", "Uniform diversity decreases",
      2 + 0 + 7, 9)

check("AR-022", "Joint diversification and rank loss",
      56 + 60 + 53, 169)

check("AR-023", "Joint loss among diversity increases",
      100 * 169 / 171, 98.83, 0.005)

check("AR-024", "Principal optimization inventory",
      858 + 90 + 240 + 120 + 180, 1488)

check("AR-025", "Recorded digest references",
      210 + 19, 229)

check("AR-026", "Digest reference resolution",
      210 + 9 + 10, 229)

check("AR-027", "Resolved digest-reference fraction",
      219 / 229, 0.95633, 0.000005)



# Supplementary provenance reconciliation.

import json as provenance_json

provenance = provenance_json.loads(
    (
        PAPER / "audit/final-provenance-reconciliation.json"
    ).read_text(encoding="utf-8")
)

recovery = provenance_json.loads(
    (
        PAPER / "audit/remaining-digest-resolution.json"
    ).read_text(encoding="utf-8")
)

check(
    "AR-028",
    "Supplementary digest recovery",
    len(recovery["matches"]),
    4,
)

check(
    "AR-029",
    "Remaining distinct digest count",
    provenance["remaining_distinct_digests"],
    1,
)

check(
    "AR-030",
    "Final resolved-reference accounting",
    provenance["previously_resolved_occurrences"]
    + provenance["newly_resolved_occurrences"],
    provenance["resolved_occurrences"],
)

check(
    "AR-031",
    "Final total-reference accounting",
    provenance["resolved_occurrences"]
    + provenance["unresolved_occurrences"],
    provenance["total_reference_occurrences"],
)

check(
    "AR-032",
    "Final resolved-reference fraction",
    provenance["resolved_occurrences"]
    / provenance["total_reference_occurrences"],
    provenance["resolved_fraction"],
    1e-12,
)

check(
    "AR-033",
    "Content-addressed search read errors",
    len(recovery["errors"]),
    0,
)


# Current manuscript source structure.

files = [PAPER / "main.tex"]
files += sorted((PAPER / "sections").glob("*.tex"))
files += sorted((PAPER / "appendices").glob("*.tex"))

source = "\n".join(
    p.read_text(encoding="utf-8")
    for p in files
)

labels = re.findall(
    r"\\label\{([^}]+)\}", source
)

references = re.findall(
    r"\\(?:ref|eqref|autoref|pageref)\{([^}]+)\}",
    source,
)

duplicate_labels = sorted(
    key for key, count in Counter(labels).items()
    if count > 1
)

undefined_references = sorted(
    set(references) - set(labels)
)

check("ST-001", "Duplicate LaTeX labels",
      duplicate_labels, [])

check("ST-002", "Undefined cross-reference targets",
      undefined_references, [])

citation_groups = re.findall(
    r"\\cite[a-zA-Z]*\*?"
    r"(?:\[[^\]]*\]){0,2}"
    r"\{([^}]+)\}",
    source,
)

citations = {
    key.strip()
    for group in citation_groups
    for key in group.split(",")
}

bib = PAPER / "references.bib"

bib_keys = set(re.findall(
    r"@\w+\s*\{\s*([^,\s]+)\s*,",
    bib.read_text(encoding="utf-8"),
))

check("ST-003", "Undefined bibliography keys",
      sorted(citations - bib_keys), [])

check("ST-004", "Principal section count",
      len(list((PAPER / "sections").glob("*.tex"))),
      13)

check("ST-005", "Appendix source count",
      len(list((PAPER / "appendices").glob("*.tex"))),
      3)


# Record current source identities.

snapshot = [
    {
        "path": str(p.relative_to(PAPER)),
        "sha256": hashlib.sha256(
            p.read_bytes()
        ).hexdigest(),
    }
    for p in files + [bib]
]

report = {
    "schema_version": "1.0",
    "scope": (
        "Arithmetic reconstruction and "
        "static manuscript source checks"
    ),
    "source_snapshot": snapshot,
    "source_statistics": {
        "labels": len(labels),
        "reference_occurrences": len(references),
        "citation_keys": len(citations),
        "bibliography_entries": len(bib_keys),
    },
    "status_counts": dict(Counter(
        record["status"] for record in records
    )),
    "records": records,
    "limitations": [
        "Arithmetic inputs are recorded experimental counts.",
        "Arithmetic consistency is not experimental replication.",
        "Citation resolution does not verify external metadata.",
        "Static checks do not establish theorem correctness.",
        "The remaining digest aliases require resolution.",
    ],
}

destination = AUDIT / "publication-checks.json"

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

for record in records:
    print(
        record["status"].upper(),
        record["id"],
        record["subject"],
        sep="\t",
    )

print()
print(json.dumps(report["status_counts"], indent=2))
print("Output:", destination)

if any(r["status"] == "failed" for r in records):
    raise SystemExit(1)
