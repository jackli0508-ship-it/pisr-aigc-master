# PISR Master plan schema

## Contents

1. Manifest
2. Looks and pairings
3. Planner outputs
4. Downstream contract

## 1. Manifest

Use UTF-8 JSON and absolute local image paths.

```json
{
  "campaign_id": "pisr-master-test",
  "target_count": 12,
  "scene_reference_mode": "locked-composition",
  "models": [{
    "id": "model-a",
    "name": "Model A",
    "images": ["/absolute/models/model-a/front.jpg"],
    "description": "Same face, short textured hair, lean proportions.",
    "tags": ["lean", "refined"]
  }],
  "scenes": [{
    "id": "scene-chair",
    "name": "Chair portrait",
    "image": "/absolute/scenes/chair.jpg",
    "source_url": "https://example.com/scene",
    "description": "Seated three-quarter interior portrait.",
    "tags": ["interior", "seated", "refined"],
    "compatible_model_ids": []
  }],
  "products": [{
    "id": "red-knit",
    "name": "Official Red Knit Product Name",
    "category": "top",
    "images": ["/absolute/products/red-knit/front.jpg"],
    "source_url": "https://example.com/red-knit",
    "notes": "Preserve neckline, knit texture, and ribbed hem.",
    "tags": ["red", "knit", "refined"]
  }],
  "looks": [{
    "id": "look-red-knit",
    "name": "Red knit look",
    "hero_product_id": "red-knit",
    "items": {"top": "red-knit"},
    "description": "Hero knit with restrained supporting pieces.",
    "tags": ["refined"],
    "compatible_model_ids": ["model-a"],
    "compatible_scene_ids": ["scene-chair"]
  }],
  "pairings": [],
  "negative_requirements": []
}
```

## 2. Looks and pairings

Every look requires `id`, `name`, `hero_product_id`, and a non-empty `items`
mapping. The hero must appear in `items`. Product category must match its slot.

An explicit pairing contains `scene_id`, `model_id`, and `look_id`. When no
pairings are supplied, the planner selects balanced unique candidates that pass
hard compatibility constraints and rewards shared tags.

## 3. Planner outputs

Write all files into the generation task's `run/` directory:

```text
run/
  plan.json
  current-assets.json
  prompts.jsonl
```

`current-assets.json` is the authoritative snapshot of model, scene, and product
metadata used to plan the run. `plan.json` contains selected jobs, complete
model/scene/look objects, attachment mappings, and the task-specific prompt.

## 4. Downstream contract

- Use job IDs shaped as `<campaign>-NNN-source-original`; the three-digit image
  ID remains compatible with PISR naming.
- Preserve `job.look.items` exactly so naming can resolve product combinations.
- Preserve exact official product names in `current-assets.json`.
- Hand the same backend-neutral planning files to `pisr-aigc-lovart` or
  `pisr-aigc-imagen`; the selected executor appends its own quality, reference,
  ratio, and execution state without changing creative decisions.
- Keep every user-facing image flat in the shared `results/` directory across
  all executors and downstream stages. Never create ratio subfolders; record
  ratio identity in `ratio-plan.json` and use collision-safe pre-naming
  filenames. Ratio adjustment and naming operate later without changing Master
  planning metadata.
