
import hashlib
import json
import subprocess

from pathlib import Path

HOME = Path.home()

ROOT = (
    HOME / "corpus-engine"
    / "experiments/incremental-acquisition"
)

MANIFEST = (
    HOME / "flyxion-corpus"
    / "metadata/incremental-acquisition-v1.jsonl"
)

CACHE = ROOT / "pdf-cache"
OUTPUT = ROOT / "registry/pdf-increment-v1.jsonl"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def excluded(path):
    return any(
        "quarantine" in part.casefold()
        or "quaranteen" in part.casefold()
        for part in path.resolve().parts
    )

assert not OUTPUT.exists()

acquisitions = [
    json.loads(line)
    for line in MANIFEST.read_text().splitlines()
]

assert len(acquisitions) == 9

records = []

for acquisition in acquisitions:
    source = Path(acquisition["source_path"])
    pdf = source.with_suffix(".pdf")

    assert pdf.is_file(), pdf
    assert not excluded(pdf), pdf

    sha = digest(pdf)
    target = CACHE / f"{sha}.txt"

    metadata = subprocess.check_output(
        ["pdfinfo", str(pdf)],
        text=True,
    )

    fields = {}

    for line in metadata.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()

    if not target.exists():
        result = subprocess.run(
            [
                "pdftotext",
                "-enc", "UTF-8",
                str(pdf),
                "-"
            ],
            capture_output=True,
            check=True,
            timeout=120,
        )

        assert digest(pdf) == sha

        with target.open("xb") as f:
            f.write(result.stdout)

    text = target.read_text(encoding="utf-8")

    segments = text.split("\f")

    if segments and not segments[-1].strip():
        segments.pop()

    record = {
        "version": "pdf-increment-v1",
        "artifact_id": f"pdf:{sha}",
        "pdf_sha256": sha,
        "verified_source_path": str(pdf),
        "associated_source_sha256":
            acquisition["file_sha256"],
        "source_corpus_path":
            acquisition["corpus_path"],
        "title": fields.get("Title", ""),
        "author": fields.get("Author", ""),
        "creation_date_raw": fields.get("CreationDate"),
        "modification_date_raw": fields.get("ModDate"),
        "pages": int(fields["Pages"]),
        "text_path": str(target.relative_to(ROOT)),
        "text_sha256": digest(target),
        "characters": len(text),
        "words": len(text.split()),
        "extracted_page_segments": len(segments),
        "nonempty_page_segments": sum(
            bool(s.strip()) for s in segments
        ),
        "replacement_characters": text.count("\ufffd"),
        "association_basis": "adjacent_same_stem_pdf",
        "correspondence_verified": False,
        "exact_compilation_verified": False,
        "textual_completeness_verified": False,
    }

    records.append(record)

    print(
        f"{pdf.name}\n"
        f"  Pages: {record['pages']}\n"
        f"  Words: {record['words']:,}\n"
        f"  Nonempty pages: "
        f"{record['nonempty_page_segments']}\n"
    )

assert len(records) == 9
assert len({r["pdf_sha256"] for r in records}) == 9

with OUTPUT.open("x") as f:
    for record in records:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

print("PDF artifacts:", len(records))
print("Total pages:", sum(r["pages"] for r in records))
print("Total extracted words:", sum(r["words"] for r in records))
print("Registry SHA256:", digest(OUTPUT))

