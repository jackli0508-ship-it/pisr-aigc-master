# PISR Master V3 plan schema

Use UTF-8 JSON and absolute local image paths. V3 adds branch routing while
retaining V2 fields required by existing executors.

Every generation plan also records the shared timing file:

```json
{
  "timing": {
    "schema_version": 1,
    "path": "/absolute/task/run/timings.json"
  }
}
```

Record the selected executor and its product-reference policy at the plan
root:

```json
{
  "backend": "lovart",
  "product_reference_policy": {
    "mode": "original-product-views",
    "derived_assets_allowed": false,
    "missing_original_views_action": "error"
  }
}
```

For `backend = lovart`, every product attachment must resolve to an original
file in the product's `views/` lineage. Prepared packages use
`product_package.semantic_views[].semantic_path`; legacy packages exclude any
path under `_derived`. If an attachment limit requires curation, keep only
angle- and detail-relevant original views and record that selection. Never
silently substitute a product board.

For `backend = imagen`, the standard Product Board remains the normal compact
attachment.

Master initializes it before planning; stage owners append events without
resetting the file. See [timing-schema.md](timing-schema.md).

## Reference classification

```json
{
  "id": "reference-001",
  "image": "/absolute/reference.jpg",
  "pipeline_branch": "graphic-composite",
  "branch_skill": "pisr-aigc-graphic-composite",
  "subject_mode": "hybrid",
  "format_type": "graphic-design-composite",
  "reference_mode": "locked-composition",
  "classification_confidence": 0.98,
  "classification_evidence": "Model crop, flat lay, headline, marker annotations, and callouts define the layout.",
  "requires_review": false
}
```

Allowed ready branches are `on-model`, `product-focused`, and
`graphic-composite`. `unclassified` is inventory-only.

## Job handoff

```json
{
  "job_id": "campaign-001-source-original",
  "pipeline_branch": "graphic-composite",
  "branch_skill": "pisr-aigc-graphic-composite",
  "subject_mode": "hybrid",
  "format_type": "graphic-design-composite",
  "reference_mode": "locked-composition",
  "source_reference": {},
  "model": null,
  "look": {},
  "combination_signature": "top:product-a|bottom:product-b",
  "combination_repeat_index": 1,
  "combination_repeat_reason": null,
  "attachments": [],
  "branch_plan": {
    "modules": [],
    "copy": {},
    "layout_intent": {},
    "protected_zones": [],
    "ratio_strategies": {"1x1": {}, "9x16": {}},
    "acceptance_rules": []
  },
  "prompt": ""
}
```

`branch_plan` is specialist-owned. Master owns its approved model/product IDs
and may validate but not silently revise them.

`combination_signature` is Master-owned. When both top and bottom exist, they
define the core signature; shoes, accessories, model, reference, and overlay do
not make that pairing unique. For other look shapes, use the available primary
garment slots or the complete visible product set. A repeat index above `1`
must carry a concise reason. The planner also writes a batch-level
`combination_diversity` summary; this is a soft audit and does not invalidate a
credible constraint-driven repeat.

## Product package lineage

For a product prepared by `pisr-source-products-collector`, preserve this
minimum metadata in the product catalog copied to `current-assets.json`:

```json
{
  "id": "product-id",
  "name": "Official Product Name",
  "images": ["/absolute/product/_derived/product-board-standard-v1.jpg"],
  "product_package_status": "prepared",
  "product_package": {
    "manifest_path": "/absolute/product/product-views.json",
    "standard_board_path": "/absolute/product/_derived/product-board-standard-v1.jpg",
    "schema_version": "product-view-contract-v1",
    "view_contract": {
      "front_available": true,
      "back_available": false,
      "human_reviewed": true
    },
    "semantic_views": []
  }
}
```

For a validated package, catalog-level `images` contains the reusable standard
board, not a recursive mixture of raw views, semantic copies, and derived
boards. Branches read exact orientation/detail evidence from
`product_package.semantic_views`. Imagen receives the board as the normal
compact attachment; Lovart receives the original semantic view paths instead.

For an unprepared legacy product, keep the old raw `images` list and set
`product_package_status = legacy-fallback`. This compatibility state must not
be mistaken for a prepared package or silently written back as one.

## Compatibility

- Keep `subject_mode`, `format_type`, `reference_mode`, `scene`, `model`,
  `look`, `attachments`, and `prompt` for current Imagen/Lovart compatibility.
- Keep official product names, sales metadata, and complete `look.items`.
- Keep `backend`, `product_reference_policy`, and per-attachment
  `product_reference_source` so executor lineage is auditable.
- Keep all user-facing outputs flat in `results/`.
- Manifests use `manifest_version = 3`; planner outputs use
  `planner_version = 3`.
