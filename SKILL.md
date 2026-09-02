---
name: pisr-aigc-master
description: "PISR AIGC Master V3: orchestrate mixed Source References by classifying and routing every reference to one of three specialist branches—pisr-aigc-on-model, pisr-aigc-product-focused, or pisr-aigc-graphic-composite—then maintain batch-level product strategy, unified planning, backend selection, and delivery handoffs. Use for PISR fashion-image batches containing worn scenes, product-only imagery, graphic-design composites, or any mixture of them."
---

# PISR AIGC Master V3

Own the orchestration layer for PISR source-led fashion images:

`unified references -> classification -> branch routing -> unified plan -> executor -> delivery`

Keep one Source References folder and one task folder. Classify and route each
reference independently; a batch may use all three branches.

## Three specialist branches

| `pipeline_branch` | Specialist Skill | Route when |
|---|---|---|
| `on-model` | `pisr-aigc-on-model` | The primary contract is replacing people and worn garments in a photographic scene. |
| `product-focused` | `pisr-aigc-product-focused` | The primary contract is replacing product instances without people: flat lay, tabletop, packshot, ghost mannequin, hanging product, or product collage. |
| `graphic-composite` | `pisr-aigc-graphic-composite` | Graphic structure is material to the ad: panels, multiple views, mixed photo/product modules, inset details, typography, annotations, arrows, or decorative copy. |

Graphic Composite takes precedence whenever removing its graphic layer would
materially change the reference's hierarchy or meaning, even when the image
also contains models or products. It may delegate photographic modules to the
other two branches.

## Master responsibility boundary

Master owns:

- reference classification, evidence, confidence, and branch routing;
- source lineage and authoritative model/product metadata;
- validation and propagation of Source Products Collector package lineage;
  Master consumes semantic view roles and the prebuilt standard Product Board
  without reclassifying front/back or rebuilding the ordinary board, then
  selects the executor-appropriate product-reference source described below;
- batch-level sales-tier strategy, product frequency, reuse, outfit-combination
  diversity, justified repeat exceptions, hero allocation, and compatibility;
- task-folder creation, unified plan schema, backend selection, and delivery
  orchestration;
- one shared `run/timings.json` contract for stage, job, ratio, retry, and
  downstream-handoff timing; Master initializes and finalizes the run clock,
  while each owner records only its own stages; the contract preserves
  `timed_out`, `cancelled`, and `superseded` native attempts so Imagen stall
  recovery remains measurable without changing creative decisions;
- final count, ratio, pairing, Naming, and optional Grain handoff.

Specialist branches own scene-specific analysis, prompts, module plans, and
acceptance rules. They must not rebalance the batch, change official product
assignments, create another task folder, or select a backend.

Executors retain their existing ownership:

- `pisr-aigc-imagen`: default native Image execution;
- `pisr-aigc-lovart`: execution only when explicitly selected or resumed;
- `pisr-aigc-ratio-adjustment`: separately requested ratio conversion/Expand;
- `pisr-aigc-naming`: product-derived final filenames;
- `pisr-aigc-grain`: terminal GrainLab pass when requested.

## Backend choice

Use Imagen by default. Use Lovart only when explicitly requested. Retain a
resumed task's recorded backend unless the user requests a switch. Master must
not call a generic image generator directly.

### Backend-specific product-reference policy

Treat the Source Products Collector package as one authoritative lineage with
two executor-specific attachment forms:

- **Imagen:** normally attach `_derived/product-board-standard-v1.jpg`; Imagen's
  attachment limit is the reason the compact board exists.
- **Lovart:** attach the original product images from each product's `views/`
  folder, using `product_package.semantic_views[].semantic_path` when the
  package is prepared. Exclude `_derived` boards, contact sheets, and other
  composites from generation attachments.

When Lovart cannot accept every original view, select the smallest sufficient
subset from `views/` by visible angle and product-risk evidence; do not replace
the originals with a derived board. Record selected paths, semantic roles, and
the selection reason. A derived fallback on the Lovart path requires explicit
user approval; if approved, record that override instead of silently changing
lineage.

## Classification and routing

Classify every Source Reference on four axes:

1. `pipeline_branch`: `on-model`, `product-focused`, `graphic-composite`, or
   unresolved `unclassified`;
2. `subject_mode`: `on-model`, `product-only`, `hybrid`, or `unclassified`;
3. `format_type`: `worn-editorial`, `flat-lay`, `tabletop`, `packshot`,
   `ghost-mannequin`, `hanging-product`, `product-collage`,
   `graphic-design-composite`, or a concise custom value;
4. `reference_mode`: `locked-composition` or `vibe-reference`.

Record confidence, evidence, and `requires_review`. A resolved branch must be
consistent with the visual contract:

- `on-model` requires `subject_mode = on-model`;
- `product-focused` requires `subject_mode = product-only`;
- `graphic-composite` may use on-model, product-only, or hybrid modules.

Do not route low-confidence or unresolved references. Skip them while unrelated
ready jobs continue.

## Workflow

1. Resolve planning-only versus generation and backend.
2. Create or resume exactly one dated task folder under
   `/Users/tianyuli/Codex Projects/AIGC/`. Initialize or resume
   `run/timings.json` before inventory and keep one run clock across Master,
   branch planning, Imagen, Naming, and optional Grain. Do not reset completed
   timing events when resuming.
3. Inventory unified references, products, and conditional model cards. For
   every product, prefer a validated Source Products Collector package:
   `product-views.json` plus `_derived/product-board-standard-v1.jpg`. Record
   the manifest, board, semantic-view contract, and hashes in authoritative
   product metadata. Do not recursively treat `views/` and `_derived/` as
   separate product images. This inventory does not make the board the
   universal generation attachment: apply the backend-specific policy above.
4. Parse leading `高` / `中` / `低` product markers into structured sales
   metadata; keep official names clean.
5. Visually classify every reference and set `pipeline_branch` plus the three
   existing classification axes.
6. Curate the whole batch: product frequency, hero visibility, reuse,
   compatibility, model assignment, outfit/product sets, and diversity. Build
   a core-combination ledger and prefer an unused compatible combination for
   each new job. Product reuse is allowed, but do not repeatedly lock the same
   top and bottom together when either can be re-paired credibly. Shoes- or
   accessory-only changes do not make a repeated core outfit unique. Treat
   this as a strong default, not an absolute ban: when compatible inventory,
   scene fit, product fidelity, or commercial priority makes full uniqueness
   unreasonable, allow a small minority of repeats—normally one or two in a
   batch—and record the reason instead of forcing a weak look.
7. Build one approved pairing for each job and preserve complete `look.items`,
   its core `combination_signature`, repeat index, and any repeat reason.
8. Dispatch each pairing to its `branch_skill`:
   - `pisr-aigc-on-model`;
   - `pisr-aigc-product-focused`;
   - `pisr-aigc-graphic-composite`.
9. Merge the branch handoff without changing the approved pairing. Record
   `pipeline_branch`, `branch_skill`, branch plan, acceptance rules, and prompt.
10. Write `run/plan.json`, `run/current-assets.json`, and `run/prompts.jsonl`.
    Record Master classification, curation, branch-handoff, and plan-write
    durations with the shared timing recorder.
11. Record `backend` and `product_reference_policy`, compile backend-specific
    product attachments, then route the unified plan to Imagen or Lovart.
12. Validate final ratios/counts, then invoke Naming and optional Grain. Wrap
    each downstream handoff in a timing event rather than modifying that
    downstream skill solely for measurement.

When a legacy product folder has no valid package, keep the existing raw-view
compatibility path for that run and record `product_package_status = legacy-fallback`.
Do not pretend the folder was preprocessed. Prefer sending it through
`pisr-source-products-collector` once so later jobs reuse the package.

Read [routing.md](references/routing.md) for ambiguous examples,
[styling-and-matching.md](references/styling-and-matching.md) before curation,
[source-replacement.md](references/source-replacement.md) before branch prompt
handoff, [plan-schema.md](references/plan-schema.md) when writing V3 files, and
[timing-schema.md](references/timing-schema.md) before a generation run.

## Task-folder ownership

Create exactly one task folder:

`/Users/tianyuli/Codex Projects/AIGC/YYYY-MM-DD-<Title-Kebab-Case>/`

Keep user-facing assets flat in `results/` and resumable state in `run/`.
Branches and executors reuse it and never create a second total task folder.

## Planning commands

```bash
MASTER="$HOME/.codex/skills/pisr-aigc-master/scripts/master_plan.py"

python3 "$MASTER" init \
  --references-dir "/absolute/input/Source References" \
  --products-dir "/absolute/input/Source Products" \
  --models-dir "/absolute/input/Source Models" \
  --output /absolute/master-v3-manifest.json \
  --target-count 12

# Visually enrich classifications, looks, and branch plans before planning.
python3 "$MASTER" plan \
  --manifest /absolute/master-v3-manifest.json \
  --output-dir "/Users/tianyuli/Codex Projects/AIGC/YYYY-MM-DD-<Task>/run"
```

`--scenes-dir` remains a deprecated alias for `--references-dir`.

## Acceptance

- Every ready reference has evidence-backed `pipeline_branch` and
  `branch_skill` routing.
- On-model jobs contain model identity and complete wearable-slot mapping.
- Product-focused jobs contain exact placement coverage and no unapproved
  person.
- Graphic-composite jobs contain modules, ratio-specific layout intent,
  protected zones, collision QA, and no non-uniform scaling.
- Master retains batch-level sales strategy and complete official metadata.
- Most jobs use a unique core outfit/product-set combination. Reusing only
  shoes or accessories does not satisfy combination diversity. Any repeated
  core combination remains a minority, has a recorded constraint-based reason,
  and is preferable to an incompatible or product-altering forced alternative.
- Every packaged product retains `product-views.json`, standard-board, and
  semantic-view lineage; downstream branches and executors can distinguish a
  reusable package from a recorded legacy fallback.
- Every Lovart job uses original Source Product `views/` attachments and
  contains no `_derived` product asset unless the user explicitly approved and
  the plan recorded a derived-reference override.
- Branches do not select backends or create task folders.
- Every final job remains traceable from reference through branch and executor
  to Naming.
- Every generation run retains one resumable `run/timings.json`; stage totals,
  per-job events, retries, and wall-clock duration remain measurable without
  changing creative or quality gates.

## V2 recovery

The final pre-V3 code is preserved in Git as tag `v2.2.0` and branch
`archive/master-v2`. To inspect or restore it, use `git switch
archive/master-v2` or create a new branch from `v2.2.0`.
