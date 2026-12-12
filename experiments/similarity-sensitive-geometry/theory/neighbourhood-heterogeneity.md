# Density and Neighbourhood Heterogeneity

Author: Flyxion
Date: 2026-12-12

## Definitions

Let A be a symmetric binary adjacency matrix on N objects,
with unit diagonal. Let k_i be the sum of row i of A.

Define the inverse-neighbourhood effective population by

    W = sum_i 1/k_i.

Let rho denote the off-diagonal edge density.

## Proposition 1: Density lower bound

The arithmetic mean of the neighbourhood sizes is

    A_k = 1 + rho (N - 1).

Their harmonic mean is

    H_k = N/W.

By the arithmetic-harmonic mean inequality,

    W >= N/[1 + rho (N - 1)].

Equality holds if and only if all neighbourhood sizes
are equal.

## Proposition 2: Heterogeneity decomposition

Define the neighbourhood heterogeneity factor by

    H = A_k/H_k.

Then

    W = N H/[1 + rho (N - 1)],

where H >= 1.

The inverse-neighbourhood effective population therefore
combines a density-dependent contribution with a
degree-heterogeneity contribution.

At fixed population and edge density, all variation in W
is attributable to variation in H.

## Empirical observations

The matched-threshold experiment demonstrates substantial
differences in neighbourhood heterogeneity between the
original and centred manuscript embedding representations.

At approximately 25 percent edge density, the original
representation has an inverse-neighbourhood weight sum
of 62.497, whereas the centred representation has a
weight sum of 4.223.

The corresponding heterogeneity factors are approximately
15.66 and 1.06.

Consequently, controlling edge density does not suffice
to establish equivalence of effective population estimates.

## Limitations

The heterogeneity factor characterizes neighbourhood-size
inequality, not semantic diversity directly.

Graphs with identical degree sequences have identical
heterogeneity factors even when their edge arrangements,
connected components, transitivity, and semantic
interpretations differ.

The decomposition is an elementary mathematical identity.
Its contribution here is its application to the empirical
interpretation of similarity-sensitive corpus geometry,
rather than a claim of mathematical priority.

The matched-density analysis is exploratory and was
introduced after observing fragmentation under fixed
cosine thresholds.
