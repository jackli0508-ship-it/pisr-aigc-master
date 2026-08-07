---
name: pisr-aigc-master
description: "Source, normalize, style, and plan PISR fashion-image transformations from model cards, person-containing scene references, and product URLs or local product assets, then route execution to either pisr-aigc-lovart or pisr-aigc-imagen after an explicit user choice. Use when Codex must find and qualify source scenes or reference views, describe model identities, curate coherent outfits, choose hero products, match models and looks to scenes, define locked-composition or vibe-reference behavior, map exact person-and-garment replacements, or produce plan.json/current-assets.json/prompts.jsonl for downstream generation, ratio, naming, and grain workflows."
---

# PISR AIGC Master

Own the creative planning layer for source-driven PISR fashion images:

`qualified scene + selected model identity + curated look -> one replacement plan`

Keep planning backend-neutral. Before generation, route the completed plan and
task-specific prompt block to the user-selected PISR executor:
`pisr-aigc-lovart` for Lovart or `pisr-aigc-imagen` for ChatGPT native Image.

## Generation-backend choice

For every new invocation that includes image generation, determine whether the
user already selected a backend. If not, pause before task-specific work and
ask the user to make this explicit choice:

1. **Lovart** — use the existing Lovart API workflow, GPT Image 2 High,
   reference uploads, batch concurrency, resumable threads, and Lovart QA.
2. **ChatGPT native Image** — hand off to `pisr-aigc-imagen`, which owns native
   Image reference packaging, generation, editing, and paired ratios; do not
   use Lovart credentials, projects, threads, or API calls.

Do not silently default to Lovart based on prior tasks. Do not ask again when
the current request already names a backend. Planning-only requests do not
require a backend choice. When resuming an existing generation, retain its
original backend unless the user explicitly requests a switch.

## Responsibility boundary

- This skill owns sourcing, asset roles, model description, product analysis,
  outfit curation, hero-product choice, model/look/scene matching, attachment
  order, replacement semantics, planning metadata, and the backend-selection
  checkpoint.
- `pisr-aigc-lovart` owns credentials, uploads, model selection, native 2K,
  threads, concurrency, retries, downloads, technical QA, and delivery only
  when the user selects Lovart.
- `pisr-aigc-imagen` owns native Image reference boards, the five-reference
  limit, generation and editing, paired 9:16/1:1 consistency, native output QA,
  resumable execution state, and delivery when the user selects ChatGPT native
  Image.
- `pisr-aigc-ratio-adjustment` owns crops and Lovart Canvas Expand after the
  Lovart source-led master is generated, plus separately requested local ratio
  conversions. It does not own native Image paired-ratio generation.
- `pisr-aigc-naming` owns final filenames from authoritative product metadata.

## Task-folder ownership

When this skill starts a master-led workflow, it owns creation and naming of
the total task folder. Create it once at:

`/Users/tianyuli/Codex Projects/AIGC/YYYY-MM-DD-<Title-Kebab-Case>/`

Use the task's creation date in the user's local timezone as a fixed-width ISO
prefix. Keep the existing concise batch, model, and test-purpose name after the
date, for example `2026-08-06-Batch-03-GPT-Image-2-High-Test`. Put resumable
state in `run/` and final user-facing assets in `results/`.

Keep all generated and transformed image deliverables flat directly inside
`results/` across every downstream stage. Do not create `1x1/`, `9x16/`, or
other ratio subfolders; record ratio identity in execution metadata and use
collision-safe temporary filenames before Naming.

When resuming the same task, reuse its original folder and original date; do
not rename it to the current date. Pass the exact task folder to downstream
skills. `pisr-aigc-lovart` and `pisr-aigc-naming` must not create or rename a
second total task folder for that workflow, and `pisr-aigc-imagen` must write
into the folder already established by this skill.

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

1. Resolve the generation-backend choice. If generation is requested and the
   user has not already chosen, ask for the explicit Lovart versus ChatGPT
   native Image selection and wait for the answer.
2. Resolve an existing task folder when resuming, or create the dated total
   task folder described above for a new master-led workflow.
3. Inventory the supplied assets. When discovery is requested, search and
   qualify candidates using [sourcing.md](references/sourcing.md).
4. Group all views of each model identity and product. Remove duplicates and
   reject mixed identities or conflicting product variants.
5. Describe every model using only generation-relevant traits: face, hair,
   grooming, skin tone, body proportions, presentation, and styling vocabulary.
6. Describe each scene's replaceability, pose, crop, camera, subject scale,
   occlusions, background, light, grain, and styling context.
7. Record each product's official name, slot, reference views, source URL,
   fidelity notes, tags, and key construction details.
8. Curate looks. Choose a hero product, balance silhouette, proportion, color,
   graphics, material, formality, and layering, then test model and scene fit.
   Never treat every mathematical combination as an acceptable outfit.
9. Add `compatible_model_ids` and `compatible_scene_ids` for hard constraints;
   use tags only as soft evidence.
10. Select `locked-composition` by default. Use `vibe-reference` only when the
   user explicitly asks for a visibly different scene with the same atmosphere.
11. Build unique scene/model/look pairings. Balance reuse across scenes, models,
   looks, and products. Do not reach a target count by inventing pose, camera,
   crop, scene, or format variants.
12. Produce deterministic attachments and one concise task-specific replacement
    prompt per pairing. Keep the order: scene, all model views, then product
    views grouped by clothing slot.
13. Inspect the plan for attachment accuracy, styling credibility, identity
    suitability, scene compatibility, and official product metadata.
14. Execute through the selected backend:
    - Lovart: hand `plan.json`, `current-assets.json`, and `prompts.jsonl` to
      `pisr-aigc-lovart`. Append its quality block without changing attachment
      numbering or transformation rules.
    - ChatGPT native Image: hand `plan.json`, `current-assets.json`, and
      `prompts.jsonl` to `pisr-aigc-imagen`. Do not package native references,
      generate ratios, or call the generic `imagegen` tool from Master.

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
  --output-dir "/Users/tianyuli/Codex Projects/AIGC/YYYY-MM-DD-<Task-Name>/run"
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
- The generation backend is explicitly confirmed before execution.
- Prompts specify what to replace and what to preserve, but do not duplicate
  executor-specific credentials, concurrency, quality, upscaling, ratio, or
  naming rules.
