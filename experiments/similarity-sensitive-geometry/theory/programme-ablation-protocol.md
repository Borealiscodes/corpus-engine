# Controlled Programme Ablation

Author: Flyxion

## Experimental population

Sixty original historical manuscripts are represented
using corrected LaTeX-derived text.

The primary intervention conditions are:

    S1: Remove title and all section headings.
    S2: Remove abstract.
    S3: Remove recurrent organizational heading labels.
    S5: Remove objections section and heading.
    T1: Remove explicit theoretical framing and heading.

The S4 metadiscourse intervention is deferred pending
classification of recurrent cross-series expressions.

## Frozen population

    Condition   Targeted    Controls
    S1                60         600
    S2                60         600
    S3                60         600
    S5                56         560
    T1                53         530

    Baselines         60
    Targeted         289
    Controls        2890
    Total           3239

All 3239 constructed document representations have
distinct text hashes.

## Deletion controls

Each applicable targeted intervention is accompanied
by five contiguous and five distributed deletion controls.

The random seeds are 42, 137, 271, 577, and 997.

Controls exclude the material selected for targeted
deletion.

Matching uses complete-document token counts obtained
from the original GGUF tokenizer.

The permitted token-count discrepancy is the greater
of one token and one percent of the targeted deletion
budget, rounded down.

The maximum number of matching attempts is 128.

The construction is a bounded randomized matching
procedure rather than uniform sampling from the set
of feasible deletions.

## Embedding preflight

    Documents:              3239
    Source tokens:          3506042
    Embedding input tokens: 3909217
    Passages:               9109
    Chunk size:             512
    Overlap:                64
    Embedding dimension:    768
    Passage matrix MiB:     26.6865234375
    Preflight seconds:      41.54442749900045

Registry SHA-256:

b72cee6a08340f32453bddf82ebd06b54673ab9034f7bb98584e4e76d26506b2

Tokenizer SHA-256:

970aa74c0a90ef7482477cf803618e776e173c007bf957f635f1015bfcfef0e6

## Primary observables

The primary geometric analysis will examine:

    Individual cosine displacement
    Mean pairwise cosine distance
    Pairwise distance dispersion
    Nearest-neighbour distance
    Relational rank preservation
    Centroid displacement
    Residual deformation
    Collective translation fraction

Targeted interventions will be compared separately
against contiguous and distributed deletion controls.

Comparisons will use identical eligible manuscript
populations within each intervention condition.

The original preceding-corpus centring and PCA
transformations will remain fixed.

## Secondary observables

Standalone optimized diversity, contextual enrichment,
and chronological absorption will be examined after
the primary geometric analysis.

## Interpretive limitations

Token matching controls the quantity of removed
material but not its informational content.

Contiguous deletion does not guarantee preservation
of sentence boundaries or positional equivalence.

Distributed deletion may disrupt grammatical structure.

The explicit theoretical section is not assumed to
exhaust the theoretical content of a manuscript.

Geometric sensitivity is not equivalent to intellectual
importance, argumentative validity, or causal influence
on human understanding.
