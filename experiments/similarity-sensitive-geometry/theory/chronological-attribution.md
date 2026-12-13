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
