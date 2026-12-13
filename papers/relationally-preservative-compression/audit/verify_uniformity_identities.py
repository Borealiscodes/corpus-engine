#!/usr/bin/env python3

import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

rng = np.random.default_rng(20261213)

records = []


def evaluate(x, h):
    n = len(x)
    u = np.full(n, 1 / n)

    d = 1 - np.clip(x @ x.T, -1, 1)
    np.fill_diagonal(d, 0)

    squared_distance = np.sum(
        (x[:, None, :] - x[None, :, :])**2,
        axis=-1,
    )

    z = np.exp(-d / h)

    uniformity = np.log(
        np.exp(-squared_distance / (2 * h)).mean()
    )

    e_uniform = float(u @ z @ u)

    result = minimize(
        lambda p: float(p @ z @ p),
        u,
        jac=lambda p: 2 * z @ p,
        method="SLSQP",
        bounds=[(0, 1)] * n,
        constraints=[{
            "type": "eq",
            "fun": lambda p: p.sum() - 1,
            "jac": lambda p: np.ones(n),
        }],
        options={
            "ftol": 1e-13,
            "maxiter": 2000,
        },
    )

    assert result.success, result.message

    p = np.maximum(result.x, 0)
    p /= p.sum()

    e_opt = float(p @ z @ p)

    # Uniform weights remain an admissible candidate.
    e_opt = min(e_opt, e_uniform)

    gamma = float(np.log(e_uniform / e_opt))

    residuals = {
        "distance_identity": float(
            np.max(np.abs(squared_distance - 2 * d))
        ),
        "uniformity_identity": float(
            abs(uniformity - np.log(e_uniform))
        ),
        "log_diversity_decomposition": float(
            abs(-np.log(e_opt) - (-uniformity + gamma))
        ),
    }

    assert gamma >= -1e-12
    assert 1 / e_opt >= np.exp(-uniformity) - 1e-12

    assert max(residuals.values()) < 1e-10

    return {
        "bandwidth": h,
        "population": n,
        "uniform_energy": e_uniform,
        "optimized_energy_estimate": e_opt,
        "gamma_estimate": gamma,
        "row_sum_range": float(np.ptp(z.sum(axis=1))),
        "residuals": residuals,
    }


# Generic asymmetric populations.

for n in (3, 5, 10, 20):
    for dimension in (2, 5, 10):
        x = rng.normal(size=(n, dimension))
        x /= np.linalg.norm(x, axis=1, keepdims=True)

        for h in (0.01, 0.1, 0.316227766, 1.0, 10.0):
            record = evaluate(x, h)
            record["family"] = "random-normalized"
            record["dimension"] = dimension
            records.append(record)


# Regular polygons have constant kernel row sums.

for n in (3, 4, 5, 8, 12, 20):
    theta = 2 * np.pi * np.arange(n) / n

    x = np.column_stack([
        np.cos(theta),
        np.sin(theta),
    ])

    for h in (0.01, 0.1, 0.316227766, 1.0, 10.0):
        record = evaluate(x, h)
        record["family"] = "regular-polygon"

        assert record["row_sum_range"] < 1e-10
        assert abs(record["gamma_estimate"]) < 1e-9

        records.append(record)


report = {
    "seed": 20261213,
    "evaluations": len(records),
    "generic_evaluations": 60,
    "constant_row_sum_evaluations": 30,
    "maximum_residuals": {
        key: max(r["residuals"][key] for r in records)
        for key in records[0]["residuals"]
    },
    "maximum_regular_polygon_gamma": max(
        abs(r["gamma_estimate"])
        for r in records
        if r["family"] == "regular-polygon"
    ),
    "records": records,
    "limitations": [
        "Synthetic mathematical regression tests.",
        "Not additional corpus experiments.",
        "Floating-point SLSQP optimization.",
        "No formal interval certification of these solves.",
        "The decomposition is established analytically.",
    ],
}

destination = (
    Path(__file__).resolve().parent
    / "uniformity-identity-verification.json"
)

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

for key, value in report.items():
    if key not in ("records", "limitations"):
        print(key, ":", value)

print("Output:", destination)
