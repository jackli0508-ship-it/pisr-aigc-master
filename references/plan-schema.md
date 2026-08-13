# PISR Master V3 plan schema

Use UTF-8 JSON and absolute local image paths. V3 adds branch routing while
retaining V2 fields required by existing executors.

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

## Compatibility

- Keep `subject_mode`, `format_type`, `reference_mode`, `scene`, `model`,
  `look`, `attachments`, and `prompt` for current Imagen/Lovart compatibility.
- Keep official product names, sales metadata, and complete `look.items`.
- Keep all user-facing outputs flat in `results/`.
- Manifests use `manifest_version = 3`; planner outputs use
  `planner_version = 3`.
