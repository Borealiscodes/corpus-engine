#!/usr/bin/env python3

import json
import re
from collections import Counter
from pathlib import Path

PAPER = Path(__file__).resolve().parent.parent

files = [PAPER / "main.tex"]
files += sorted((PAPER / "sections").glob("*.tex"))
files += sorted((PAPER / "appendices").glob("*.tex"))

citation_pattern = re.compile(
    r"\\cite[a-zA-Z]*\*?"
    r"(?:\[[^\]]*\]){0,2}"
    r"\{([^}]+)\}"
)

citations = Counter()
locations = {}

for path in files:
    source = path.read_text(encoding="utf-8")

    for match in citation_pattern.finditer(source):
        keys = [
            k.strip()
            for k in match.group(1).split(",")
        ]

        line = source.count("\n", 0, match.start()) + 1

        for key in keys:
            citations[key] += 1

            locations.setdefault(key, []).append({
                "path": str(path.relative_to(PAPER)),
                "line": line,
            })

bib = (PAPER / "references.bib").read_text(
    encoding="utf-8"
)

entries = Counter(re.findall(
    r"@\w+\s*\{\s*([^,\s]+)\s*,",
    bib,
))

duplicates = sorted(
    key for key, count in entries.items()
    if count > 1
)

undefined = sorted(set(citations) - set(entries))
uncited = sorted(set(entries) - set(citations))

report = {
    "bibliography_entries": sum(entries.values()),
    "distinct_bibliography_keys": len(entries),
    "distinct_cited_keys": len(citations),
    "citation_occurrences": sum(citations.values()),
    "duplicate_bibliography_keys": duplicates,
    "undefined_citation_keys": undefined,
    "uncited_bibliography_keys": uncited,
    "citation_locations": locations,
    "limitations": [
        "Static citation-key audit",
        "Does not verify external bibliographic metadata",
        "Does not establish correctness of cited interpretations",
    ],
}

destination = PAPER / "audit/bibliography-audit.json"

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

for key in sorted(entries):
    print(
        f"{key:40s}"
        f" citations={citations[key]}"
    )

print()

for key, value in report.items():
    if key not in ("citation_locations", "limitations"):
        print(f"{key}: {value}")

print("Output:", destination)

if duplicates or undefined or uncited:
    raise SystemExit(1)
