#!/usr/bin/env python3

import hashlib
import json
import re
from pathlib import Path

BASE = Path("experiments/compiled-artifact-reconciliation")
SOURCE = BASE / "registry/latex-concordance-v1.jsonl"
OUTPUT = BASE / "registry/work-identity-candidates-v1.jsonl"
REPORT = BASE / "reports/work-identity-candidates-v1.txt"


def argument(text, command):
    pattern = (
        r"\\" + re.escape(command)
        + r"\*?\s*(?:\[[^\]]*\]\s*)?\{"
    )

    match = re.search(pattern, text)

    if not match:
        return None

    start = match.end()
    depth = 1

    for i in range(start, len(text)):
        if text[i] == "{" and text[i - 1] != "\\":
            depth += 1
        elif text[i] == "}" and text[i - 1] != "\\":
            depth -= 1

        if depth == 0:
            return text[start:i].strip()

    return None


def inspect(source):
    path = Path(source["path"])
    raw = path.read_bytes()

    actual_hash = hashlib.sha256(raw).hexdigest()

    if actual_hash != source["sha256"]:
        raise ValueError(f"Hash mismatch: {path}")

    text = raw.decode("utf-8")

    abstract = re.search(
        r"\\begin\{abstract\}(.*?)\\end\{abstract\}",
        text,
        re.S
    )

    body = text.split(r"\begin{document}", 1)[-1]
    body = body.split(r"\end{document}", 1)[0]

    return {
        "artifact_id": source["artifact_id"],
        "sha256": actual_hash,
        "master_path": source.get("master_path"),
        "title": argument(text, "title"),
        "subtitle": argument(text, "subtitle"),
        "declared_author": argument(text, "author"),
        "declared_date": argument(text, "date"),
        "abstract": (
            abstract.group(1).strip()
            if abstract else None
        ),
        "structure": source.get("structure"),
        "sections": source.get("sections"),
        "chapters": source.get("chapters"),
        "missing_dependencies": source.get(
            "missing_dependencies"
        ),
        "opening_excerpt": body[:1800].strip(),
        "closing_excerpt": body[-1200:].strip()
    }


results = []

for line in SOURCE.read_text().splitlines():
    record = json.loads(line)

    for comparison in record["comparisons"]:
        if comparison["relationship"] != "low_lexical_overlap":
            continue

        selected = inspect(record["selected"])
        alternative = inspect(comparison["alternative"])

        metrics = comparison["metrics"]

        identity = hashlib.sha256(
            (
                selected["sha256"]
                + ":"
                + alternative["sha256"]
            ).encode()
        ).hexdigest()

        results.append({
            "version": "work-identity-candidates-v1",
            "candidate_id": identity,
            "chronology_index": record["chronology_index"],
            "catalogue_title": record["title"],
            "selected": selected,
            "alternative": alternative,
            "metrics": metrics,
            "both_closed": (
                selected["structure"] == "closed_document"
                and alternative["structure"] == "closed_document"
            ),
            "decision": "pending_manual_adjudication",
            "work_identity_verified": False,
            "chronology_modified": False
        })


results.sort(
    key=lambda r: (
        not r["both_closed"],
        r["metrics"]["jaccard"]
    )
)

with OUTPUT.open("w") as f:
    for r in results:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")


with REPORT.open("w") as f:
    for i, r in enumerate(results, 1):
        f.write("\n" + "=" * 76 + "\n")
        f.write(
            f"CANDIDATE {i:03d} | "
            f"CHRONOLOGY {r['chronology_index']}\n"
        )
        f.write("=" * 76 + "\n")

        f.write(f"Catalogue title: {r['catalogue_title']}\n")
        f.write(f"Candidate ID: {r['candidate_id']}\n")
        f.write(
            f"Jaccard: {r['metrics']['jaccard']:.2%}\n"
        )

        for role in ("selected", "alternative"):
            s = r[role]

            f.write("\n" + role.upper() + "\n")
            f.write("-" * 60 + "\n")

            for key in (
                "master_path",
                "title",
                "subtitle",
                "declared_author",
                "declared_date",
                "structure",
                "sections",
                "chapters"
            ):
                f.write(f"{key}: {s.get(key)}\n")

            f.write("\nABSTRACT\n")
            f.write(
                (s["abstract"] or "[No explicit abstract]")
                + "\n"
            )

            f.write("\nOPENING\n")
            f.write(s["opening_excerpt"] + "\n")

            f.write("\nCLOSING\n")
            f.write(s["closing_excerpt"] + "\n")


print("Candidate comparisons:", len(results))

print(
    "Affected chronology records:",
    len({r["chronology_index"] for r in results})
)

print(
    "Pairs of closed documents:",
    sum(r["both_closed"] for r in results)
)

print("Registry:", OUTPUT)
print("Report:", REPORT)
print("Historical chronology modified: False")
print("Paid inference requests: 0")
