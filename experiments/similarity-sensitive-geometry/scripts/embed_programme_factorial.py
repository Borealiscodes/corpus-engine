#!/usr/bin/env python3

"""Embed frozen programme factorial components using the original runner."""

import json
import sys

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

BASE = ROOT / "experiments/similarity-sensitive-geometry"
COMP = ROOT / "experiments/comprehensive-topic-geometry"

OUT = BASE / "results/programme-factorial-v1"

ORIGINAL = (
    COMP / "embeddings/comprehensive-fulltext-geometry-v1"
    / "a57dfb4a3a984491"
)

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(COMP / "scripts"))

import embed_manuscripts as runner

from corpus_engine.embedding import CachedEmbedder

from corpus_engine.tokenization import (
    GGUFTokenizer,
    resolve_ollama_model,
    file_sha256,
)

manifest = json.loads(
    (ORIGINAL / "run-manifest.json").read_text()
)

construction = json.loads(
    (OUT / "construction-summary.json").read_text()
)

registry = OUT / "factorial-registry.jsonl"

assert file_sha256(registry) == (
    construction["registry_sha256"]
)

assert construction["constructed_variants"] == 371
assert construction["baseline_identity_checks"] == 53
assert construction["theoretical_ablation_identity_checks"] == 53
assert construction["reused_representations"] >= 106
assert construction["new_unique_texts"] > 0

runner.BASE = OUT
runner.REGISTRY = registry
runner.VERSION = "programme-factorial-fulltext-v1"
runner.CACHE = OUT / "embedding-cache"

(OUT / "registry").mkdir(exist_ok=True)

tokenizer = GGUFTokenizer(
    resolve_ollama_model(runner.MODEL)
)

embedder = CachedEmbedder(
    runner.MODEL,
    runner.CACHE,
    prefix=runner.PREFIX,
    batch_size=16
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

    if observed != manifest[key]:

        raise RuntimeError(
            f"Original configuration mismatch: {key}"
        )

runner.write_json(
    OUT / "configuration-verification.json",
    checks
)

print("Original embedding configuration verified.")

sys.argv = [
    str(runner.__file__),
    "--batch-size", "16",
    *sys.argv[1:]
]

runner.main()
