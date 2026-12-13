#!/usr/bin/env python3

import json
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "observatory/shared"


def load(name):
    return json.loads(
        (SHARED / name).read_text(encoding="utf-8")
    )


manifest = load("manifest.json")
index = load("index.json")
locations = load("locations.json")
world = load("world.json")

rooms = world["rooms"]
entrance = world["entrance"]

errors = []
warnings = []


def check(condition, message):
    if not condition:
        errors.append(message)


ids = [r["id"] for r in index]
known = set(ids)

check(len(ids) == len(known), "Duplicate manuscript IDs")
check(set(locations) == known, "Location index mismatch")
check(entrance in rooms, "Missing entrance")
check(
    manifest["manuscripts"] == len(index),
    "Manifest manuscript count mismatch"
)

# Validate record batches.

batch_files = sorted(set(locations.values()))
stored = Counter()

for filename in batch_files:
    path = SHARED / filename

    if not path.is_file():
        errors.append(f"Missing batch: {filename}")
        continue

    for record in load(filename):
        mid = record["id"]
        stored[mid] += 1

        check(
            locations.get(mid) == filename,
            f"Incorrect batch location: {mid}"
        )

check(set(stored) == known, "Stored manuscript coverage mismatch")

for mid, count in stored.items():
    check(count == 1, f"Duplicate stored record: {mid}")

for record in index:
    check(
        record["record_file"] == locations.get(record["id"]),
        f"Index location mismatch: {record['id']}"
    )

# Validate room references and manuscript placements.

placements = Counter()
edges = 0

for rid, room in rooms.items():
    check(room["id"] == rid, f"Room ID mismatch: {rid}")

    parent = room.get("parent")

    if parent:
        check(parent in rooms, f"Unknown parent: {rid}")

    for destination in room["doors"]:
        edges += 1
        check(
            destination in rooms,
            f"Broken door: {rid} -> {destination}"
        )

    for mid in room["manuscripts"]:
        placements[mid] += 1
        check(mid in known, f"Unknown manuscript: {mid}")

    check(
        len(room["manuscripts"]) ==
        len(set(room["manuscripts"])),
        f"Duplicate manuscript placement within {rid}"
    )

# Traverse the world using doors and parent transitions.

visited = set()
queue = deque([(entrance, 0)])
depths = {}

while queue:
    rid, depth = queue.popleft()

    if rid in visited or rid not in rooms:
        continue

    visited.add(rid)
    depths[rid] = depth

    room = rooms[rid]
    neighbours = list(room["doors"])

    if room.get("parent"):
        neighbours.append(room["parent"])

    for destination in neighbours:
        queue.append((destination, depth + 1))

unreachable = set(rooms) - visited
check(not unreachable, f"Unreachable rooms: {len(unreachable)}")

accessible = {
    mid
    for rid in visited
    for mid in rooms[rid]["manuscripts"]
}

missing = known - accessible

check(
    not missing,
    f"Spatially inaccessible manuscripts: {len(missing)}"
)

# Report structural properties.

print("\nRESEARCH OBSERVATORY VALIDATION")
print("=" * 48)

statistics = {
    "Manuscripts": len(index),
    "Stored records": sum(stored.values()),
    "Record batches": len(batch_files),
    "Rooms": len(rooms),
    "Reachable rooms": len(visited),
    "Explicit doors": edges,
    "Manuscript placements": sum(placements.values()),
    "Accessible manuscripts": len(accessible),
    "Maximum traversal depth": max(depths.values(), default=0),
    "Maximum room occupancy": max(
        (
            len(r["doors"])
            + len(r["manuscripts"])
            + bool(r.get("parent"))
            for r in rooms.values()
        ),
        default=0
    ),
}

for name, value in statistics.items():
    print(f"{name:30s} {value:>8,}")

print("\nPlacement multiplicity")

for multiplicity, count in sorted(
    Counter(placements.values()).items()
):
    print(f"{multiplicity:4d} locations: {count:6d} manuscripts")

print("\nDeepest rooms")

for rid, depth in sorted(
    depths.items(),
    key=lambda item: -item[1]
)[:10]:
    print(f"{depth:4d}  {rooms[rid]['title']}")

print(f"\nErrors: {len(errors)}")

for error in errors[:30]:
    print("ERROR:", error)

print(f"Warnings: {len(warnings)}")

if errors:
    raise SystemExit(1)

print("\nPASS: Observatory data integrity")
