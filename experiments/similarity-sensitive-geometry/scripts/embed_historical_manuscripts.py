#!/usr/bin/env python3

"""Reconstruct historical representations using the original runner."""

import copy
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]

BASE = ROOT / "experiments/similarity-sensitive-geometry"
COMP = ROOT / "experiments/comprehensive-topic-geometry"

PROVENANCE = BASE / "results/antigravity-provenance-v1"

OUT = BASE / "results/historical-embeddings-v1"

ORIGINAL = (
    COMP / "embeddings/comprehensive-fulltext-geometry-v1"
    / "a57dfb4a3a984491"
)

OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(COMP / "scripts"))

import embed_manuscripts as runner

from corpus_engine.embedding import CachedEmbedder
from corpus_engine.tokenization import (
    GGUFTokenizer,
    resolve_ollama_model,
    file_sha256,
)

def read_json(path):
    return json.loads(path.read_text())

def cosine_distance(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)

    return float(1.0 - np.clip(
        np.dot(a, b) /
        (np.linalg.norm(a) * np.linalg.norm(b)),
        -1.0, 1.0
    ))

original_manifest = read_json(
    ORIGINAL / "run-manifest.json"
)

original_index = read_json(
    ORIGINAL / "full/manuscript-index.json"
)

original_by_id = {
    r["manuscript_id"]: r
    for r in original_index
}

registry = {
    r["manuscript_id"]: r
    for r in map(
        json.loads,
        (COMP / "registry/manuscripts-v3.jsonl").open()
    )
}

audit = read_json(
    PROVENANCE / "artifact-fidelity-audit.json"
)

text_audit = read_json(
    PROVENANCE / "historical-text-cache-audit.json"
)

recovery = read_json(
    BASE / "historical-artifacts/antigravity-august-v1"
    / "manifest.json"
)

recovered_by_subject = {
    r["subject"]: r
    for r in recovery["artifacts"]
}

population = []
mapping = []

# Recover the eleven missing original versions.

for entry in sorted(
    text_audit, key=lambda r: r["subject"]
):

    assert entry["status"] == "verified_cached_text"

    subject = entry["subject"]
    mid = entry["manuscript_id"]

    historical = recovered_by_subject[subject]

    matches = [
        r for r in entry["matches"]
        if r["verified"]
        and r["pdf_sha256"] == historical["sha256"]
    ]

    assert len(matches) == 1, subject

    match = matches[0]

    text_path = ROOT / match["text_path"]

    assert file_sha256(text_path) == (
        match["expected_text_sha256"]
    )

    record = copy.deepcopy(registry[mid])

    new_id = f"historical-august-{subject}"

    record["manuscript_id"] = new_id
    record["date"] = "2026-08-29"
    record["date_basis"] = "historical_git_snapshot"
    record["date_precision"] = "day"
    record["status"] = "fulltext_candidate"

    record["artifact_ids"] = [
        historical["artifact_id"]
    ]

    record["selected"].update({
        "artifact_id": historical["artifact_id"],
        "text_path": match["text_path"],
        "text_sha256": match["expected_text_sha256"],
        "words": match["words"],
        "representation": "pdf_fulltext",
        "quality_flags": [],
    })

    # Recover the original title from the PDF registry.

    pdf_records = [
        r for r in map(
            json.loads,
            (COMP / "registry/pdf-text-registry.jsonl").open()
        )
        if r["pdf_sha256"] == historical["sha256"]
    ]

    assert pdf_records, subject

    if pdf_records[0].get("title"):
        record["title"] = pdf_records[0]["title"]

    population.append(record)

    mapping.append({
        "supplementary_id": new_id,
        "original_corpus_id": mid,
        "original_matrix_row":
            original_by_id[mid]["matrix_row"],
        "subject": subject,
        "role": "historical_recovery",
        "historical_artifact_id":
            historical["artifact_id"],
        "text_sha256":
            match["expected_text_sha256"],
    })

assert len(population) == 11

# Select three reproducibility controls deterministically.
# Selection is independent of observed reproduction error.

eligible_controls = sorted(
    [
        r for r in audit
        if r["status"] == "historically_exact"
    ],
    key=lambda r: r["subject"]
)

control_indices = [
    0,
    len(eligible_controls) // 2,
    len(eligible_controls) - 1,
]

for i in control_indices:

    member = eligible_controls[i]

    mid = member["manuscript_id"]
    stored = original_by_id[mid]

    record = copy.deepcopy(registry[mid])

    assert record["selected"]["text_sha256"] == (
        stored["text_sha256"]
    )

    assert record["selected"]["artifact_id"] == (
        stored["selected_artifact_id"]
    )

    new_id = f"control-{mid}"

    record["manuscript_id"] = new_id

    population.append(record)

    mapping.append({
        "supplementary_id": new_id,
        "original_corpus_id": mid,
        "original_matrix_row": stored["matrix_row"],
        "subject": member["subject"],
        "role": "reproducibility_control",
        "text_sha256": stored["text_sha256"],
    })

assert len(population) == 14

registry_path = OUT / "historical-registry.jsonl"

with registry_path.open("w", encoding="utf-8") as f:
    for record in population:
        f.write(json.dumps(
            record, ensure_ascii=False
        ) + "\n")

runner.write_json(
    OUT / "population-mapping.json",
    mapping
)

# Redirect the existing runner without changing its source.

runner.BASE = OUT
runner.REGISTRY = registry_path
runner.VERSION = "historical-fulltext-v1"
runner.CACHE = OUT / "independent-embedding-cache"

# Verify model and implementation identity before execution.

tokenizer = GGUFTokenizer(
    resolve_ollama_model(runner.MODEL)
)

embedder = CachedEmbedder(
    runner.MODEL,
    runner.CACHE,
    prefix=runner.PREFIX,
    batch_size=16,
)

checks = {
    "embedding": embedder.identity,
    "tokenizer_sha256": tokenizer.fingerprint(),
    "chunk_size": runner.CHUNK_SIZE,
    "overlap": runner.OVERLAP,
    "dimension": runner.DIMENSION,
    "runner_sha256": file_sha256(runner.__file__),
    "chunking_module_sha256": file_sha256(
        ROOT / "generate_fulltext_embeddings.py"
    ),
    "embedding_module_sha256": file_sha256(
        ROOT / "corpus_engine/embedding.py"
    ),
    "tokenization_module_sha256": file_sha256(
        ROOT / "corpus_engine/tokenization.py"
    ),
}

for key, observed in checks.items():

    expected = original_manifest[key]

    if observed != expected:
        raise RuntimeError(
            f"Original configuration mismatch: {key}\n"
            f"Expected: {expected}\n"
            f"Observed: {observed}"
        )

print("\nOriginal configuration verified.")

runner.write_json(
    OUT / "configuration-verification.json",
    checks
)

# Execute the unchanged embedding implementation.

sys.argv = [
    str(runner.__file__),
    "--batch-size", "16"
]

runner.main()

# Locate the exact supplementary run.

runs = list(
    (OUT / "embeddings/historical-fulltext-v1")
    .glob("*/full/manuscript-index.json")
)

assert len(runs) == 1, runs

new_index_path = runs[0]
new_run = new_index_path.parent.parent

new_index = {
    r["manuscript_id"]: r
    for r in read_json(new_index_path)
}

assert len(new_index) == 14

comparisons = []

print("\nHistorical reconstruction and reproduction:")

for entry in mapping:

    old = original_by_id[
        entry["original_corpus_id"]
    ]

    new = new_index[
        entry["supplementary_id"]
    ]

    old_path = (
        ORIGINAL / "completed"
        / old["vectors_file"]
    )

    new_path = (
        new_run / "completed"
        / new["vectors_file"]
    )

    assert file_sha256(old_path) == old["vectors_sha256"]
    assert file_sha256(new_path) == new["vectors_sha256"]

    assert new["text_sha256"] == entry["text_sha256"]

    with np.load(old_path, allow_pickle=False) as a:
        with np.load(new_path, allow_pickle=False) as b:

            result = {
                **entry,
                "old_source_tokens": old["source_tokens"],
                "new_source_tokens": new["source_tokens"],
                "old_chunk_count": old["chunk_count"],
                "new_chunk_count": new["chunk_count"],
                "text_hash_equal": (
                    old["text_sha256"] == new["text_sha256"]
                ),
                "chunk_metadata_equal": (
                    old["chunks"] == new["chunks"]
                ),
                "mean_cosine_distance": cosine_distance(
                    a["normalized_mean"],
                    b["normalized_mean"]
                ),
                "max_pool_cosine_distance": cosine_distance(
                    a["componentwise_max"],
                    b["componentwise_max"]
                ),
            }

            if entry["role"] == "reproducibility_control":

                assert result["text_hash_equal"]
                assert result["chunk_metadata_equal"]
                assert a["chunks"].shape == b["chunks"].shape

                x = a["chunks"].astype(np.float64)
                y = b["chunks"].astype(np.float64)

                distances = 1.0 - np.clip(
                    np.sum(x * y, axis=1) /
                    (
                        np.linalg.norm(x, axis=1)
                        * np.linalg.norm(y, axis=1)
                    ),
                    -1.0, 1.0
                )

                result.update({
                    "passage_mean_cosine_distance":
                        float(distances.mean()),
                    "passage_max_cosine_distance":
                        float(distances.max()),
                    "passage_max_absolute_difference":
                        float(np.max(np.abs(x - y))),
                    "passage_vectors_bitwise_equal":
                        bool(np.array_equal(x, y)),
                })

    comparisons.append(result)

    print(
        f"{entry['subject']:32s}",
        f"{entry['role']:24s}",
        f"tokens {old['source_tokens']:5d}"
        f" -> {new['source_tokens']:5d}",
        f"distance={result['mean_cosine_distance']:.10e}"
    )

runner.write_json(
    OUT / "historical-comparisons.json",
    comparisons
)

controls = [
    r for r in comparisons
    if r["role"] == "reproducibility_control"
]

recoveries = [
    r for r in comparisons
    if r["role"] == "historical_recovery"
]

summary = {
    "supplementary_run": str(new_run.relative_to(ROOT)),
    "historical_recoveries": len(recoveries),
    "reproducibility_controls": len(controls),
    "maximum_control_mean_distance": max(
        r["mean_cosine_distance"] for r in controls
    ),
    "maximum_control_passage_distance": max(
        r["passage_max_cosine_distance"] for r in controls
    ),
    "minimum_revision_mean_distance": min(
        r["mean_cosine_distance"] for r in recoveries
    ),
    "median_revision_mean_distance": float(np.median([
        r["mean_cosine_distance"] for r in recoveries
    ])),
    "maximum_revision_mean_distance": max(
        r["mean_cosine_distance"] for r in recoveries
    ),
    "embedding_execution": read_json(
        new_run / "full/audit.json"
    ),
}

runner.write_json(
    OUT / "reconstruction-summary.json",
    summary
)

print("\nReconstruction summary:")
print(json.dumps(summary, indent=2))
