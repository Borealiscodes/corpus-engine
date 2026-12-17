import json
import hashlib
from pathlib import Path

BASE = Path("experiments/chronological-abstracts/registry")
INPUT = BASE / "frontier-input-v1.jsonl"
OUTPUT = BASE / "identity-review-v1.jsonl"

def load(path):
    return [
        json.loads(s)
        for s in path.read_text().splitlines()
        if s.strip()
    ]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

records = load(INPUT)

assert len(records) == 1473

registry = {
    r["chronology_index"]: r
    for r in records
}

titles = {
    191: (
        "Principia Ratio Entropica: "
        "De Causis Recursivis, de Pleno Scalar-Vectoriali, "
        "et de Conscientiae Structura"
    ),
    192: (
        "Principia Ratio Entropica, Volumen Secundum: "
        "De Natura Cognitionis et Legibus Vivis"
    ),
    193: (
        "Principia Ratio Entropica, Volumen Tertium: "
        "De Machinis et Arte Recursiva"
    ),
    194: (
        "Principia Ratio Entropica, Volumen Quartum: "
        "De Signis Antiquis et Figuris Mechanicis"
    ),
    195: (
        "Principia Ratio Entropica, Volumen Quartum: "
        "De Signis Antiquis et Figuris Mechanicis"
    ),
    196: (
        "Principia Ratio Entropica, Volumen Quintum: "
        "De Ratione Civilitatis et Oeconomia Entropica"
    ),
    197: (
        "Principia Ratio Entropica, Volumen Sextum: "
        "De Anima Universali et Spiritu Computante"
    ),
    271: (
        "The RSVP Spectral-Lamphrodynamic Meditation System: "
        "Theory, Practice, and Operator Phenomenology"
    ),
    448: "The Incoherence",
    621: (
        "The Kinetic–Event Synthesis (KES): "
        "Mathematical Supplement & Structural Reference"
    ),
    654: (
        "The Yarncrawlers of Titan: "
        "Production Outline and Story Bible, Expanded Edition"
    ),
    685: (
        "Admissibility as a Unifying Concept: Constraint, "
        "Reachability, and Relaxation Across Biological, "
        "Cognitive, Industrial, and Cosmological Systems"
    ),
    713: "Nine Parsecs: A Graphic Novel in Three Volumes",
    918: "Aniara",
    1211: (
        "English in Arabic Script: "
        "Reading and Writing Cheat Sheet"
    ),
}

# source index, related index, directional containment,
# review decision

relationships = [
    (191, 198, .934, .188, "possible_collected_edition"),
    (191, 199, .934, .945, "consolidate"),
    (192, 200, .934, .946, "consolidate"),
    (193, 201, .925, .939, "consolidate"),
    (195, 194, 1.000, 1.000, "consolidate_typographical"),
    (194, 202, .516, .623, "probable_representation"),
    (196, 203, .662, .703, "probable_representation"),
    (197, 204, .606, .660, "probable_representation"),
    (271, 273, .636, .634, "probable_representation"),
    (448, 450, .799, .794, "probable_representation"),
    (448, 560, .097, .029, "retain_separately"),
    (654, 657, .851, .838, "probable_representation"),
    (713, 717, .766, .763, "probable_representation"),
    (918, 919, .969, .970, "consolidate"),
    (1211, 1212, .343, .361, "identity_unresolved"),
    (1211, 1213, .052, .002, "retain_separately"),
]

results = []

for index, title in titles.items():

    r = registry[index]

    assert not r["title"]

    results.append({
        "version": "identity-review-v1",
        "record_type": "title_recovery",
        "chronology_index": index,
        "chronology_sha256": r["chronology_sha256"],
        "original_title": r["title"],
        "recovered_title": title,
        "title_basis": "manual_title_page_inspection",
        "artifact_ids": r["artifact_ids"],
    })

for a, b, ca, cb, decision in relationships:

    results.append({
        "version": "identity-review-v1",
        "record_type": "representation_relationship",
        "source_chronology_index": a,
        "related_chronology_index": b,
        "chronology_sha256": registry[a]["chronology_sha256"],
        "source_containment": ca,
        "related_containment": cb,
        "comparison_method": "normalized_five_word_shingles",
        "decision": decision,
        "exact_compilation_verified": False,
        "source_artifact_ids": registry[a]["artifact_ids"],
        "related_artifact_ids": registry[b]["artifact_ids"],
    })

# Conflicting representations within an existing entry.

results.append({
    "version": "identity-review-v1",
    "record_type": "representation_warning",
    "chronology_index": 450,
    "chronology_sha256": registry[450]["chronology_sha256"],
    "related_chronology_index": 448,
    "pdf_containment": [.799, .794],
    "latex_containment": [.015, .015],
    "decision": "inspect_selected_representation",
    "preferred_representation_for_review": "pdf_fulltext",
    "reason": (
        "PDF corresponds substantially to entry 448, "
        "but associated LaTeX does not."
    ),
})

digest = sha(INPUT)

for r in results:
    r["input_registry_sha256"] = digest

assert len(titles) == 15

with OUTPUT.open("x", encoding="utf-8") as f:
    for r in results:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

from collections import Counter

print("Historical chronology:", len(records))
print("Recovered titles:", len(titles))
print("Reviewed relationships:", len(relationships))

for decision, count in Counter(
    r[4] for r in relationships
).items():
    print(decision, count)

print("Representation warnings: 1")
print("Output:", OUTPUT)
print("SHA256:", sha(OUTPUT))
