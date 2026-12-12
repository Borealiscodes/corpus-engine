#!/usr/bin/env python3

"""Reconstruct historical programme membership without embeddings."""

import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

HOME = Path.home()

BASE = Path("experiments/similarity-sensitive-geometry")

ARCHIVE = (
    HOME / "research-snapshots/2026-12-12/antigravity.git"
)

OUT = BASE / "results/antigravity-provenance-v1"

REVISIONS = {
    "august_original": "4f54775",
    "november_expansion": "afdcd8c",
    "november_development": "38d851b"
}

OUT.mkdir(parents=True, exist_ok=True)


def git(*args):
    return subprocess.check_output(
        ["git", f"--git-dir={ARCHIVE}", *args]
    )


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def inventory(revision):
    commit = git(
        "rev-parse", revision
    ).decode().strip()

    paths = git(
        "ls-tree", "-r", "--name-only", "-z", commit
    ).decode().split("\0")

    records = []

    for path in paths:
        if not path.lower().endswith((".tex", ".pdf")):
            continue

        content = git("show", f"{commit}:{path}")

        parts = Path(path).parts

        records.append({
            "commit": commit,
            "path": path,
            "format": Path(path).suffix.lower(),
            "subject": Path(path).stem,
            "layer": parts[0] if len(parts) > 1 else "root",
            "volume": (
                parts[1]
                if len(parts) >= 3
                else None
            ),
            "sha256": sha256(content),
            "bytes": len(content)
        })

    return records


def summarize(records):
    tex = [r for r in records if r["format"] == ".tex"]
    pdf = [r for r in records if r["format"] == ".pdf"]

    return {
        "tex_occurrences": len(tex),
        "pdf_occurrences": len(pdf),
        "distinct_tex_hashes": len({
            r["sha256"] for r in tex
        }),
        "distinct_pdf_hashes": len({
            r["sha256"] for r in pdf
        }),
        "tex_subject_identifiers": len({
            r["subject"] for r in tex
        }),
        "tex_layers": dict(Counter(
            r["layer"] for r in tex
        )),
        "full_series_volumes": dict(Counter(
            r["volume"] for r in tex
            if r["layer"] == "full-series"
        ))
    }


def main():
    inventories = {}
    summary = {}

    for label, revision in REVISIONS.items():
        records = inventory(revision)
        inventories[label] = records
        summary[label] = summarize(records)

        print(f"\n{label}")
        print(json.dumps(summary[label], indent=2))

        (OUT / f"{label}.json").write_text(
            json.dumps(records, indent=2) + "\n"
        )

    august = {
        r["path"]: r
        for r in inventories["august_original"]
    }

    november = {
        r["path"]: r
        for r in inventories["november_development"]
    }

    shared = august.keys() & november.keys()

    summary["historical_changes"] = {
        "added_paths": sorted(
            november.keys() - august.keys()
        ),
        "removed_paths": sorted(
            august.keys() - november.keys()
        ),
        "modified_paths": sorted(
            p for p in shared
            if august[p]["sha256"] != november[p]["sha256"]
        )
    }

    groups = defaultdict(list)

    for r in inventories["november_development"]:
        if r["format"] == ".tex":
            groups[r["subject"]].append(r)

    print("\nRepeated subject identifiers:")

    for subject, records in sorted(groups.items()):
        if len(records) < 2:
            continue

        print(
            f"{subject:40s}",
            f"occurrences={len(records)}",
            f"distinct_hashes={len({r['sha256'] for r in records})}"
        )

    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )

    print("\nHistorical changes:")

    for key, paths in summary["historical_changes"].items():
        print(key, len(paths))

        for path in paths:
            print(" ", path)


if __name__ == "__main__":
    main()
