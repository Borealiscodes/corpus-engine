# Contextual Nonseparability of Textual Components

Author: Flyxion
Date: December 2026

## Experimental basis

The historical programme comprises sixty original
manuscripts, represented through corrected source
extraction and controlled textual interventions.

The deletion experiment contains 3239 document
representations, including 289 targeted interventions
and 2890 token-matched deletion controls.

The primary geometric analysis evaluates three
representations using frozen preceding-corpus
preprocessing.

The secondary diversity experiment evaluates four
interventions at two bandwidths against the initial
and final chronological backgrounds.

## Numerical certification

    Optimization solves:       858
    Uncertified solves:          0
    Bound violations:            0
    Diversity contrasts:       144
    Resolved contrasts:        144
    Chronological interactions: 48
    Resolved interactions:      48

## Chronological interaction signatures

    Component              Increasing  Decreasing
    Titles and headings            12           0
    Recurrent headings              0          12
    Objections                     11           1
    Theoretical framing             2          10

All chronological directions are independently
certified through interval arithmetic.

## Standalone control-relative effects

The removal of recurrent headings and explicit
theoretical framing increases optimized standalone
diversity relative to matched deletion controls in
all twelve tested configurations.

The removal of objections decreases standalone
diversity relative to matched controls in all twelve
configurations.

Titles and headings exhibit representation-dependent
effects.

## Absolute targeted effects

Positive diversity changes relative to intact
source-derived manuscripts:

    Component              Alone  Initial  Final
    Titles and headings      5/6      4/6    5/6
    Recurrent headings       5/6      4/6    4/6
    Objections               5/6      5/6    5/6
    Theoretical framing      6/6      6/6    6/6

The theoretical intervention exhibits positive
absolute effects in every tested configuration.

The negative control-relative effects of objections
do not imply that their removal generally decreases
absolute diversity.

## Contextual sign transitions

    Component              + to +  - to -  - to +  + to -
    Titles and headings         5       6       1       0
    Recurrent headings         10       2       0       0
    Objections                  1       7       4       0
    Theoretical framing        10       0       0       2

The theoretical sign reversals concern control-relative
effects. Absolute theoretical ablation effects remain
positive throughout the tested configurations.

## Contextual nonseparability

Let D_h denote optimized similarity-sensitive diversity
at bandwidth h.

For a targeted intervention A and matched control
ensemble C, define the contextual contrast

    Phi(A,C;B) =
        D_h(B union A) - mean_r D_h(B union C_r).

Its chronological interaction is

    Omega =
        Phi(A,C;B_final) - Phi(A,C;B_initial).

The observed nonzero interactions establish that the
relative contribution of a textual intervention
cannot generally be represented by a context-independent
scalar plus a common additive background correction.

The background participates in determining the
relative diversity contribution of the intervention.

## Theoretical compression

The explicit theoretical apparatus contributes to
collective orientation and internal geometric cohesion
without exhibiting exceptional individual salience.

Its removal increases standalone optimized diversity
in every tested representation-bandwidth configuration.

The contextual advantage of theoretical removal
decreases in ten of twelve control-relative
configurations.

These results distinguish referential differentiation
from theoretical coordination.

An intellectual programme may exhibit increasing
referential extension while preserving a comparatively
compact common explanatory apparatus.

Increased representational diversity is therefore not
an unconditional measure of intellectual achievement.

## Interpretive restrictions

The experiments characterize a particular historical
programme under a specified embedding pipeline.

Numerical certificates are not statistical confidence
intervals.

The secondary diversity conditions were selected
after examining the primary geometric results.

Token matching does not eliminate positional,
grammatical, semantic, or chunk-boundary effects.

Chronological comparisons use retrospectively available
embeddings with preceding-only preprocessing.

The results do not establish causal authorship
attribution, theoretical correctness, or universal
properties of scientific writing.
