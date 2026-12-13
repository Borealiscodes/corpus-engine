#!/usr/bin/env python3

"""Absolute and normalized chronological attribution contraction."""

import math
from collections import Counter, defaultdict
from pathlib import Path

from analyze_programme_ablation_diversity import (
    BASE,
    CUTOFFS,
    read,
    write,
    sha256,
    classify,
)

SOURCE = (
    BASE / "results/programme-factorial-diversity-v1"
)

INITIAL, FINAL = CUTOFFS

KEYS = ("estimate", "lower", "upper")


def absolute(x):

    lo = x["lower"]
    hi = x["upper"]

    return {
        "estimate": abs(x["estimate"]),
        "lower": (
            0.0 if lo <= 0 <= hi
            else min(abs(lo), abs(hi))
        ),
        "upper": max(abs(lo), abs(hi)),
    }


def difference(a, b):

    result = {
        "estimate": a["estimate"] - b["estimate"],
        "lower": a["lower"] - b["upper"],
        "upper": a["upper"] - b["lower"],
    }

    result["classification"] = classify(result)

    return result


def ratio(a, b):

    if b["lower"] <= 0:

        return None

    endpoints = [
        x / y
        for x in (a["lower"], a["upper"])
        for y in (b["lower"], b["upper"])
    ]

    return {
        "estimate": a["estimate"] / b["estimate"],
        "lower": min(endpoints),
        "upper": max(endpoints),
    }


def logarithm(x):

    if x is None or x["lower"] <= 0:

        return None

    return {
        key: math.log(x[key])
        for key in KEYS
    }


def reduction(initial, final):

    r = ratio(final, initial)

    if r is None:

        return None

    return {
        "estimate": 1.0 - r["estimate"],
        "lower": 1.0 - r["upper"],
        "upper": 1.0 - r["lower"],
    }


def format_interval(x):

    if x is None:

        return "undefined"

    return (
        f"{x['estimate']:+.8f}"
        f" [{x['lower']:+.8f},"
        f"{x['upper']:+.8f}]"
    )


def main():

    summary_path = SOURCE / "summary.json"

    summary = read(summary_path)

    assert summary["optimization_solves"] == 90
    assert summary["uncertified_solves"] == 0
    assert summary["bound_violations"] == 0

    filenames = (
        "component-diversities.json",
        "conditional-diversity-effects.json",
        "chronological-factorial-interactions.json",
        "conditional-diversity-allocations.json",
    )

    data = {}

    for filename in filenames:

        path = SOURCE / filename

        assert sha256(path) == (
            summary["outputs"][str(path)]
        )

        data[filename] = read(path)

    components = data["component-diversities.json"]

    conditional = data[
        "conditional-diversity-effects.json"
    ]

    interactions = data[
        "chronological-factorial-interactions.json"
    ]

    allocations = data[
        "conditional-diversity-allocations.json"
    ]

    assert len(components) == 42
    assert len(conditional) == 54
    assert len(interactions) == 18
    assert len(allocations) == 54

    complete = {
        (r["representation"], r["scale"]): r
        for r in components
        if r["combination"] == "ITO"
    }

    assert len(complete) == 6

    allocation_lookup = {
        (
            r["representation"],
            r["scale"],
            r["components"],
            r["background"],
            r["context"],
        ): r
        for r in allocations
    }

    assert len(allocation_lookup) == 54

    records = []

    absolute_counts = defaultdict(Counter)
    relative_counts = defaultdict(Counter)
    allocation_counts = defaultdict(Counter)

    maximum_log_error = 0.0

    print("=== Chronological attribution widths ===")

    for r in interactions:

        name = r["representation"]
        scale = r["scale"]

        pair = r["components"]
        background = r["background"]

        label = pair + "|" + background

        programme = complete[name, scale]

        g0 = programme["contextual"][
            INITIAL
        ]["enrichment"]

        gf = programme["contextual"][
            FINAL
        ]["enrichment"]

        j0 = r["initial_interaction"]
        jf = r["final_interaction"]

        w0 = absolute(j0)
        wf = absolute(jf)

        dw = difference(wf, w0)

        n0 = ratio(w0, g0)
        nf = ratio(wf, gf)

        assert n0 is not None
        assert nf is not None

        dn = difference(nf, n0)

        absolute_counts[label][
            dw["classification"]
        ] += 1

        relative_counts[label][
            dn["classification"]
        ] += 1

        log_width = logarithm(
            ratio(wf, w0)
        )

        log_programme = logarithm(
            ratio(gf, g0)
        )

        log_relative = logarithm(
            ratio(nf, n0)
        )

        log_error = None

        if all(
            x is not None
            for x in (
                log_width,
                log_programme,
                log_relative,
            )
        ):

            log_error = abs(
                log_width["estimate"]
                - log_programme["estimate"]
                - log_relative["estimate"]
            )

            maximum_log_error = max(
                maximum_log_error,
                log_error,
            )

            assert log_error < 1e-12

        first = allocation_lookup[
            name, scale, pair, background, INITIAL
        ]

        final = allocation_lookup[
            name, scale, pair, background, FINAL
        ]

        allocation_changes = {}

        for component in pair:

            phi0 = first["allocations"][component]
            phif = final["allocations"][component]

            delta = difference(phif, phi0)

            relative_phi0 = ratio(phi0, g0)
            relative_phif = ratio(phif, gf)

            relative_delta = difference(
                relative_phif,
                relative_phi0,
            )

            allocation_changes[component] = {
                "initial": phi0,
                "final": phif,
                "change": delta,
                "normalized_initial": relative_phi0,
                "normalized_final": relative_phif,
                "normalized_change": relative_delta,
            }

            allocation_counts[
                label, component, "absolute"
            ][delta["classification"]] += 1

            allocation_counts[
                label, component, "normalized"
            ][relative_delta["classification"]] += 1

        record = {
            "representation": name,
            "scale": scale,
            "components": pair,
            "background": background,
            "initial_programme_enrichment": g0,
            "final_programme_enrichment": gf,
            "initial_width": w0,
            "final_width": wf,
            "absolute_width_change": dw,
            "absolute_width_reduction":
                reduction(w0, wf),
            "initial_normalized_width": n0,
            "final_normalized_width": nf,
            "normalized_width_change": dn,
            "normalized_width_reduction":
                reduction(n0, nf),
            "programme_enrichment_reduction":
                reduction(g0, gf),
            "log_width_ratio": log_width,
            "log_programme_ratio": log_programme,
            "log_normalized_width_ratio":
                log_relative,
            "log_decomposition_error": log_error,
            "allocation_changes":
                allocation_changes,
        }

        records.append(record)

        absolute_reduction = record[
            "absolute_width_reduction"
        ]

        relative_reduction = record[
            "normalized_width_reduction"
        ]

        print(
            f"{name:14s} {scale:.6f} {label}"
            f" absolute="
            f"{100*absolute_reduction['estimate']:+8.3f}%"
            f" normalized="
            f"{100*relative_reduction['estimate']:+8.3f}%"
            f" signs={dw['classification']}/"
            f"{dn['classification']}"
        )

        print(
            "    normalized change:",
            format_interval(dn),
        )

    assert len(records) == 18

    total_absolute = Counter()
    total_relative = Counter()

    for counts in absolute_counts.values():

        total_absolute.update(counts)

    for counts in relative_counts.values():

        total_relative.update(counts)

    assert total_absolute == Counter({
        "negative": 15,
        "positive": 3,
    })

    print("\n=== Absolute width classifications ===")

    for label, counts in sorted(
        absolute_counts.items()
    ):

        print(label, dict(counts))

    print("Total:", dict(total_absolute))

    print("\n=== Normalized width classifications ===")

    for label, counts in sorted(
        relative_counts.items()
    ):

        print(label, dict(counts))

    print("Total:", dict(total_relative))

    print("\n=== Allocation displacement ===")

    for key, counts in sorted(
        allocation_counts.items()
    ):

        print(*key, dict(counts))

    # Audit the ordering and chronological evolution
    # of theoretical compression.

    theory = {
        (
            r["representation"],
            r["scale"],
            r["initial_subset"],
        ): r
        for r in conditional
        if r["added_component"] == "T"
    }

    assert len(theory) == 18

    hierarchy_counts = Counter()
    compression_change_counts = defaultdict(Counter)

    theory_records = []

    print("\n=== Theoretical compression hierarchy ===")

    for name, scale in sorted(complete):

        for context in (
            "standalone", INITIAL, FINAL
        ):

            compression = {
                subset: absolute(
                    theory[
                        name, scale, subset
                    ]["effects"][context]
                )
                for subset in ("I", "O", "IO")
            }

            for subset in compression:

                assert theory[
                    name, scale, subset
                ]["effects"][context][
                    "classification"
                ] == "negative"

            i_o = difference(
                compression["I"],
                compression["O"],
            )

            i_io = difference(
                compression["I"],
                compression["IO"],
            )

            o_io = difference(
                compression["O"],
                compression["IO"],
            )

            largest = (
                i_o["classification"] == "positive"
                and i_io["classification"] == "positive"
            )

            if largest:

                ordering = {
                    "positive": "I>O>IO",
                    "negative": "I>IO>O",
                    "unresolved": "I>others",
                }[o_io["classification"]]

            else:

                ordering = "unresolved"

            hierarchy_counts[ordering] += 1

            theory_records.append({
                "representation": name,
                "scale": scale,
                "context": context,
                "compression": compression,
                "I_minus_O": i_o,
                "I_minus_IO": i_io,
                "O_minus_IO": o_io,
                "certified_ordering": ordering,
            })

            print(
                name,
                f"{scale:.6f}",
                context,
                ordering,
            )

        for subset in ("I", "O", "IO"):

            effects = theory[
                name, scale, subset
            ]["effects"]

            change = difference(
                absolute(effects[FINAL]),
                absolute(effects[INITIAL]),
            )

            compression_change_counts[subset][
                change["classification"]
            ] += 1

    print("\nHierarchy counts:", dict(hierarchy_counts))

    print("\n=== Chronological theoretical compression ===")

    for subset, counts in sorted(
        compression_change_counts.items()
    ):

        print("T|" + subset, dict(counts))

    result = {
        "experiment":
            "chronological-factorial-attribution-v1",
        "embedding_calls": 0,
        "optimization_solves": 0,
        "records": records,
        "absolute_width_classifications": {
            k: dict(v)
            for k, v in absolute_counts.items()
        },
        "normalized_width_classifications": {
            k: dict(v)
            for k, v in relative_counts.items()
        },
        "total_absolute_classifications":
            dict(total_absolute),
        "total_normalized_classifications":
            dict(total_relative),
        "allocation_displacement_classifications": [
            {
                "interaction": key[0],
                "component": key[1],
                "normalization": key[2],
                "counts": dict(counts),
            }
            for key, counts in sorted(
                allocation_counts.items()
            )
        ],
        "theoretical_hierarchy_records":
            theory_records,
        "theoretical_hierarchy_counts":
            dict(hierarchy_counts),
        "theoretical_compression_changes": {
            k: dict(v)
            for k, v in
            compression_change_counts.items()
        },
        "maximum_log_decomposition_error":
            maximum_log_error,
        "inputs": {
            str(p): sha256(p)
            for p in (
                summary_path,
                Path(__file__),
                *(SOURCE / f for f in filenames),
            )
        },
    }

    destination = (
        SOURCE / "chronological-attribution-audit.json"
    )

    write(destination, result)

    print("\n=== Final audit ===")

    print("Chronological records:", len(records))

    print(
        "Absolute width changes:",
        dict(total_absolute),
    )

    print(
        "Normalized width changes:",
        dict(total_relative),
    )

    print(
        "Maximum logarithmic decomposition error:",
        maximum_log_error,
    )

    print("Saved:", destination)


if __name__ == "__main__":
    main()
