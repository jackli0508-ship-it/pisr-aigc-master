---
name: pisr-aigc-master
description: "PISR AIGC Master V2: ingest unified Source References, visually classify each reference as on-model, product-only flat lay, tabletop, packshot, collage, or unresolved hybrid, then normalize assets, curate products and looks, build type-specific replacement plans, and route image generation to pisr-aigc-imagen by default unless the user explicitly selects pisr-aigc-lovart. Use when Codex must plan PISR fashion transformations from mixed person-containing and product-only references without requiring users to separate Source Scenes from Source Formats."
---

# PISR AIGC Master V2

Own the creative-planning and routing layer for PISR source-led fashion images:

`unified Source References -> per-reference classification -> curated plan -> Imagen by default`

Users may mix on-model scenes, flat lays, tabletop images, packshots, and other
format references in one `Source References` folder. Keep that input experience
simple, but store an explicit internal classification for every reference.

## Generation-backend choice

For a new invocation that includes image generation, do not ask the user to
choose a backend. Apply this routing order:

1. If the user explicitly requests **Lovart**, hand off to
   `pisr-aigc-lovart`.
2. If the user explicitly requests **Imagen**, ChatGPT native Image, or does
   not specify a backend, hand off to `pisr-aigc-imagen`.

Treat Imagen as the default, not as an irreversible constraint. An explicit
user choice always overrides the default. Planning-only requests do not execute
a backend. When resuming an existing generation task, retain its recorded
backend, including Lovart, unless the user asks to switch. Do not infer Lovart
from credentials, an open Lovart canvas, or an unrelated prior task.

## Responsibility boundary

- This skill owns reference classification, source lineage, model/product
  metadata, filename-derived sales tiers, product-set and outfit curation,
  hero selection, compatibility,
  placement mapping, replacement semantics, task-folder creation, planning
  metadata, and backend routing.
- `pisr-aigc-lovart` owns Lovart execution, uploads, threads, concurrency,
  retries, downloads, and Lovart quality controls.
- `pisr-aigc-imagen` owns native Image reference boards, the five-reference
  limit, generation/editing, paired ratios, fallback, and native delivery.
- `pisr-aigc-ratio-adjustment` owns Lovart Canvas Expand and separately
  requested local ratio conversions.
- `pisr-aigc-naming` owns product-derived final filenames.
- `pisr-aigc-grain` owns the terminal grain pass.

## Task-folder ownership

For a new run, create exactly one task folder:

`/Users/tianyuli/Codex Projects/AIGC/YYYY-MM-DD-<Title-Kebab-Case>/`

Keep resumable state in `run/` and all user-facing image deliverables flat in
`results/`. Never create ratio subfolders. Reuse the original task folder and
date when resuming; downstream skills must not create another total folder.

Read [sourcing.md](references/sourcing.md) whenever references must be found or
qualified. Read [styling-and-matching.md](references/styling-and-matching.md)
before curating looks/product sets or pairings. Read
[source-replacement.md](references/source-replacement.md) before writing
prompts. Read [plan-schema.md](references/plan-schema.md) when creating or
validating V2 manifests and handoffs.

## Conditional inputs

Require `products` and one or more unified `source_references`. Require `models`
only for references classified as `on-model`.

```text
on-model     = Source Reference + Model Card + Products
product-only = Source Reference + Products
```

Do not ask users to split Source Scenes and Source Formats. A batch may contain
both modes. The mode belongs to each reference and each job, not the campaign.

## Reference classification

Classify every source reference on three independent axes:

1. `subject_mode`: `on-model`, `product-only`, or unresolved `hybrid`.
2. `format_type`: `worn-editorial`, `flat-lay`, `tabletop`, `packshot`,
   `product-collage`, `ghost-mannequin`, or a concise explicit custom value.
3. `reference_mode`: `locked-composition` or `vibe-reference`.

Record `classification_confidence`, evidence, and `requires_review`. User
overrides are authoritative. Automatically route a high-confidence
`on-model` or `product-only` reference. Do not execute `hybrid`,
`unclassified`, or low-confidence references until resolved; skip and report
them rather than blocking unrelated ready references when batch semantics allow.

## Workflow

1. Resolve planning-only versus generation. For a new generation task, route
   to Imagen without asking unless the user explicitly selected Lovart.
2. Reuse or create the dated task folder.
3. Inventory models, products, and the single Source References folder.
4. Deduplicate and group model/product views without mixing identities,
   revisions, or colorways. Parse any leading product-name `高` / `中` / `低`
   marker before cleaning the official name; preserve it as structured sales
   metadata rather than passing it to Naming.
5. Visually classify every source reference and store the three classification
   axes, confidence, evidence, and review status.
6. Describe models only when on-model references require identity transfer.
7. Describe each reference's replaceable subjects, count, crop, camera,
   perspective, occlusions, background, light, shadow, texture, and layout.
8. Record every product's official name, category, views, URL, fidelity notes,
   colorway, construction details, `sales_tier`, and `sales_weight`.
9. Curate an on-model outfit or product-only product set. Apply sales tier as a
   soft selection and visibility preference: high may recur more and is
   preferred as a clearly readable hero, medium is baseline, and low appears
   less often. Choose a hero, test silhouette/material/color hierarchy, and
   reject combinations that require redesigning supplied products.
10. For on-model jobs, map one product per wearable slot and match a model.
    For product-only jobs, create explicit `placements` mapping every visible
    source instance to one product and layer position; the same category may
    appear more than once.
11. Apply hard compatibility IDs and soft tags, then build balanced unique
    reference/model/look pairings with sales-aware reuse. Product-only pairings
    have no model. Never let sales tier override physical compatibility,
    category/placement coverage, product fidelity, or batch-level diversity.
12. Compile deterministic attachments: source reference, optional model views,
    then product views grouped by slot and product ID.
13. Write the type-specific replacement prompt. Never use the on-model contract
    for a product-only reference or vice versa.
14. Validate attachment accuracy, replacement-target count, placement coverage,
    official metadata, creative fit, and unresolved classifications.
15. Write `run/plan.json`, `run/current-assets.json`, and `run/prompts.jsonl`.
16. Hand the unchanged creative plan to `pisr-aigc-imagen` by default, or to
    `pisr-aigc-lovart` only when the user explicitly selected Lovart. Master
    must not call a generic generation tool directly.

## Planning commands

```bash
MASTER="$HOME/.codex/skills/pisr-aigc-master/scripts/master_plan.py"

python3 "$MASTER" init \
  --references-dir "/absolute/input/Source References" \
  --products-dir "/absolute/input/Source Products" \
  --models-dir "/absolute/input/Source Models" \
  --output /absolute/master-v2-manifest.json \
  --target-count 12

# Models are optional when every resolved reference is product-only.
# Visually enrich classifications, metadata, looks, and placements first.

python3 "$MASTER" plan \
  --manifest /absolute/master-v2-manifest.json \
  --output-dir "/Users/tianyuli/Codex Projects/AIGC/YYYY-MM-DD-<Task>/run"
```

`--scenes-dir` remains a deprecated alias for `--references-dir` to ease local
transition, but all new manifests use `source_references`.

## Acceptance

- Every reference has a resolved, evidence-backed classification before its job
  executes.
- On-model jobs contain one identity and model attachments; product-only jobs
  contain no model attachment.
- Flat-lay/product-only jobs map every visible replaceable product instance to
  exactly one authoritative product through `placements`.
- No product-only prompt invents a person, body, hand, hanger, or mannequin
  unless explicitly preserved by the approved reference contract.
- Every on-model wearable slot maps one-to-one to an authoritative product.
- Every pairing passes hard constraints and retains complete `look.items` for
  Naming.
- Product-name sales markers are stored as structured metadata, removed from
  official names, and influence selection frequency and hero visibility without
  becoming a hard placement rule.
- `current-assets.json` preserves official product names and reference
  classifications.
- Every new generation task has a resolved backend before execution: Imagen by
  default, or Lovart when explicitly requested. Resumed tasks retain their
  recorded backend unless the user requests a switch.
- Prompts contain creative replacement semantics but not executor-specific
  credentials, concurrency, retries, output resolution, ratio, or naming rules.
