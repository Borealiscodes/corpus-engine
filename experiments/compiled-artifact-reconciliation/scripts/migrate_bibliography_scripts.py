
from pathlib import Path

ROOT = Path("experiments/compiled-artifact-reconciliation")
SCRIPTS = ROOT / "scripts"

def replace(text, old, new):
    count = text.count(old)
    assert count == 1, (count, old[:150])
    return text.replace(old, new, 1)

association_source = (
    SCRIPTS / "associate_bibliographies_v2.py"
)

recovery_source = (
    SCRIPTS / "recover_compiled_bibliographies.py"
)

association_target = (
    SCRIPTS / "associate_bibliographies_v3.py"
)

recovery_target = (
    SCRIPTS / "recover_compiled_bibliographies_v2.py"
)

assert not association_target.exists()
assert not recovery_target.exists()

# --------------------------------------------------
# Bibliography association migration
# --------------------------------------------------

s = association_source.read_text()

s = s.replace(
    "frontier-input-v2.jsonl",
    "frontier-input-v3.jsonl"
)

s = s.replace(
    "bibliography-associations-v2",
    "bibliography-associations-v3"
)

s = replace(
    s,
    'OVERLAY = REGISTRY / "source-selection-overlay-v1.jsonl"',
    'HISTORICAL_INPUT = INPUT.with_name("frontier-input-v2.jsonl")'
)

s = replace(
    s,
    """overlays = load(OVERLAY)

assert len(frontier) == len(structures) == 1473
assert len(overlays) == 6""",
    """historical = load(HISTORICAL_INPUT)

assert len(frontier) == 1482
assert len(historical) == len(structures) == 1473

historical_index = {
    r["chronology_index"]: r
    for r in historical
}"""
)

s = replace(
    s,
    """overlay_index = {
    r["chronology_index"]: r
    for r in overlays
}""",
    """assert len(structure_index) == 1473"""
)

start = s.index('    structure = structure_index[index]')
end = s.index('    base = {', start)

s = s[:start] + '''    old_index = r["previous_chronology_index"]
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

''' + s[end:]

s = replace(
    s,
    '        "selection_overlay_applied": overlay_applied,',
    '''        "selection_overlay_applied": overlay_applied,
        "previous_chronology_index": old_index,
        "previous_chronology_sha256":
            r["previous_chronology_sha256"],
        "source_selection_changed":
            r["source_selection_changed"],'''
)

s = replace(
    s,
    'selected["representation"] != "expanded_latex"',
    'selected["representation"] not in {"expanded_latex", "original_latex"}'
)

start = s.index('        source_index = selected.get(')
end = s.index('        if len(matches) != 1:', start)

s = s[:start] + '''        if selected["representation"] == "original_latex":
            assert old_index is None

            text = verified_text(
                selected["path"],
                selected["sha256"]
            )

            clean = uncomment(text)

            declarations = re.findall(
                r"\\\\(?:bibliography|addbibresource)"
                r"(?:\\s*\\[[^\\]]*\\])?\\s*\\{([^{}]+)\\}",
                clean
            )

            candidate = {
                "sha256": selected["sha256"],
                "master_path": selected["path"],
                "source_locations": [],
                "bibliography_resources": declarations,
                "inline_bibliography": bool(re.search(
                    r"\\\\begin\\s*\\{thebibliography\\}",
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

''' + s[end:]

s = replace(
    s,
    "assert len(output) == 1473",
    "assert len(output) == 1482"
)

s = replace(
    s,
    '    "historical_entries": len(output),',
    '''    "total_entries": len(output),
    "historical_entries": 1473,
    "incremental_entries": 9,''',
)

s = replace(
    s,
    '    "selection_overlay_sha256": sha256(OVERLAY),',
    '    "historical_input_sha256": sha256(HISTORICAL_INPUT),'
)

# --------------------------------------------------
# Compiled bibliography recovery migration
# --------------------------------------------------

t = recovery_source.read_text()

t = t.replace(
    "bibliography-associations-v2.jsonl",
    "bibliography-associations-v3.jsonl"
)

t = t.replace(
    "compiled-bibliography-recovery-v1",
    "compiled-bibliography-recovery-v2"
)

t = replace(
    t,
    "assert len(associations) == len(compiled) == 1473",
    """assert len(associations) == 1482
assert len(compiled) == 1473"""
)

t = replace(
    t,
    """    c = compiled_index[index]

    assert (
        a["chronology_sha256"]
        == c["chronology_sha256"]
    )""",
    """    old_index = a["previous_chronology_index"]
    c = compiled_index.get(old_index)

    if old_index is not None:
        assert c is not None

        assert (
            a["previous_chronology_sha256"]
            == c["chronology_sha256"]
        )

        assert sorted(a["artifact_ids"]) == sorted(
            c["artifact_ids"]
        )"""
)

t = replace(
    t,
    '        "selected_source_sha256": selected.get("sha256"),',
    '''        "selected_source_sha256": selected.get("sha256"),
        "previous_chronology_index": old_index,
        "previous_chronology_sha256":
            a["previous_chronology_sha256"],'''
)

t = replace(
    t,
    'selected.get("representation") != "expanded_latex"',
    'selected.get("representation") not in {"expanded_latex", "original_latex"}'
)

t = replace(
    t,
    """    else:
        pdfs = [""",
    """    elif c is None:
        disposition = "incremental_compiled_review_required"

    else:
        pdfs = ["""
)

t = replace(
    t,
    "assert len(output) == 1473",
    "assert len(output) == 1482"
)

t = replace(
    t,
    '    "historical_entries": len(output),',
    '''    "total_entries": len(output),
    "historical_entries": 1473,
    "incremental_entries": 9,''',
)

# Validate Python syntax before creating either script.

compile(s, str(association_target), "exec")
compile(t, str(recovery_target), "exec")

with association_target.open("x") as f:
    f.write(s)

with recovery_target.open("x") as f:
    f.write(t)

print("Created:", association_target)
print("Created:", recovery_target)
print("Historical implementations preserved.")

