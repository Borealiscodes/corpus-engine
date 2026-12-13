#!/usr/bin/env python3

"""Freeze uniform 68-token component controls."""

import json
import time

from collections import Counter
from pathlib import Path

import numpy as np

from freeze_programme_ablations import (
    ROOT,
    BASE,
    SOURCE,
    ORIGINAL,
    SEEDS,
    FAMILIES,
    runner,
    GGUFTokenizer,
    resolve_ollama_model,
    file_sha256,
    read,
    write,
    digest,
    stable_seed,
    construct_units,
    render,
    contiguous_runs,
    deletion_spans,
)

FACTORIAL = BASE / "results/programme-factorial-v1"

FEASIBILITY = (
    BASE / "results/programme-length-feasibility-v1"
)

OUT = BASE / "results/programme-fixed-budget-v1"
TEXTS = OUT / "texts"

OUT.mkdir(parents=True, exist_ok=True)
TEXTS.mkdir(parents=True, exist_ok=True)


# Convert NumPy scalar values at the serialization boundary.
_original_write = write

def native_json(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return native_json(value.tolist())
    if isinstance(value, dict):
        return {
            native_json(k): native_json(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [native_json(v) for v in value]
    return value

def write(path, value):
    return _original_write(path, native_json(value))


MAX_ATTEMPTS = 256

FIXED_BUDGET = 68

CONDITIONS = (
    "matched-I",
    "matched-T",
    "matched-O",
)


def category(component):

    section = component.get("section_category")

    if section == "individual_investigation":
        return "I"

    if section == "theoretical_framing":
        return "T"

    return "O"


def render_kept(units, kept):

    return render(
        units,
        set(range(len(units))) - set(kept)
    )


def sample_exact(
    tokenizer,
    units,
    eligible,
    fixed,
    target,
    family,
    rng,
    forbidden,
):

    eligible = np.asarray(
        sorted(eligible), dtype=int
    )

    fixed = set(fixed)

    assert not fixed.intersection(eligible)

    runs = contiguous_runs(eligible.tolist())

    best_error = None

    # An unchanged complete component is intentionally
    # reusable across sampling families and seeds.

    complete_kept = fixed | set(eligible)

    complete = render_kept(
        units, complete_kept
    )

    complete_count = tokenizer.count(complete)

    if complete_count == target:

        return {
            "text": complete,
            "kept": sorted(complete_kept),
            "source_tokens": complete_count,
            "attempts": 0,
            "complete_component": True,
        }, 0

    for attempt in range(1, MAX_ATTEMPTS + 1):

        if family == "distributed":

            order = rng.permutation(eligible)

        elif family == "contiguous":

            capacities = np.asarray([
                end - start
                for start, end in runs
            ], dtype=float)

            if not len(capacities):
                break

            j = int(rng.choice(
                len(runs),
                p=capacities / capacities.sum()
            ))

            start, end = runs[j]

            anchor = int(
                rng.integers(start, end)
            )

            if rng.integers(2):

                order = np.arange(anchor, end)

            else:

                order = np.arange(
                    anchor, start - 1, -1
                )

        else:

            raise ValueError(family)

        evaluated = {}

        def evaluate(k):

            nonlocal best_error

            if k in evaluated:
                return evaluated[k]

            kept = fixed | set(
                map(int, order[:k])
            )

            text = render_kept(units, kept)

            count = tokenizer.count(text)

            error = abs(count - target)

            if best_error is None:
                best_error = error
            else:
                best_error = min(
                    best_error, error
                )

            candidate = {
                "text": text,
                "kept": sorted(kept),
                "source_tokens": count,
                "attempts": attempt,
                "complete_component": False,
            }

            evaluated[k] = candidate

            return candidate

        lo = 1
        hi = len(order)

        # Binary search proposes a sample size.
        # Exact token counts are always verified.

        while lo <= hi:

            k = (lo + hi) // 2

            candidate = evaluate(k)

            count = candidate["source_tokens"]

            if count < target:

                lo = k + 1

            elif count > target:

                hi = k - 1

            else:

                break

        if not evaluated:
            continue

        centre = min(
            evaluated,
            key=lambda k: abs(
                evaluated[k]["source_tokens"]
                - target
            )
        )

        for k in range(
            max(1, centre - 4),
            min(len(order), centre + 4) + 1
        ):

            evaluate(k)

        for candidate in evaluated.values():

            if candidate["source_tokens"] != target:
                continue

            if digest(candidate["text"]) in forbidden:
                continue

            return candidate, 0

    return None, best_error


def main():

    started = time.monotonic()

    feasibility_path = FEASIBILITY / "summary.json"

    budget_path = (
        FEASIBILITY / "manuscript-token-budgets.json"
    )

    factorial_path = (
        FACTORIAL / "factorial-manifest.json"
    )

    feasibility = read(feasibility_path)

    # Normalize provenance keys to absolute paths.
    for section in ("inputs", "outputs"):
        feasibility[section] = {
            str((ROOT / Path(key)).resolve()): value
            for key, value in feasibility[section].items()
        }


    assert feasibility["population"] == 53

    assert file_sha256(budget_path) == (
        feasibility["outputs"][str(budget_path)]
    )

    assert file_sha256(factorial_path) == (
        feasibility["inputs"][str(factorial_path)]
    )

    budgets = {
        r["subject"]: r
        for r in read(budget_path)
    }

    factorial = read(factorial_path)

    lookup = {
        (r["subject"], r["combination"]): r
        for r in factorial
    }

    assert len(lookup) == 371

    historical = {
        r["subject"]: r
        for r in read(SOURCE)
    }

    original = read(ORIGINAL)

    tokenizer = GGUFTokenizer(
        resolve_ollama_model(runner.MODEL)
    )

    fingerprint = tokenizer.fingerprint()

    assert fingerprint == original["tokenizer_sha256"]

    assert fingerprint == feasibility["tokenizer_sha256"]

    # Existing factorial identities are reused only
    # when exact rendered text hashes agree.

    existing = {}

    for r in factorial:

        existing.setdefault(
            r["text_sha256"],
            r
        )

    registry = {}
    variants = []
    failures = []

    for number, subject in enumerate(
        sorted(budgets), 1
    ):

        record = historical[subject]
        budget = budgets[subject]

        units, ranges = construct_units(record)

        all_indices = set(range(len(units)))

        fulltext = render_kept(
            units, all_indices
        )

        assert fulltext == record["fulltext"]

        assert digest(fulltext) == (
            record["fulltext_sha256"]
        )

        groups = {
            c: set() for c in "ITO"
        }

        for component, span in zip(
            record["components"], ranges
        ):

            groups[category(component)].update(
                range(*span)
            )

        assert set.union(
            *groups.values()
        ) == all_indices

        assert sum(
            len(v) for v in groups.values()
        ) == len(units)

        # Independently reconstruct and verify all
        # seven factorial representations.

        for combination in (
            "I", "T", "O", "IT",
            "IO", "TO", "ITO"
        ):

            kept = set.union(*[
                groups[c] for c in combination
            ])

            text = render_kept(units, kept)

            old = lookup[subject, combination]

            assert digest(text) == old["text_sha256"], (
                subject, combination
            )

            assert tokenizer.count(text) == (
                old["source_tokens"]
            )

        assert budget["common_budget"] >= FIXED_BUDGET

        m = FIXED_BUDGET

        specifications = {
            "matched-I": (
                groups["I"], set(), m
            ),
            "matched-T": (
                groups["T"], set(), m
            ),
            "matched-O": (
                groups["O"], set(), m
            ),
        }

        for condition in CONDITIONS:

            eligible, fixed, target = (
                specifications[condition]
            )

            for family in FAMILIES:

                forbidden = set()

                for seed in SEEDS:

                    rng = np.random.default_rng(
                        stable_seed(
                            "fixed-budget-v1",
                            subject,
                            condition,
                            family,
                            seed
                        )
                    )

                    candidate, best_error = (
                        sample_exact(
                            tokenizer,
                            units,
                            eligible,
                            fixed,
                            target,
                            family,
                            rng,
                            forbidden,
                        )
                    )

                    variant_id = (
                        f"{subject}-{condition}"
                        f"-{family}-{seed}"
                    )

                    repeated_selection = False

                    # Preserve the exact token budget even
                    # when five distinct selections cannot
                    # be constructed within the attempt cap.

                    if candidate is None:

                        candidate, best_error = sample_exact(
                            tokenizer,
                            units,
                            eligible,
                            fixed,
                            target,
                            family,
                            rng,
                            set(),
                        )

                    if candidate is not None:

                        repeated_selection = (
                            digest(candidate["text"])
                            in forbidden
                        )

                    if candidate is None:

                        failures.append({
                            "variant_id": variant_id,
                            "subject": subject,
                            "condition": condition,
                            "family": family,
                            "seed": seed,
                            "target_tokens": target,
                            "best_token_error": best_error,
                        })

                        continue

                    text = candidate["text"]
                    text_hash = digest(text)

                    kept = set(candidate["kept"])

                    assert fixed <= kept

                    assert kept <= fixed | eligible

                    assert tokenizer.count(text) == target

                    assert repeated_selection == (
                        text_hash in forbidden
                    )

                    forbidden.add(text_hash)

                    selected = kept - fixed

                    if family == "contiguous":

                        assert len(
                            contiguous_runs(selected)
                        ) == 1 or (
                            candidate["complete_component"]
                        )

                    if text_hash in existing:

                        reuse = existing[text_hash]

                        embedding_id = reuse["embedding_id"]

                        embedding_source = "factorial"

                    else:

                        embedding_id = (
                            f"fixed-budget-{text_hash}"
                        )

                        embedding_source = "new"

                        if text_hash not in registry:

                            path = TEXTS / (
                                f"{text_hash}.txt"
                            )

                            path.write_bytes(
                                text.encode("utf-8")
                            )

                            registry[text_hash] = {
                                "manuscript_id":
                                    embedding_id,
                                "title": variant_id,
                                "date": "2026-08-29",
                                "date_basis":
                                    "historical_source_intervention",
                                "date_precision": "day",
                                "status":
                                    "fulltext_candidate",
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
                                        "historical_latex_fixed_budget",
                                    "quality_flags": [],
                                },
                            }

                    variants.append({
                        "variant_id": variant_id,
                        "subject": subject,
                        "historical_matrix_row":
                            record["matrix_row"],
                        "historical_source_sha256":
                            record["historical_source_sha256"],
                        "condition": condition,
                        "family": family,
                        "seed": seed,
                        "embedding_id": embedding_id,
                        "embedding_source":
                            embedding_source,
                        "text_sha256": text_hash,
                        "target_tokens": target,
                        "source_tokens":
                            candidate["source_tokens"],
                        "token_error": 0,
                        "repeated_selection":
                            repeated_selection,
                        "matching_attempts":
                            candidate["attempts"],
                        "complete_component":
                            candidate["complete_component"],
                        "retained_spans":
                            deletion_spans(kept),
                        "sampled_spans":
                            deletion_spans(selected),
                        "fixed_spans":
                            deletion_spans(fixed),
                        "sampled_words": len(selected),
                        "sampled_span_count": len(
                            contiguous_runs(selected)
                        ),
                    })

        print(
            f"[{number:2d}/53] {subject:32s}"
            f" variants={len(variants):4d}"
            f" new={len(registry):4d}"
            f" failures={len(failures):3d}",
            flush=True,
        )

    expected = 53 * 3 * 2 * 5

    assert len(variants) + len(failures) == expected

    registry_path = OUT / "length-control-registry.jsonl"

    with registry_path.open(
        "w", encoding="utf-8"
    ) as f:

        for record in registry.values():

            f.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                ) + "\n"
            )

    manifest_path = OUT / "length-control-manifest.json"

    failure_path = OUT / "matching-failures.json"

    write(manifest_path, variants)
    write(failure_path, failures)

    counts = Counter(
        (
            r["condition"],
            r["family"],
            r["embedding_source"],
        )
        for r in variants
    )

    reused = sum(
        r["embedding_source"] == "factorial"
        for r in variants
    )

    new_logical = len(variants) - reused

    summary = {
        "experiment": "programme-fixed-budget-v1",
        "population": 53,
        "fixed_token_budget": FIXED_BUDGET,
        "logical_source_tokens": sum(
            r["source_tokens"] for r in variants
        ),
        "repeated_selections": sum(
            r["repeated_selection"] for r in variants
        ),
        "complete_component_selections": sum(
            r["complete_component"] for r in variants
        ),
        "expected_variants": expected,
        "constructed_variants": len(variants),
        "matching_failures": len(failures),
        "exact_matches": len(variants),
        "reused_logical_variants": reused,
        "new_logical_variants": new_logical,
        "new_unique_texts": len(registry),
        "deduplicated_new_variants":
            new_logical - len(registry),
        "embedding_calls": 0,
        "optimization_solves": 0,
        "maximum_matching_attempts": MAX_ATTEMPTS,
        "seeds": list(SEEDS),
        "counts": [
            {
                "condition": key[0],
                "family": key[1],
                "embedding_source": key[2],
                "variants": count,
            }
            for key, count in sorted(counts.items())
        ],
        "tokenizer_sha256": fingerprint,
        "registry_sha256": file_sha256(registry_path),
        "inputs": {
            str(p): file_sha256(p)
            for p in (
                SOURCE,
                ORIGINAL,
                feasibility_path,
                budget_path,
                factorial_path,
                Path(__file__),
                Path(__file__).with_name(
                    "freeze_programme_length_controls.py"
                ),
            )
        },
        "outputs": {
            str(p): file_sha256(p)
            for p in (
                registry_path,
                manifest_path,
                failure_path,
            )
        },
        "elapsed_seconds":
            time.monotonic() - started,
    }

    write(OUT / "construction-summary.json", summary)

    print("\n=== Construction summary ===")

    print(json.dumps(summary, indent=2))

    # Do not proceed to inference with an incomplete
    # population or silently relaxed matching criteria.

    assert not failures, (
        "Exact matching incomplete. "
        "Inspect matching-failures.json."
    )


if __name__ == "__main__":
    main()
