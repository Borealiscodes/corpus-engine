#!/usr/bin/env python3

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "catalogue/catalogue-data.json"
OUTPUT = ROOT / "observatory/shared"
BATCH_SIZE = 40
ROOM_SIZE = 12

OUTPUT.mkdir(parents=True, exist_ok=True)
(OUTPUT / "records").mkdir(exist_ok=True)

data = json.loads(SOURCE.read_text())
records = data["records"]

assert len({r["id"] for r in records}) == len(records)


def write_json(path, value):
    path.write_text(
        json.dumps(
            value,
            ensure_ascii=False,
            separators=(",", ":")
        ),
        encoding="utf-8"
    )


index = []
locations = {}
collections = defaultdict(list)

for offset in range(0, len(records), BATCH_SIZE):
    batch = records[offset:offset + BATCH_SIZE]
    number = offset // BATCH_SIZE
    filename = f"records/{number:04d}.json"

    write_json(OUTPUT / filename, batch)

    for record in batch:
        mid = record["id"]
        locations[mid] = filename

        entry = {
            "id": mid,
            "title": record["title"],
            "date": record.get("date"),
            "classified": record.get("classified", False),
            "programmes": record.get("programmes", []),
            "structural_concepts":
                record.get("structural_concepts", []),
            "domains":
                record.get("labels", {}).get("domains", []),
            "record_file": filename
        }

        index.append(entry)

        for programme in entry["programmes"]:
            collections[
                ("programmes", programme)
            ].append(mid)

        for concept in entry["structural_concepts"]:
            collections[
                ("concepts", concept)
            ].append(mid)

        for domain in entry["domains"]:
            collections[
                ("disciplines", domain)
            ].append(mid)

        year = str(entry["date"] or "Unknown")[:4]
        collections[("chronology", year)].append(mid)

        if not entry["classified"]:
            collections[
                ("special", "Awaiting classification")
            ].append(mid)

collections[("special", "Recent manuscripts")] = [
    r["id"] for r in records[:80]
]

write_json(OUTPUT / "index.json", index)
write_json(OUTPUT / "locations.json", locations)

rooms = {}


def make_room(room_id, title, parent=None):
    rooms[room_id] = {
        "id": room_id,
        "title": title,
        "parent": parent,
        "doors": [],
        "manuscripts": []
    }
    return rooms[room_id]


def connect(source, destination):
    if destination not in rooms[source]["doors"]:
        rooms[source]["doors"].append(destination)


make_room("entrance", "Central Research Library")

wings = {
    "programmes": "Research Programmes",
    "concepts": "Structural Concepts",
    "disciplines": "Disciplinary Collections",
    "chronology": "Chronological Archive",
    "special": "Special Collections"
}

for wing, title in wings.items():
    make_room(wing, title, "entrance")
    connect("entrance", wing)

for wing in wings:
    groups = sorted(
        [
            (label, list(dict.fromkeys(ids)))
            for (category, label), ids in collections.items()
            if category == wing
        ],
        key=lambda item: (-len(item[1]), item[0])
    )

    # Divide large directories into navigable galleries.
    for offset in range(0, len(groups), ROOM_SIZE):
        page = offset // ROOM_SIZE
        directory = f"{wing}-directory-{page}"

        make_room(
            directory,
            f"{wings[wing]} — Directory {page + 1}",
            wing
        )

        if page == 0:
            connect(wing, directory)
        else:
            previous = f"{wing}-directory-{page - 1}"
            connect(previous, directory)
            connect(directory, previous)

        for j, (label, ids) in enumerate(
            groups[offset:offset + ROOM_SIZE]
        ):
            collection_id = f"{wing}-{offset + j}"

            make_room(
                collection_id,
                f"{label} ({len(ids)})",
                directory
            )
            connect(directory, collection_id)

            for start in range(0, len(ids), ROOM_SIZE):
                number = start // ROOM_SIZE
                gallery = f"{collection_id}-gallery-{number}"

                room = make_room(
                    gallery,
                    f"{label} — Gallery {number + 1}",
                    collection_id
                )

                room["manuscripts"] = ids[
                    start:start + ROOM_SIZE
                ]

                if number == 0:
                    connect(collection_id, gallery)
                else:
                    previous = (
                        f"{collection_id}-gallery-{number - 1}"
                    )
                    connect(previous, gallery)
                    connect(gallery, previous)

for room in rooms.values():
    assert all(d in rooms for d in room["doors"])
    assert all(m in locations for m in room["manuscripts"])

write_json(
    OUTPUT / "world.json",
    {
        "version": "observatory-world-v1",
        "entrance": "entrance",
        "rooms": rooms
    }
)

write_json(
    OUTPUT / "manifest.json",
    {
        "author": data.get("author", "Flyxion"),
        "manuscripts": len(records),
        "classified": sum(
            bool(r.get("classified")) for r in records
        ),
        "record_batches":
            (len(records) + BATCH_SIZE - 1) // BATCH_SIZE,
        "collections": len(collections),
        "rooms": len(rooms),
        "batch_size": BATCH_SIZE,
        "room_size": ROOM_SIZE
    }
)

print(f"Manuscripts: {len(records):,}")
print(f"Collections: {len(collections):,}")
print(f"Spatial rooms: {len(rooms):,}")
print(f"Output: {OUTPUT}")
