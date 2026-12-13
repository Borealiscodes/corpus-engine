#!/usr/bin/env python3

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

PAPER = Path(__file__).resolve().parent.parent
AUDIT = PAPER / "audit"

SLUG = "relationally-preservative-compression"

RELEASE = PAPER / "release"
STAGING = RELEASE / SLUG
ARCHIVE = RELEASE / f"{SLUG}-source.zip"

RELEASE.mkdir(exist_ok=True)

if STAGING.exists() or ARCHIVE.exists():
    raise SystemExit(
        "A previous release already exists. "
        "Rename it before rebuilding."
    )


def sha256(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            h.update(block)

    return h.hexdigest()


sources = [
    PAPER / "main.tex",
    PAPER / "references.bib",
    PAPER / "Makefile",
    PAPER / "main.pdf",
    PAPER / "relationally-preservative-compression.pdf",
    PAPER / "relationally-preservative-compression.tex",
]

sources += sorted((PAPER / "sections").glob("*.tex"))
sources += sorted((PAPER / "appendices").glob("*.tex"))

audit_names = [
    "dependency-ledger.json",
    "hash-alias-audit.json",
    "remaining-digest-resolution.json",
    "final-provenance-reconciliation.json",
    "publication-ledger.json",
    "publication-checks.json",
    "release-ledger.json",
    "bibliography-audit.json",
    "bibliography-metadata.json",
    "spherical-counterexample.json",
    "uniformity-identity-verification.json",
    "numerical-reconciliation.txt",
    "numerical-reconciliation-detail.txt",
    "numerical-claims.json",
    "manuscript-tables.txt",
    "manuscript-checkpoint.sha256",
    "repository-revision.txt",
    "working-tree-status.txt",
    "environment.txt",
]

audit_files = [AUDIT / name for name in audit_names]

audit_files += sorted(
    p for p in AUDIT.glob("*.py")
    if "-before-" not in p.name
    and not p.name.endswith(".bak.py")
)

files = sorted(set(sources + audit_files))

missing = [
    str(p.relative_to(PAPER))
    for p in files
    if not p.is_file()
]

if missing:
    print("Missing expected release artifacts:")

    for name in missing:
        print(" ", name)

    raise SystemExit("Release inventory incomplete.")


# Verify that the manuscript checkpoint is current.

checkpoint = AUDIT / "manuscript-checkpoint.sha256"

for line in checkpoint.read_text().splitlines():
    if not line.strip():
        continue

    expected, relative = line.split(maxsplit=1)
    relative = relative.strip().lstrip("*")
    path = PAPER / relative

    if not path.is_file():
        raise SystemExit(f"Missing checkpoint file: {relative}")

    if sha256(path) != expected:
        raise SystemExit(f"Stale checkpoint: {relative}")

print("Manuscript checkpoint verified.")


# Verify the final provenance accounting.

provenance = json.loads(
    (AUDIT / "final-provenance-reconciliation.json").read_text()
)

assert provenance["total_reference_occurrences"] == 229
assert provenance["resolved_occurrences"] == 224
assert provenance["unresolved_occurrences"] == 5
assert provenance["remaining_distinct_digests"] == 1

print("Final provenance accounting verified.")


# Verify release-ledger source and evidence fingerprints.

ledger = json.loads(
    (AUDIT / "release-ledger.json").read_text()
)

for field in ("source_inventory", "evidence_inventory"):
    for record in ledger[field]:
        path = PAPER / record["path"]

        if not path.is_file():
            raise SystemExit(f"Missing ledger artifact: {path}")

        if sha256(path) != record["sha256"]:
            raise SystemExit(f"Stale ledger artifact: {path}")

print("Release ledger fingerprints verified.")


# Construct the staging directory.

STAGING.mkdir()

for source in files:
    relative = source.relative_to(PAPER)
    destination = STAGING / relative

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    shutil.copy2(source, destination)


readme = """# Relationally Preservative Compression

## Organizational Complementarity and the Limits of Similarity-Sensitive Diversity

Author: Flyxion

## Contents

This archive contains the compiled manuscript, LaTeX sources,
bibliographic database, executable audit scripts, and selected
machine-readable verification artifacts.

## Compilation

Run `make` from the manuscript directory.

A compatible LaTeX installation and the required packages
must be available.

## Experimental inventory

The principal empirical programme comprises 1488 recorded
optimization solves.

The supplementary mathematical evaluations comprise 52
spherical-counterexample optimization evaluations and
90 Gaussian uniformity regression evaluations.

These supplementary evaluations are not additional corpus
experiments.

## Provenance

The final dependency reconciliation resolves 224 of 229
recorded dependency-reference occurrences, approximately
97.82 percent.

The five remaining unresolved reference occurrences
correspond to one distinct recorded digest.

Digest agreement establishes artifact content identity.
It does not independently establish historical execution.

## Verification

The audit directory contains arithmetic and static source
checks, mathematical regression tests, numerical reconciliation
records, bibliographic metadata, and dependency provenance
reports.

The recorded environment describes the inspected computational
environment, not necessarily the exact historical environment
of every experimental execution.

## Scope and limitations

Some audit scripts require the original corpus-engine repository
and its experimental artifacts.

This archive is a manuscript and supplementary audit archive,
not a self-contained replication package for the entire
empirical programme.

The large derivative experimental-values.json inventory
is excluded. It can be regenerated in the original experimental
environment using the corresponding extraction script.

Historical manuscript backups and temporary source exports
are excluded.

Independent experimental replication has not been performed.

See audit/release-ledger.json for the recorded release status
and outstanding verification obligations.

## Archive integrity

MANIFEST.json records the included artifacts, their sizes,
and their SHA-256 digests.

Run `sha256sum -c SHA256SUMS` from the extracted manuscript
directory to verify the included payload files.
"""

(STAGING / "README.md").write_text(
    readme,
    encoding="utf-8",
)


# Generate the payload manifest.

inventory = []

for path in sorted(STAGING.rglob("*")):
    if path.is_file():
        inventory.append({
            "path": path.relative_to(STAGING).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })

manifest = {
    "title": "Relationally Preservative Compression",
    "subtitle": (
        "Organizational Complementarity and the Limits "
        "of Similarity-Sensitive Diversity"
    ),
    "author": "Flyxion",
    "archive_type": "manuscript-and-selected-audit-artifacts",
    "self_contained_empirical_replication": False,
    "file_count": len(inventory),
    "total_bytes": sum(r["bytes"] for r in inventory),
    "files": inventory,
}

manifest_path = STAGING / "MANIFEST.json"

manifest_path.write_text(
    json.dumps(manifest, indent=2) + "\n",
    encoding="utf-8",
)

checksum_text = "".join(
    f'{r["sha256"]}  {r["path"]}\n'
    for r in inventory
)

checksum_text += (
    f"{sha256(manifest_path)}  MANIFEST.json\n"
)

(STAGING / "SHA256SUMS").write_text(
    checksum_text,
    encoding="utf-8",
)


# Verify the staged payload before compression.

for record in inventory:
    path = STAGING / record["path"]

    assert path.stat().st_size == record["bytes"]
    assert sha256(path) == record["sha256"]

print("Staged payload verified.")


# Create the compressed publication archive.

with zipfile.ZipFile(
    ARCHIVE,
    "w",
    compression=zipfile.ZIP_DEFLATED,
    compresslevel=9,
) as z:
    for path in sorted(STAGING.rglob("*")):
        if path.is_file():
            z.write(
                path,
                path.relative_to(RELEASE),
            )


# Verify ZIP integrity and archived payload identity.

with zipfile.ZipFile(ARCHIVE) as z:
    assert z.testzip() is None

    for record in inventory:
        name = f'{SLUG}/{record["path"]}'

        with z.open(name) as f:
            h = hashlib.sha256()

            for block in iter(lambda: f.read(2**20), b""):
                h.update(block)

        assert h.hexdigest() == record["sha256"]

print("Compressed archive verified.")


archive_digest = sha256(ARCHIVE)

checksum = RELEASE / f"{ARCHIVE.name}.sha256"

checksum.write_text(
    f"{archive_digest}  {ARCHIVE.name}\n",
    encoding="utf-8",
)

print()
print("PUBLICATION ARCHIVE")
print("Packaged files:", len(inventory) + 2)
print("Payload bytes:", manifest["total_bytes"])
print("Archive bytes:", ARCHIVE.stat().st_size)
print("Archive MiB:", round(ARCHIVE.stat().st_size / 2**20, 3))
print("Archive SHA256:", archive_digest)
print("Archive:", ARCHIVE)
print("Checksum:", checksum)
