# Corpus Engine

A local research intelligence system for extracting, indexing, summarizing, classifying, and synthesizing large collections of research manuscripts.

The system provides a reproducible computational framework for investigating semantic compression, representational sufficiency, conceptual relationships, and intellectual development across a research corpus.

Author: Flyxion

## Architecture

The system separates primary source material from computational interpretation.

- `flyxion-corpus`: primary research manuscripts
- `corpus-inventory`: provenance and inventory records
- `corpus-engine`: extraction and analytical machinery

The engine is intended to become a general-purpose framework for computational corpus analysis, rather than a collection of scripts specific to a single research corpus.

## Processing Pipeline

1. Discover and deduplicate LaTeX source files.
2. Extract titles, authors, dates, abstracts, and document structure.
3. Normalize textual and bibliographic metadata.
4. Construct provisional manuscript families and identify related versions.
5. Select representative manuscripts while preserving source provenance.
6. Produce local language-model summaries.
7. Extract conceptual categories and formal frameworks.
8. Construct semantic embeddings and thematic classifications.
9. Generate hierarchical full-text syntheses.
10. Construct controlled generative and extractive representations.
11. Evaluate representational sufficiency and semantic preservation.
12. Reconstruct conceptual relationships and intellectual development.

## Computational Methods

The engine incorporates deterministic text processing, local language-model inference, statistical analysis, and geometric representations of textual material.

Implemented methods include:

- Cryptographic source identification and exact deduplication
- Structured LaTeX extraction
- Provisional manuscript-family identification
- Character-level and word-level TF-IDF similarity
- Token-aware document segmentation
- Hierarchical map-reduce summarization
- Adaptive generation budgets
- Deterministic length-matched extraction
- Length-constrained generative synthesis
- Semantic embedding
- Agglomerative and K-means clustering
- Conceptual classification and co-occurrence analysis
- Persistent inference caching
- Resumable population-level computation
- Experimental provenance and integrity auditing

## Research Roadmap

The project follows three complementary research trajectories: representational sufficiency, chronological intellectual evolution, and generative multiplicity and similarity-sensitive diversity. The third trajectory is a proposed extension, not a completed experiment.

See the [Research and Development Roadmap](ROADMAP.md)
for completed experiments, current findings, historical
acquisition plans, methodological constraints, and
future research directions.

## Scripts

### Extraction and Normalization

- `extract_abstracts.py`: title and abstract extraction
- `clean_abstracts.py`: LaTeX metadata normalization
- `extract_documents.py`: structured full-document extraction
- `extract_documents_resumable.py`: parallel, resumable document extraction

### Manuscript Identification

- `audit_manuscript_families.py`: provisional manuscript-family construction
- `detect_manuscript_relationships.py`: textual similarity and relationship detection
- `consolidate_manuscript_families.py`: provisional leakage-group consolidation
- `select_canonical_manuscripts.py`: automated representative selection

### Summarization and Representation

- `summarize.py`: full-text hierarchical summarization
- `summarize_abstracts.py`: abstract-level summarization
- `generate_extractive_representations.py`: controlled extractive representations
- `generate_abstract_representations.py`: generative abstract compression
- `generate_hierarchical_representations.py`: population-scale hierarchical synthesis

### Semantic Analysis

- `categorize.py`: structured conceptual classification
- `analyze_categories.py`: category frequency analysis
- `analyze_programmes.py`: research programme identification
- `analyze_programme_relationships.py`: conceptual co-occurrence analysis
- `embed_corpus.py`: semantic embedding construction
- `cluster_corpus.py`: agglomerative clustering
- `cluster_corpus_kmeans.py`: K-means clustering
- `name_clusters_kmeans.py`: language-model-assisted cluster interpretation

## Local Inference

The engine uses Ollama for locally hosted language-model inference and semantic embedding.

Initial language models:

- `granite4.1:3b`
- `granite4.1:8b`

Initial embedding model:

- `nomic-embed-text`

Inference results are cached and associated with source identifiers, model identities, prompt versions, decoding configurations, and experimental run identities.

Token-aware operations use locally accessible model vocabularies. Hierarchical synthesis allows documents exceeding the model's context window to be processed through recursive segmentation, intermediate compression, and final synthesis.

Completed computations are preserved between runs through persistent caches and manuscript-level checkpoints.

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Install Ollama separately and make the required models available:

```bash
ollama pull granite4.1:3b
ollama pull granite4.1:8b
ollama pull nomic-embed-text
```

Additional experimental dependencies may be installed from:

```bash
pip install -r requirements-experiment.txt
```

## Usage

### Abstract Processing

```bash
python3 extract_abstracts.py
python3 clean_abstracts.py
python3 summarize_abstracts.py --model granite4.1:3b
```

### Conceptual Classification and Semantic Analysis

```bash
python3 categorize.py
python3 analyze_categories.py
python3 embed_corpus.py
python3 cluster_corpus_kmeans.py
```

### Hierarchical Population Synthesis

```bash
export CORPUS_INVENTORY="$PWD/experiments/representational-sufficiency/inventory-v4"

python3 -u generate_hierarchical_representations.py
```

Previously completed computations are reused when the experimental configuration and run identity remain compatible.

## Initial Corpus

December 9, 2026:

| Measure | Count |
|---|---:|
| Distinct LaTeX file contents | 3,878 |
| Distinct title-abstract pairs | 1,337 |
| Distinct cleaned titles | 1,214 |
| Abstract-bearing title-abstract pairs | 1,026 |
| Abstract words | 216,635 |

Exact source deduplication does not imply that every distinct file represents an independent intellectual work. Multiple versions, drafts, compilations, and related manuscripts remain represented in the corpus.

## Experimental Population

December 10, 2026:

| Measure | Count |
|---|---:|
| Distinct source files | 3,878 |
| Successfully parsed source files | 3,877 |
| Extracted document records | 3,880 |
| Abstract-bearing document records | 1,217 |
| Structurally eligible manuscript records | 596 |
| Provisional manuscript families | 464 |
| Consolidated provisional manuscript groups | 456 |
| Selected representative manuscripts | 456 |
| Selected substantive manuscript words | 3,243,512 |

Manuscript families and representative selections are provisional computational constructions. They have not undergone exhaustive independent manual verification.

## Research Milestones

### Hierarchical Population Synthesis

December 10, 2026

[Hierarchical Population Completion Report](https://github.com/standardgalactic/corpus-engine/blob/main/protocols/hierarchical-population-completion.md)

The hierarchical population experiment completed processing of all 456 selected manuscripts using a locally hosted IBM Granite 4.1 3B language model running on an NVIDIA GeForce RTX 5060 with 8 GB of video memory.

| Measure | Result |
|---|---:|
| Selected manuscripts | 456 |
| Completed manuscripts | 456 |
| Unresolved document-level failures | 0 |
| Expected representation records | 3,648 |
| Assembled representation records | 3,648 |
| Recorded inference attempts | 5,260 |
| Recorded processing time | 6 hours, 42 minutes |

The experiment constructed introduction-guided syntheses, length-matched unguided syntheses, randomly selected body excerpts, and abstract-length full-text syntheses.

| Condition | Accepted records | Expected records |
|---|---:|---:|
| Introduction-guided synthesis | 447 | 456 |
| Length-matched unguided synthesis | 125 | 456 |
| Length-matched random body excerpts | 2,196 | 2,280 |
| Abstract-length full-text synthesis | 100 | 456 |

Acceptance denotes operational compliance with the corresponding representation condition, not independently established semantic fidelity.

The results reveal a substantial difference between the ability of a language model to generate extended semantic syntheses and its ability to satisfy quantitative length constraints. Deterministic extraction achieved substantially higher length-matching compliance than generative synthesis.

The computation also recovered from an unexpected system interruption through persistent inference caches, checkpoint reconstruction, and selective quarantine of corrupted records.

The completed representations are preserved for subsequent exploratory evaluation.

## Representational Sufficiency

The principal experimental research programme investigates what information survives successive transformations of research manuscripts into textual, generative, and geometric representations.

The experimental framework distinguishes:

- Authorial titles and abstracts
- Deterministically extracted passages
- Generated abstract summaries
- Introduction and conclusion representations
- Introduction-guided extended syntheses
- Unguided extended syntheses
- Length-matched random body excerpts
- Abstract-length full-text syntheses
- Full-text chunk embeddings

The objective is to distinguish the effects of source selection, representation length, generative transformation, and geometric compression.

[Experimental Design](protocols/experimental-design.md)

[Annotation Guidelines](protocols/annotation-guidelines.md)

[Representation Availability](protocols/representation-availability.md)

[Experimental Amendments](protocols/amendments.md)

The current population and generated representations remain exploratory. Confirmatory evaluation requires additional methodological controls, population specification, and independent assessment of representational fidelity.

## Comprehensive Corpus Geometry

December 12, 2026

The comprehensive experiment extends the earlier selected population through a separate provenance-oriented manuscript registry. Its results are not directly interchangeable with those of the 456-manuscript representational sufficiency experiment.

| Measure | Count |
|---|---:|
| Original manuscript registry | 1,471 |
| Original embedded manuscripts | 1,419 |
| Original embedded passages | 53,757 |
| Corrected active manuscript registry | 1,469 |
| Primary full-text analytical population | 1,414 |
| Primary analytical passages | 53,700 |
| Manuscript clustering fits | 180 |
| Passage clustering fits | 50 |

The experiment includes intrinsic geometry, consensus clustering, thematic entropy decomposition, matched manuscript and passage sampling, and chronological analysis in calendar and production-time windows. Multiple resolutions and weighting policies are retained rather than treating one partition as authoritative.

The corrected analytical population preserves the original embedding matrix and records identity corrections and exclusions separately. Chronological observations are archival evidence, not necessarily composition dates.

The August 29, 2026 concentration of short essays motivated a new investigation of generative multiplicity. Retrospective authorial testimony identifies the antigravity collection as its principal source; exact membership reconciliation remains outstanding. Concentration alone does not establish shared argument or intellectual redundancy. The separate cubic rhombus mathematical collection was not included in the analytical population.

Experiment directory: `experiments/comprehensive-topic-geometry/`.

Large generated matrices and experimental outputs require separate checksummed archives. See the roadmap for release status and outstanding controls.

## Publication Programme

The planned textbook is *Computational Corpus Analysis: From Document Acquisition to Semantic Knowledge Discovery*. Companion research papers are:

- *Representational Sufficiency: Localizing Information Loss Across Textual, Generative, and Geometric Representations*.
- *Statistical Invariance Without Categorical Identifiability: A Multiresolution Study of Semantic Corpus Geometry*.
- *Conceptual Redistribution: Entropy Decomposition and the Historical Organization of Intellectual Production*.
- *Authorship Without Enumeration*.
- *Similarity-Sensitive Corpus Geometry*.

The last two papers introduce a proposed research trajectory concerning procedural intention, endorsement, verification, originality, labour, and the simultaneous requirements of redundancy invariance and distinction preservation. Planned computational comparisons include Leinster–Cobbold diversity, magnitude, nonnegative minimum-energy weighting, controlled duplication, distinctness interventions and template ablation. These are research plans, not completed findings.

## Methodological Principles

Primary sources remain unchanged.

Generated interpretations remain distinguishable from authorial abstracts and original manuscript content.

Exact deduplication does not erase source provenance.

Missing attribution does not imply external authorship.

Textual similarity does not establish manuscript identity or intellectual descent.

Generated conceptual classifications do not establish authorial endorsement of the concepts being classified.

Operational completion does not establish semantic fidelity.

Representation availability does not establish representational sufficiency.

Failure to satisfy a quantitative constraint is an experimental observation rather than a justification for retrospectively relaxing that constraint.

Model-generated summaries are analytical aids, not authoritative replacements for manuscripts.

Computational results remain associated with their source material, experimental configuration, and transformation history.

## Future Development

Full-text geometric evaluation, representation comparison and initial chronological reconstruction have been implemented. Future work includes conceptual retrieval, historical version alignment, intellectual genealogy, similarity-sensitive diversity and redundancy-adjusted chronology.

A separate monograph-processing pathway is planned for extended theoretical works whose internal structure cannot be adequately represented by conventional article-level abstracts.

An initial application will be [The Smoothness Paradox: From Primordial Regularity to Heat Death](https://standardgalactic.github.io/cosmology/smoothness-paradox.pdf), a cosmological monograph synthesizing numerous earlier research contributions into an extended theoretical framework.

Chapter-aware processing will preserve intermediate mathematical, conceptual, and epistemic structures rather than reducing an entire monograph to a single summary or embedding.

Further engineering development will include durable checkpoint writes, automatic corruption detection, cache validation, and reconstruction of invalid computational artifacts.

## Long-Term Objective

The long-term objective is to develop a reproducible, locally executable research intelligence system capable of reconstructing conceptual relationships, identifying theoretical continuities, preserving intellectual provenance, and tracing the development of ideas across large research corpora.

Rather than replacing primary research material with generated interpretations, the engine constructs persistent layers of computational representation through which that material can be examined, compared, retrieved, and synthesized.

The broader project investigates how intellectual structure can be compressed without erasing the distinctions necessary for its subsequent reconstruction, interpretation, and development.

## Textual Identity and Perturbation Amplification

The compiled-artifact reconciliation experiment uncovered a fundamental
limitation of lexical concordance as a proxy for intellectual identity.

A deterministic watermark applied to *Provenance Without Ownership*
altered only 554 of 30,906 normalized characters (1.7925%), preserving
98.2075% positional character identity. Nevertheless, the Jaccard
similarity of unique word fivegrams fell to 24.54%.

| Comparison scale | Similarity |
|---|---:|
| Positional character identity | 98.2075% |
| Character 3-grams | 76.93% |
| Character 5-grams | 78.79% |
| Character 10-grams | 69.15% |
| Character 20-grams | 47.03% |
| Character 40-grams | 16.41% |
| Word 5-grams | 24.54% |

Three calibration cases distinguish different mechanisms of textual
divergence:

- **Automap specification (1151):** zero shared word fivegrams despite
  clear developmental continuity.
- **Eloi treatises (313):** 2.32% word-fivegram Jaccard similarity,
  with evidence suggesting distinct works sharing a title.
- **Watermarked authorship essay (870):** 24.54% word-fivegram
  Jaccard similarity despite a known representational transformation.

The corpus-wide audit examined 1,473 chronology records and 413
alternative-source comparisons. It identified 88 low-overlap
comparisons affecting 63 records, including 78 pairs of structurally
closed documents.

These are adjudication candidates, not automatically distinct works.
Lexical similarity measures observable correspondence rather than
historical continuity.

Related repositories:

- [Corpus Inventory](https://github.com/standardgalactic/corpus-inventory)
- [Syntropy](https://github.com/standardgalactic/syntropy)

The associated methodological investigation is provisionally titled
*The Non-Identifiability of Textual Identity*.
