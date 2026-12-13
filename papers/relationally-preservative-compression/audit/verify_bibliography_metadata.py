#!/usr/bin/env python3

import json
import re
import time
import unicodedata
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
from difflib import SequenceMatcher

PAPER = Path(__file__).resolve().parent.parent

source = (PAPER / "references.bib").read_text(
    encoding="utf-8"
)

entries = re.split(
    r"(?m)(?=^@\w+\s*\{)",
    source,
)

records = []


def normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = text.casefold()

    return re.sub(r"[^a-z0-9]", "", text)


for entry in entries:
    key = re.search(
        r"@\w+\s*\{\s*([^,\s]+)",
        entry,
    )

    if not key:
        continue

    identifier = key.group(1)

    doi = re.search(
        r"\bdoi\s*=\s*\{([^}]+)\}",
        entry,
        re.I,
    )

    if not doi:
        records.append({
            "key": identifier,
            "status": "requires-non-doi-review",
        })
        continue

    doi = doi.group(1).strip()

    # Capture title fields up to the following BibTeX field.
    title = re.search(
        r"\btitle\s*=\s*\{(.*?)\},\s*\n\s*\w+\s*=",
        entry,
        re.S | re.I,
    )

    year = re.search(
        r"\byear\s*=\s*\{?(\d{4})",
        entry,
        re.I,
    )

    record = {
        "key": identifier,
        "doi": doi,
    }

    try:
        url = (
            "https://api.crossref.org/works/"
            + quote(doi, safe="")
        )

        request = Request(
            url,
            headers={
                "User-Agent": (
                    "ManuscriptBibliographyAudit/1.0"
                )
            },
        )

        with urlopen(request, timeout=30) as response:
            metadata = json.load(response)["message"]

        remote_title = metadata.get("title", [""])[0]

        remote_year = (
            metadata.get("issued", {})
            .get("date-parts", [[None]])[0][0]
        )

        record.update({
            "status": "metadata-retrieved",
            "registered_title": remote_title,
            "registered_year": remote_year,
            "registered_authors": metadata.get("author", []),
            "registered_volume": metadata.get("volume"),
            "registered_issue": metadata.get("issue"),
            "registered_pages": metadata.get("page"),
            "registered_container": metadata.get(
                "container-title", []
            ),
        })

        if title:
            local_title = title.group(1)

            similarity = SequenceMatcher(
                None,
                normalize(local_title),
                normalize(remote_title),
            ).ratio()

            record["local_title"] = local_title
            record["title_similarity"] = similarity

            if similarity < 0.95:
                record["status"] = "review-required"

        if year:
            record["local_year"] = int(year.group(1))
            record["year_agreement"] = (
                int(year.group(1)) == remote_year
            )

            if not record["year_agreement"]:
                record["status"] = "review-required"

    except Exception as exc:
        record["status"] = "retrieval-failed"
        record["error"] = str(exc)

    records.append(record)

    print(
        identifier,
        record["status"],
        sep="\t",
        flush=True,
    )

    time.sleep(0.5)

destination = PAPER / "audit/bibliography-metadata.json"

destination.write_text(
    json.dumps(records, indent=2) + "\n",
    encoding="utf-8",
)

print("Output:", destination)
