import json
import re
import hashlib

from pathlib import Path

ROOT = Path("experiments/compiled-artifact-reconciliation")
REGISTRY = ROOT / "registry"

SOURCE = REGISTRY / "compiled-bibliography-recovery-v1.jsonl"
OUTPUT = REGISTRY / "bibliography-boundary-overlay-v2.jsonl"
CACHE = ROOT / "texts/compiled-bibliographies"

assert not OUTPUT.exists()

records = {
    r["chronology_index"]: r
    for r in map(json.loads, SOURCE.read_text().splitlines())
}

assert len(records) == 1473


def digest(data):
    return hashlib.sha256(data).hexdigest()


def clean_passage(text):
    text = text.replace("\f", "\n")

    # Remove isolated pagination and repeated running headers.
    text = re.sub(
        r"(?m)^[ \t]*\d+[ \t]*$",
        "",
        text
    )

    text = re.sub(
        r"(?im)^[ \t]*(?:References|Bibliography)[ \t]*$",
        "",
        text
    )

    text = re.sub(r"\n{3,}", "\n\n", text)

    return "References\n\n" + text.strip() + "\n"


def numbered_bibliography(text, expected):
    markers = list(re.finditer(
        r"(?m)^[ \t\f]*\[(\d+)\][ \t]+",
        text
    ))

    target = list(range(1, expected + 1))
    candidates = []

    for i, marker in enumerate(markers):
        if int(marker.group(1)) != 1:
            continue

        sequence = markers[i:i + expected]

        if [int(m.group(1)) for m in sequence] == target:
            candidates.append(sequence)

    assert candidates, "No complete numbered sequence"

    sequence = candidates[-1]

    start = sequence[0].start()

    return start, len(text), {
        "expected_reference_count": expected,
        "detected_reference_count": len(sequence),
        "continuous_numbering_verified": True,
    }


def bounded_bibliography(text, boundary):
    headings = list(re.finditer(
        r"(?im)^[ \t\f]*References[ \t]*$",
        text
    ))

    headings = [
        h for h in headings
        if h.start() > len(text) * 0.5
    ]

    assert headings

    start = headings[0].start()

    end = re.search(
        boundary,
        text[headings[0].end():],
        flags=re.I | re.M
    )

    assert end, "Expected boundary not found"

    stop = headings[0].end() + end.start()

    return start, stop, {
        "boundary_pattern": boundary,
        "expected_boundary_detected": True,
    }


plans = {
    189: (
        "bounded",
        r"^[ \t\f]*Acknowledg(?:e)?ments[ \t]*$"
    ),
    303: (
        "bounded",
        r"^[ \t\f]*Appendix B[ \t]*$"
    ),
    506: (
        "bounded",
        r"^[ \t\f]*A[ \t]*\n\s*"
        r"Mathematical Model of Stalagmite Lithophones"
    ),
    507: (
        "bounded",
        r"^[ \t\f]*Trajectories All the Way Down"
        r"[ \t]*\n\s*Flyxion[ \t]*$"
    ),
    840: ("numbered", 104),
    1216: ("numbered", 40),
}

output = []

for index, (method, parameter) in plans.items():
    r = records[index]

    seen = set()

    for previous in r["recovered_passages"]:
        pdf_hash = previous["pdf_text_sha256"]

        if pdf_hash in seen:
            continue

        seen.add(pdf_hash)

        data = Path(previous["pdf_text_path"]).read_bytes()

        assert digest(data) == pdf_hash

        text = data.decode("utf-8")

        if method == "numbered":
            start, end, evidence = numbered_bibliography(
                text, parameter
            )
        else:
            start, end, evidence = bounded_bibliography(
                text, parameter
            )

        raw = text[start:end]

        cleaned = clean_passage(raw)

        payload = cleaned.encode("utf-8")
        sha = digest(payload)

        path = CACHE / f"{sha}.txt"

        if not path.exists():
            path.write_bytes(payload)

        assert digest(path.read_bytes()) == sha

        output.append({
            "version": "bibliography-boundary-overlay-v2",
            "chronology_index": index,
            "chronology_sha256": r["chronology_sha256"],
            "title": r["title"],
            "selected_source_sha256":
                r["selected_source_sha256"],
            "pdf_text_path": previous["pdf_text_path"],
            "pdf_text_sha256": pdf_hash,
            "pdf_artifact_id": previous["pdf_artifact_id"],
            "superseded_passage_hashes": sorted({
                b["sha256"]
                for b in r["recovered_passages"]
                if b["pdf_text_sha256"] == pdf_hash
            }),
            "raw_start_character": start,
            "raw_end_character": end,
            "raw_passage_sha256":
                digest(raw.encode("utf-8")),
            "corrected_path": str(path),
            "corrected_sha256": sha,
            "corrected_bytes": len(payload),
            "recovery_method": method,
            "evidence": evidence,
            "review_status": "provisional",
            "bibliographic_completeness_verified": False,
            "supplement_applied": False,
        })

        print(f"\n{index}: {r['title']}")
        print(json.dumps(evidence, indent=2))
        print(f"Recovered bytes: {len(payload):,}")
        print("\nBEGIN:")
        print(cleaned[:250])
        print("\nEND:")
        print(cleaned[-250:])

assert {
    r["chronology_index"] for r in output
} == set(plans)

with OUTPUT.open("x") as f:
    for r in output:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(json.dumps({
    "historical_entries": len(records),
    "corrected_manuscripts": len(plans),
    "corrected_passage_observations": len(output),
    "unique_corrected_passages": len({
        r["corrected_sha256"] for r in output
    }),
    "output_sha256": digest(OUTPUT.read_bytes()),
    "historical_entries_added": 0,
    "historical_entries_removed": 0,
}, indent=2))

