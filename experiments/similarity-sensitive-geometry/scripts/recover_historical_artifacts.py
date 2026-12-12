#!/usr/bin/env python3

"""Recover original manuscript versions from archived Git objects."""

import hashlib
import json
import subprocess
from pathlib import Path

BASE = Path("experiments/similarity-sensitive-geometry")

PROVENANCE = BASE / "results/antigravity-provenance-v1"

OUT = BASE / "historical-artifacts/antigravity-august-v1"

ARCHIVE = (
    Path.home()
    / "research-snapshots/2026-12-12/antigravity.git"
)

REVISION = "4f54775"

OUT.mkdir(parents=True, exist_ok=True)

audit = json.loads(
    (PROVENANCE / "artifact-fidelity-audit.json").read_text()
)

commit = subprocess.check_output([
    "git",
    f"--git-dir={ARCHIVE}",
    "rev-parse",
    REVISION
]).decode().strip()

records = []

for member in audit:

    if member["status"] != "later_developed_artifact":
        continue

    candidates = [
        r for r in member["august_artifacts"]
        if r["format"] == ".pdf"
        and r["layer"] == "full-series"
    ]

    assert len(candidates) == 1, (
        member["subject"], candidates
    )

    artifact = candidates[0]

    content = subprocess.check_output([
        "git",
        f"--git-dir={ARCHIVE}",
        "show",
        f"{commit}:{artifact['path']}"
    ])

    digest = hashlib.sha256(content).hexdigest()

    assert digest == artifact["sha256"]

    path = OUT / f"{member['subject']}.pdf"

    path.write_bytes(content)

    record = {
        "subject": member["subject"],
        "historical_version_id": (
            f"antigravity:august:{member['subject']}"
        ),
        "existing_manuscript_id": member["manuscript_id"],
        "existing_matrix_row": member["matrix_row"],
        "historical_snapshot_date": "2026-08-29",
        "git_commit": commit,
        "git_path": artifact["path"],
        "artifact_id": f"pdf:{digest}",
        "sha256": digest,
        "bytes": len(content),
        "local_path": str(path),
        "later_artifact_id": member["selected_artifact_id"]
    }

    records.append(record)

    print(
        f"{member['subject']:32s}",
        f"{len(content):8d} bytes",
        digest[:16]
    )

assert len(records) == 11

manifest = {
    "experiment": "antigravity-august-recovery-v1",
    "revision": commit,
    "artifact_count": len(records),
    "artifacts": records
}

(OUT / "manifest.json").write_text(
    json.dumps(manifest, indent=2) + "\n"
)

print("\nRecovered artifacts:", len(records))
print("Manifest:", OUT / "manifest.json")
