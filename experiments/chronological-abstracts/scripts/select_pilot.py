import json
import hashlib
from pathlib import Path

ROOT = Path("experiments/chronological-abstracts")

INPUT = ROOT / "registry/frontier-input-v2.jsonl"
OUTPUT = ROOT / "registry/frontier-pilot-v1.jsonl"
PROMPT = ROOT / "prompts/retrospective-abstract-v2.txt"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

records = [
    json.loads(s)
    for s in INPUT.read_text().splitlines()
    if s.strip()
]

eligible = {
    r["chronology_index"]: r
    for r in records
    if r["abstract_generation_eligible"]
}

assert len(records) == 1473
assert len(eligible) == 1404

# Deliberately selected heterogeneous cases.

chosen = {
    96: "recovered_markdown",
    128: "partial_monograph",
    134: "theoretical_and_simulation_research",
    199: "latin_philosophical_treatise",
    307: "short_technical_tutorial",
    450: "screenplay_pdf",
    617: "formal_mathematical_research",
    849: "philosophical_research_essay",
}

assert all(i in eligible for i in chosen)

def size(r):
    return Path(r["selected"]["path"]).stat().st_size

remaining = [
    r for i, r in eligible.items()
    if i not in chosen
    and r["selected"]["representation"] == "expanded_latex"
    and r["processing_disposition"] == "fulltext_candidate"
]

medium = min(
    remaining,
    key=lambda r: (
        abs(size(r) - 60000),
        r["chronology_index"],
    )
)

chosen[medium["chronology_index"]] = "medium_length_manuscript"

long = max(
    (
        r for r in remaining
        if r["chronology_index"] not in chosen
        and size(r) <= 500000
    ),
    key=lambda r: (
        size(r),
        -r["chronology_index"],
    )
)

chosen[long["chronology_index"]] = "long_manuscript"

assert len(chosen) == 10

results = []

for index, reason in chosen.items():

    r = eligible[index]
    selected = r["selected"]

    path = Path(selected["path"])

    assert sha(path) == selected["sha256"]

    results.append({
        "version": "frontier-pilot-v1",
        "chronology_index": index,
        "chronology_sha256": r["chronology_sha256"],
        "title": r["display_title"],
        "manuscript_id": r.get("manuscript_id"),
        "pilot_selection_reason": reason,
        "processing_disposition": r["processing_disposition"],
        "selected": selected,
        "source_bytes": size(r),
        "prompt_path": str(PROMPT),
        "prompt_sha256": sha(PROMPT),
        "input_registry_sha256": sha(INPUT),
        "generation_status": "not_generated",
    })

with OUTPUT.open("x", encoding="utf-8") as f:
    for r in results:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

for r in results:
    print(
        f'{r["chronology_index"]:4d} '
        f'{r["source_bytes"]/1024:8.1f} KiB  '
        f'{r["pilot_selection_reason"]:35s} '
        f'{r["title"]}'
    )

print("\nPilot manuscripts:", len(results))
print("Total source bytes:", sum(
    r["source_bytes"] for r in results
))
print("Pilot manifest SHA256:", sha(OUTPUT))
