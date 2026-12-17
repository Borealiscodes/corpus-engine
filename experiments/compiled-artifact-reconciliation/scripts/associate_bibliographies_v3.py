
import json
import re
import hashlib

from pathlib import Path
from collections import Counter, defaultdict

HOME = Path.home()

ROOT = Path("experiments/compiled-artifact-reconciliation")
REGISTRY = ROOT / "registry"

INPUT = Path(
    "experiments/chronological-abstracts/"
    "registry/frontier-input-v3.jsonl"
)

STRUCTURE = REGISTRY / "latex-structure-v1.jsonl"
INVENTORY = REGISTRY / "bibliography-inventory-v1.jsonl"
HISTORICAL_INPUT = INPUT.with_name("frontier-input-v2.jsonl")

OUTPUT = REGISTRY / "bibliography-associations-v3.jsonl"
SUMMARY = ROOT / "reports/bibliography-associations-v3-summary.json"

assert not OUTPUT.exists()
assert not SUMMARY.exists()


def load(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def sha256(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def verified_text(path, digest):
    data = Path(path).read_bytes()

    assert hashlib.sha256(data).hexdigest() == digest, path

    return data.decode("utf-8", errors="replace")


def uncomment(text):
    return re.sub(r"(?<!\\)%[^\n]*", "", text)


def citation_keys(text):
    keys = set()

    pattern = (
        r"\\(?:cite[A-Za-z]*|parencite|textcite|"
        r"autocite|footcite|nocite)"
        r"\*?(?:\s*\[[^\]]*\])*\s*\{([^{}]*)\}"
    )

    for match in re.finditer(pattern, uncomment(text)):
        keys.update(
            k.strip()
            for k in match.group(1).split(",")
            if k.strip()
        )

    return keys


def bibliography_keys(text, extension):
    if extension == ".bib":
        return {
            m.group(2).strip()
            for m in re.finditer(
                r"@([A-Za-z]+)\s*[\{\(]\s*([^,\s]+)\s*,",
                text
            )
            if m.group(1).lower() not in {
                "string", "preamble", "comment"
            }
        }

    keys = set(re.findall(
        r"\\bibitem\s*(?:\[[^\]]*\]\s*)?\{([^{}]+)\}",
        text
    ))

    # BibLaTeX-generated intermediate bibliography.
    keys.update(re.findall(
        r"\\entry\s*\{([^{}]+)\}",
        text
    ))

    return keys


def original_locations(path):
    path = Path(path)
    locations = {path}

    corpus = HOME / "flyxion-corpus"

    mappings = [
        corpus / "sources/standardgalactic",
        corpus / "imports/local",
        corpus / "imports/remote",
    ]

    for prefix in mappings:
        try:
            relative = path.relative_to(prefix)
        except ValueError:
            continue

        locations.add(HOME / relative)

    return locations


def resource_paths(master, resource):
    resource = resource.strip()

    if not resource or "\\" in resource:
        return []

    path = Path(resource)

    if path.suffix.lower() != ".bib":
        path = Path(str(path) + ".bib")

    return [
        (master.parent / path).resolve()
    ]


frontier = load(INPUT)
structures = load(STRUCTURE)
inventory = load(INVENTORY)
historical = load(HISTORICAL_INPUT)

assert len(frontier) == 1482
assert len(historical) == len(structures) == 1473

historical_index = {
    r["chronology_index"]: r
    for r in historical
}

structure_index = {
    r["chronology_index"]: r
    for r in structures
}

assert len(structure_index) == 1473

path_index = defaultdict(list)
resource_keys = {}

for r in inventory:
    path_index[
        str(Path(r["source_path"]).resolve())
    ].append(r)

    identity = (r["sha256"], r["extension"])

    if identity not in resource_keys:
        text = verified_text(
            r["cache_path"],
            r["sha256"]
        )

        resource_keys[identity] = bibliography_keys(
            text,
            r["extension"]
        )


output = []
counts = Counter()

for r in frontier:
    index = r["chronology_index"]
    old_index = r["previous_chronology_index"]
    selected = r.get("selected")
    overlay_applied = False

    if old_index is not None:
        structure = structure_index[old_index]

        assert (
            structure["chronology_sha256"]
            == r["previous_chronology_sha256"]
        )

        assert sorted(structure["artifact_ids"]) == sorted(
            r["artifact_ids"]
        )

        assert sorted(historical_index[old_index]["artifact_ids"]) == sorted(
            r["artifact_ids"]
        )

    base = {
        "version": "bibliography-associations-v3",
        "chronology_index": index,
        "chronology_sha256": r["chronology_sha256"],
        "title": r["title"],
        "artifact_ids": r["artifact_ids"],
        "generation_eligible":
            r["abstract_generation_eligible"],
        "selection_overlay_applied": overlay_applied,
        "previous_chronology_index": old_index,
        "previous_chronology_sha256":
            r["previous_chronology_sha256"],
        "source_selection_changed":
            r["source_selection_changed"],
        "selected_source": selected,
        "associations": [],
        "historical_revision_verified": False,
        "bibliographic_completeness_verified": False,
    }

    if not r["abstract_generation_eligible"]:
        disposition = "not_generation_eligible"

    elif not selected or (
        selected["representation"] not in {"expanded_latex", "original_latex"}
    ):
        disposition = "no_selected_latex"

    else:
        if selected["representation"] == "original_latex":
            assert old_index is None

            text = verified_text(
                selected["path"],
                selected["sha256"]
            )

            clean = uncomment(text)

            declarations = re.findall(
                r"\\(?:bibliography|addbibresource)"
                r"(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}",
                clean
            )

            candidate = {
                "sha256": selected["sha256"],
                "master_path": selected["path"],
                "source_locations": [],
                "bibliography_resources": declarations,
                "inline_bibliography": bool(re.search(
                    r"\\begin\s*\{thebibliography\}",
                    clean
                )),
            }

            matches = [candidate]
            source_index = None

        else:
            assert old_index is not None

            source_index = selected.get(
                "source_chronology_index", old_index
            )

            source_structure = structure_index[source_index]

            assert (
                source_structure["chronology_sha256"]
                == r["previous_chronology_sha256"]
            )

            matches = [
                c for c in source_structure["candidates"]
                if c["sha256"] == selected["sha256"]
            ]

        base["structural_source_chronology_index"] = source_index
        base["transferred_representation"] = (
            source_index is not None
            and source_index != old_index
        )

        if len(matches) != 1:
            disposition = "structural_candidate_unresolved"

        else:
            candidate = matches[0]

            text = verified_text(
                selected["path"],
                selected["sha256"]
            )

            citations = citation_keys(text)
            explicit_keys = citations - {"*"}

            inline_keys = bibliography_keys(text, ".bbl")

            declarations = sorted({
                name.strip()
                for declaration
                in candidate["bibliography_resources"]
                for name in declaration.split(",")
                if name.strip()
            })

            masters = set()

            for location in candidate["source_locations"]:
                masters.update(original_locations(
                    location["master_path"]
                ))

            masters.update(original_locations(
                candidate["master_path"]
            ))

            found = {}

            def associate(path, evidence, master):
                for resource in path_index.get(
                    str(path.resolve()), []
                ):
                    identity = (
                        resource["sha256"],
                        resource["extension"]
                    )

                    if identity not in found:
                        found[identity] = {
                            "resource": resource,
                            "association_evidence": [],
                        }

                    observation = {
                        "method": evidence,
                        "master_path": str(master),
                        "resolved_resource_path": str(path),
                    }

                    if observation not in found[
                        identity
                    ]["association_evidence"]:
                        found[identity][
                            "association_evidence"
                        ].append(observation)

            for master in sorted(masters):
                for declaration in declarations:
                    for path in resource_paths(
                        master, declaration
                    ):
                        associate(
                            path,
                            "declared_relative_resource",
                            master
                        )

                associate(
                    master.with_suffix(".bbl"),
                    "same_directory_same_stem_bbl",
                    master
                )

            associations = []
            recovered_keys = set()

            for identity, association in sorted(
                found.items()
            ):
                keys = resource_keys[identity]
                shared = explicit_keys & keys

                recovered_keys.update(keys)

                association.update({
                    "bibliography_key_count": len(keys),
                    "bibliography_keys": sorted(keys),
                    "matching_citation_keys": sorted(shared),
                    "matching_citation_key_count": len(shared),
                    "citation_coverage": (
                        len(shared) / len(explicit_keys)
                        if explicit_keys else None
                    ),
                    "uncited_resource_keys": sorted(
                        keys - explicit_keys
                    ),
                    "citation_key_corroborated": bool(shared),
                    "historical_revision_verified": False,
                })

                associations.append(association)

            base.update({
                "bibliography_declarations": declarations,
                "inline_bibliography":
                    candidate["inline_bibliography"],
                "inline_bibliography_keys":
                    sorted(inline_keys),
                "citation_keys": sorted(explicit_keys),
                "nocite_all": "*" in citations,
                "citation_key_count": len(explicit_keys),
                "candidate_master_paths": [
                    str(p) for p in sorted(masters)
                ],
                "associations": associations,
                "unresolved_citation_keys": sorted(
                    explicit_keys
                    - recovered_keys
                    - inline_keys
                ),
            })

            if associations:
                if any(
                    a["citation_key_corroborated"]
                    for a in associations
                ):
                    disposition = (
                        "citation_corroborated_resources"
                    )
                else:
                    disposition = (
                        "path_associated_resources"
                    )

            elif declarations:
                disposition = (
                    "declared_resources_not_recovered"
                )

            elif candidate["inline_bibliography"]:
                disposition = "inline_bibliography_present"

            elif explicit_keys:
                disposition = (
                    "citations_without_recovered_bibliography"
                )

            else:
                disposition = (
                    "no_detected_bibliography_requirement"
                )

    base["disposition"] = disposition

    counts[disposition] += 1
    output.append(base)


assert len(output) == 1482

for a, b in zip(frontier, output):
    for key in (
        "chronology_index",
        "chronology_sha256",
        "title",
        "artifact_ids",
    ):
        assert a[key] == b[key]

with OUTPUT.open("x") as f:
    for r in output:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

associated_resources = {
    (
        a["resource"]["sha256"],
        a["resource"]["extension"]
    )
    for r in output
    for a in r["associations"]
}

summary = {
    "version": "bibliography-associations-v3",
    "total_entries": len(output),
    "historical_entries": 1473,
    "incremental_entries": 9,
    "generation_eligible_entries": sum(
        r["generation_eligible"] for r in output
    ),
    "input_registry_sha256": sha256(INPUT),
    "structure_registry_sha256": sha256(STRUCTURE),
    "bibliography_inventory_sha256": sha256(INVENTORY),
    "historical_input_sha256": sha256(HISTORICAL_INPUT),
    "output_sha256": sha256(OUTPUT),
    "dispositions": dict(counts),
    "selection_overlays_applied": sum(
        r["selection_overlay_applied"]
        for r in output
    ),
    "entries_with_associations": sum(
        bool(r["associations"]) for r in output
    ),
    "entries_with_bib_associations": sum(
        any(
            a["resource"]["extension"] == ".bib"
            for a in r["associations"]
        )
        for r in output
    ),
    "entries_with_bbl_associations": sum(
        any(
            a["resource"]["extension"] == ".bbl"
            for a in r["associations"]
        )
        for r in output
    ),
    "distinct_associated_resources":
        len(associated_resources),
    "historical_entries_added": 0,
    "historical_entries_removed": 0,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

