import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path("experiments/chronological-abstracts")
REGISTRY = ROOT / "registry"
PROMPT = ROOT / "prompts/retrospective-abstract-v2.txt"

parser = argparse.ArgumentParser()

parser.add_argument(
    "--population",
    choices=["pilot", "full"],
    default="pilot"
)

parser.add_argument(
    "--model",
    default="claude-haiku-5-5"
)

parser.add_argument(
    "--limit",
    type=int,
    default=10
)

parser.add_argument(
    "--index",
    type=int,
    default=None
)

parser.add_argument(
    "--max-tokens",
    type=int,
    default=2048
)

parser.add_argument(
    "--max-source-bytes",
    type=int,
    default=500000
)

args = parser.parse_args()

MANIFEST = REGISTRY / (
    "frontier-pilot-v1.jsonl"
    if args.population == "pilot"
    else "frontier-input-v2.jsonl"
)

DEST = ROOT / "abstracts" / args.model
RAW = DEST / "raw"
RESULTS = DEST / "results"
FAILURES = DEST / "failures"

for directory in (RAW, RESULTS, FAILURES):
    directory.mkdir(parents=True, exist_ok=True)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return [
        json.loads(s)
        for s in path.read_text().splitlines()
        if s.strip()
    ]

def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

prompt_bytes = PROMPT.read_bytes()
prompt = prompt_bytes.decode("utf-8")
prompt_sha = sha(prompt_bytes)

manifest_sha = sha(MANIFEST.read_bytes())

records = load(MANIFEST)

if args.population == "full":
    records = [
        r for r in records
        if r["abstract_generation_eligible"]
    ]

if args.index is not None:
    records = [
        r for r in records
        if r["chronology_index"] == args.index
    ]

assert records, "No matching manuscripts"

schema = {
    "type": "object",
    "properties": {
        "source_assessment": {
            "type": "string",
            "enum": [
                "substantive",
                "partial",
                "prospectus",
                "compilation",
                "component",
                "placeholder",
                "indeterminate"
            ]
        },
        "genre": {
            "type": "string"
        },
        "abstract": {
            "type": ["string", "null"]
        },
        "limitations": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": [
        "source_assessment",
        "genre",
        "abstract",
        "limitations"
    ],
    "additionalProperties": False
}

output_format = {
    "type": "json_schema",
    "schema": schema
}

def parse_response(response):

    text = "\n".join(
        block["text"]
        for block in response.get("content", [])
        if block.get("type") == "text"
    ).strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(r"\s*```$", "", text)

    result = json.loads(text)

    assert isinstance(result, dict)
    assert set(result) == set(schema["required"])

    assert result["source_assessment"] in (
        schema["properties"]["source_assessment"]["enum"]
    )

    assert isinstance(result["genre"], str)

    assert (
        result["abstract"] is None
        or isinstance(result["abstract"], str)
    )

    assert isinstance(result["limitations"], list)
    assert all(
        isinstance(s, str)
        for s in result["limitations"]
    )

    if result["source_assessment"] == "substantive":
        assert result["abstract"]
        assert result["abstract"].strip()

    return result

def split_source(text, size=16000):
    return [
        text[i:i + size]
        for i in range(0, len(text), size)
    ]

completed = 0
total_input = 0
total_output = 0
total_thinking = 0

for r in records:

    if completed >= args.limit:
        break

    index = r["chronology_index"]
    title = r.get("display_title") or r["title"]
    selected = r["selected"]

    source_path = Path(selected["path"])
    source_bytes = source_path.read_bytes()
    source_sha = sha(source_bytes)

    assert source_sha == selected["sha256"], index

    if r.get("prompt_sha256"):
        assert r["prompt_sha256"] == prompt_sha

    identity = sha(
        (
            args.model
            + ":" + str(index)
            + ":" + source_sha
            + ":" + prompt_sha
        ).encode()
    )

    stem = f"{index:04d}-{identity[:16]}"

    result_path = RESULTS / (stem + ".json")
    raw_path = RAW / (stem + ".json")
    failure_path = FAILURES / (stem + ".json")

    if result_path.exists():
        print(f"SKIP completed {index}: {title}")
        continue

    if failure_path.exists():
        print(f"SKIP previous failure {index}: {title}")
        continue

    if len(source_bytes) > args.max_source_bytes:
        print(
            f"DEFER large source {index}: "
            f"{len(source_bytes):,} bytes"
        )
        continue

    source = source_bytes.decode("utf-8")

    metadata = (
        f"Manuscript title: {title}\n"
        f"Representation: {selected['representation']}\n"
        f"Processing disposition: "
        f"{r['processing_disposition']}\n"
        "The following consecutive messages contain "
        "one complete supplied source representation. "
        "Read them together before responding.\n"
    )

    command = [
        "ant", "messages", "create",
        "--model", args.model,
        "--max-tokens", str(args.max_tokens),
        "--output-config.effort", "low",
        "--output-config.format",
        json.dumps(output_format),
        "--system", json.dumps(prompt, ensure_ascii=False)
    ]

    chunks = split_source(source)

    messages = [metadata] + chunks

    for content in messages:

        message = json.dumps(
            {
                "role": "user",
                "content": content
            },
            ensure_ascii=False
        )

        assert len(message.encode("utf-8")) < 120000

        command.extend(["--message", message])

    print(
        f"\nPROCESS {index}: {title}\n"
        f"Source: {len(source_bytes):,} bytes; "
        f"{len(chunks)} transport segments",
        flush=True
    )

    started = time.monotonic()

    try:

        if raw_path.exists():

            # Recover an existing paid response without
            # making another inference request.

            response = json.loads(
                raw_path.read_text()
            )

        else:

            process = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=900
            )

            if process.returncode != 0:
                raise RuntimeError(
                    process.stderr.strip()[:4000]
                )

            response = json.loads(process.stdout)

            save(raw_path, response)

        usage = response.get("usage", {})

        total_input += usage.get("input_tokens", 0)
        total_output += usage.get("output_tokens", 0)

        total_thinking += (
            usage.get("output_tokens_details", {})
            .get("thinking_tokens", 0)
        )

        if response.get("stop_reason") != "end_turn":
            raise RuntimeError(
                "Unexpected stop reason: "
                + str(response.get("stop_reason"))
            )

        abstract = parse_response(response)

        result = {
            "version": "retrospective-abstract-v1",
            "chronology_index": index,
            "chronology_sha256": r["chronology_sha256"],
            "title": title,
            "manuscript_id": r.get("manuscript_id"),
            "processing_disposition":
                r["processing_disposition"],
            "source_path": str(source_path),
            "source_sha256": source_sha,
            "source_bytes": len(source_bytes),
            "source_representation":
                selected["representation"],
            "prompt_sha256": prompt_sha,
            "manifest_sha256": manifest_sha,
            "requested_model": args.model,
            "response_model": response.get("model"),
            "response_id": response.get("id"),
            "reasoning_effort": "low",
            "usage": usage,
            "elapsed_seconds": round(
                time.monotonic() - started, 3
            ),
            "raw_response_path": str(raw_path),
            "review_status": "unreviewed",
            **abstract
        }

        save(result_path, result)

        completed += 1

        print(
            "Assessment:",
            abstract["source_assessment"]
        )

        print("Genre:", abstract["genre"])

        print(
            "Tokens:",
            usage.get("input_tokens", 0),
            "input;",
            usage.get("output_tokens", 0),
            "output"
        )

        print("\n" + str(abstract["abstract"]))

        print("\nLimitations:", abstract["limitations"])

        print(
            "\nSession totals:",
            f"{total_input:,} input;",
            f"{total_output:,} output;",
            f"{total_thinking:,} thinking"
        )

    except Exception as exc:

        save(failure_path, {
            "chronology_index": index,
            "title": title,
            "model": args.model,
            "source_sha256": source_sha,
            "prompt_sha256": prompt_sha,
            "error": repr(exc),
            "raw_response_exists": raw_path.exists()
        })

        print("FAILED:", repr(exc))
        print("Stopping without automatic retry.")
        break

print("\n" + "=" * 72)
print("Completed this session:", completed)
print("Input tokens:", total_input)
print("Output tokens:", total_output)
print("Thinking tokens:", total_thinking)
print("Results:", RESULTS)
