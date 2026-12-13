#!/usr/bin/env python3

import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent

REGISTRY = (
    ROOT / "experiments/comprehensive-topic-geometry"
    / "registry/manuscripts-v4.jsonl"
)

ORIGINAL = ROOT / "metadata/abstracts-clean.jsonl"

OUTPUT = ROOT / "metadata/classification-passages-v1.jsonl"

MAX_WORDS = 600
MAX_SEARCH = 80000


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def normalize_title(title):
    title = unicodedata.normalize("NFKC", title).casefold()
    return re.sub(r"[\W_]+", " ", title).strip()


def normalize_text(text):
    text = unicodedata.normalize("NFKC", text)

    # Rejoin words hyphenated across extracted PDF lines.
    text = re.sub(r"(?<=\w)-\n(?=\w)", "", text)

    return re.sub(r"\s+", " ", text).strip()


def limit_words(text, maximum=MAX_WORDS):
    return " ".join(text.split()[:maximum])


ABSTRACT = re.compile(
    r"(?im)^[ \t]*abstract[ \t]*[:.]?[ \t]*$"
    r"|§\s+ABSTRACT\b"
)

PREFACE = re.compile(
    r"(?im)^[ \t]*(?:CHAPTER:\s*)?PREFACE[ \t]*$"
    r"|§\s+PREFACE\b"
)

INTRODUCTION = re.compile(
    r"(?im)^[ \t]*(?:\d+\.?\s+)?"
    r"(?:introduction|clinical scope|"
    r"orientation and clinical intent|"
    r"conceptual orientation)[ \t]*$"
    r"|§\s+(?:INTRODUCTION|CLINICAL SCOPE|"
    r"ORIENTATION AND CLINICAL INTENT|"
    r"CONCEPTUAL ORIENTATION)\b"
)

BOUNDARY = re.compile(
    r"(?im)^[ \t]*(?:\d+\.?\s+)?"
    r"(?:introduction|keywords|references|"
    r"table of contents|acknowledgements|"
    r"notation guide|background|methods)[ \t]*$"
    r"|§\s+"
    r"|^[ \t]*CHAPTER:"
)

DIALOGUE = re.compile(
    r"(?im)^[ \t]*(?:Flyxion:|Pi:|ChatGPT\s*$|"
    r"WhatsApp Chat with)"
)


def extract_after(text, match):
    tail = text[match.end():].lstrip()
    boundary = BOUNDARY.search(tail)

    if boundary:
        tail = tail[:boundary.start()]

    return limit_words(normalize_text(tail))



def looks_like_contents(passage):
    leaders = len(re.findall(
        r"(?:\.\s*){4,}", passage
    ))

    numbered_sections = len(re.findall(
        r"\b\d+\.\d+(?:\.\d+)*\s+", passage
    ))

    chapter_markers = len(re.findall(
        r"\bCHAPTER:", passage
    ))

    return (
        leaders >= 3
        or numbered_sections >= 12
        or chapter_markers >= 5
    )


def recover(text):
    opening = text[:MAX_SEARCH]

    # Dialogue transcripts are not conventional abstracts.
    if DIALOGUE.search(opening[:4000]):
        return (
            "dialogue_excerpt",
            limit_words(normalize_text(opening)),
            "review"
        )

    for match in ABSTRACT.finditer(opening):
        passage = extract_after(opening, match)

        if (40 <= len(passage.split()) <= MAX_WORDS
                and not looks_like_contents(passage)):
            return "recovered_abstract", passage, "review"

    for pattern, kind in [
        (PREFACE, "preface_excerpt"),
        (INTRODUCTION, "introduction_excerpt"),
    ]:
        for match in pattern.finditer(opening):
            passage = extract_after(opening, match)

            if (len(passage.split()) >= 40
                    and not looks_like_contents(passage)):
                return kind, passage, "review"

    # Detect structural material lacking substantive prose.
    if len(re.findall(r"(?im)^CHAPTER:", opening)) >= 5:
        return (
            "outline_excerpt",
            limit_words(normalize_text(opening)),
            "review"
        )

    passage = limit_words(normalize_text(opening))

    if len(passage.split()) >= 40:
        return (
            "outline_excerpt"
            if looks_like_contents(passage)
            else "opening_excerpt",
            passage, "review"
        )

    return "unavailable", "", "insufficient_text"


old = load(ORIGINAL)
registry = load(REGISTRY)

index = defaultdict(list)

for record in old:
    title = record.get("title_clean") or record["title"]
    index[normalize_title(title)].append(record)

counts = Counter()
results = []

for manuscript in registry:
    title = manuscript["title"]
    matches = index.get(normalize_title(title), [])
    selected = manuscript.get("selected") or {}

    record = {
        "manuscript_id": manuscript["manuscript_id"],
        "title": title,
        "date": manuscript.get("date"),
        "registry_status": manuscript.get("status"),
        "representation": selected.get("representation"),
        "text_path": selected.get("text_path"),
        "text_sha256": selected.get("text_sha256"),
        "candidate_abstract_ids": [m["id"] for m in matches],
    }

    if len(matches) == 1 and matches[0].get("abstract"):
        match = matches[0]

        record.update({
            "source_type": "original_abstract",
            "passage": (
                match.get("abstract_clean")
                or match["abstract"]
            ),
            "original_abstract_id": match["id"],
            "status": "provisional_title_match",
        })

    elif len(matches) > 1 and any(
        m.get("abstract") for m in matches
    ):
        record.update({
            "source_type": "unresolved_identity",
            "passage": "",
            "status": "ambiguous_title_match",
        })

    else:
        path = selected.get("text_path")

        if path and (ROOT / path).is_file():
            text = (ROOT / path).read_text(
                encoding="utf-8", errors="replace"
            )

            kind, passage, status = recover(text)

        else:
            kind, passage, status = (
                "unavailable", "", "missing_text"
            )

        record.update({
            "source_type": kind,
            "passage": passage,
            "status": status,
        })

    passage = record["passage"]

    record["passage_words"] = len(passage.split())
    record["passage_sha256"] = (
        hashlib.sha256(passage.encode()).hexdigest()
        if passage else None
    )

    counts[record["source_type"]] += 1
    results.append(record)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT.open("w", encoding="utf-8") as out:
    for record in results:
        out.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

print("CLASSIFICATION PASSAGE INVENTORY")
print("=" * 60)

for kind, count in counts.most_common():
    print(f"{kind:35s} {count:6,d}")

print("-" * 60)
print(f"{'Total manuscripts':35s} {len(results):6,d}")
print("\nOutput:", OUTPUT)
