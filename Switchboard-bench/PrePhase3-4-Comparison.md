# Comparison & Phase 3–4 Plan: `switchboard-bench` vs. `standardgalactic/corpus-engine`

- **Date:** 2026-12-18
- **Compared Repositories:**
  - `Borealiscodes/switchboard-bench` (`v0.2.1`, commit `ddae713`)
  - `standardgalactic/corpus-engine` (Flyxion, `granite4.1:3b`, `granite4.1:8b`, `nomic-embed-text`)
- **License:** `MIT`

---

## 1. Core Question: Do Deterministic Guardrails Eliminate Summarization Failure?

Deterministic guardrails (trie masks, banned phrases, length budgets, and verbatim span checks) prevent **illegal output forms**—such as out-of-set node IDs, invented citations (`|E_out \ E_src| > 0`), and length overruns. They do **not** guarantee semantic faithfulness inside allowed tokens.

Flyxion's completion run on `456` manuscripts using `granite4.1:3b` (RTX 5060, 8 GB VRAM, 6 hours 42 minutes) illustrates that gap directly:
- Introduction-guided synthesis met operational acceptance on `447 / 456` manuscripts, while unguided length-matched synthesis met acceptance on only `125 / 456` and abstract-length full-text synthesis on `100 / 456`.
- Even when a record is accepted, acceptance only establishes compliance with the representation condition—not semantic fidelity.
- Small surface perturbations also break naive n-gram checks: altering `554 / 30,906` characters (`1.7925%`) left `98.2075%` positional character identity intact while dropping unique word 5-gram Jaccard similarity to `24.54%`.

Pre-softmax trie masks and banned-phrase filters therefore belong at the **routing and formatting boundary** (selecting IDs, enforcing JSON keys, blocking banned boilerplate), while **human adjudication** remains the final check on meaning and cross-document contradiction.

---

## 2. Where `switchboard-bench` Differs from `corpus-engine`

| Dimension | `switchboard-bench` (`v0.2.1`) | `standardgalactic/corpus-engine` |
| :--- | :--- | :--- |
| **Primary Job** | Minimal falsification test: deterministic lexical routing (`BM25F` + bigram proximity + `RRF`) vs. constrained `Qwen2.5-0.5B-Instruct` option selection | Population-scale corpus pipeline: LaTeX extraction, deduplication, family grouping, clustering, and hierarchical synthesis |
| **Scale & Hardware** | `8` synthetic/paraphrase fixtures, `< 100 KB` source tree, CPU-only GitHub Actions and constrained ARM64 Termux | `3,878` distinct LaTeX files (`456` selected manuscripts; separate `1,414`-manuscript / `53,700`-passage geometry population) on desktop GPU + Ollama |
| **Output Policy** | Single candidate ID or `UNESTABLISHED`; zero prose generation | Multi-condition summaries, extractive passages, K-means/agglomerative clusters, and topic analyses |
| **Contradiction Handling** | Rejects ungrounded entities (`|E_out \ E_src| > 0`) and flags non-commuting rule pairs (`[A, B] != 0`) | Retains multiple clustering resolutions, identity corrections, and low-overlap adjudication pairs side by side without collapsing them into one verdict |
| **Lexical Caveat** | Exact entity/span matching (`verify_spans`) works on unperturbed identifiers (`sec-14`, `rule-8`) | Demonstrates that word 5-gram overlap fails under light watermarking (`24.54%`) or conceptual revision (`0` shared 5-grams on case `1151`) |

---

## 3. Acknowledging Assistant Limitations (Google Gemini in This Session)

Using Google Gemini to co-draft specs, scripts, and CI workflows during this series exposed four concrete limits that belong on the record alongside the benchmarks:

1. **Syntax & String Corruption in Generated Patches:** Multi-chunk code blocks dropped delimiters (array literals, backticks, closing tags) and duplicated lines during inline edits, requiring local checks (`node --check`, `py_compile`, `unittest`) to catch broken output.
2. **URL & Command Rewrites:** A workflow patch emitted a truncated PyTorch index URL (`https://pytorch.org` instead of the CPU wheel index), causing a preventable CI failure and a no-op `sed` command before explicit string construction fixed it.
3. **Benchmark Confound Introduced in First Draft:** The initial `scripts/run_open_weights.py` placed all three paraphrase targets in slot `A` and summed unnormalized token log-probabilities across single-token option letters vs. multi-token `" UNESTABLISHED"`. Both bugs masked as a flat `375` tie across `FP32`, `INT8`, and ternary `PTQ` until `v0.2.1` separated them (`500` → `250` → `125`).
4. **Prior Redundancy & Over-Framing:** Earlier drafts proposed mechanisms already built in sibling repositories and dressed simple lookups in heavy geometric language until pruned back to plain module names (`bm25f_rrf.py`, `abstention_gate.py`).

These failures reinforce the same rule used across both repos: treat model output as an unverified draft gated by deterministic tests and human inspection.

---

## 4. Phase 3 & Phase 4 Execution Plan

### Phase 3 — Workstation Contradiction-Preserving Backend (Non-Default, Opt-In)

1. **Keep Primary Files Read-Only:** Store original sources outside any notebook database (e.g., `synapse` / SurrealDB) so derived notes can never be retrieved as primary testimony.
2. **Split Sensitive vs. Non-Sensitive Routing:** Allow hosted providers and free-form notes/podcasts only on non-sensitive public reading; restrict sensitive records to local loopback inference with zero outbound egress and span-level extraction.
3. **Preserve Disagreements as Paired Records:** When two sources conflict on a date, scope, or rule, emit an adjudication record holding `(source_a_span, source_b_span, status="CONFLICT_UNRESOLVED")` rather than asking a model to reconcile them into one paragraph.
4. **Upgrade Lexical Matching Beyond Exact Word N-Grams:** Following `corpus-engine`'s perturbation finding, pair exact identifier checks (`sec-14`, `rule-8`) with normalized character n-gram fallback so minor formatting or watermark changes do not trigger false mismatches.

### Phase 4 — Read-Only Accessible Switchboard Views (`Ledger 2`)

1. **One Backend Contract, Multiple Views:** Project the same locked JSONL receipt (`status`, `selected | UNESTABLISHED | CONFLICT_UNRESOLVED`, verbatim spans, and `SHA-256` receipt) into plain CLI tables, keyboard-first cards, or optional notebook panes without altering backend state.
2. **Accessibility & Sensory Bounds:** Keep polite live-region updates (`role="status"`), 5-cell Unicode Braille indicators (`U+2800`–`U+28FF`), zero strobe or camera shake, and optional mute-by-default tones capped at `<= 680 Hz`.
3. **Verification Gate:** Confirm `receipt_sha256` is identical with all Phase 4 views detached and that every conflict and `UNESTABLISHED` marker survives intact into the rendered view.
