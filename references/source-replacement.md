# PISR Master V2 source-reference replacement

## Shared transformation model

Treat the source reference as structured evidence:

- subjects: people, products, props, count, placement, contact, and occlusion;
- frame: crop, camera, perspective, scale, orientation, and layout;
- environment: background, surface, spatial relationships, and shadows;
- rendering: light direction, contrast, color response, grain, and texture.

Product references are authoritative for product identity. Model cards are
authoritative only for on-model identity transfer.

## Reference modes

Use `locked-composition` by default. Preserve the reference's subject count,
placement, scale, crop, camera, perspective, background, light, shadows, grain,
and texture.

Use `vibe-reference` only after an explicit user request. Preserve atmosphere,
materiality, lighting language, color, and broad concept while creating a
visibly different composition.

## On-model contract

Attachment order begins with one Source Reference, then all views of one model,
then products grouped by slot and product ID.

- Replace the source person with the selected model identity.
- Preserve source pose, gesture, gaze, expression, body placement, crop,
  camera, perspective, background, light, and contact points when locked.
- Map one product to each visible wearable slot.
- Preserve product colorway, silhouette, construction, graphics, material,
  wash, seams, pockets, hardware, and front/back logic.
- Adapt only drape, folds, tension, occlusion, and perspective required by the
  locked body and pose.

## Product-only contract

Attachment order begins with one Source Reference and contains no model card.
Products follow, grouped by category and product ID.

- Treat each visible replaceable source product as a placement instance.
- Replace every placement one-to-one with its assigned product.
- Preserve product count, spatial position, orientation, relative scale,
  overlap, layer order, crop, surface, background, camera, light, shadows,
  folds, and photographic texture when locked.
- Adapt only the folds, flattening, gravity, contact shadow, occlusion, and
  perspective needed for the reference surface and arrangement.
- Never merge details between products or retain an old source product in an
  assigned placement.
- Do not invent a person, body, hand, hanger, mannequin, or worn presentation
  unless the resolved contract explicitly preserves one.

For a flat lay, name each placement by stable visual location such as
`foreground`, `upper-left`, or `upper-right`. Do not identify placements by the
source garment's brand or color when location is sufficient.

## Prompt structure

Write one concise task-specific block:

1. identify Attachment 1, subject mode, format type, and reference mode;
2. for on-model, identify the model attachment range;
3. map every wearable slot or product placement to exact product attachments;
4. state what composition evidence to preserve or change;
5. state product-specific fidelity notes;
6. prohibit cross-product blending and unrequested subjects;
7. request exactly one result.

Do not add backend-specific resolution, reference-limit, concurrency, retry,
ratio, naming, or grain rules. The selected executor owns those.

## Review

For on-model jobs, review identity, anatomy, pose, garment placement, and scene
drift. For product-only jobs, review product count, placement coverage,
orientation, overlap order, product fusion, construction, label/graphic
fidelity, surface contact, shadows, and invented human elements.
