#!/usr/bin/env python3

import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.stats import spearmanr

X = np.array([
    [1.0, 0.0],
    [0.8, 0.6],
    [0.0, 1.0],
])

Y = np.array([
    [1.0, 0.0],
    [-1.0, 0.0],
    [0.6, 0.8],
])

Y_permuted = Y[[0, 2, 1]]

assert np.allclose(np.linalg.norm(X, axis=1), 1)
assert np.allclose(np.linalg.norm(Y, axis=1), 1)


def dissimilarity(x):
    d = 1 - np.clip(x @ x.T, -1, 1)
    np.fill_diagonal(d, 0)
    return d


def upper(d):
    return d[np.triu_indices(len(d), k=1)]


def diversity(d, h):
    z = np.exp(-d / h)
    n = len(d)

    result = minimize(
        lambda p: float(p @ z @ p),
        np.full(n, 1 / n),
        jac=lambda p: 2 * z @ p,
        method="SLSQP",
        bounds=[(0, 1)] * n,
        constraints=[{
            "type": "eq",
            "fun": lambda p: p.sum() - 1,
            "jac": lambda p: np.ones(n),
        }],
        options={
            "ftol": 1e-14,
            "maxiter": 1000,
        },
    )

    assert result.success, result.message

    p = np.maximum(result.x, 0)
    p /= p.sum()

    energy = float(p @ z @ p)
    gap = max(0.0, 2 * (energy - np.min(z @ p)))
    lower_energy = min(
        energy,
        max(1 / n, energy - gap),
    )

    return {
        "estimate": 1 / energy,
        "lower": 1 / energy,
        "upper": 1 / lower_energy,
        "fw_gap": float(gap),
    }


dx = dissimilarity(X)
dy = dissimilarity(Y)
dyp = dissimilarity(Y_permuted)

assert np.all(upper(dyp) > upper(dx))

rho = float(spearmanr(upper(dx), upper(dy)).statistic)

assert np.isclose(rho, -1)

print("Reference dissimilarities:", upper(dx))
print("Transformed dissimilarities:", upper(dy))
print("Permuted dissimilarities:", upper(dyp))
print("Relational rank correspondence:", rho)
print("Reference dispersion:", upper(dx).mean())
print("Transformed dispersion:", upper(dy).mean())

records = []

print()
print(
    f"{'Bandwidth':>12}"
    f"{'D(X)':>16}"
    f"{'D(Y)':>16}"
    f"{'Difference':>16}  Status"
)

for h in np.logspace(-2, 3, 26):
    a = diversity(dx, h)
    b = diversity(dy, h)

    lower_difference = b["lower"] - a["upper"]
    upper_difference = b["upper"] - a["lower"]

    if lower_difference > 0:
        status = "positive"
    elif upper_difference < 0:
        status = "negative"
    else:
        status = "unresolved"

    records.append({
        "bandwidth": float(h),
        "reference_diversity": a,
        "transformed_diversity": b,
        "difference_lower": lower_difference,
        "difference_upper": upper_difference,
        "status": status,
    })

    print(
        f"{h:12.5g}"
        f"{a['estimate']:16.9f}"
        f"{b['estimate']:16.9f}"
        f"{b['estimate']-a['estimate']:16.9f}"
        f"  {status}"
    )

report = {
    "reference_dissimilarities": upper(dx).tolist(),
    "transformed_dissimilarities": upper(dy).tolist(),
    "permuted_dissimilarities": upper(dyp).tolist(),
    "rank_correspondence": rho,
    "reference_dispersion": float(upper(dx).mean()),
    "transformed_dispersion": float(upper(dy).mean()),
    "records": records,
    "negative_contrasts": sum(
        r["status"] == "negative" for r in records
    ),
    "unresolved_contrasts": sum(
        r["status"] == "unresolved" for r in records
    ),
}

destination = Path(__file__).resolve().parent / (
    "spherical-counterexample.json"
)

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

assert report["negative_contrasts"] == 0

print()
print("Output:", destination)
