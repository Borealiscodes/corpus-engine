#!/usr/bin/env python3

import hashlib
import json
import os
from pathlib import Path
from collections import defaultdict

PAPER = Path(__file__).resolve().parent.parent
ROOT = PAPER.parents[1]
AUDIT = PAPER / "audit"

alias_report = json.loads(
    (AUDIT / "hash-alias-audit.json").read_text()
)

remaining = alias_report["remaining"]

targets = {
    "5aa9bb20a3315d42fe183141eb04c237156ea4a70834b5c9147a2343db2fb286",
    "8af6bfb6d8a1c991616c0bb8ea25b6d277702e479b60a56717e369280d502127",
    "8dc5e300c1d3e0d873ee34428a408032699c2564ceae0d25ba391c87be250592",
    "970aa74c0a90ef7482477cf803618e776e173c007bf957f635f1015bfcfef0e6",
    "b72cee6a08340f32453bddf82ebd06b54673ab9034f7bb98584e4e76d26506b2",
}

roots = [
    ROOT / "experiments",
    ROOT / "models",
    ROOT / "tokenizers",
    Path.home() / ".cache/huggingface",
    Path.home() / ".cache/nomic",
    Path.home() / ".ollama/models",
]

matches = defaultdict(list)
seen = set()
errors = []
scanned = 0
bytes_hashed = 0


def sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            digest.update(block)

    return digest.hexdigest()


def scan(root):
    global scanned, bytes_hashed

    if not root.exists():
        print("Unavailable:", root)
        return

    print("Searching:", root, flush=True)

    for directory, subdirs, filenames in os.walk(root):

        subdirs[:] = [
            d for d in subdirs
            if d not in {".git", "__pycache__"}
        ]

        for filename in filenames:
            path = Path(directory) / filename

            try:
                stat = path.stat()

                if not path.is_file():
                    continue

                identity = (stat.st_dev, stat.st_ino)

                if identity in seen:
                    continue

                seen.add(identity)

                digest = sha256(path)

                scanned += 1
                bytes_hashed += stat.st_size

                if digest in targets:
                    matches[digest].append(str(path))

                    print(
                        "MATCH",
                        digest,
                        path,
                        sep="\t",
                        flush=True,
                    )

                if scanned % 1000 == 0:
                    print(
                        "Scanned:",
                        scanned,
                        "files;",
                        round(bytes_hashed / 2**30, 3),
                        "GiB",
                        flush=True,
                    )

            except OSError as exc:
                errors.append({
                    "path": str(path),
                    "error": str(exc),
                })


for root in roots:
    scan(root)

report = {
    "search_roots": [str(p) for p in roots],
    "files_scanned": scanned,
    "bytes_hashed": bytes_hashed,
    "target_digests": sorted(targets),
    "resolved_digests": len(matches),
    "unresolved_digests": sorted(
        targets - set(matches)
    ),
    "matches": dict(matches),
    "errors": errors,
    "limitations": [
        "Search is restricted to the listed roots.",
        "Matching content establishes digest identity.",
        "Matching content does not establish historical use.",
        "Missing matches do not establish artifact destruction.",
    ],
}

destination = AUDIT / "remaining-digest-resolution.json"

destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

print()
print("Files scanned:", scanned)
print("GiB hashed:", round(bytes_hashed / 2**30, 3))
print("Resolved digests:", len(matches))
print("Unresolved digests:", len(targets - set(matches)))
print("Read errors:", len(errors))
print("Output:", destination)
