#!/usr/bin/env python3

"""Inventory the structure of the original historical programme."""

import hashlib
import json
import re
import subprocess
import unicodedata

from collections import Counter, defaultdict
from pathlib import Path

from pylatexenc.latex2text import LatexNodes2Text
from pylatexenc.latexwalker import (
    LatexWalker,
    LatexMacroNode,
    LatexEnvironmentNode,
    LatexGroupNode,
)

BASE = Path("experiments/similarity-sensitive-geometry")

ARCHIVE = (
    Path.home()
    / "research-snapshots/2026-12-12/antigravity.git"
)

MEMBERSHIP = (
    BASE / "results/complete-historical-enrichment-v1"
    / "membership-manifest.json"
)

OUT = BASE / "results/programme-structure-v1"
SOURCES = OUT / "historical-sources"

REVISION = "4f54775"

OUT.mkdir(parents=True, exist_ok=True)
SOURCES.mkdir(parents=True, exist_ok=True)

CONVERTER = LatexNodes2Text()

SECTION_MACROS = {
    "part",
    "chapter",
    "section",
    "subsection",
    "subsubsection",
    "paragraph",
}

MATH_ENVIRONMENTS = {
    "equation",
    "equation*",
    "align",
    "align*",
    "gather",
    "gather*",
    "multline",
    "multline*",
    "displaymath",
    "math",
    "eqnarray",
    "eqnarray*",
}

WORD_PATTERN = re.compile(
    r"\b[^\W\d_]+(?:[-'][^\W\d_]+)*\b",
    re.UNICODE
)


def git(*args):
    return subprocess.check_output([
        "git", f"--git-dir={ARCHIVE}", *args
    ])


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        ) + "\n"
    )


def normalize(text):

    text = unicodedata.normalize("NFC", text)

    return " ".join(text.split())


def words(text):

    return WORD_PATTERN.findall(text.casefold())


def plain(text):

    return normalize(
        CONVERTER.latex_to_text(text)
    )


def descendants(nodes):

    for node in nodes:

        yield node

        children = getattr(node, "nodelist", None)

        if children:
            yield from descendants(children)

        arguments = getattr(node, "nodeargd", None)

        if arguments:

            for arg in arguments.argnlist:

                if arg is not None:
                    yield from descendants([arg])


def macro_argument(node):

    arguments = getattr(node, "nodeargd", None)

    if not arguments:
        return ""

    groups = [
        arg for arg in arguments.argnlist
        if isinstance(arg, LatexGroupNode)
    ]

    if not groups:
        return ""

    return normalize(
        CONVERTER.nodelist_to_text(
            groups[-1].nodelist
        )
    )


def heading_key(text):

    return " ".join(words(text))


def inspect_source(subject, source):

    walker = LatexWalker(source)

    nodes, _, _ = walker.get_latex_nodes()

    all_nodes = list(descendants(nodes))

    documents = [
        n for n in all_nodes
        if isinstance(n, LatexEnvironmentNode)
        and n.environmentname == "document"
    ]

    assert len(documents) == 1, subject

    document = documents[0]

    body_nodes = list(
        descendants(document.nodelist)
    )

    title_nodes = [
        n for n in all_nodes
        if isinstance(n, LatexMacroNode)
        and n.macroname == "title"
    ]

    title = (
        macro_argument(title_nodes[0])
        if title_nodes else ""
    )

    headings = []

    for node in body_nodes:

        if not isinstance(node, LatexMacroNode):
            continue

        if node.macroname not in SECTION_MACROS:
            continue

        heading = macro_argument(node)

        headings.append({
            "level": node.macroname,
            "heading": heading,
            "normalized_heading": heading_key(heading),
            "source_start": node.pos,
            "source_end": node.pos + node.len,
        })

    headings.sort(
        key=lambda h: h["source_start"]
    )

    body_end = (
        document.pos + document.len
    )

    for i, h in enumerate(headings):

        end = (
            headings[i+1]["source_start"]
            if i+1 < len(headings)
            else body_end
        )

        section_text = plain(
            source[h["source_end"]:end]
        )

        h["following_segment_end"] = end
        h["following_segment_words"] = len(
            words(section_text)
        )

        h["relative_position"] = (
            (h["source_start"] - document.pos)
            / document.len
        )

    environments = Counter(
        n.environmentname
        for n in body_nodes
        if isinstance(n, LatexEnvironmentNode)
    )

    macros = Counter(
        n.macroname
        for n in body_nodes
        if isinstance(n, LatexMacroNode)
    )

    abstracts = [
        n for n in body_nodes
        if isinstance(n, LatexEnvironmentNode)
        and n.environmentname == "abstract"
    ]

    abstract_words = sum(
        len(words(
            CONVERTER.nodelist_to_text(n.nodelist)
        ))
        for n in abstracts
    )

    body = normalize(
        CONVERTER.nodelist_to_text(
            document.nodelist
        )
    )

    return {
        "subject": subject,
        "title": title,
        "body_words": len(words(body)),
        "abstract_count": len(abstracts),
        "abstract_words": abstract_words,
        "heading_count": len(headings),
        "headings": headings,
        "heading_sequence": [
            h["normalized_heading"]
            for h in headings
        ],
        "environment_counts": dict(environments),
        "macro_counts": dict(macros),
        "math_environment_count": sum(
            environments.get(e, 0)
            for e in MATH_ENVIRONMENTS
        ),
    }, body


membership = json.loads(
    MEMBERSHIP.read_text()
)

originals = {
    r["subject"]: r
    for r in membership["originals"]
}

assert len(originals) == 60

commit = git(
    "rev-parse", REVISION
).decode().strip()

paths = git(
    "ls-tree", "-r", "--name-only", "-z", commit
).decode().split("\0")

candidates = defaultdict(list)

for path in paths:

    p = Path(path)

    if (
        p.suffix.lower() == ".tex"
        and p.parts[0] == "full-series"
        and p.stem in originals
    ):

        candidates[p.stem].append(path)

records = []

heading_frequency = Counter()
heading_positions = defaultdict(list)
sequence_frequency = Counter()
environment_frequency = Counter()

ngram_frequency = {
    n: Counter()
    for n in (3, 4, 5, 6)
}

for subject, member in sorted(originals.items()):

    matches = candidates[subject]

    assert len(matches) == 1, (
        subject, matches
    )

    git_path = matches[0]

    raw = git(
        "show", f"{commit}:{git_path}"
    )

    source = raw.decode("utf-8")

    local = SOURCES / f"{subject}.tex"
    local.write_bytes(raw)

    record, body = inspect_source(
        subject, source
    )

    record.update({
        "matrix_row": member["matrix_row"],
        "manuscript_id": member["manuscript_id"],
        "historical_pdf_artifact_id":
            member["artifact_id"],
        "historical_source_sha256": sha256(raw),
        "historical_git_path": git_path,
        "historical_git_commit": commit,
        "historical_source_path": str(local),
        "original_embedding_source_tokens":
            member["source_tokens"],
    })

    records.append(record)

    heading_frequency.update(
        set(record["heading_sequence"])
    )

    sequence_frequency.update([
        tuple(record["heading_sequence"])
    ])

    environment_frequency.update(
        record["environment_counts"].keys()
    )

    for h in record["headings"]:

        heading_positions[
            h["normalized_heading"]
        ].append(h["relative_position"])

    tokens = words(body)

    for n, counter in ngram_frequency.items():

        phrases = {
            " ".join(tokens[i:i+n])
            for i in range(len(tokens)-n+1)
        }

        counter.update(phrases)

    print(
        f"{subject:32s}"
        f" words={record['body_words']:5d}"
        f" headings={record['heading_count']:2d}"
        f" math_env={record['math_environment_count']:2d}"
    )

assert len(records) == 60

write(
    OUT / "manuscript-structure.json",
    records
)

summary = {
    "experiment": "programme-structure-inventory-v1",
    "historical_commit": commit,
    "population": len(records),
    "embedding_calls": 0,
    "optimization_solves": 0,
    "total_body_words": sum(
        r["body_words"] for r in records
    ),
    "heading_count_distribution": dict(Counter(
        r["heading_count"] for r in records
    )),
    "abstract_count_distribution": dict(Counter(
        r["abstract_count"] for r in records
    )),
    "heading_document_frequency": [
        {
            "heading": heading,
            "documents": count,
            "mean_relative_position": (
                sum(heading_positions[heading])
                / len(heading_positions[heading])
            ),
        }
        for heading, count
        in heading_frequency.most_common()
    ],
    "heading_sequences": [
        {
            "sequence": list(sequence),
            "documents": count
        }
        for sequence, count
        in sequence_frequency.most_common()
    ],
    "environment_document_frequency": dict(
        environment_frequency.most_common()
    ),
    "recurrent_ngrams": {
        str(n): [
            {
                "phrase": phrase,
                "documents": count
            }
            for phrase, count
            in counter.most_common()
            if count >= 6
        ]
        for n, counter in ngram_frequency.items()
    },
    "membership_sha256": sha256(
        MEMBERSHIP.read_bytes()
    ),
    "script_sha256": sha256(
        Path(__file__).read_bytes()
    ),
}

write(
    OUT / "structure-summary.json",
    summary
)

print("\n=== Heading frequencies ===")

for r in summary["heading_document_frequency"][:40]:

    print(
        f"{r['documents']:2d}/60",
        f"position={r['mean_relative_position']:.3f}",
        r["heading"]
    )

print("\n=== Most frequent heading sequences ===")

for r in summary["heading_sequences"][:10]:

    print(
        f"{r['documents']:2d}/60",
        " | ".join(r["sequence"])
    )

print("\n=== Recurrent five-word phrases ===")

for r in summary["recurrent_ngrams"]["5"][:40]:

    print(
        f"{r['documents']:2d}/60",
        r["phrase"]
    )

print("\n=== Environment frequencies ===")

print(json.dumps(
    summary["environment_document_frequency"],
    indent=2
))

print("\nSaved:", OUT)
