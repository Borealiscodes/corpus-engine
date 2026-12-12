#!/usr/bin/env python3

"""Freeze independently reconstructed programme membership."""

import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

BASE = Path("experiments/similarity-sensitive-geometry")

OUT = BASE / "results/antigravity-provenance-v1"

RUN = Path(
    "experiments/comprehensive-topic-geometry/"
    "embeddings/comprehensive-fulltext-geometry-v1/"
    "a57dfb4a3a984491/full"
)

CANDIDATES = OUT / "membership-candidates.json"

ORIGINAL_INDEX = RUN / "manuscript-index.json"

CORRECTED_INDEX = (
    RUN / "corrected-metadata-v1/manuscript-index.json"
)

GEOMETRY = BASE / "results/similarity-geometry-v1"

REPRESENTATIONS = [
    "R1-original",
    "R2-centred",
    "R3-pca200"
]


def load(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():

    candidates = load(CANDIDATES)
    original = load(ORIGINAL_INDEX)
    corrected = load(CORRECTED_INDEX)

    assert isinstance(original, list)
    assert isinstance(corrected, list)

    original_by_id = {
        r["manuscript_id"]: r for r in original
    }

    corrected_by_id = {
        r["manuscript_id"]: r for r in corrected
    }

    assert len(original_by_id) == len(original)
    assert len(corrected_by_id) == len(corrected)

    geometries = {}

    for name in REPRESENTATIONS:
        path = GEOMETRY / name / "geometry.npz"

        with np.load(path) as data:
            rows = data["matrix_rows"].astype(int)

        geometries[name] = {
            "rows": set(rows.tolist()),
            "sha256": digest(path)
        }

    reference_rows = geometries[
        REPRESENTATIONS[0]
    ]["rows"]

    for name in REPRESENTATIONS:
        assert geometries[name]["rows"] == reference_rows

    members = []
    discrepancies = []

    for candidate in candidates:

        mid = candidate["manuscript_id"]

        assert candidate["classification"] == (
            "exact_artifact_hash"
        )

        source = original_by_id[mid]
        current = corrected_by_id[mid]

        assert current["source_status"] == (
            "fulltext_candidate"
        )

        row = source.get("matrix_row")

        if row is None:
            raise RuntimeError(
                f"Missing explicit matrix row: {mid}"
            )

        row = int(row)

        if current.get("matrix_row") is not None:
            assert row == int(current["matrix_row"])

        assert row in reference_rows

        phases = {
            e["phase"]
            for e in candidate["exact_artifact_matches"]
        }

        subjects = {
            e["subject"]
            for e in candidate["exact_artifact_matches"]
        }

        if len(subjects) != 1:
            raise RuntimeError(
                f"Ambiguous subject association: "
                f"{mid}: {subjects}"
            )

        subject = next(iter(subjects))

        if "august" in phases:
            population = "A0-original"
            first_observed = "2026-08-29"
        elif phases == {"november"}:
            population = "A1-developed"
            first_observed = "2026-11-02"
        else:
            raise RuntimeError(
                f"Unexpected phases: {phases}"
            )

        member = {
            "manuscript_id": mid,
            "matrix_row": row,
            "title": current["title"],
            "subject": subject,
            "population": population,
            "recorded_date": current.get("date"),
            "date_basis": current.get("date_basis"),
            "date_precision": current.get("date_precision"),
            "first_observed_snapshot_date": first_observed,
            "source_tokens": current.get("source_tokens"),
            "selected_artifact_id": current.get(
                "selected_artifact_id"
            ),
            "exact_artifact_matches": candidate[
                "exact_artifact_matches"
            ]
        }

        members.append(member)

        if (
            member["recorded_date"]
            and member["recorded_date"] < first_observed
        ):
            discrepancies.append(member)

    counts = Counter(
        r["population"] for r in members
    )

    assert len(members) == 70
    assert counts["A0-original"] == 60
    assert counts["A1-developed"] == 10

    assert len({
        r["matrix_row"] for r in members
    }) == len(members)

    originals = {
        r["subject"]: r
        for r in members
        if r["population"] == "A0-original"
    }

    assert len(originals) == 60

    pairs = []

    for r in members:

        if r["population"] != "A1-developed":
            continue

        parent = originals[r["subject"]]

        pairs.append({
            "subject": r["subject"],
            "original_manuscript_id": parent["manuscript_id"],
            "developed_manuscript_id": r["manuscript_id"],
            "original_matrix_row": parent["matrix_row"],
            "developed_matrix_row": r["matrix_row"],
            "original_tokens": parent["source_tokens"],
            "developed_tokens": r["source_tokens"]
        })

    assert len(pairs) == 10

    manifest = {
        "experiment": "antigravity-membership-v1",
        "membership_basis": "exact historical artifact hashes",
        "original_revision": "4f54775",
        "developed_revision": "38d851b",
        "population_counts": dict(counts),
        "total_members": len(members),
        "chronological_discrepancies": len(discrepancies),
        "paired_versions": len(pairs),
        "input_sha256": {
            "candidates": digest(CANDIDATES),
            "original_index": digest(ORIGINAL_INDEX),
            "corrected_index": digest(CORRECTED_INDEX),
            "geometry": {
                name: geometries[name]["sha256"]
                for name in REPRESENTATIONS
            }
        },
        "members": sorted(
            members,
            key=lambda r: (
                r["population"],
                r["subject"]
            )
        ),
        "version_pairs": pairs
    }

    (OUT / "membership-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )

    print("Population counts:", dict(counts))
    print("Total members:", len(members))
    print("Paired versions:", len(pairs))
    print("Chronological discrepancies:", len(discrepancies))

    print("\nChronological discrepancies:")

    for r in discrepancies:
        print(
            r["recorded_date"],
            r["first_observed_snapshot_date"],
            r["subject"]
        )

    print("\nPaired manuscript lengths:")

    for r in pairs:
        a = r["original_tokens"]
        b = r["developed_tokens"]

        ratio = b / a if a and b else float("nan")

        print(
            f"{r['subject']:32s}",
            f"{a!s:>8}",
            f"{b!s:>8}",
            f"{ratio:8.3f}"
        )

    print("\nManifest SHA-256:")
    print(digest(OUT / "membership-manifest.json"))


if __name__ == "__main__":
    main()
