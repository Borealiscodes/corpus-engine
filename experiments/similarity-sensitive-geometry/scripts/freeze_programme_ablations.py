#!/usr/bin/env python3

"""Freeze token-matched historical programme interventions."""

import hashlib
import json
import re
import sys
import time

from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]

BASE = ROOT / "experiments/similarity-sensitive-geometry"
COMP = ROOT / "experiments/comprehensive-topic-geometry"

SOURCE = (
    BASE / "results/programme-text-components-v1"
    / "text-components.json"
)

OUT = BASE / "results/programme-ablations-v1"
TEXTS = OUT / "texts"

OUT.mkdir(parents=True, exist_ok=True)
TEXTS.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(COMP / "scripts"))

import embed_manuscripts as runner

from corpus_engine.tokenization import (
    GGUFTokenizer,
    resolve_ollama_model,
    file_sha256,
)

ORIGINAL = (
    COMP / "embeddings/comprehensive-fulltext-geometry-v1"
    / "a57dfb4a3a984491/run-manifest.json"
)

CONDITIONS = (
    "S1",
    "S2",
    "S3",
    "S5",
    "T1",
)

SEEDS = (42, 137, 271, 577, 997)

FAMILIES = (
    "contiguous",
    "distributed",
)

MAX_ATTEMPTS = 128

RECURRENT = {
    "introduction",
    "theoretical_framing",
    "objections",
    "conclusion",
}


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        ) + "\n"
    )


def digest(text):
    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def stable_seed(*parts):

    raw = "|".join(map(str, parts))

    return int.from_bytes(
        hashlib.sha256(raw.encode()).digest()[:8],
        "little"
    )


def targeted(condition, component):

    kind = component["kind"]
    category = component.get("section_category")

    if condition == "S1":
        return kind in ("title", "heading")

    if condition == "S2":
        return kind == "abstract"

    if condition == "S3":
        return (
            kind == "heading"
            and category in RECURRENT
        )

    if condition == "S5":
        return category == "objections"

    if condition == "T1":
        return category == "theoretical_framing"

    raise ValueError(condition)


def construct_units(record):

    units = []
    component_ranges = []

    for i, component in enumerate(record["components"]):

        start = len(units)

        for word in component["text"].split():

            units.append({
                "text": word,
                "component": i,
            })

        component_ranges.append(
            (start, len(units))
        )

    return units, component_ranges


def render(units, deleted):

    deleted = set(deleted)

    parts = []
    current = []
    previous = None

    for i, unit in enumerate(units):

        if i in deleted:
            continue

        component = unit["component"]

        if previous is not None and component != previous:

            if current:
                parts.append(" ".join(current))

            current = []

        current.append(unit["text"])
        previous = component

    if current:
        parts.append(" ".join(current))

    return "\n\n".join(parts)


def contiguous_runs(eligible):

    eligible = sorted(eligible)

    if not eligible:
        return []

    runs = []
    start = previous = eligible[0]

    for i in eligible[1:]:

        if i != previous + 1:

            runs.append(
                (start, previous + 1)
            )

            start = i

        previous = i

    runs.append(
        (start, previous + 1)
    )

    return runs


def match_control(
    tokenizer,
    units,
    eligible,
    target_tokens,
    target_words,
    tolerance,
    family,
    rng,
    forbidden_hashes,
):

    eligible = np.array(
        sorted(eligible),
        dtype=int
    )

    runs = contiguous_runs(eligible)

    best = None

    # Each candidate defines a nested deletion sequence.
    # Token counts are measured after rendering the entire
    # resulting manuscript.

    for attempt in range(MAX_ATTEMPTS):

        if family == "distributed":

            order = rng.permutation(eligible)

        elif family == "contiguous":

            capacities = np.array([
                end - start
                for start, end in runs
            ])

            if not len(capacities):
                break

            # Prefer runs large enough to support the
            # requested deletion, where available.

            plausible = np.flatnonzero(
                capacities >= max(1, target_words // 2)
            )

            if not len(plausible):
                plausible = np.arange(len(runs))

            weights = capacities[plausible].astype(float)
            weights /= weights.sum()

            j = int(rng.choice(
                plausible,
                p=weights
            ))

            start, end = runs[j]

            if rng.integers(2):

                anchor = int(rng.integers(
                    start, end
                ))

                order = np.arange(
                    anchor, end
                )

            else:

                anchor = int(rng.integers(
                    start, end
                ))

                order = np.arange(
                    anchor, start - 1, -1
                )

        else:
            raise ValueError(family)

        if not len(order):
            continue

        evaluated = {}

        def evaluate(k):

            k = int(k)

            if k in evaluated:
                return evaluated[k]

            deleted = sorted(
                map(int, order[:k])
            )

            text = render(units, deleted)

            if not text:
                return None

            count = tokenizer.count(text)

            result = {
                "deleted_units": deleted,
                "text": text,
                "source_tokens": count,
                "token_error": abs(
                    count - target_tokens
                ),
                "text_sha256": digest(text),
                "attempt": attempt + 1,
            }

            evaluated[k] = result

            return result

        lo = 1
        hi = len(order)

        # Binary search is a proposal mechanism.
        # Retokenization need not be strictly monotone.

        while lo <= hi:

            k = (lo + hi) // 2
            candidate = evaluate(k)

            if candidate is None:
                hi = k - 1
                continue

            if candidate["source_tokens"] > target_tokens:
                lo = k + 1

            elif candidate["source_tokens"] < target_tokens:
                hi = k - 1

            else:
                break

        if evaluated:

            centre = min(
                evaluated,
                key=lambda k: (
                    evaluated[k]["token_error"],
                    abs(k - target_words)
                )
            )

            # Explicitly inspect the local neighbourhood
            # to accommodate token-boundary changes.

            for k in range(
                max(1, centre - 4),
                min(len(order), centre + 4) + 1
            ):

                evaluate(k)

        for candidate in evaluated.values():

            if candidate["text_sha256"] in forbidden_hashes:
                continue

            if best is None or (
                candidate["token_error"]
                < best["token_error"]
            ):

                best = candidate

        if best is not None and (
            best["token_error"] <= tolerance
        ):

            return best

    return best


def deletion_spans(indices):

    return [
        {
            "unit_start": start,
            "unit_end_exclusive": end,
        }
        for start, end in contiguous_runs(indices)
    ]


def main():

    started = time.monotonic()

    records = read(SOURCE)
    original = read(ORIGINAL)

    tokenizer = GGUFTokenizer(
        resolve_ollama_model(runner.MODEL)
    )

    fingerprint = tokenizer.fingerprint()

    assert fingerprint == original["tokenizer_sha256"]

    print("Original tokenizer verified.")

    assert len(records) == 60

    variants = []
    registry = []
    failures = []

    unique_texts = {}

    def register(
        record,
        condition,
        family,
        seed,
        text,
        tokens,
        deleted,
        **metadata
    ):

        subject = record["subject"]

        variant_id = (
            f"{subject}-{condition}-{family}-{seed}"
        )

        text_hash = digest(text)

        # Identical texts share one physical file and one
        # embedding-registry identity.

        if text_hash not in unique_texts:

            path = TEXTS / f"{text_hash}.txt"

            path.write_bytes(
                text.encode("utf-8")
            )

            embedding_id = f"ablation-{text_hash}"

            unique_texts[text_hash] = embedding_id

            registry.append({
                "manuscript_id": embedding_id,
                "title": variant_id,
                "date": "2026-08-29",
                "date_basis": "historical_source_intervention",
                "date_precision": "day",
                "status": "fulltext_candidate",
                "artifact_ids": [
                    f"derived-text-{text_hash}"
                ],
                "selected": {
                    "artifact_id":
                        f"derived-text-{text_hash}",
                    "text_path": str(
                        path.relative_to(ROOT)
                    ),
                    "text_sha256": text_hash,
                    "words": len(text.split()),
                    "representation":
                        "historical_latex_ablation",
                    "quality_flags": [],
                }
            })

        variants.append({
            "variant_id": variant_id,
            "subject": subject,
            "historical_matrix_row": record["matrix_row"],
            "historical_source_sha256":
                record["historical_source_sha256"],
            "condition": condition,
            "family": family,
            "seed": seed,
            "embedding_id": unique_texts[text_hash],
            "text_sha256": text_hash,
            "source_tokens": tokens,
            "deleted_unit_count": len(deleted),
            "deleted_spans": deletion_spans(deleted),
            **metadata
        })

    for number, record in enumerate(records, 1):

        subject = record["subject"]

        units, ranges = construct_units(record)

        baseline = render(units, [])

        assert baseline == record["fulltext"], subject

        assert digest(baseline) == (
            record["fulltext_sha256"]
        )

        baseline_tokens = tokenizer.count(baseline)

        register(
            record,
            "S0",
            "baseline",
            0,
            baseline,
            baseline_tokens,
            [],
            baseline_tokens=baseline_tokens,
            removed_tokens=0,
            token_error=0,
        )

        for condition in CONDITIONS:

            component_ids = [
                i
                for i, component
                in enumerate(record["components"])
                if targeted(condition, component)
            ]

            deleted = sorted({
                j
                for i in component_ids
                for j in range(*ranges[i])
            })

            if not deleted:
                continue

            target = render(units, deleted)
            target_tokens = tokenizer.count(target)

            budget = baseline_tokens - target_tokens

            assert budget > 0, (
                subject, condition
            )

            tolerance = max(
                1, int(0.01 * budget)
            )

            register(
                record,
                condition,
                "targeted",
                0,
                target,
                target_tokens,
                deleted,
                baseline_tokens=baseline_tokens,
                removed_tokens=budget,
                token_error=0,
                deleted_components=component_ids,
            )

            eligible = (
                set(range(len(units))) - set(deleted)
            )

            for family in FAMILIES:

                forbidden = {
                    digest(baseline),
                    digest(target),
                }

                for seed in SEEDS:

                    rng = np.random.default_rng(
                        stable_seed(
                            subject,
                            condition,
                            family,
                            seed
                        )
                    )

                    control = match_control(
                        tokenizer,
                        units,
                        eligible,
                        target_tokens,
                        len(deleted),
                        tolerance,
                        family,
                        rng,
                        forbidden
                    )

                    if (
                        control is None
                        or control["token_error"] > tolerance
                    ):

                        failures.append({
                            "subject": subject,
                            "condition": condition,
                            "family": family,
                            "seed": seed,
                            "target_removed_tokens": budget,
                            "tolerance": tolerance,
                            "best_token_error": (
                                control["token_error"]
                                if control else None
                            )
                        })

                        continue

                    forbidden.add(
                        control["text_sha256"]
                    )

                    assert not (
                        set(control["deleted_units"])
                        & set(deleted)
                    )

                    register(
                        record,
                        condition,
                        family,
                        seed,
                        control["text"],
                        control["source_tokens"],
                        control["deleted_units"],
                        baseline_tokens=baseline_tokens,
                        removed_tokens=(
                            baseline_tokens
                            - control["source_tokens"]
                        ),
                        target_removed_tokens=budget,
                        token_error=control["token_error"],
                        matching_tolerance=tolerance,
                        matching_attempts=control["attempt"],
                    )

        print(
            f"[{number:2d}/60] {subject:30s}"
            f" variants={len(variants):5d}"
            f" failures={len(failures):3d}",
            flush=True
        )

    registry_path = OUT / "ablation-registry.jsonl"

    with registry_path.open(
        "w", encoding="utf-8"
    ) as f:

        for record in registry:

            f.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                ) + "\n"
            )

    write(
        OUT / "variant-manifest.json",
        variants
    )

    write(
        OUT / "matching-failures.json",
        failures
    )

    controls = [
        r for r in variants
        if r["family"] in FAMILIES
    ]

    errors = [
        r["token_error"]
        for r in controls
    ]

    counts = Counter(
        (r["condition"], r["family"])
        for r in variants
    )

    summary = {
        "experiment": "programme-ablations-v1",
        "population": len(records),
        "expected_variants": 3239,
        "constructed_variants": len(variants),
        "unique_texts": len(unique_texts),
        "deduplicated_variants": (
            len(variants) - len(unique_texts)
        ),
        "matching_failures": len(failures),
        "embedding_calls": 0,
        "seeds": list(SEEDS),
        "maximum_matching_attempts": MAX_ATTEMPTS,
        "counts": [
            {
                "condition": condition,
                "family": family,
                "variants": count
            }
            for (condition, family), count
            in sorted(counts.items())
        ],
        "token_matching": {
            "exact_matches": sum(
                e == 0 for e in errors
            ),
            "median_error": float(
                np.median(errors)
            ),
            "maximum_error": max(errors),
            "mean_error": float(
                np.mean(errors)
            ),
        },
        "inputs": {
            str(SOURCE.relative_to(ROOT)):
                file_sha256(SOURCE),
            str(ORIGINAL.relative_to(ROOT)):
                file_sha256(ORIGINAL),
            str(Path(__file__).relative_to(ROOT)):
                file_sha256(Path(__file__)),
        },
        "tokenizer_sha256": fingerprint,
        "registry_sha256": file_sha256(
            registry_path
        ),
        "elapsed_seconds": (
            time.monotonic() - started
        )
    }

    assert len(variants) + len(failures) == 3239

    write(
        OUT / "construction-summary.json",
        summary
    )

    print("\n=== Construction summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
