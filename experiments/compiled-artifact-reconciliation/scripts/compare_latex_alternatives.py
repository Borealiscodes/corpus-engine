import json
import re
import hashlib
import unicodedata
from pathlib import Path
from collections import Counter
from functools import lru_cache

ROOT = Path("experiments/compiled-artifact-reconciliation")

SOURCE = ROOT / "registry/latex-structure-v1.jsonl"
OUTPUT = ROOT / "registry/latex-concordance-v1.jsonl"
SUMMARY = ROOT / "reports/latex-concordance-v1-summary.json"

assert not OUTPUT.exists()
assert not SUMMARY.exists()

records = [
    json.loads(line)
    for line in SOURCE.read_text().splitlines()
    if line.strip()
]

assert len(records) == 1473


def sha256(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=32)
def tokenize(path, expected_hash):
    data = Path(path).read_bytes()

    assert sha256(data) == expected_hash, path

    text = data.decode("utf-8", errors="replace")
    text = unicodedata.normalize("NFKC", text)

    text = re.sub(r"(?<!\\)%[^\n]*", "", text)

    # Remove the preamble where a document body exists.
    parts = re.split(
        r"\\begin\s*\{document\}", text, maxsplit=1
    )

    if len(parts) == 2:
        text = parts[1]

    text = re.split(
        r"\\end\s*\{document\}", text, maxsplit=1
    )[0]

    # Remove common citation and cross-reference commands.
    text = re.sub(
        r"\\(?:cite\w*|label|ref|eqref|pageref)"
        r"\*?(?:\s*\[[^\]]*\])*\s*\{[^}]*\}",
        " ",
        text
    )

    # Remove command names while retaining their arguments.
    text = re.sub(r"\\[A-Za-z@]+\*?", " ", text)

    return tuple(re.findall(
        r"[^\W_]+",
        text.casefold(),
        flags=re.UNICODE
    ))


def shingles(tokens, n=5):
    return {
        tokens[i:i+n]
        for i in range(len(tokens)-n+1)
    }


def compare(a, b):
    ta = tokenize(a["path"], a["sha256"])
    tb = tokenize(b["path"], b["sha256"])

    sa = shingles(ta)
    sb = shingles(tb)

    shared = len(sa & sb)

    return {
        "selected_words": len(ta),
        "alternative_words": len(tb),
        "selected_shingles": len(sa),
        "alternative_shingles": len(sb),
        "shared_shingles": shared,
        "selected_containment":
            shared / len(sa) if sa else None,
        "alternative_containment":
            shared / len(sb) if sb else None,
        "jaccard":
            shared / len(sa | sb) if sa or sb else None,
        "word_ratio":
            len(tb) / len(ta) if ta else None,
    }


def classify(metrics):
    a = metrics["selected_containment"]
    b = metrics["alternative_containment"]
    ratio = metrics["word_ratio"]

    if a is None or b is None:
        return "insufficient_text"

    if a >= 0.90 and b >= 0.90:
        return "near_equivalent"

    if a >= 0.80 and ratio >= 1.15:
        return "probable_expansion"

    if b >= 0.80 and ratio <= 0.85:
        return "probable_contraction"

    if a >= 0.50 and b >= 0.50:
        return "substantial_revision"

    if max(a, b) >= 0.50:
        return "asymmetric_overlap"

    return "low_lexical_overlap"


output = []
counts = Counter()

for r in records:
    selected = r.get("selected")

    comparisons = []

    if selected:
        for alternative in r["candidates"]:
            if alternative["sha256"] == selected["sha256"]:
                continue

            metrics = compare(selected, alternative)
            relationship = classify(metrics)

            counts[relationship] += 1

            comparisons.append({
                "alternative": alternative,
                "metrics": metrics,
                "relationship": relationship,
                "revision_identity_verified": False,
            })

    output.append({
        "version": "latex-concordance-v1",
        "chronology_index": r["chronology_index"],
        "chronology_sha256": r["chronology_sha256"],
        "title": r["title"],
        "artifact_ids": r["artifact_ids"],
        "structural_disposition": r["disposition"],
        "selected": selected,
        "comparisons": comparisons,
        "selection_changed": False,
    })

assert len(output) == len(records)

with OUTPUT.open("x") as f:
    for r in output:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

summary = {
    "version": "latex-concordance-v1",
    "historical_entries": len(output),
    "input_sha256": sha256(SOURCE.read_bytes()),
    "output_sha256": sha256(OUTPUT.read_bytes()),
    "entries_with_alternatives": sum(
        bool(r["comparisons"]) for r in output
    ),
    "pairwise_comparisons": sum(counts.values()),
    "relationships": dict(counts),
    "selection_changes": 0,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

print("\nStructurally promising alternatives:\n")

for r in output:
    if r["structural_disposition"] not in (
        "closed_alternative_available",
        "substantially_larger_closed_alternative",
    ):
        continue

    print(f'\n{r["chronology_index"]}: {r["title"]}')

    for c in r["comparisons"]:
        a = c["alternative"]
        m = c["metrics"]

        if a["structure"] != "closed_document":
            continue

        print(
            f'  {a["bytes"]/1024:8.1f} KiB | '
            f'{c["relationship"]:24s} | '
            f'A in B: {m["selected_containment"] or 0:.3f} | '
            f'B in A: {m["alternative_containment"] or 0:.3f}'
        )

        print(f'    {a["master_path"]}')

