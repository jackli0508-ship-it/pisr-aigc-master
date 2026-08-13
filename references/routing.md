# Master V3 branch routing

## Decision order

1. Route to `graphic-composite` when typography, panels, insets, diagrams,
   arrows, annotations, mixed photographic modules, or repeated angle layouts
   materially define the reference.
2. Otherwise route person-containing worn photography to `on-model`.
3. Otherwise route product-only photography to `product-focused`.
4. Use `unclassified` and `requires_review = true` when the primary contract is
   ambiguous.

## Examples

- One model wearing one look in a street scene: `on-model`.
- Four angles of the same model arranged as a designed catalog plate with
  headline and footer: `graphic-composite`, which delegates the photographic
  module to On-Model.
- Seven garments arranged on a floor: `product-focused`.
- A flat lay plus a model crop, marker notes, and product callouts:
  `graphic-composite`, delegating its two module types.
- A product collage with no meaningful graphic layer beyond the photography:
  `product-focused`.
- A product collage whose panels, labels, arrows, and typography are essential:
  `graphic-composite`.

The branch is determined by the primary transformation and acceptance
contract, not merely by whether a person is visible.
