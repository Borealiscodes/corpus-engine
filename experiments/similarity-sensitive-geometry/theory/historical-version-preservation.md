# Historical Version Preservation and Editorial Differentiation

Author: Flyxion
Date: December 2026
Experiment: E7b.2–3

## Version-preserving population

The reconstructed programme contains 60 original manuscripts and
21 developed versions, representing 60 distinct subjects and 81
historical manuscript versions. Twenty-one subjects admit paired
original and developed representations.

The analytical background contains 1344 manuscripts. The complete
version-preserving population contains 1425 manuscripts.

All geometric transformations and absolute kernel bandwidths are
inherited from the original analytical population. No preprocessing
parameters are refitted.

## Editorial decomposition

Let Y denote the background together with the historical originals,
and let A1 denote the developed versions. Let Q denote the original
versions corresponding to the developed versions.

Define the additive revision effect

    G = D+(Y union A1) - D+(Y).

Define the replacement effect

    R = D+((Y minus Q) union A1) - D+(Y).

Define the preservation effect

    P = D+(Y union A1)
        - D+((Y minus Q) union A1).

These satisfy the exact identity

    G = R + P.

Addition and preservation are nonnegative by inclusion monotonicity.
Replacement need not be nonnegative.

## Preservation amplification

For strictly positive additive revision enrichment, define

    amplification = P / G = 1 - R / G.

Negative replacement effects imply amplification greater than one.

At normalized bandwidth 0.316228, the observed amplification ratios
are approximately 4.307, 3.136, and 2.181 for the original, centred,
and PCA representations respectively.

These ratios are descriptive and become unstable when additive
enrichment approaches zero.

## Empirical revision differentiation

At normalized bandwidth 0.1, the collective replacement effects
are approximately -0.723293, -1.577620, and -1.175106.

The corresponding numbers of individually negative replacement
effects are 15, 13, and 12 out of 21.

All three representations therefore exhibit intermediate-scale
replacement detriment.

The result does not establish editorial inferiority. Manuscript
development and corpus differentiation are distinct properties.

## Collective revision interaction

Let b_j denote an individual developed version. Define

    I = D+(Y union A1) - D+(Y)
        - sum_j [D+(Y union {b_j}) - D+(Y)].

Negative interaction indicates that collective marginal enrichment
is smaller than the sum of individually measured marginal gains.

This is a conditional empirical property, not a general
submodularity theorem for optimized diversity.

## Historical substitution distortion

Replacing eleven historical originals with their later developed
versions changes the measured enrichment of the original programme,
even when manuscript cardinality and subject membership remain fixed.

At the intermediate bandwidths, the observed substitution distortion
is negative across all three representations.

Historical fidelity consequently requires version-level provenance
rather than manuscript identity alone.

## Limitations

The representations measure textual geometry rather than theoretical
validity, intellectual quality, or propositional novelty.

Some revision pairs use different textual extraction formats.
Consequently, editorial displacement and extraction displacement
are not fully separated.

Optimization certificates are numerical floating-point certificates.

Historical Git availability establishes observed archival existence,
not necessarily the exact date of manuscript composition.

The three representations are transformations of a shared embedding
population and do not constitute independent empirical replications.
