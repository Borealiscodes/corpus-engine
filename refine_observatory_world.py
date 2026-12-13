#!/usr/bin/env python3

import json
import re
from collections import defaultdict, deque
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = ROOT / "observatory/shared"

SOURCE = SHARED / "world.json"
OUTPUT = SHARED / "world-v2.json"

FANOUT = 10

original = json.loads(SOURCE.read_text())
world = deepcopy(original)
rooms = world["rooms"]

original_ids = set(rooms)


def connect(a, b):
    if b not in rooms[a]["doors"]:
        rooms[a]["doors"].append(b)


def disconnect(a, b):
    rooms[a]["doors"] = [
        d for d in rooms[a]["doors"] if d != b
    ]


def make_hall(rid, title, parent):
    assert rid not in rooms

    rooms[rid] = {
        "id": rid,
        "title": title,
        "parent": parent,
        "doors": [],
        "manuscripts": [],
        "kind": "distribution_hall"
    }


groups = defaultdict(list)

for rid in sorted(original_ids):
    match = re.fullmatch(
        r"(.+)-(gallery|directory)-(\d+)",
        rid
    )

    if match:
        prefix, kind, number = match.groups()

        groups[(prefix, kind)].append(
            (int(number), rid)
        )


def distribute(parent, members, kind, level=0):
    if len(members) <= FANOUT:
        for rid in members:
            connect(parent, rid)
            rooms[rid]["parent"] = parent
        return

    # Increase group capacity until the number of
    # distribution halls fits within the fanout.
    capacity = FANOUT

    while (
        len(members) + capacity - 1
    ) // capacity > FANOUT:
        capacity *= FANOUT

    for start in range(0, len(members), capacity):
        chunk = members[start:start + capacity]

        hall = (
            f"{parent}-distribution-"
            f"{kind}-{level}-{start}"
        )

        first = rooms[chunk[0]]["title"]
        last = rooms[chunk[-1]]["title"]

        title = (
            f"{first} through {last}"
            if first != last else first
        )

        make_hall(hall, title, parent)
        connect(parent, hall)

        distribute(
            hall,
            chunk,
            kind,
            level + 1
        )


refined = 0

for (prefix, kind), entries in sorted(groups.items()):
    if prefix not in rooms:
        continue

    entries.sort()
    members = [rid for _, rid in entries]

    if len(members) <= 1:
        continue

    # Preserve sequential gallery connections.
    # Replace the original entrance to the chain
    # with a bounded hierarchical directory.
    for rid in members:
        disconnect(prefix, rid)

    distribute(prefix, members, kind)
    refined += 1


def distances(graph, entrance):
    result = {}
    queue = deque([(entrance, 0)])

    while queue:
        rid, depth = queue.popleft()

        if rid in result:
            continue

        result[rid] = depth

        room = graph[rid]
        neighbours = list(room["doors"])

        if room.get("parent"):
            neighbours.append(room["parent"])

        for neighbour in neighbours:
            assert neighbour in graph

            if neighbour not in result:
                queue.append((neighbour, depth + 1))

    return result


def placements(graph):
    return {
        (rid, mid)
        for rid, room in graph.items()
        for mid in room["manuscripts"]
    }


def occupancy(graph):
    return max(
        len(r["doors"])
        + len(r["manuscripts"])
        + bool(r.get("parent"))
        for r in graph.values()
    )


before = distances(
    original["rooms"],
    original["entrance"]
)

after = distances(
    rooms,
    world["entrance"]
)

assert len(after) == len(rooms)
assert original_ids <= set(rooms)
assert placements(original["rooms"]) == placements(rooms)

old_depth = max(before.values())
new_depth = max(after.values())

old_mean = sum(before.values()) / len(before)

new_mean = (
    sum(after[rid] for rid in original_ids)
    / len(original_ids)
)

world["version"] = "observatory-world-v2"
world["topology"] = {
    "method": "hierarchical_distribution",
    "fanout": FANOUT,
    "original_rooms": len(original_ids),
    "distribution_halls": len(rooms) - len(original_ids),
    "refined_collections": refined
}

OUTPUT.write_text(
    json.dumps(
        world,
        ensure_ascii=False,
        separators=(",", ":")
    ),
    encoding="utf-8"
)

print("\nOBSERVATORY TOPOLOGY REFINEMENT")
print("=" * 60)

print(f"{'Property':30s} {'Before':>12s} {'After':>12s}")

for label, a, b in [
    ("Rooms", len(original_ids), len(rooms)),
    ("Reachable rooms", len(before), len(after)),
    ("Maximum depth", old_depth, new_depth),
    ("Maximum occupancy",
     occupancy(original["rooms"]),
     occupancy(rooms)),
    ("Manuscript placements",
     len(placements(original["rooms"])),
     len(placements(rooms)))
]:
    print(f"{label:30s} {a:12,d} {b:12,d}")

print(
    f"{'Mean original-room depth':30s}"
    f" {old_mean:12.3f} {new_mean:12.3f}"
)

print(f"\nRefined collections: {refined}")
print(f"Distribution halls: {len(rooms)-len(original_ids)}")

print("\nDeepest refined rooms")

for rid, depth in sorted(
    after.items(),
    key=lambda item: -item[1]
)[:10]:
    print(f"{depth:4d}  {rooms[rid]['title']}")

print(f"\nWritten: {OUTPUT}")
print("PASS: All original manuscript placements preserved")
