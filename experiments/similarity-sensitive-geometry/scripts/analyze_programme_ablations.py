#!/usr/bin/env python3

"""Analyze controlled programme ablations in frozen geometry."""

import hashlib
import json
import time

from collections import Counter
from pathlib import Path

import numpy as np

from scipy.stats import spearmanr

BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/programme-ablations-v1"

GEOMETRY = BASE / "results/preceding-geometry-v1"

OUT = BASE / "results/programme-ablation-geometry-v1"

OUT.mkdir(parents=True, exist_ok=True)

NAMES = (
    "R1-original",
    "R2-centred",
    "R3-pca200",
)

CONDITIONS = (
    "S1",
    "S2",
    "S3",
    "S5",
    "T1",
)

FAMILIES = (
    "contiguous",
    "distributed",
)

SEEDS = (42, 137, 271, 577, 997)

EXPECTED = {
    "S1": 60,
    "S2": 60,
    "S3": 60,
    "S5": 56,
    "T1": 53,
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


def sha256(path):

    h = hashlib.sha256()

    with path.open("rb") as f:

        for block in iter(
            lambda: f.read(1024 * 1024),
            b""
        ):

            h.update(block)

    return h.hexdigest()


def normalize(x):

    x = np.asarray(
        x, dtype=np.float64
    )

    norms = np.linalg.norm(
        x, axis=1, keepdims=True
    )

    assert np.isfinite(norms).all()
    assert norms.min() > 1e-12

    return x / norms


def stats(x):

    x = np.asarray(
        x, dtype=np.float64
    )

    assert np.isfinite(x).all()

    return {
        "minimum": float(x.min()),
        "q05": float(np.quantile(x, 0.05)),
        "q25": float(np.quantile(x, 0.25)),
        "median": float(np.median(x)),
        "mean": float(x.mean()),
        "q75": float(np.quantile(x, 0.75)),
        "q95": float(np.quantile(x, 0.95)),
        "maximum": float(x.max()),
        "std": float(x.std()),
    }


def cosine_displacement(a, b):

    assert a.shape == b.shape

    return 1.0 - np.clip(
        np.sum(a * b, axis=1),
        -1.0,
        1.0
    )


def geometry(x):

    n = len(x)

    assert n > 1

    cosine = np.clip(
        x @ x.T,
        -1.0,
        1.0
    )

    distance = 1.0 - cosine

    np.fill_diagonal(distance, 0.0)

    triangle = np.triu_indices(n, k=1)

    pairwise = distance[triangle]

    nearest_matrix = distance.copy()

    np.fill_diagonal(
        nearest_matrix, np.inf
    )

    nearest = nearest_matrix.min(axis=1)

    centroid = x.mean(axis=0)

    concentration = float(
        centroid @ centroid
    )

    predicted_mean = (
        n / (n - 1)
        * (1.0 - concentration)
    )

    assert abs(
        predicted_mean - pairwise.mean()
    ) < 1e-10

    return {
        "population": n,
        "pairwise": pairwise,
        "nearest": nearest,
        "centroid": centroid,
        "pairwise_mean": float(pairwise.mean()),
        "pairwise_std": float(pairwise.std()),
        "nearest_mean": float(nearest.mean()),
        "nearest_median": float(np.median(nearest)),
        "centroid_concentration": concentration,
    }


def rank_correlation(a, b):

    if np.ptp(a) == 0 or np.ptp(b) == 0:
        return None

    value = float(
        spearmanr(a, b).statistic
    )

    return value if np.isfinite(value) else None


def compare(baseline, variant):

    assert baseline.shape == variant.shape

    g0 = geometry(baseline)
    g1 = geometry(variant)

    individual = cosine_displacement(
        baseline, variant
    )

    displacement = variant - baseline

    translation = displacement.mean(axis=0)

    total = float(
        np.mean(
            np.sum(displacement ** 2, axis=1)
        )
    )

    collective = float(
        translation @ translation
    )

    residual = float(
        np.mean(
            np.sum(
                (displacement - translation) ** 2,
                axis=1
            )
        )
    )

    assert abs(
        total - collective - residual
    ) < 1e-10

    assert abs(
        total - 2.0 * individual.mean()
    ) < 1e-10

    fraction = (
        collective / total
        if total > 1e-15
        else None
    )

    if fraction is not None:

        assert -1e-12 <= fraction <= 1.0 + 1e-12

        fraction = float(
            np.clip(fraction, 0.0, 1.0)
        )

    return {
        "population": len(baseline),

        "individual_displacement": stats(individual),

        "mean_displacement": float(
            individual.mean()
        ),

        "baseline_pairwise_mean":
            g0["pairwise_mean"],

        "variant_pairwise_mean":
            g1["pairwise_mean"],

        "pairwise_mean_change": (
            g1["pairwise_mean"]
            - g0["pairwise_mean"]
        ),

        "pairwise_std_change": (
            g1["pairwise_std"]
            - g0["pairwise_std"]
        ),

        "nearest_mean_change": (
            g1["nearest_mean"]
            - g0["nearest_mean"]
        ),

        "nearest_median_change": (
            g1["nearest_median"]
            - g0["nearest_median"]
        ),

        "pairwise_rank_correlation":
            rank_correlation(
                g0["pairwise"],
                g1["pairwise"]
            ),

        "pairwise_mean_absolute_change": float(
            np.mean(
                np.abs(
                    g1["pairwise"]
                    - g0["pairwise"]
                )
            )
        ),

        "centroid_concentration_change": (
            g1["centroid_concentration"]
            - g0["centroid_concentration"]
        ),

        "centroid_displacement": float(
            np.sqrt(collective)
        ),

        "total_squared_displacement": total,

        "collective_squared_displacement":
            collective,

        "residual_squared_displacement":
            residual,

        "collective_translation_fraction":
            fraction,

    }, individual


METRICS = (
    "mean_displacement",
    "pairwise_mean_change",
    "pairwise_std_change",
    "nearest_mean_change",
    "nearest_median_change",
    "pairwise_rank_correlation",
    "pairwise_mean_absolute_change",
    "centroid_concentration_change",
    "centroid_displacement",
    "total_squared_displacement",
    "collective_squared_displacement",
    "residual_squared_displacement",
    "collective_translation_fraction",
)


def contrast(target, controls):

    result = {}

    for key in METRICS:

        a = target[key]

        values = [
            c[key] for c in controls
        ]

        if a is None or any(
            v is None for v in values
        ):

            result[key] = None
            continue

        values = np.asarray(
            values, dtype=np.float64
        )

        result[key] = {
            "target": a,
            "control_mean": float(values.mean()),
            "control_std": float(values.std()),
            "control_minimum": float(values.min()),
            "control_maximum": float(values.max()),
            "excess": float(a - values.mean()),
            "target_above_all_controls": bool(
                a > values.max()
            ),
            "target_below_all_controls": bool(
                a < values.min()
            ),
        }

    return result


def main():

    started = time.monotonic()

    construction = read(
        SOURCE / "construction-summary.json"
    )

    manifest_path = (
        SOURCE / "variant-manifest.json"
    )

    variants = read(manifest_path)

    assert len(variants) == 3239
    assert construction["matching_failures"] == 0

    assert sha256(
        SOURCE / "ablation-registry.jsonl"
    ) == construction["registry_sha256"]

    runs = sorted(
        (SOURCE / "embeddings"
         / "programme-ablations-fulltext-v1")
        .glob("*/full/audit.json")
    )

    assert len(runs) == 1, runs

    audit_path = runs[0]
    run = audit_path.parent

    audit = read(audit_path)

    index_path = run / "manuscript-index.json"
    matrix_path = run / "manuscript-embeddings.npz"

    assert sha256(index_path) == audit["index_sha256"]
    assert sha256(matrix_path) == audit["matrix_sha256"]

    run_manifest = read(
        run.parent / "run-manifest.json"
    )

    assert run_manifest["registry_sha256"] == (
        construction["registry_sha256"]
    )

    index = read(index_path)

    by_id = {
        r["manuscript_id"]: r
        for r in index
    }

    assert len(by_id) == (
        construction["unique_texts"]
    )

    with np.load(
        matrix_path, allow_pickle=False
    ) as d:

        raw = normalize(
            d["normalized_mean"]
        )

    assert raw.shape == (len(index), 768)

    for v in variants:

        entry = by_id[v["embedding_id"]]

        assert entry["text_sha256"] == (
            v["text_sha256"]
        )

        assert entry["source_tokens"] == (
            v["source_tokens"]
        )

    preprocessing_path = (
        GEOMETRY / "preprocessing.npz"
    )

    geometry_summary = read(
        GEOMETRY / "summary.json"
    )

    assert sha256(preprocessing_path) == (
        geometry_summary["preprocessing_sha256"]
    )

    with np.load(
        preprocessing_path,
        allow_pickle=False
    ) as d:

        mean = d["global_mean"]
        components = d["pca_components"]
        training_rows = d["training_matrix_rows"]

    assert len(training_rows) == 863
    assert mean.shape == (768,)
    assert components.shape == (200, 768)

    centred = raw - mean

    representations = {
        "R1-original": raw,
        "R2-centred": normalize(centred),
        "R3-pca200": normalize(
            centred @ components.T
        ),
    }

    lookup = {
        (
            v["subject"],
            v["condition"],
            v["family"],
            v["seed"]
        ): v
        for v in variants
    }

    assert len(lookup) == len(variants)

    subjects = sorted({
        v["subject"]
        for v in variants
    })

    assert len(subjects) == 60

    def get_variant(subject, condition, family, seed):

        return lookup[
            (subject, condition, family, seed)
        ]

    def select(x, members, condition, family, seed):

        rows = [
            by_id[
                get_variant(
                    subject,
                    condition,
                    family,
                    seed
                )["embedding_id"]
            ]["matrix_row"]
            for subject in members
        ]

        return x[rows]

    results = []
    individual_records = []
    control_comparisons = []
    medium_records = []
    medium_summary = []
    geometry_inputs = {}

    for name, x in representations.items():

        print(f"\n=== {name} ===")

        baseline_all = select(
            x, subjects,
            "S0", "baseline", 0
        )

        historical_path = (
            GEOMETRY / name / "geometry.npz"
        )

        expected_hash = (
            geometry_summary["representations"]
            [name]["geometry_sha256"]
        )

        assert sha256(historical_path) == expected_hash

        geometry_inputs[str(historical_path)] = (
            expected_hash
        )

        with np.load(
            historical_path,
            allow_pickle=False
        ) as d:

            historical_rows = d["matrix_rows"]
            historical_vectors = d["vectors"]

        positions = {
            int(row): i
            for i, row in enumerate(historical_rows)
        }

        historical_all = normalize(
            historical_vectors[[
                positions[
                    get_variant(
                        subject,
                        "S0", "baseline", 0
                    )["historical_matrix_row"]
                ]
                for subject in subjects
            ]]
        )

        medium_metrics, medium = compare(
            historical_all,
            baseline_all
        )

        medium_summary.append({
            "representation": name,
            **medium_metrics
        })

        medium_by_subject = dict(
            zip(subjects, medium)
        )

        for subject, distance in zip(
            subjects, medium
        ):

            medium_records.append({
                "representation": name,
                "subject": subject,
                "extraction_medium_displacement":
                    float(distance)
            })

        print(
            "Extraction-medium displacement:",
            f"{medium.mean():.9f}"
        )

        for condition in CONDITIONS:

            members = [
                subject
                for subject in subjects
                if (
                    subject,
                    condition,
                    "targeted",
                    0
                ) in lookup
            ]

            assert len(members) == EXPECTED[condition]

            baseline = select(
                x, members,
                "S0", "baseline", 0
            )

            targeted = select(
                x, members,
                condition, "targeted", 0
            )

            target_metrics, target_distances = compare(
                baseline,
                targeted
            )

            result = {
                "representation": name,
                "condition": condition,
                "population": len(members),
                "subjects": members,
                "targeted": target_metrics,
                "controls": {},
                "contrasts": {},
            }

            for family in FAMILIES:

                controls = []
                distances = []

                for seed in SEEDS:

                    control = select(
                        x, members,
                        condition, family, seed
                    )

                    metrics, individual = compare(
                        baseline,
                        control
                    )

                    controls.append({
                        "seed": seed,
                        **metrics
                    })

                    distances.append(individual)

                    for i, subject in enumerate(members):

                        control_comparisons.append({
                            "representation": name,
                            "condition": condition,
                            "family": family,
                            "seed": seed,
                            "subject": subject,
                            "target_displacement": float(
                                target_distances[i]
                            ),
                            "control_displacement": float(
                                individual[i]
                            ),
                            "excess_displacement": float(
                                target_distances[i]
                                - individual[i]
                            )
                        })

                distances = np.stack(distances)

                control_mean = distances.mean(axis=0)

                excess = (
                    target_distances - control_mean
                )

                result["controls"][family] = controls

                result["contrasts"][family] = contrast(
                    target_metrics,
                    controls
                )

                result["contrasts"][family][
                    "individual_excess_distribution"
                ] = stats(excess)

                result["contrasts"][family][
                    "positive_individual_excess"
                ] = int((excess > 0).sum())

                result["contrasts"][family][
                    "negative_individual_excess"
                ] = int((excess < 0).sum())

                for i, subject in enumerate(members):

                    variant = get_variant(
                        subject,
                        condition,
                        "targeted",
                        0
                    )

                    individual_records.append({
                        "representation": name,
                        "condition": condition,
                        "family": family,
                        "subject": subject,
                        "baseline_tokens":
                            variant["baseline_tokens"],
                        "removed_tokens":
                            variant["removed_tokens"],
                        "removed_token_fraction": (
                            variant["removed_tokens"]
                            / variant["baseline_tokens"]
                        ),
                        "extraction_medium_displacement":
                            float(medium_by_subject[subject]),
                        "target_displacement":
                            float(target_distances[i]),
                        "control_mean_displacement":
                            float(control_mean[i]),
                        "control_displacements":
                            distances[:, i].tolist(),
                        "excess_displacement":
                            float(excess[i]),
                    })

                c = result["contrasts"][family]

                print(
                    f"{condition:3s}"
                    f" {family:12s}"
                    f" n={len(members):2d}"
                    f" target={target_metrics['mean_displacement']:.8f}"
                    f" excess={c['mean_displacement']['excess']:+.8f}"
                    f" dispersion={c['pairwise_mean_change']['excess']:+.8f}"
                    f" kappa={target_metrics['collective_translation_fraction']:.6f}"
                )

            results.append(result)

    assert len(results) == 15
    assert len(individual_records) == 1734
    assert len(control_comparisons) == 8670
    assert len(medium_records) == 180

    write(
        OUT / "geometric-comparisons.json",
        results
    )

    write(
        OUT / "individual-comparisons.json",
        individual_records
    )

    write(
        OUT / "control-realization-comparisons.json",
        control_comparisons
    )

    write(
        OUT / "extraction-medium-comparisons.json",
        medium_records
    )

    write(
        OUT / "extraction-medium-summary.json",
        medium_summary
    )

    np.savez_compressed(
        OUT / "transformed-ablation-vectors.npz",
        **representations
    )

    summary = {
        "experiment": "programme-ablation-geometry-v1",
        "embedding_calls": 0,
        "optimization_solves": 0,
        "representations": list(NAMES),
        "conditions": list(CONDITIONS),
        "targeted_configurations": len(results),
        "control_configurations": 150,
        "individual_comparisons": len(
            individual_records
        ),
        "control_realization_comparisons": len(
            control_comparisons
        ),
        "extraction_medium_comparisons": len(
            medium_records
        ),
        "preprocessing_refitted": False,
        "training_population": len(training_rows),
        "inputs": {
            str(manifest_path): sha256(manifest_path),
            str(index_path): sha256(index_path),
            str(matrix_path): sha256(matrix_path),
            str(preprocessing_path): sha256(
                preprocessing_path
            ),
            str(Path(__file__)): sha256(
                Path(__file__)
            ),
            **geometry_inputs,
        },
        "outputs": {
            str(path): sha256(path)
            for path in sorted(OUT.iterdir())
            if path.is_file()
            and path.name != "summary.json"
        },
        "elapsed_seconds": (
            time.monotonic() - started
        )
    }

    write(
        OUT / "summary.json",
        summary
    )

    print("\n=== Analysis summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
