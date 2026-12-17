#!/usr/bin/env python3

import json
import re
import hashlib
from pathlib import Path
from collections import Counter
from functools import lru_cache

HOME = Path.home()
CORPUS = HOME / "flyxion-corpus"

BASE = Path("experiments/comprehensive-topic-geometry")
REG = BASE / "registry"
CACHE = BASE / "texts/expanded-latex"

CHRON = HOME / "corpus-inventory/chronology/derived"

OUTPUT = REG / "full-latex-recovery-v2.jsonl"

CACHE.mkdir(parents=True, exist_ok=True)


def load(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def sha(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=None)
def digest(path):
    return sha(path.read_bytes())


def cache(text):
    data = text.encode("utf-8")
    h = sha(data)
    path = CACHE / f"{h}.tex"

    if not path.exists():
        path.write_bytes(data)

    assert digest(path) == h
    return str(path), h


# Recognize ordinary inclusion commands and two-argument
# commands supplied by the import package.
#
# This remains a lexical resolver, not a TeX interpreter.

DEPENDENCY = re.compile(
    r"\\(?P<simple>input|include|subfile)"
    r"\s*\{(?P<name>[^{}]+)\}"
    r"|"
    r"\\(?P<compound>import|subimport|inputfrom|"
    r"subinputfrom|includefrom|subincludefrom)"
    r"\s*\{(?P<directory>[^{}]*)\}"
    r"\s*\{(?P<filename>[^{}]+)\}"
)

PROTECTED = re.compile(
    r"\\begin\{(?P<env>verbatim\*?|lstlisting|minted)\}"
    r".*?\\end\{(?P=env)\}"
    r"|\\verb\*?(?P<delimiter>[^a-zA-Z\s])"
    r".*?(?P=delimiter)"
    r"|(?<!\\)%[^\n]*",
    re.S
)

TOKEN = re.compile(
    PROTECTED.pattern + "|" + DEPENDENCY.pattern,
    re.S
)



# Recognize conditional, single-argument inclusion macros.
# Example:
# \newcommand{\chap}[1]{\IfFileExists{chapters/#1.tex}
#     {\input{chapters/#1}}{}}

CONDITIONAL_INCLUDE = re.compile(
    r"\\(?:newcommand|renewcommand)\*?"
    r"\s*\{\s*\\(?P<macro>[A-Za-z@]+)\s*\}"
    r"\s*\[1\]\s*\{"
    r"\s*\\IfFileExists"
    r"\s*\{(?P<test>[^{}]+)\}"
    r"\s*\{"
    r"\s*\\input\s*\{(?P<target>[^{}]+)\}"
    r"\s*\}"
    r"\s*\{\s*\}"
    r"\s*\}"
)


def normalize_conditional_includes(text):

    macros = {}

    def register(match):

        test = match.group("test")
        target = match.group("target")

        if "#1" not in target:
            return match.group(0)

        if test not in (target, target + ".tex"):
            return match.group(0)

        macros[match.group("macro")] = target

        return (
            "\n% RECOVERY: recognized conditional inclusion "
            + match.group("macro") + "\n"
        )

    # Preserve comments and literal code while discovering
    # inclusion definitions.

    definitions = re.compile(
        PROTECTED.pattern + "|" + CONDITIONAL_INCLUDE.pattern,
        re.S
    )

    def discover(match):
        if match.group("macro"):
            return register(match)
        return match.group(0)

    text = definitions.sub(discover, text)

    if not macros:
        return text

    names = "|".join(
        re.escape(name)
        for name in sorted(macros, key=len, reverse=True)
    )

    invocation = re.compile(
        PROTECTED.pattern
        + r"|\\(?P<invocation>" + names + r")"
        + r"(?![A-Za-z@])"
        + r"\s*\{(?P<argument>[^{}]+)\}",
        re.S
    )

    def substitute(match):

        name = match.group("invocation")

        if not name:
            return match.group(0)

        target = macros[name].replace(
            "#1", match.group("argument").strip()
        )

        return "\\input{" + target + "}"

    return invocation.sub(substitute, text)


def source_candidates(artifact, document):

    paths = set()

    for raw in (
        artifact.get("paths", [])
        + document.get("paths", [])
    ):
        p = Path(raw).expanduser()

        if p.is_absolute():
            paths.add(p)
            continue

        paths.add(CORPUS / p)
        paths.add(HOME / p)

        if p.parts[:2] in (
            ("imports", "local"),
            ("imports", "remote"),
            ("sources", "standardgalactic"),
        ):
            paths.add(HOME.joinpath(*p.parts[2:]))

    return sorted(
        paths,
        key=lambda p: (
            "cache" in p.parts,
            p.is_relative_to(CORPUS),
            str(p),
        )
    )


def expand(path, root, manifest, missing, stack=()):

    path = path.resolve()

    if path in stack:
        missing.append({
            "dependency": str(path),
            "reason": "circular_dependency",
        })

        return (
            "\n% RECOVERY WARNING: circular dependency "
            + str(path) + "\n"
        )

    raw = path.read_bytes()

    manifest[str(path)] = {
        "sha256": sha(raw),
        "bytes": len(raw),
    }

    text = raw.decode("utf-8", errors="replace")
    text = normalize_conditional_includes(text)

    def substitute(match):

        simple = match.group("simple")
        compound = match.group("compound")

        # Preserve comments and literal code environments.
        if not simple and not compound:
            return match.group(0)

        if simple:
            name = Path(match.group("name").strip())

            locations = [
                path.parent / name,
                root / name,
            ]

        else:
            directory = Path(
                match.group("directory").strip()
            )

            name = Path(
                match.group("filename").strip()
            )

            locations = [
                path.parent / directory / name,
                root / directory / name,
            ]

        candidates = []

        for candidate in locations:
            candidates.append(candidate)

            if not candidate.suffix:
                candidates.append(
                    candidate.with_suffix(".tex")
                )

        for candidate in candidates:

            if candidate.is_file():

                content = expand(
                    candidate,
                    root,
                    manifest,
                    missing,
                    stack + (path,)
                )

                # Strip the document wrapper of subfiles.
                if simple == "subfile":
                    body = re.search(
                        r"\\begin\s*\{document\}(.*?)"
                        r"\\end\s*\{document\}",
                        content,
                        re.S
                    )

                    if body:
                        content = body.group(1)

                return (
                    "\n% BEGIN RECOVERED SOURCE: "
                    + str(candidate) + "\n"
                    + content
                    + "\n% END RECOVERED SOURCE\n"
                )

        missing.append({
            "parent": str(path),
            "command": match.group(0),
            "reason": "unresolved_dependency",
            "searched_paths": [
                str(p) for p in candidates
            ],
        })

        return (
            "\n% RECOVERY WARNING: unresolved dependency\n"
            + match.group(0)
            + "\n"
        )

    return TOKEN.sub(substitute, text)


artifacts = {
    r["artifact_id"]: r
    for r in load(CHRON / "unified-chronology-v7.jsonl")
}

documents = {
    r["id"]: r
    for r in load(
        Path(
            "experiments/representational-sufficiency/"
            "inventory-v4/documents.jsonl"
        )
    )
}

chronology_path = CHRON / "augmented-chronology-v11.jsonl"
chronology = load(chronology_path)
chronology_hash = digest(chronology_path)

assert len(chronology) == 1473

results = []

temporary = OUTPUT.with_suffix(".tmp")

with temporary.open("w", encoding="utf-8") as out:

    for index, entry in enumerate(chronology, 1):

        result = {
            "version": "full-latex-recovery-v2",
            "chronology_sha256": chronology_hash,
            "chronology_index": index,
            "title": entry["title"],
            "chronological_start": entry.get(
                "chronological_start"
            ),
            "artifact_ids": entry["artifact_ids"],
            "attempts": [],
            "selected": None,
        }

        tex_artifacts = [
            artifacts[aid]
            for aid in entry["artifact_ids"]
            if artifacts[aid]["artifact_type"]
            == "latex_document"
        ]

        for artifact in tex_artifacts:

            document = documents.get(
                artifact.get("document_id"), {}
            )

            expected = artifact.get("file_sha256")

            for master in source_candidates(
                artifact, document
            ):

                if not master.is_file():
                    continue

                try:
                    if digest(master) != expected:
                        continue

                    manifest = {}
                    missing = []

                    expanded = expand(
                        master,
                        master.parent,
                        manifest,
                        missing
                    )

                    cache_path, cache_hash = cache(
                        expanded
                    )

                    attempt = {
                        "artifact_id": artifact["artifact_id"],
                        "document_id": artifact.get(
                            "document_id"
                        ),
                        "master_path": str(master),
                        "master_sha256": expected,
                        "dependency_manifest": manifest,
                        "dependency_count": len(manifest) - 1,
                        "missing_dependencies": missing,
                        "expanded_latex_path": cache_path,
                        "expanded_latex_sha256": cache_hash,
                        "expanded_bytes": len(
                            expanded.encode("utf-8")
                        ),
                        "historical_master_hash_match": True,
                        "historical_dependency_versions_verified": False,
                        "textual_completeness_verified": False,
                        "status": (
                            "partial_dependency_resolution"
                            if missing else
                            "no_unresolved_detected_dependencies"
                        ),
                    }

                except Exception as exc:

                    attempt = {
                        "artifact_id": artifact["artifact_id"],
                        "master_path": str(master),
                        "status": "recovery_error",
                        "error": repr(exc),
                    }

                result["attempts"].append(attempt)

        successful = [
            a for a in result["attempts"]
            if a["status"] != "recovery_error"
        ]

        if successful:

            selected = min(
                successful,
                key=lambda a: (
                    len(a["missing_dependencies"]),
                    "cache" in Path(
                        a["master_path"]
                    ).parts,
                    -a["dependency_count"],
                )
            )

            result["selected"] = selected
            result["status"] = selected["status"]

        elif tex_artifacts:
            result["status"] = "latex_recovery_failed"

        else:
            result["status"] = "pdf_only"

        results.append(result)

        out.write(
            json.dumps(result, ensure_ascii=False) + "\n"
        )
        out.flush()

        print(
            f"[{index}/{len(chronology)}]",
            result["status"],
            entry["title"],
            flush=True
        )

assert len(results) == len(chronology)

temporary.replace(OUTPUT)

summary = {
    "chronological_entries": len(results),
    "chronology_sha256": chronology_hash,
    "recovery_status": dict(
        Counter(r["status"] for r in results)
    ),
    "selected_modular_manuscripts": sum(
        bool(r["selected"])
        and r["selected"]["dependency_count"] > 0
        for r in results
    ),
    "unresolved_dependency_references": sum(
        len(r["selected"]["missing_dependencies"])
        for r in results
        if r["selected"]
    ),
}

summary_path = REG / "full-latex-recovery-v2-summary.json"

summary_path.write_text(
    json.dumps(summary, indent=2) + "\n"
)

print("\n=== FULL LATEX RECOVERY ===")
print(json.dumps(summary, indent=2))
