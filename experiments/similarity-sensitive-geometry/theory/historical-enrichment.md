# Historical Enrichment and Revision Preservation

Author: Flyxion
Date: December 2026

## Marginal realization coefficient

For nonempty populations A and B under a fixed
nonnegative similarity kernel, define

    eta(A | B) = [D+(A union B) - D+(B)] / D+(A).

Monotonicity and subadditivity establish

    0 <= eta(A | B) <= 1.

This coefficient measures the proportion of the
internal diversity of A realized as marginal
diversity relative to B.

It is background-dependent, representation-dependent,
and bandwidth-dependent. It does not independently
measure theoretical originality or intellectual merit.

## Revision decomposition

Let X contain the original versions O, and let Y
contain their developed counterparts.

Define

    addition = D+(X union Y) - D+(X)

    replacement = D+((X \ O) union Y) - D+(X)

    preservation = D+(X union Y)
                   - D+((X \ O) union Y).

Then

    addition = replacement + preservation.

Addition and preservation are nonnegative under
a fixed kernel. Replacement is not sign-constrained.

Consequently, an expanded manuscript may contribute
additional diversity while failing to preserve all
the distinctions represented by its predecessor.

## Historical evidence

The Antigravity programme contains 60 original
subjects, 81 distinct source versions, 95 source
occurrences, and 70 represented corpus manuscripts.

Ten original-developed pairs are represented.

At normalized bandwidths 0.1 and 0.316228,
collective replacement of the ten original versions
by their developed counterparts reduces optimized
diversity in all three analytical representations.

The result does not establish that the original
versions are scientifically or editorially superior.

## Interpretive constraint

Geometric substitutability is not equivalent to
historical dispensability, theoretical equivalence,
or absence of authorial contribution.

The relevant identity relation must be specified
before enumeration, replacement, or attribution.
