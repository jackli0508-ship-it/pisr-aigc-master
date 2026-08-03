# PISR reference sourcing

## Contents

1. Search boundary
2. Scene discovery
3. Model-card discovery
4. Product-reference capture
5. Qualification and lineage

## 1. Search boundary

Use user-provided libraries first. When external discovery is requested, read
and use `agent-reach` for web or platform research. Use the browser skill to
inspect candidate pages and capture clean media. Do not treat a search-result
thumbnail, Pinterest pin, or product-page screenshot as the final reference
when the original image is available.

Record the original page URL, source platform, capture date, and usage status.
Pinterest is a discovery surface, not proof of ownership or usage permission.

## 2. Scene discovery

Build searches from five axes:

`person/action + location + camera/crop + lighting + editorial style`

Examples include seated library portrait, full-body stairwell streetwear,
low-angle convenience-store flash, or side-profile studio hard light.

Select scenes that:

- contain a clearly readable person and pose;
- have sufficient face, limb, garment, and contact-point information;
- offer a strong camera, crop, composition, subject scale, and lighting idea;
- contain garments that can be mapped to the available product slots;
- do not rely on extreme occlusion, impossible perspective, or unreadable body
  geometry for their appeal;
- are strong enough to use as-is rather than requiring arbitrary variants.

Record the intended mode. In `locked-composition`, the scene supplies pose,
crop, camera, perspective, subject scale, background, light, and texture. In
`vibe-reference`, it supplies only atmosphere, materiality, lighting language,
color response, grain, and broad concept.

## 3. Model-card discovery

Prefer an authoritative model library or user-approved cards. Keep all views of
one identity together and reject groups with mixed identities, heavy face
filters, incompatible hair states, or contradictory body proportions.

Prefer a useful set of views:

- clean front or near-front face;
- three-quarter face and body;
- profile or full-body view when available;
- consistent grooming, skin tone, hair, and presentation.

Describe only traits needed for identity transfer. Do not infer sensitive
attributes or invent biographical claims.

## 4. Product-reference capture

Use the official product page or another authoritative user-approved source.
Preserve the exact product name and variant. Capture original product media,
not the surrounding webpage, whenever possible.

Retain:

- front/full view;
- side, back, or three-quarter view;
- detail views for graphics, text, hardware, seams, distressing, knit, wash,
  transparency, or material sheen;
- official colorway and variant information.

Reject a reference set when views show different colorways or revisions under
one product ID. Record fidelity notes for details that generation commonly
loses.

## 5. Qualification and lineage

Deduplicate local files by content hash. Keep a candidate only when its role,
identity or product variant, source URL, and local file path are unambiguous.
Use a status such as `user-provided`, `approved`, or `unverified`; never convert
an unknown usage status into an approval.
