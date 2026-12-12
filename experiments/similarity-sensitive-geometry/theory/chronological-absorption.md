# Chronological Absorption and Historical Distinctiveness

Author: Flyxion
Date: December 2026
Experiment: E7c.2

## Historical contextual enrichment

For an invariant historical manuscript family A and an expanding
background B_t, define

    G_h(t) = D_h+(B_t union A) - D_h+(B_t).

The chronological absorption coefficient is

    absorption_h(t; t0) = 1 - G_h(t) / G_h(t0),

provided the initial enrichment is strictly positive.

Positive absorption indicates diminished contextual enrichment.
Negative absorption indicates increased contextual enrichment.

## Experimental population

The historical programme contains 60 original manuscripts.

The strictly preceding day-dated background expands from 863
manuscripts on August 29 to 1299 manuscripts on December 13,
an increase of approximately 50.52 percent.

The programme remains invariant throughout the experiment.
All 21 developed versions are excluded from the background.

The primary experiment retains frozen retrospective geometry
and absolute bandwidth calibration.

All 384 optimization problems satisfy the adopted numerical
certification criterion. No bound violations are reported.

## Scale dependence

Observed absorption percentages:

    Scale       R1          R2          R3
    0.01        0.00        0.00        0.00
    0.1         0.25        8.61        9.32
    0.316228   25.06       61.53       61.42
    1.0        54.68       66.99       66.94

Chronological absorption increases with bandwidth across all
three representations.

The centred and PCA representations exhibit particularly close
agreement at intermediate and coarse bandwidths.

## Temporal concentration

September contributes 166 of the 436 additional background
manuscripts, approximately 38.07 percent of population growth.

Its contribution to total chronological enrichment decline is:

    Scale       R1          R2          R3
    0.1        70.58       59.93       61.67
    0.316228   81.60       84.86       85.81
    1.0        89.17       90.27       91.60

The decline is therefore temporally concentrated rather than
uniformly distributed across the observation interval.

These observations do not control for manuscript length,
conceptual composition, or generic background-growth effects.

## Nonmonotonic contextual enrichment

Across 96 chronological transitions, 56 exhibit certified
decreases, one exhibits a certified increase, and 39 remain
numerically unresolved.

The certified increase occurs in the centred representation
at normalized bandwidth 0.316228.

Inclusion monotonicity of optimized diversity does not imply
monotonic diminution of marginal enrichment.

## Historical distinctiveness

Historical distinctiveness is relational rather than solely
intrinsic to the historical manuscript.

An invariant manuscript family can retain its internal geometry
while losing contextual enrichment against an evolving corpus.

Chronological absorption and historical substitution distortion
are distinct effects: the former changes the conditioning
background, whereas the latter changes the historical
representation of the programme.

## Limitations

The geometry measures representational relations, not causal
influence, propositional novelty, or intellectual quality.

The representations share an underlying embedding population
and are not independent empirical replications.

The primary chronology excludes 45 imprecisely dated manuscripts.

Retrospective preprocessing incorporates later manuscripts.

Recorded manuscript dates do not guarantee historical availability
of the particular textual version selected for embedding.

Matched-population controls and structural ablations remain
necessary for stronger programme-specific interpretations.

## Chronological sensitivity controls

Experiments E7c.3 and E7c.4 examine sensitivity to temporal
precision and population-dependent geometric calibration.

The complete chronological analysis comprises 1672 new
optimization problems, all numerically certified, with no
reported bound violations.

### Temporal precision

The inclusion of month-dated and year-dated manuscripts under
certain and possible membership policies produces comparatively
small changes in chronological absorption.

The maximum observed departure from the primary absorption
estimate is approximately 1.61 percentage points.

These alternative membership policies are sensitivity scenarios,
not extremal bounds on contextual enrichment.

### Preceding-only calibration

Centring, PCA estimation, and bandwidth calibration are fitted
exclusively to the 863 manuscripts dated before August 29.

The resulting transformations remain frozen throughout the
chronological trajectory.

Fully preceding-calibrated absorption percentages:

    Scale       R1          R2          R3
    0.01        0.00        0.00        0.00
    0.1         0.09       13.78       17.36
    0.316228   19.55       52.48       49.85
    1.0        53.35       51.50       47.05

Chronological absorption persists after the removal of
population-level preprocessing lookahead.

Its magnitude remains calibration-dependent. Retrospective
calibration can either exaggerate or attenuate absorption,
depending on representation and bandwidth.

Absorption is scale-dependent but need not increase monotonically
with bandwidth.

### Temporal concentration and compensation

September remains the principal interval of enrichment decline
under all tested nontrivial calibration and dating conditions.

Under fully preceding PCA calibration at scale 1, September
accounts for 105.5514 percent of the net chronological decline.

This value is admissible because the statistic is a signed
decomposition of net change. Other intervals collectively offset
part of the September decline.

The result motivates a distinction between chronological
absorption and compensatory differentiation.

### Relative methodological sensitivity

Geometric calibration produces substantially greater variation
in absorption estimates than alternative treatment of imprecise
manuscript dates.

The qualitative absorption phenomenon survives both controls.

The analysis remains retrospective with respect to the embedding
model and potentially revised background manuscript versions.
It does not establish causal influence or propositional reuse.
