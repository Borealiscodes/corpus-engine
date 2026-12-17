import os
import json
import hashlib

from pathlib import Path
from collections import Counter

HOME = Path.home()

ROOT = Path("experiments/compiled-artifact-reconciliation")
CACHE = ROOT / "texts/bibliography-cache"
OUTPUT = ROOT / "registry/bibliography-inventory-v1.jsonl"
SUMMARY = ROOT / "registry/bibliography-inventory-v1-summary.json"

assert not OUTPUT.exists()
assert not SUMMARY.exists()

CACHE.mkdir(parents=True, exist_ok=True)

EXCLUDED = {
    ".git", ".cache", ".local", ".venv",
    ".cargo", ".rustup", ".lake",
    "node_modules", "__pycache__", "snap",
    "flyxion-corpus", "bibliography-cache",
}

records = []
errors = []
unique = set()
counts = Counter()

for directory, dirs, files in os.walk(HOME):
    dirs[:] = sorted(
        d for d in dirs
        if d not in EXCLUDED
        and not d.startswith(".")
    )

    for name in sorted(files):
        path = Path(directory) / name
        ext = path.suffix.lower()

        if ext not in {".bib", ".bbl"}:
            continue

        try:
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()

            cached = CACHE / f"{digest}{ext}"

            if not cached.exists():
                cached.write_bytes(data)

            assert hashlib.sha256(
                cached.read_bytes()
            ).hexdigest() == digest

            unique.add((digest, ext))
            counts[ext] += 1

            records.append({
                "version": "bibliography-inventory-v1",
                "source_path": str(path),
                "relative_path": str(path.relative_to(HOME)),
                "filename": name,
                "extension": ext,
                "sha256": digest,
                "bytes": len(data),
                "cache_path": str(cached),
                "mtime_ns": path.stat().st_mtime_ns,
                "manuscript_association_verified": False,
                "historical_revision_verified": False,
            })

        except OSError as exc:
            errors.append({
                "path": str(path),
                "error": str(exc),
            })

records.sort(key=lambda r: r["source_path"])

with OUTPUT.open("x") as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

summary = {
    "version": "bibliography-inventory-v1",
    "physical_files": len(records),
    "unique_content_hashes": len({
        r["sha256"] for r in records
    }),
    "unique_cached_representations": len(unique),
    "physical_files_by_extension": dict(counts),
    "unique_files_by_extension": dict(
        Counter(ext for _, ext in unique)
    ),
    "physical_bytes": sum(r["bytes"] for r in records),
    "cached_bytes": sum(
        (CACHE / f"{digest}{ext}").stat().st_size
        for digest, ext in unique
    ),
    "inventory_sha256": hashlib.sha256(
        OUTPUT.read_bytes()
    ).hexdigest(),
    "excluded_directories": sorted(EXCLUDED),
    "read_errors": errors,
    "verified_manuscript_associations": 0,
}

with SUMMARY.open("x") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))

