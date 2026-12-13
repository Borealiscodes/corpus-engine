#!/usr/bin/env python3

import json
import hashlib
from collections import defaultdict, Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = ROOT / "observatory/shared"

source = SHARED / "world-v2.json"

if not source.exists():
    source = SHARED / "world.json"

world = json.loads(source.read_text(encoding="utf-8"))
index = json.loads(
    (SHARED / "index.json").read_text(encoding="utf-8")
)

rooms = world["rooms"]
records = {entry["id"]: entry for entry in index}
entrance = world["entrance"]

children = defaultdict(list)

for rid, room in rooms.items():
    parent = room.get("parent")

    if parent in rooms:
        children[parent].append(rid)


def stable_rank(room_id, manuscript_id):
    return hashlib.sha256(
        f"{room_id}:{manuscript_id}".encode()
    ).hexdigest()


def representatives(ids, room_id, limit):
    candidates = sorted(
        set(ids),
        key=lambda mid: stable_rank(room_id, mid)
    )

    selected = []
    covered = set()

    # Prefer diversity of programme membership.
    for mid in candidates:
        programmes = set(
            records[mid].get("programmes", [])
        )

        if programmes - covered:
            selected.append(mid)
            covered.update(programmes)

        if len(selected) >= limit:
            return selected

    selected_set = set(selected)

    for mid in candidates:
        if mid not in selected_set:
            selected.append(mid)

        if len(selected) >= limit:
            break

    return selected


def descendant_manuscripts(rid):
    visited = set()
    result = set()
    queue = deque([rid])

    while queue:
        current = queue.popleft()

        if current in visited:
            continue

        visited.add(current)

        result.update(
            rooms[current]["manuscripts"]
        )

        queue.extend(children[current])

    return result


def nearby_manuscripts(rid, minimum):
    visited = set()
    result = set()
    queue = deque([rid])

    while queue and len(result) < minimum:
        current = queue.popleft()

        if current in visited:
            continue

        visited.add(current)
        room = rooms[current]

        result.update(room["manuscripts"])

        queue.extend(room["doors"])

        if room.get("parent"):
            queue.append(room["parent"])

    return result


for rid, room in rooms.items():
    original = set(room["manuscripts"])

    if rid == entrance:
        minimum = 24
        candidates = set(records)

    elif room.get("kind") == "distribution_hall":
        minimum = 10
        candidates = descendant_manuscripts(rid)

    elif original:
        minimum = 6
        candidates = descendant_manuscripts(rid)

    else:
        minimum = 12
        candidates = descendant_manuscripts(rid)

    needed = max(0, minimum-len(original))

    candidates -= original

    if len(candidates) < needed:
        candidates.update(
            nearby_manuscripts(
                rid, minimum+len(original)
            )
        )

    candidates -= original

    exhibitions = representatives(
        candidates,
        rid,
        needed
    )

    room["exhibitions"] = exhibitions

    room["display_manuscripts"] = list(
        dict.fromkeys(
            room["manuscripts"] + exhibitions
        )
    )


assert all(
    room["display_manuscripts"]
    for room in rooms.values()
)

assert all(
    mid in records
    for room in rooms.values()
    for mid in room["display_manuscripts"]
)

assert all(
    set(room["manuscripts"])
    <= set(room["display_manuscripts"])
    for room in rooms.values()
)

world["version"] = "observatory-world-v3"

world["exhibition_policy"] = {
    "method": "deterministic_representative_selection",
    "canonical_memberships_preserved": True,
    "entrance_target": 24,
    "distribution_target": 10,
    "gallery_target": 6,
    "other_room_target": 12
}

output = SHARED / "world-v3.json"

output.write_text(
    json.dumps(
        world,
        ensure_ascii=False,
        separators=(",", ":")
    ),
    encoding="utf-8"
)

print("\nINHABITED LIBRARY")
print("="*48)

print(f"Rooms: {len(rooms):,}")

print(
    "Original manuscript placements:",
    f"{sum(len(r['manuscripts']) for r in rooms.values()):,}"
)

print(
    "Additional exhibitions:",
    f"{sum(len(r['exhibitions']) for r in rooms.values()):,}"
)

print(
    "Total readable placements:",
    f"{sum(len(r['display_manuscripts']) for r in rooms.values()):,}"
)

print(
    "Entrance manuscripts:",
    len(rooms[entrance]["display_manuscripts"])
)

print("\nReadable manuscripts per room")

for count, frequency in sorted(
    Counter(
        len(r["display_manuscripts"])
        for r in rooms.values()
    ).items()
):
    print(f"{count:4d} manuscripts: {frequency:6d} rooms")

print(f"\nWritten: {output}")
print("PASS: Every room contains readable manuscripts")
