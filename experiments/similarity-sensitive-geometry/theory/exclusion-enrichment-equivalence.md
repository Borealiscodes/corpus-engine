# Exclusion-Enrichment Equivalence

Author: Flyxion

December 2026

## Definitions

Let X be a finite population with a positive semidefinite
similarity kernel Z having unit diagonal and nonnegative
entries.

Define optimized diversity by

    D(X) = 1 / min_{p in simplex(X)} p^T Z p.

For a proper subset A of X, define marginal enrichment by

    G(A | X\A) = D(X) - D(X\A).

Define the near-optimal region by

    P_epsilon = {
        p in simplex(X):
        E(p) <= (1 + epsilon) E_*
    }.

## Theorem

There exists a distribution in P_epsilon assigning
zero aggregate probability to A if and only if

    epsilon >= D(X)/D(X\A) - 1.

Equivalently, the exact exclusion threshold is

    epsilon_exclude(A) =
        G(A | X\A) / D(X\A).

## Proof

Restricting aggregate probability on A to zero
reduces the feasible simplex to that of X\A.

The minimum attainable energy under this restriction
is therefore 1/D(X\A).

Complete exclusion is feasible precisely when

    1/D(X\A) <= (1 + epsilon)/D(X).

Rearranging proves the result.

## Identity-kernel corollary

For an identity kernel on N objects and a designated
population of cardinality k,

    D(X) = N,
    D(X\A) = N-k.

Consequently,

    epsilon_exclude(A) = k/(N-k).

## Attribution ambiguity amplification

Let W_epsilon(A; Z) denote the width of the attainable
aggregate probability interval under kernel Z.

Define the ambiguity amplification factor by

    Amplification(A; Z, epsilon) =
        W_epsilon(A; Z) / W_epsilon(A; I),

whenever the denominator is positive.

The identity-kernel denominator controls for population
size, target cardinality and objective tolerance.

Numerically attainable inner widths provide lower
bounds on the amplification factor.

## Interpretation

Marginal diversity enrichment determines the objective
tolerance at which a population becomes dispensable.

This is a statement about geometric capacity and
probability attribution, not about historical,
causal, intellectual or argumentative dispensability.

The complete mass interval generally requires
additional constrained optimization.
