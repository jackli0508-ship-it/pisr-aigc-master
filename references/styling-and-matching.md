# PISR styling and matching

## Contents

1. Look hierarchy
2. Outfit construction
3. Model fit
4. Source Reference fit
5. Matching constraints
6. Failure conditions

## 1. Look hierarchy

Choose one hero product per look. Give it the clearest silhouette or graphic
read and make supporting pieces quieter. Do not combine several products that
all demand attention unless deliberate maximalism is part of the brief.

Treat a leading product-name `高` / `中` / `低` marker as sales priority, not as
part of the official product name. Normalize it to `sales_tier` and use the
fixed weights `high=3`, `medium=2`, `low=1`; unmarked products are
`unranked=0`. High-tier products may recur more often and should preferentially
receive clear hero visibility. Medium-tier products use baseline exposure.
Low-tier products remain eligible but should appear less often. This is a soft
commercial signal: scene fit, wearable slot, placement coverage, product
fidelity, and a varied batch remain hard constraints.

## 2. Outfit construction

A normal full look contains one top, one bottom, one pair of shoes, and optional
outerwear or accessories. Evaluate:

- silhouette balance: volume, length, rise, hem, shoulder, and footwear mass;
- body proportion: where visual weight sits and whether the look supports the
  model's proportions;
- color hierarchy: dominant, supporting, and accent colors;
- graphic density: placement, scale, and competition between logos or prints;
- material relationship: weight, sheen, texture, season, and drape;
- layering: believable order, opening, overlap, and visibility of the hero;
- context: formality, subculture, activity, weather, and location credibility.

Preserve the product rather than altering it to rescue a weak outfit. If a
combination only works after changing color, crop, silhouette, or construction,
reject the combination.

## 3. Model fit

Match the look to the model's proportions, presentation, grooming, and visual
identity. Use product sizing or gender labels only as evidence, not as a reason
to stereotype. The decisive question is whether the supplied product can be
fitted naturally while remaining recognizable.

Avoid a model/look match when the hero product becomes illegible, the required
layering conflicts with body placement, or the model reference is insufficient
for the Source Reference's crop and face angle.

## 4. Source Reference fit

For on-model references, check action, weather, location, lighting, crop, and
social context. Every assigned product needs a visible, replaceable target
region. Omit shoes when both feet are outside the frame and do not assign a
back-graphic hero to a front-only pose.

For product-only references, check visible product-instance count, silhouette
footprint, category, orientation, overlap, surface, camera, light, and shadow.
Every selected product occurrence needs one explicit placement. Reject a set
whose product construction cannot remain legible in the available footprint or
whose required layer order hides the hero.

## 5. Matching constraints

Use `compatible_model_ids` and `compatible_reference_ids` as hard constraints.
An empty list means unrestricted. Use tags as soft hints only; examples include
`lean`, `oversized`, `graphic`, `refined`, `sport`, `interior`, `night-flash`,
or `full-body`.

Prefer explicit pairings when the creative choice is deliberate. Otherwise
balance reuse of Source References, models, looks, and products while rewarding
tag agreement and sales priority. Reduce the reuse penalty for high-tier
products, use the normal penalty for medium-tier products, and raise it for
low-tier products. Never invent new looks or reference variants merely to
satisfy a count, and do not let high-tier repetition collapse the batch into
near-identical looks.

## 6. Failure conditions

Reject or revise a look when:

- there is no clear hero or several graphics collide;
- silhouette and layering obscure product construction;
- product color or material conflicts with the intended visual hierarchy;
- the source pose hides the hero product or makes the replacement implausible;
- an assigned product is completely outside the source crop;
- the look does not fit the Source Reference's physical or social context;
- success would require redesigning a supplied product.
