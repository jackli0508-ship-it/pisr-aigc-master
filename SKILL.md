---
name: pisr-aigc-master
description: "Source, normalize, style, and plan PISR fashion-image transformations from model cards, person-containing scene references, and product URLs or local product assets. Use when Codex must find and qualify source scenes or reference views, describe model identities, curate coherent outfits, choose hero products, match models and looks to scenes, define locked-composition or vibe-reference behavior, map exact person-and-garment replacements, or produce plan.json/current-assets.json for PISR Lovart, ratio adjustment, and naming workflows."
---

# PISR AIGC Master

Own the creative planning layer for source-driven PISR fashion images:

`qualified scene + selected model identity + curated look -> one replacement plan`

Do not generate images in this skill. Hand the completed plan and task-specific
prompt block to `pisr-aigc-lovart`, which owns Lovart execution and the technical
quality block.

## Responsibility boundary

- This skill owns sourcing, asset roles, model description, product analysis,
  outfit curation, hero-product choice, model/look/scene matching, attachment
  order, replacement semantics, and planning metadata.
- `pisr-aigc-lovart` owns credentials, uploads, model selection, native 2K,
  threads, concurrency, retries, downloads, technical QA, and delivery.
- `pisr-aigc-ratio-adjustment` owns crops and Lovart Canvas Expand after the
  source-led master is generated.
- `pisr-aigc-naming` owns final filenames from authoritative product metadata.

Read [sourcing.md](references/sourcing.md) whenever references must be found,
downloaded, or qualified. Read [styling-and-matching.md](references/styling-and-matching.md)
before creating looks or pairings. Read [source-replacement.md](references/source-replacement.md)
before writing prompts. Read [plan-schema.md](references/plan-schema.md) when
creating or validating a manifest or downstream handoff.

## Inputs

Require three asset groups:

1. `models`: one or more identity cards; keep every view of one person under a
   single model ID.
2. `scenes`: images containing the source person, pose, crop, camera,
   composition, background, and light.
3. `products`: local reference views or product pages, categorized as `top`,
   `bottom`, `shoes`, `outerwear`, `accessory`, or `other`.

Never generate from a product URL alone. Capture clean local product media and
retain the source URL and official product name as lineage.

## Workflow

1. Inventory the supplied assets. When discovery is requested, search and
   qualify candidates using [sourcing.md](references/sourcing.md).
2. Group all views of each model identity and product. Remove duplicates and
   reject mixed identities or conflicting product variants.
3. Describe every model using only generation-relevant traits: face, hair,
   grooming, skin tone, body proportions, presentation, and styling vocabulary.
4. Describe each scene's replaceability, pose, crop, camera, subject scale,
   occlusions, background, light, grain, and styling context.
5. Record each product's official name, slot, reference views, source URL,
   fidelity notes, tags, and key construction details.
6. Curate looks. Choose a hero product, balance silhouette, proportion, color,
   graphics, material, formality, and layering, then test model and scene fit.
   Never treat every mathematical combination as an acceptable outfit.
7. Add `compatible_model_ids` and `compatible_scene_ids` for hard constraints;
   use tags only as soft evidence.
8. Select `locked-composition` by default. Use `vibe-reference` only when the
   user explicitly asks for a visibly different scene with the same atmosphere.
9. Build unique scene/model/look pairings. Balance reuse across scenes, models,
   looks, and products. Do not reach a target count by inventing pose, camera,
   crop, scene, or format variants.
10. Produce deterministic attachments and one concise task-specific replacement
    prompt per pairing. Keep the order: scene, all model views, then product
    views grouped by clothing slot.
11. Inspect the plan for attachment accuracy, styling credibility, identity
    suitability, scene compatibility, and official product metadata.
12. Hand `plan.json`, `current-assets.json`, and `prompts.jsonl` to
    `pisr-aigc-lovart`. Its quality block must be appended without changing this
    skill's attachment numbering or transformation rules.

## Planning commands

```bash
MASTER="$HOME/.codex/skills/pisr-aigc-master/scripts/master_plan.py"

python3 "$MASTER" init \
  --models-dir /absolute/input/models \
  --scenes-dir /absolute/input/scenes \
  --products-dir /absolute/input/products \
  --output /absolute/master-manifest.json \
  --target-count 48

# Enrich model/scene/product metadata and curate looks in the manifest first.

python3 "$MASTER" plan \
  --manifest /absolute/master-manifest.json \
  --output-dir /absolute/task/run
```

The planner deliberately refuses an empty `looks` array. Styling requires a
curated decision; it must not silently fall back to a Cartesian product.

## Acceptance

- Every model ID contains views of one identity only.
- Every product ID contains one exact product variant and at least one local
  reference image; use front/full plus side/back/detail views when available.
- Every look names a hero product and has a credible silhouette, visual
  hierarchy, model fit, and scene fit.
- Every assigned product has a visible, replaceable target region inside the
  selected source crop; omit products that are entirely outside the frame.
- Every pairing is unique and passes all hard compatibility constraints.
- Attachment 1 has exactly one role: scene or atmosphere master.
- Every replacement slot maps one-to-one to an authoritative product ID.
- `plan.json` preserves complete `look.items` metadata for downstream naming.
- `current-assets.json` preserves exact official product names.
- Prompts specify what to replace and what to preserve, but do not duplicate
  Lovart credentials, concurrency, native-2K, upscaling, ratio, or naming rules.
