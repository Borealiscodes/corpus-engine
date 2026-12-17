#!/usr/bin/env python3

import hashlib
import json
import subprocess
import unicodedata

from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("experiments/compiled-artifact-reconciliation")
INVENTORY = Path.home() / "corpus-inventory/chronology"

ORIGINAL = Path(
    "experiments/comprehensive-topic-geometry/"
    "registry/pdf-text-registry.jsonl"
)

CACHE = ROOT / "texts/supplementary-pdf-cache"
REGISTRY = ROOT / "registry/supplementary-pdf-fulltext-v1.jsonl"
SUMMARY = ROOT / "registry/supplementary-pdf-fulltext-v1-summary.json"

VERSION = "supplementary-pdf-fulltext-v1"


def load(path):
    with path.open() as f:
        return [
            json.loads(line)
            for line in f
            if line.strip()
        ]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def atomic_write(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def main():
    inventory = load(
        INVENTORY / "artifacts/local-pdf-inventory.jsonl"
    )

    original = {
        r["pdf_sha256"]
        for r in load(ORIGINAL)
    }

    relationships = defaultdict(list)

    for r in load(
        INVENTORY / "relationships/pdf-manuscript-candidates.jsonl"
    ):
        relationships[r["pdf_sha256"]].append(r)

    pending = sorted(
        (r for r in inventory if r["sha256"] not in original),
        key=lambda r: r["sha256"]
    )

    CACHE.mkdir(parents=True, exist_ok=True)
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)

    results = []

    for i, item in enumerate(pending, 1):
        h = item["sha256"]
        candidates = relationships[h]

        if any(r.get("correspondence_verified") for r in candidates):
            classification = "verified_correspondence"
        elif any(r.get("title_supported") for r in candidates):
            classification = "title_supported_unverified"
        elif candidates:
            classification = "other_candidate_evidence"
        else:
            classification = "no_candidate_relationship"

        output = CACHE / f"{h}.txt"
        metadata = CACHE / f"{h}.json"

        print(
            f"[{i}/{len(pending)}] {h[:16]} "
            f"{classification}",
            flush=True
        )

        if output.exists() and metadata.exists():
            record = json.loads(metadata.read_text())

            if (
                record.get("version") == VERSION
                and record.get("pdf_sha256") == h
                and record.get("text_sha256") == file_hash(output)
                and record.get("status") in {
                    "extracted", "short_text"
                }
            ):
                results.append(record)
                continue

        record = {
            "version": VERSION,
            "artifact_id": f"pdf:{h}",
            "pdf_sha256": h,
            "paths": item["paths"],
            "classification": classification,
            "candidate_relationships": candidates,
            "verified_source_path": None,
            "path_errors": [],
            "text_path": None,
            "text_sha256": None,
            "textual_completeness_verified": False,
            "chronology_admission_authorized": False,
        }

        source = None

        for p in item["paths"]:
            path = Path(p)

            try:
                if file_hash(path) == h:
                    source = path
                    break

                record["path_errors"].append({
                    "path": p,
                    "error": "hash_mismatch"
                })

            except OSError as exc:
                record["path_errors"].append({
                    "path": p,
                    "error": str(exc)
                })

        if source is None:
            record["status"] = "source_unavailable"

        else:
            record["verified_source_path"] = str(source)

            try:
                proc = subprocess.run(
                    [
                        "pdftotext",
                        "-enc", "UTF-8",
                        str(source),
                        "-"
                    ],
                    capture_output=True,
                    timeout=180
                )

                record["stderr"] = proc.stderr.decode(
                    "utf-8", errors="replace"
                )

                if proc.returncode != 0:
                    record["status"] = "extraction_failed"

                else:
                    text = proc.stdout.decode(
                        "utf-8", errors="replace"
                    )

                    text = unicodedata.normalize("NFC", text)
                    text = text.replace("\u00ad", "")
                    text = text.replace("\x00", "")

                    data = text.encode("utf-8")
                    words = len(text.split())
                    pages = text.split("\f")

                    if pages and not pages[-1].strip():
                        pages.pop()

                    atomic_write(output, data)

                    record.update({
                        "status": (
                            "extracted"
                            if words >= 100
                            else "short_text"
                        ),
                        "text_path": str(output),
                        "text_sha256": sha256(data),
                        "characters": len(text),
                        "bytes": len(data),
                        "words": words,
                        "extracted_page_segments": len(pages),
                        "nonempty_page_segments": sum(
                            bool(p.strip()) for p in pages
                        ),
                        "replacement_characters": text.count("\ufffd"),
                    })

            except (OSError, subprocess.TimeoutExpired) as exc:
                record["status"] = "extraction_failed"
                record["error"] = str(exc)

        atomic_write(
            metadata,
            json.dumps(
                record, ensure_ascii=False, indent=2
            ).encode("utf-8")
        )

        results.append(record)

    assert len(results) == len(pending)
    assert len({r["pdf_sha256"] for r in results}) == len(results)
    assert not ({r["pdf_sha256"] for r in results} & original)

    registry_data = "".join(
        json.dumps(r, ensure_ascii=False) + "\n"
        for r in results
    ).encode("utf-8")

    atomic_write(REGISTRY, registry_data)

    summary = {
        "version": VERSION,
        "inventory_artifacts": len(inventory),
        "original_extraction_artifacts": len(original),
        "supplementary_artifacts": len(results),
        "statuses": dict(Counter(
            r["status"] for r in results
        )),
        "classifications": dict(Counter(
            r["classification"] for r in results
        )),
        "total_words": sum(
            r.get("words", 0) for r in results
        ),
        "total_bytes": sum(
            r.get("bytes", 0) for r in results
        ),
        "replacement_characters": sum(
            r.get("replacement_characters", 0)
            for r in results
        ),
        "registry_sha256": sha256(registry_data),
        "historical_records_modified": 0,
        "chronology_admissions": 0,
        "paid_inference_requests": 0,
    }

    atomic_write(
        SUMMARY,
        json.dumps(summary, indent=2).encode("utf-8")
    )

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

