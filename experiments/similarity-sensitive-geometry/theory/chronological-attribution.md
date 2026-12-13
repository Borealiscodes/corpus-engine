# Chronological Attribution and Programme Dispensability

## Exclusion threshold

For a fixed similarity kernel and historical programme A,
the minimum relative energy tolerance permitting complete
programme exclusion is

    epsilon_excl(t) = D(B_t union A)/D(B_t) - 1
                    = G(A | B_t)/D(B_t).

The threshold is bounded using certified diversity intervals.

## Chronological threshold reduction

    Representation  Scale      Initial       Final      Reduction
    R1-original     0.100    0.11090839  0.07219622      34.904640%
    R1-original     0.316    0.21950247  0.11870666      45.920127%
    R2-centred      0.100    0.05370350  0.03494465      34.930408%
    R2-centred      0.316    0.00229981  0.00108306      52.906662%
    R3-pca200       0.100    0.04354816  0.02797113      35.769661%
    R3-pca200       0.316    0.00148039  0.00073775      50.165285%

All six configurations exhibit declining exclusion thresholds.

## Attribution transition

In R3 at relative bandwidth 0.316228, complete programme
exclusion is infeasible at relative energy tolerance 0.001
on August 29 and September 1, but feasible on October 1
and December 13.

This is a certified transition from necessary positive
programme participation to optional participation.

The result concerns near-optimal probability attribution,
not the removal or invalidation of intellectual artefacts.

## Absorption and background dilution

Define

    alpha = 1 - G_final/G_initial
    beta  = 1 - D_background_initial/D_background_final
    rho   = 1 - epsilon_final/epsilon_initial.

Then

    rho = alpha + beta - alpha*beta.

Declining attribution necessity can therefore result from
contextual absorption, background dilution, or both.

The narrow-bandwidth R1 result demonstrates substantial
decline in attribution necessity despite almost unchanged
absolute contextual enrichment.

## Interpretive limits

Complete exclusion feasibility establishes the existence
of a near-optimal distribution assigning zero programme
weight. It does not imply that all near-optimal distributions
exclude the programme.

Full attainable attribution intervals are investigated
separately in E7e.2.

## Adaptive attribution refinement

The original attribution experiment established 23
chronological width contractions, two expansions, and
five unresolved comparisons.

Targeted adaptive refinement reconstructed twelve
directional penalty sweeps across six population-kernel
configurations, tightened baseline optimization, and
intersected new endpoint bounds with the original
certified enclosures.

The refinement required 187 optimization solves,
with zero iteration-limit terminations, and completed
in 53.92960364099417 seconds.

All five previously unresolved comparisons were resolved.

    Representation  Scale  Tolerance  Width change interval
    R1-original     0.316  0.00001   [-0.000316525,-0.000307857]
    R2-centred      0.316  0.00001   [+0.000158830,+0.000209793]
    R3-pca200       0.316  0.00001   [-0.000032326,-0.000022995]
    R3-pca200       0.316  0.0001    [+0.000026498,+0.000062568]
    R3-pca200       0.316  0.1       [-0.003311525,-0.003273010]

Final classifications:

    Contraction: 26
    Expansion:    4
    Unresolved:   0

All fifteen narrow-bandwidth comparisons exhibit
attribution contraction. All four expansions occur
in centred representations at intermediate bandwidth
and restrictive energy tolerances.

These configuration counts are descriptive rather
than independent statistical observations.

## Attribution contraction under contextual assimilation

Declining exclusion thresholds do not imply increasing
attribution ambiguity. The historical programme becomes
easier to exclude while its attainable attribution
interval predominantly contracts.

In particular, the R3 intermediate-bandwidth result
at relative energy tolerance 0.001 demonstrates a
transition to complete exclusion feasibility alongside
certified contraction of attainable attribution width.

Preservation of intellectual artefacts, contextual
differentiation, attribution necessity, and attribution
ambiguity are distinct properties of the corpus.

## Attribution displacement and deformation

An attainable attribution interval can be characterized
by its midpoint C and width W.

    C = (m_max + m_min)/2
    W = m_max - m_min

The chronological endpoint changes decompose as

    delta m_min = delta C - delta W/2
    delta m_max = delta C + delta W/2

Displacement and deformation are distinct observables.
Their certified bounds can be extracted algebraically
without additional optimization.

The midpoint is a geometric descriptor of the attainable
interval, not an expected attribution under a probability
measure over admissible distributions.
