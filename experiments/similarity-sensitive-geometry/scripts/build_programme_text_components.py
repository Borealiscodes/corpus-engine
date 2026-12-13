#!/usr/bin/env python3

"""Construct a corrected, section-resolved historical text corpus."""

import hashlib
import json
import re
import unicodedata

from collections import Counter, defaultdict
from pathlib import Path

from pylatexenc.latex2text import LatexNodes2Text
from pylatexenc.latexwalker import (
    LatexWalker,
    LatexMacroNode,
    LatexEnvironmentNode,
)

BASE = Path("experiments/similarity-sensitive-geometry")

SOURCE = BASE / "results/programme-structure-v1"
OUT = BASE / "results/programme-text-components-v1"

OUT.mkdir(parents=True, exist_ok=True)

INVENTORY = SOURCE / "manuscript-structure.json"

CONVERTER = LatexNodes2Text()

RECURRENT_HEADINGS = {
    "introduction": "introduction",
    "the entropic gravity framing": "theoretical_framing",
    "objections": "objections",
    "conclusion": "conclusion",
}

WORD_PATTERN = re.compile(
    r"\b[^\W\d_]+(?:[-'][^\W\d_]+)*\b",
    re.UNICODE
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def digest(text):
    return sha256(text.encode("utf-8"))


def normalize(text):
    text = unicodedata.normalize("NFC", text)
    return " ".join(text.split())


def words(text):
    return WORD_PATTERN.findall(text.casefold())


def write(path, data):
    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        ) + "\n"
    )


def plain(source):

    source = re.sub(
        r"\\maketitle\b",
        "",
        source
    )

    return normalize(
        CONVERTER.latex_to_text(source)
    )


def component(kind, text, **metadata):

    text = normalize(text)

    return {
        "kind": kind,
        "text": text,
        "words": len(words(text)),
        "characters": len(text),
        "sha256": digest(text),
        **metadata
    }


def extract(record):

    path = Path(record["historical_source_path"])
    raw = path.read_bytes()

    assert sha256(raw) == (
        record["historical_source_sha256"]
    )

    source = raw.decode("utf-8")

    nodes, _, _ = LatexWalker(
        source
    ).get_latex_nodes()

    documents = [
        n for n in nodes
        if isinstance(n, LatexEnvironmentNode)
        and n.environmentname == "document"
    ]

    assert len(documents) == 1

    document = documents[0]

    body_start = source.index(
        r"\begin{document}",
        document.pos
    ) + len(r"\begin{document}")

    body_end = source.rfind(
        r"\end{document}",
        document.pos,
        document.pos + document.len
    )

    assert body_end > body_start

    headings = record["headings"]

    assert headings

    components = [
        component(
            "title",
            record["title"]
        )
    ]

    abstracts = [
        n for n in document.nodelist
        if isinstance(n, LatexEnvironmentNode)
        and n.environmentname == "abstract"
    ]

    assert len(abstracts) == 1

    abstract = abstracts[0]

    abstract_start = abstract.pos
    abstract_end = abstract.pos + abstract.len

    first_heading = headings[0]["source_start"]

    assert (
        body_start
        <= abstract_start
        < abstract_end
        <= first_heading
    )

    before = plain(
        source[body_start:abstract_start]
    )

    if before:

        components.append(
            component(
                "front_matter",
                before,
                source_start=body_start,
                source_end=abstract_start
            )
        )

    abstract_text = normalize(
        CONVERTER.nodelist_to_text(
            abstract.nodelist
        )
    )

    components.append(
        component(
            "abstract",
            abstract_text,
            source_start=abstract_start,
            source_end=abstract_end
        )
    )

    after = plain(
        source[abstract_end:first_heading]
    )

    if after:

        components.append(
            component(
                "front_matter",
                after,
                source_start=abstract_end,
                source_end=first_heading
            )
        )

    for i, heading in enumerate(headings):

        start = heading["source_end"]

        end = (
            headings[i+1]["source_start"]
            if i+1 < len(headings)
            else body_end
        )

        assert start <= end <= body_end

        key = heading["normalized_heading"]

        category = RECURRENT_HEADINGS.get(
            key,
            "individual_investigation"
        )

        components.append(
            component(
                "heading",
                heading["heading"],
                section_category=category,
                section_index=i,
                source_start=heading["source_start"],
                source_end=start
            )
        )

        components.append(
            component(
                "section_body",
                plain(source[start:end]),
                section_category=category,
                section_index=i,
                source_start=start,
                source_end=end
            )
        )

    fulltext = "\n\n".join(
        c["text"]
        for c in components
        if c["text"]
    )

    # Fail explicitly if synthetic metadata survives.

    lowered = fulltext.casefold()

    assert "no title given" not in lowered
    assert "no author given" not in lowered

    # Independently convert the complete document body,
    # excluding the title-generation macro.

    independent_body = plain(
        source[body_start:body_end]
    )

    reconstructed_body = " ".join(
        c["text"]
        for c in components
        if c["kind"] != "title"
    )

    # Record differences rather than assuming equivalence.

    a = words(independent_body)
    b = words(reconstructed_body)

    ca = Counter(a)
    cb = Counter(b)

    intersection = sum(
        (ca & cb).values()
    )

    union = sum(
        (ca | cb).values()
    )

    return {
        "subject": record["subject"],
        "matrix_row": record["matrix_row"],
        "manuscript_id": record["manuscript_id"],
        "historical_source_sha256":
            record["historical_source_sha256"],
        "historical_pdf_artifact_id":
            record["historical_pdf_artifact_id"],
        "components": components,
        "fulltext": fulltext,
        "fulltext_sha256": digest(fulltext),
        "fulltext_words": len(words(fulltext)),
        "extraction_audit": {
            "independent_body_words": len(a),
            "component_body_words": len(b),
            "word_multiset_jaccard": (
                intersection / union
                if union else 1.0
            ),
            "independent_only_words": dict(ca-cb),
            "component_only_words": dict(cb-ca),
        }
    }


inventory = json.loads(
    INVENTORY.read_text()
)

records = [
    extract(r) for r in inventory
]

assert len(records) == 60

category_words = defaultdict(int)
category_documents = Counter()
category_components = Counter()

for r in records:

    seen = set()

    for c in r["components"]:

        category = c["kind"]

        if category in ("heading", "section_body"):

            category += ":" + c["section_category"]

        category_words[category] += c["words"]
        category_components[category] += 1

        seen.add(category)

    category_documents.update(seen)

total = sum(
    r["fulltext_words"] for r in records
)

summary = {
    "experiment": "programme-text-components-v1",
    "population": len(records),
    "total_words": total,
    "embedding_calls": 0,
    "categories": [
        {
            "category": category,
            "documents": category_documents[category],
            "components": category_components[category],
            "words": count,
            "word_fraction": count / total
        }
        for category, count
        in sorted(category_words.items())
    ],
    "extraction_audit": {
        "minimum_word_multiset_jaccard": min(
            r["extraction_audit"]["word_multiset_jaccard"]
            for r in records
        ),
        "mean_word_multiset_jaccard": sum(
            r["extraction_audit"]["word_multiset_jaccard"]
            for r in records
        ) / len(records)
    },
    "inputs": {
        str(INVENTORY): sha256(
            INVENTORY.read_bytes()
        ),
        str(Path(__file__)): sha256(
            Path(__file__).read_bytes()
        )
    }
}

write(
    OUT / "text-components.json",
    records
)

write(
    OUT / "summary.json",
    summary
)

print("Manuscripts:", len(records))
print("Total words:", total)

print("\n=== Component inventory ===")

for r in summary["categories"]:

    print(
        f"{r['category']:42s}"
        f" docs={r['documents']:2d}"
        f" words={r['words']:6d}"
        f" share={100*r['word_fraction']:7.3f}%"
    )

print("\n=== Extraction fidelity ===")

print(json.dumps(
    summary["extraction_audit"],
    indent=2
))

print("\n=== Largest extraction discrepancies ===")

ordered = sorted(
    records,
    key=lambda r: (
        r["extraction_audit"]["word_multiset_jaccard"]
    )
)

for r in ordered[:5]:

    print(
        r["subject"],
        json.dumps(
            r["extraction_audit"],
            ensure_ascii=False
        )
    )

print("\nSaved:", OUT)
