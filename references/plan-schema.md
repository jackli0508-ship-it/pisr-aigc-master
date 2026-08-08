# PISR Master V2 plan schema

## Manifest

Use UTF-8 JSON and absolute local image paths.

```json
{
  "manifest_version": 2,
  "campaign_id": "pisr-master-v2-test",
  "target_count": 2,
  "models": [{
    "id": "model-a",
    "name": "Model A",
    "images": ["/absolute/models/model-a/front.jpg"],
    "description": "Same adult identity, face, hair, and proportions.",
    "tags": ["refined"]
  }],
  "source_references": [{
    "id": "reference-flat-lay",
    "name": "Three-sweatshirt flat lay",
    "image": "/absolute/references/flat-lay.jpg",
    "source_url": "",
    "subject_mode": "product-only",
    "format_type": "flat-lay",
    "reference_mode": "locked-composition",
    "classification_confidence": 0.98,
    "classification_evidence": "Three garments on a floor; no person or mannequin.",
    "requires_review": false,
    "description": "Three overlapping sweatshirts in a triangular arrangement.",
    "tags": ["product-only", "flat-lay", "soft-light"],
    "compatible_model_ids": []
  }],
  "products": [{
    "id": "sweatshirt-a",
    "name": "Official Sweatshirt A",
    "category": "top",
    "sales_tier": "high",
    "sales_weight": 3,
    "images": ["/absolute/products/a/front.jpg"],
    "source_url": "",
    "notes": "Preserve neckline, wash, cuffs, and hem.",
    "tags": ["sweatshirt"]
  }],
  "looks": [{
    "id": "look-flat-lay",
    "name": "Three-product flat lay",
    "hero_product_id": "sweatshirt-a",
    "items": {"top": ["sweatshirt-a", "sweatshirt-b", "sweatshirt-c"]},
    "placements": [
      {"placement_id": "foreground", "product_id": "sweatshirt-a", "source_region": "front center", "layer_order": 3},
      {"placement_id": "upper-left", "product_id": "sweatshirt-b", "source_region": "upper left", "layer_order": 1},
      {"placement_id": "upper-right", "product_id": "sweatshirt-c", "source_region": "upper right", "layer_order": 2}
    ],
    "description": "One hero in front with two supporting products behind.",
    "tags": ["flat-lay"],
    "compatible_model_ids": [],
    "compatible_reference_ids": ["reference-flat-lay"]
  }],
  "pairings": [],
  "negative_requirements": []
}
```

`models` may be empty only when no planned job is `on-model`.

## Product sales priority

Parse a leading Chinese sales marker from a product folder or filename before
normalizing its official name. Supported examples include `【高】Product`,
`[中] Product`, `（低）Product`, `高_Product`, `中-Product`, and `低 Product`.
Store the result as `sales_tier` with one of `high`, `medium`, `low`, or
`unranked`, and store the corresponding fixed `sales_weight` as `3`, `2`, `1`,
or `0`. Remove the marker from `product.name` so it never reaches final Naming.

Treat the tier as a soft ranking signal. Prefer high-tier products for repeated
exposure and hero placement; use medium as baseline and low less frequently.
Compatibility, product fidelity, explicit pairings, and source placement
coverage remain authoritative.

## Classification contract

Each `source_references` record owns its classification. Use `hybrid` or
`unclassified` only during inventory; planning rejects unresolved references.
`classification_confidence` is a number from 0 to 1. Set `requires_review` when
confidence is below the working threshold or the visual contract is ambiguous.

Keep `subject_mode` separate from `format_type`: `product-only + flat-lay` and
`product-only + packshot` share an input mode but need different composition
descriptions. Keep `reference_mode` separate so either format may be locked or
vibe-led.

## Looks and placements

`look.items` accepts one product ID or a list of product IDs per category. The
hero must appear in the flattened items list. On-model jobs require one product
per wearable slot. Product-only jobs require a non-empty `placements` array.

Every placement requires a unique `placement_id` and one `product_id` from
`look.items`. The placement set must cover every flattened product occurrence;
use separate placement IDs when the same product appears more than once.

## Pairings

An explicit on-model pairing contains `reference_id`, `model_id`, and
`look_id`. A product-only pairing contains `reference_id` and `look_id`, with
`model_id` omitted or null.

When pairings are absent, the planner ranks compatible candidates while
balancing reference, model, look, and product reuse. It never auto-plans
unresolved references.

## Planner outputs

Write into the shared task's `run/` directory:

```text
run/
  plan.json
  current-assets.json
  prompts.jsonl
```

Each job records `subject_mode`, `format_type`, `reference_mode`,
`source_reference`, optional `model`, complete `look`, deterministic
attachments, and the type-specific prompt. Job IDs remain
`<campaign>-NNN-source-original` for Naming compatibility.

## Downstream contract

- Preserve `job.look.items` and authoritative product names.
- Hand the same plan to `pisr-aigc-imagen` by default. Use
  `pisr-aigc-lovart` only when the user explicitly selected Lovart, or when
  resuming a task already recorded with Lovart.
- Executors must respect the job's type-specific replacement contract and must
  not add a model to product-only jobs.
- Keep every user-facing image flat in `results/`; record ratio identity in
  `ratio-plan.json`, not directory names.
