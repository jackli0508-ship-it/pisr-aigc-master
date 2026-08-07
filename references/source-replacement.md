# PISR source-led replacement

## Contents

1. Transformation model
2. Scene modes
3. Attachment contract
4. Replacement contract
5. Prompt structure
6. Creative review

## 1. Transformation model

Treat the source scene as structured evidence, not a generic moodboard:

- source person: pose, gesture, expression, gaze, body placement, and contact;
- frame: crop, camera, lens impression, perspective, subject scale, and layout;
- environment: background objects, spatial relationships, shadows, and props;
- rendering: light direction, contrast, color response, grain, and texture.

The target model supplies identity. Product references supply garments and
accessories. Never let the source person's identity or assigned old garments
survive merely because they fit the original pixels more easily.

## 2. Scene modes

Use `locked-composition` by default. Preserve the source pose, action, hand and
foot placement, expression, subject size, crop, camera, perspective, background,
composition, light, grain, and overall texture.

Use `vibe-reference` only after an explicit user request. Preserve atmosphere,
materiality, lighting language, color, grain, and broad concept, but create a
visibly different location, background structure, composition, camera, and
pose. Do not accidentally produce a near-copy while calling it a new scene.

## 3. Attachment contract

Order attachments deterministically:

1. exactly one scene reference;
2. every view of the selected model, kept contiguous;
3. every view of each product, grouped contiguously and ordered by `top`,
   `bottom`, `shoes`, `outerwear`, `accessory`, then `other`.

Name exact attachment ranges in the prompt. Never rely on visual guessing when
metadata can identify the role.

## 4. Replacement contract

- Replace the original person with the selected model identity.
- Replace each assigned garment slot one-to-one with its product ID.
- Preserve product category, silhouette, proportion, length, volume, color,
  graphics, typography, fabric, wash, seams, pockets, hardware, and front/back
  construction.
- Adapt only drape, fold, tension, occlusion, and perspective needed for the
  source body and pose.
- Do not blend details across products, retain an assigned source garment,
  invent a new product, or add unrequested clothing and accessories.

## 5. Prompt structure

Write one concise task-specific block:

1. identify the scene and its mode;
2. identify the model attachment range and request identity replacement;
3. map every product slot to its attachment range and official name;
4. state what scene properties to preserve or deliberately change;
5. state product-specific fidelity notes;
6. request exactly one source-led result.

Do not add backend-specific technical quality or ratio blocks here. The
selected executor appends them: `pisr-aigc-lovart` for Lovart or
`pisr-aigc-imagen` for ChatGPT native Image.

## 6. Creative review

Warn when model identity, source composition, pose, scene, product construction,
garment placement, hero-product legibility, outfit coherence, or scene fit
drifts. Separate creative-plan problems from backend execution failures.
