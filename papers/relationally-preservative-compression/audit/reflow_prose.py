#!/usr/bin/env python3

import re
import sys
import textwrap
from pathlib import Path

WIDTH = 76
APPLY = "--apply" in sys.argv

files = sorted(
    list(Path("sections").glob("*.tex"))
    + list(Path("appendices").glob("*.tex"))
)

special = re.compile(r"[\\$%{}&#_^~]")
environment = re.compile(r"\\(begin|end)\{([^}]+)\}")


def reflow(text):
    blocks = re.split(r"(\n[ \t]*\n)", text)
    depth = 0
    changed = 0

    for i, block in enumerate(blocks):
        if not block.strip():
            continue

        events = list(environment.finditer(block))
        protected = depth > 0 or bool(events)

        for event in events:
            if event.group(1) == "begin":
                depth += 1
            else:
                depth = max(0, depth - 1)

        if protected or special.search(block):
            continue

        lines = block.splitlines()

        if len(lines) < 2:
            continue

        if any(line.startswith((" ", "\t")) for line in lines):
            continue

        paragraph = " ".join(block.split())

        if not paragraph:
            continue

        replacement = textwrap.fill(
            paragraph,
            width=WIDTH,
            break_long_words=False,
            break_on_hyphens=False,
        )

        if block.endswith("\n"):
            replacement += "\n"

        if replacement != block:
            blocks[i] = replacement
            changed += 1

    return "".join(blocks), changed


total = 0

for path in files:
    original = path.read_text()
    revised, count = reflow(original)

    if not count:
        continue

    assert original.split() == revised.split(), path

    print(f"{count:4d} paragraphs  {path}")
    total += count

    if APPLY:
        path.write_text(revised)

print(f"\nTotal: {total} paragraphs")
print("Mode:", "APPLIED" if APPLY else "DRY RUN")
