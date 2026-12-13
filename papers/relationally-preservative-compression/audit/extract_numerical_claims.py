#!/usr/bin/env python3

import json
import re
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "audit"

files = sorted((ROOT / "sections").glob("*.tex"))
files += sorted((ROOT / "appendices").glob("*.tex"))

NUMBER = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"[-+]?"
    r"(?:\d{1,3}(?:,\d{3})+|\d+)"
    r"(?:\.\d+)?"
    r"(?:[eE][-+]?\d+)?"
    r"(?![A-Za-z0-9_])"
)

HEADING = re.compile(
    r"\\(?:section|subsection|subsubsection)"
    r"\*?\{([^}]*)\}"
)

records = []
counts = Counter()

for path in files:
    lines = path.read_text(
        encoding="utf-8"
    ).splitlines()

    heading = ""

    for i, line in enumerate(lines):
        stripped = line.strip()

        if not stripped or stripped.startswith("%"):
            continue

        match = HEADING.search(line)

        if match:
            heading = match.group(1)

        matches = NUMBER.findall(line)

        if not matches:
            continue

        context = "\n".join(
            lines[max(0, i - 3):min(len(lines), i + 4)]
        )

        record = {
            "file": str(path.relative_to(ROOT)),
            "line": i + 1,
            "heading": heading,
            "numbers": matches,
            "source": stripped,
            "context": context,
        }

        records.append(record)
        counts[record["file"]] += 1

destination = OUT / "numerical-claims.json"

destination.write_text(
    json.dumps(records, indent=2) + "\n",
    encoding="utf-8",
)

print("=== NUMERICAL CLAIM INVENTORY ===")

for file, count in counts.items():
    print(f"{count:5d}  {file}")

print()
print("Total candidate lines:", len(records))
print("Inventory:", destination)
