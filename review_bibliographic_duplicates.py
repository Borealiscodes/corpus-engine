import json
import re
import unicodedata

from pathlib import Path
from itertools import combinations

ROOT = Path(__file__).resolve().parent
META = ROOT / "metadata"


def load(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


inventory = load(
    META / "classification-inventory-v3.jsonl"
)

groups = load(
    META / "bibliographic-duplicate-candidates-v1.jsonl"
)

records = {
    r["manuscript_id"]: r
    for r in inventory
}

# Include the known mathematical title extraction failure.

unidimary = [
    r for r in inventory
    if "unidimary numbers" in r["title"].casefold()
]

if len(unidimary) > 1:
    groups.append({
        "normalized_title": "unidimary numbers",
        "members": unidimary,
    })


def read_words(record):
    path = record.get("text_path")

    if not path:
        return []

    path = ROOT / path

    if not path.is_file():
        return []

    text = path.read_text(
        encoding="utf-8", errors="replace"
    )

    text = unicodedata.normalize("NFKC", text).casefold()

    text = re.sub(
        r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)",
        "",
        text
    )

    return re.findall(r"\w+", text)


def shingles(words, n=5):
    return {
        tuple(words[i:i+n])
        for i in range(len(words)-n+1)
    }


for group in groups:

    print("\n" + "=" * 72)
    print(group["normalized_title"])

    for a, b in combinations(group["members"], 2):

        a = records[a["manuscript_id"]]
        b = records[b["manuscript_id"]]

        wa, wb = read_words(a), read_words(b)
        sa, sb = shingles(wa), shingles(wb)

        common = len(sa & sb)
        union = len(sa | sb)

        print()

        for label, r, words in [
            ("A", a, wa),
            ("B", b, wb),
        ]:
            print(f"{label}: {r['manuscript_id'][:16]}")
            print(f"   Title: {r['canonical_title']}")
            print(f"   Representation: {r.get('representation')}")
            print(f"   Words: {len(words):,}")
            print(f"   Source: {r.get('source_type')}")
            print(f"   Text: {r.get('text_path')}")

        if not sa or not sb:
            print("Insufficient text for comparison")
            continue

        ha = a.get("text_sha256")
        hb = b.get("text_sha256")

        print(f"Exact text hash: {bool(ha and ha == hb)}")
        print(f"Containment A in B: {common / len(sa):.4f}")
        print(f"Containment B in A: {common / len(sb):.4f}")
        print(f"Jaccard similarity: {common / union:.4f}")
        print(
            f"Length ratio: "
            f"{min(len(wa), len(wb)) / max(len(wa), len(wb)):.4f}"
        )

print("\nUNMATCHED BIBLIOGRAPHIC RECORDS")

for r in inventory:
    if r.get("bibliographic_match_status") == "no_artifact_match":
        print(r["title"])
