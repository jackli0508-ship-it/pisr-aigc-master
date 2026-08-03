#!/usr/bin/env python3
"""Build deterministic PISR creative plans without running image generation."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from pathlib import Path
import random
import sys
from typing import Any


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
PRODUCT_SLOTS = ("top", "bottom", "shoes", "outerwear", "accessory", "other")
SLOT_LABELS = {
    "top": "上衣",
    "bottom": "下装",
    "shoes": "鞋子",
    "outerwear": "外套",
    "accessory": "配饰",
    "other": "单品",
}
PLANNER_VERSION = 1


class MasterPlanError(RuntimeError):
    pass


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise MasterPlanError(f"File not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise MasterPlanError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise MasterPlanError(f"Expected a JSON object in {path}")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def stable_id(value: str) -> str:
    cleaned = "".join(char.lower() if char.isalnum() else "-" for char in value)
    return "-".join(part for part in cleaned.split("-") if part)[:80] or "item"


def required_text(item: dict[str, Any], field: str, label: str) -> str:
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise MasterPlanError(f"{label} needs a non-empty {field}")
    return value.strip()


def normalized_tags(item: dict[str, Any]) -> set[str]:
    values = item.get("tags", [])
    if not isinstance(values, list):
        raise MasterPlanError(f"tags must be a list: {item!r}")
    return {str(value).strip().lower() for value in values if str(value).strip()}


def validate_image(path_value: str, label: str) -> str:
    path = Path(path_value).expanduser()
    if not path.is_absolute():
        raise MasterPlanError(f"{label} must use an absolute path: {path_value}")
    if not path.is_file():
        raise MasterPlanError(f"{label} not found: {path}")
    if path.suffix.lower() not in IMAGE_EXTENSIONS:
        raise MasterPlanError(f"Unsupported {label}: {path}")
    return str(path.resolve())


def validate_image_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise MasterPlanError(f"{label} needs at least one local image")
    return [validate_image(str(path), label) for path in value]


def image_files(path: Path, recursive: bool = False) -> list[str]:
    iterator = path.rglob("*") if recursive else path.iterdir()
    return sorted(
        str(value.resolve())
        for value in iterator
        if value.is_file() and value.suffix.lower() in IMAGE_EXTENSIONS
    )


def scan_groups(path: Path) -> list[dict[str, Any]]:
    directories = sorted(value for value in path.iterdir() if value.is_dir())
    groups: list[dict[str, Any]] = []
    if directories:
        for directory in directories:
            images = image_files(directory, recursive=True)
            if images:
                groups.append(
                    {"id": stable_id(directory.name), "name": directory.name, "images": images}
                )
    else:
        for raw in image_files(path):
            image = Path(raw)
            groups.append({"id": stable_id(image.stem), "name": image.stem, "images": [raw]})
    return groups


def infer_category(name: str) -> str:
    lowered = name.lower()
    keywords = {
        "top": ("top", "shirt", "tee", "sweater", "hoodie", "jersey", "上衣", "衬衫", "卫衣"),
        "bottom": ("bottom", "pant", "trouser", "jean", "short", "skirt", "裤", "下装", "裙"),
        "shoes": ("shoe", "sneaker", "boot", "loafer", "鞋", "靴"),
        "outerwear": ("outerwear", "jacket", "coat", "blazer", "夹克", "外套", "西装"),
        "accessory": ("accessory", "hat", "cap", "bag", "jewelry", "necklace", "帽", "包", "配饰"),
    }
    for category, candidates in keywords.items():
        if any(candidate in lowered for candidate in candidates):
            return category
    return "other"


def scan_products(path: Path) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    for child in sorted(value for value in path.iterdir() if value.is_dir()):
        category = infer_category(child.name)
        nested = sorted(value for value in child.iterdir() if value.is_dir())
        if category != "other" and nested:
            for product_dir in nested:
                images = image_files(product_dir, recursive=True)
                if images:
                    products.append(
                        {
                            "id": stable_id(product_dir.name),
                            "name": product_dir.name,
                            "images": images,
                            "category": category,
                        }
                    )
            continue
        images = image_files(child, recursive=True)
        if images:
            products.append(
                {
                    "id": stable_id(child.name),
                    "name": child.name,
                    "images": images,
                    "category": category,
                }
            )
    for raw in image_files(path):
        image = Path(raw)
        products.append(
            {
                "id": stable_id(image.stem),
                "name": image.stem,
                "images": [raw],
                "category": infer_category(image.stem),
            }
        )
    return products


def ensure_unique(items: list[dict[str, Any]], label: str) -> set[str]:
    seen: set[str] = set()
    for item in items:
        identifier = required_text(item, "id", label)
        if identifier in seen:
            raise MasterPlanError(f"Duplicate {label} ID: {identifier}")
        seen.add(identifier)
    return seen


def validate_compatible_ids(
    item: dict[str, Any], field: str, valid_ids: set[str], label: str
) -> None:
    values = item.get(field, [])
    if not isinstance(values, list):
        raise MasterPlanError(f"{label}.{field} must be a list")
    unknown = {str(value) for value in values} - valid_ids
    if unknown:
        raise MasterPlanError(f"{label}.{field} contains unknown IDs: {sorted(unknown)}")


def validate_manifest(manifest: dict[str, Any], manifest_path: Path) -> None:
    if manifest_path.suffix.lower() != ".json":
        raise MasterPlanError("Manifest must be a .json file")
    required_text(manifest, "campaign_id", "Manifest")
    target = manifest.get("target_count", 1)
    if not isinstance(target, int) or not 1 <= target <= 100:
        raise MasterPlanError("target_count must be an integer from 1 to 100")
    mode = manifest.get("scene_reference_mode", "locked-composition")
    if mode not in {"locked-composition", "vibe-reference"}:
        raise MasterPlanError("scene_reference_mode must be locked-composition or vibe-reference")

    for key in ("models", "scenes", "products"):
        values = manifest.get(key)
        if not isinstance(values, list) or not values or any(not isinstance(value, dict) for value in values):
            raise MasterPlanError(f"{key} must be a non-empty list of objects")

    model_ids = ensure_unique(manifest["models"], "model")
    for model in manifest["models"]:
        model_id = required_text(model, "id", "Model")
        required_text(model, "name", f"Model {model_id}")
        required_text(model, "description", f"Model {model_id}")
        validate_image_list(model.get("images"), f"Model {model_id}")
        normalized_tags(model)

    scene_ids = ensure_unique(manifest["scenes"], "scene")
    for scene in manifest["scenes"]:
        scene_id = required_text(scene, "id", "Scene")
        required_text(scene, "name", f"Scene {scene_id}")
        required_text(scene, "description", f"Scene {scene_id}")
        validate_image(required_text(scene, "image", f"Scene {scene_id}"), f"Scene {scene_id}")
        normalized_tags(scene)
        validate_compatible_ids(scene, "compatible_model_ids", model_ids, f"Scene {scene_id}")

    product_ids = ensure_unique(manifest["products"], "product")
    products_by_id = {product["id"]: product for product in manifest["products"]}
    for product in manifest["products"]:
        product_id = required_text(product, "id", "Product")
        required_text(product, "name", f"Product {product_id}")
        category = required_text(product, "category", f"Product {product_id}")
        if category not in PRODUCT_SLOTS:
            raise MasterPlanError(f"Product {product_id} has unsupported category: {category}")
        validate_image_list(product.get("images"), f"Product {product_id}")
        normalized_tags(product)

    looks = manifest.get("looks")
    if not isinstance(looks, list) or not looks:
        raise MasterPlanError("looks must contain curated outfits; automatic Cartesian looks are forbidden")
    look_ids = ensure_unique(looks, "look")
    for look in looks:
        look_id = required_text(look, "id", "Look")
        required_text(look, "name", f"Look {look_id}")
        required_text(look, "description", f"Look {look_id}")
        items = look.get("items")
        if not isinstance(items, dict) or not items:
            raise MasterPlanError(f"Look {look_id} needs a non-empty items object")
        for slot, product_id in items.items():
            if slot not in PRODUCT_SLOTS:
                raise MasterPlanError(f"Look {look_id} has unsupported slot: {slot}")
            if product_id not in product_ids:
                raise MasterPlanError(f"Look {look_id} references unknown product: {product_id}")
            product = products_by_id[product_id]
            if slot != "other" and product["category"] != slot:
                raise MasterPlanError(
                    f"Look {look_id} puts {product_id} in {slot}, but its category is {product['category']}"
                )
        hero = required_text(look, "hero_product_id", f"Look {look_id}")
        if hero not in items.values():
            raise MasterPlanError(f"Look {look_id} hero_product_id must appear in look.items")
        normalized_tags(look)
        validate_compatible_ids(look, "compatible_model_ids", model_ids, f"Look {look_id}")
        validate_compatible_ids(look, "compatible_scene_ids", scene_ids, f"Look {look_id}")

    pairings = manifest.get("pairings", [])
    if not isinstance(pairings, list):
        raise MasterPlanError("pairings must be a list")
    seen_pairings: set[tuple[str, str, str]] = set()
    for index, pairing in enumerate(pairings, 1):
        if not isinstance(pairing, dict):
            raise MasterPlanError(f"Pairing {index} must be an object")
        key = (str(pairing.get("scene_id")), str(pairing.get("model_id")), str(pairing.get("look_id")))
        if key[0] not in scene_ids or key[1] not in model_ids or key[2] not in look_ids:
            raise MasterPlanError(f"Pairing {index} references an unknown scene, model, or look")
        if key in seen_pairings:
            raise MasterPlanError(f"Duplicate pairing: {key}")
        seen_pairings.add(key)


def allowed(scene: dict[str, Any], model: dict[str, Any], look: dict[str, Any]) -> bool:
    return all(
        not values or identifier in values
        for values, identifier in (
            (scene.get("compatible_model_ids", []), model["id"]),
            (look.get("compatible_model_ids", []), model["id"]),
            (look.get("compatible_scene_ids", []), scene["id"]),
        )
    )


def compatibility_score(scene: dict[str, Any], model: dict[str, Any], look: dict[str, Any]) -> int:
    scene_tags = normalized_tags(scene)
    model_tags = normalized_tags(model)
    look_tags = normalized_tags(look)
    return 2 * len(scene_tags & model_tags) + 2 * len(model_tags & look_tags) + len(scene_tags & look_tags)


def choose_pairings(manifest: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]:
    scenes = {item["id"]: item for item in manifest["scenes"]}
    models = {item["id"]: item for item in manifest["models"]}
    looks = {item["id"]: item for item in manifest["looks"]}
    target = manifest["target_count"]
    explicit = manifest.get("pairings", [])
    if explicit:
        selected = [(scenes[item["scene_id"]], models[item["model_id"]], looks[item["look_id"]]) for item in explicit]
        invalid = [item for item in selected if not allowed(*item)]
        if invalid:
            raise MasterPlanError("An explicit pairing violates a hard compatibility constraint")
        if len(selected) < target:
            raise MasterPlanError(f"Only {len(selected)} explicit pairings exist for target_count={target}")
        return selected[:target]

    candidates = [
        (scene, model, look)
        for scene, model, look in itertools.product(scenes.values(), models.values(), looks.values())
        if allowed(scene, model, look)
    ]
    if len(candidates) < target:
        raise MasterPlanError(
            f"Only {len(candidates)} unique compatible pairings exist for target_count={target}; add assets or curated looks"
        )

    rng = random.Random(f"{manifest['campaign_id']}:master-pairings")
    rng.shuffle(candidates)
    uses: dict[str, dict[str, int]] = {key: {} for key in ("scene", "model", "look", "product")}
    selected: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    remaining = list(candidates)
    while len(selected) < target:
        def rank(candidate: tuple[dict[str, Any], dict[str, Any], dict[str, Any]]) -> tuple[int, int, int]:
            scene, model, look = candidate
            product_reuse = sum(uses["product"].get(value, 0) for value in look["items"].values())
            reuse = (
                4 * uses["scene"].get(scene["id"], 0)
                + 4 * uses["model"].get(model["id"], 0)
                + 2 * uses["look"].get(look["id"], 0)
                + product_reuse
            )
            return (reuse - 3 * compatibility_score(scene, model, look), reuse, len(selected))

        best = min(range(len(remaining)), key=lambda index: rank(remaining[index]))
        scene, model, look = remaining.pop(best)
        selected.append((scene, model, look))
        for kind, identifier in (("scene", scene["id"]), ("model", model["id"]), ("look", look["id"])):
            uses[kind][identifier] = uses[kind].get(identifier, 0) + 1
        for product_id in look["items"].values():
            uses["product"][product_id] = uses["product"].get(product_id, 0) + 1
    return selected


def attachment_range(start: int, count: int) -> str:
    return f"附件 {start}" if count == 1 else f"附件 {start}–{start + count - 1}"


def build_attachments(
    scene: dict[str, Any], model: dict[str, Any], look: dict[str, Any], products: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    attachments = [{"index": 1, "role": "scene", "id": scene["id"], "path": scene["image"]}]
    for path in model["images"]:
        attachments.append({"index": len(attachments) + 1, "role": "model-card", "id": model["id"], "path": path})
    for slot in PRODUCT_SLOTS:
        product_id = look["items"].get(slot)
        if not product_id:
            continue
        for path in products[product_id]["images"]:
            attachments.append({"index": len(attachments) + 1, "role": f"product:{slot}", "id": product_id, "path": path})
    return attachments


def build_prompt(manifest: dict[str, Any], job: dict[str, Any], products: dict[str, dict[str, Any]]) -> str:
    mode = manifest.get("scene_reference_mode", "locked-composition")
    model_refs = [item for item in job["attachments"] if item["role"] == "model-card"]
    model_range = attachment_range(model_refs[0]["index"], len(model_refs))
    if mode == "vibe-reference":
        opening = (
            "附件 1 只作为氛围与概念参考，不是构图母版。继承材质、光线语言、色彩、颗粒与整体情绪，"
            "但创建明显不同的地点、背景、构图、镜头和人物姿势。"
        )
        model_line = f"新场景主角使用{model_range}中同一个模特：{job['model']['description']}。"
    else:
        opening = "附件 1 是唯一场景与构图母版。"
        model_line = (
            f"把附件 1 中原人物替换成{model_range}里的同一个模特：{job['model']['description']}。"
            "身份来自模卡，姿势与身体位置来自附件 1。"
        )
    lines = [opening, model_line, "", "逐项替换："]
    number = 1
    for slot in PRODUCT_SLOTS:
        product_id = job["look"]["items"].get(slot)
        if not product_id:
            continue
        product = products[product_id]
        refs = [item for item in job["attachments"] if item["role"] == f"product:{slot}" and item["id"] == product_id]
        line = f"{number}. 将原{SLOT_LABELS[slot]}替换为{attachment_range(refs[0]['index'], len(refs))}中的 {product['name']}"
        notes = str(product.get("notes") or "").strip().rstrip("。.")
        if notes:
            line += f"；{notes}"
        lines.append(line + "。")
        number += 1
    if mode == "locked-composition":
        lines.extend(
            [
                "",
                "严格保留附件 1 的姿势、动作、表情、视线、手脚位置、人物大小、裁切、镜头、透视、背景、构图、光线、颗粒与整体质感。",
                "服装只为该身体和姿势适配必要的透视、褶皱、张力与遮挡，不得重新设计产品，也不要保留已分配 slot 的原服装。",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "新场景必须与附件 1 的空间、画面结构、镜头和姿势有清晰区别，同时保持相同的氛围语言。",
                "严格保持目标商品的身份和结构，只做自然穿着所需的褶皱、张力、遮挡与透视适配。",
            ]
        )
    lines.append("只生成 1 张与该 pairing 对应的成片。")
    for requirement in manifest.get("negative_requirements", []):
        lines.append(f"不要：{requirement}")
    return "\n".join(lines)


def command_init(args: argparse.Namespace) -> None:
    models_dir = Path(args.models_dir).expanduser().resolve()
    scenes_dir = Path(args.scenes_dir).expanduser().resolve()
    products_dir = Path(args.products_dir).expanduser().resolve()
    for label, path in (("models", models_dir), ("scenes", scenes_dir), ("products", products_dir)):
        if not path.is_dir():
            raise MasterPlanError(f"{label} directory not found: {path}")
    models = scan_groups(models_dir)
    scenes = [
        {
            "id": stable_id(Path(raw).stem),
            "name": Path(raw).stem,
            "image": raw,
            "source_url": "",
            "description": "Describe pose, crop, camera, occlusion, background, light, grain, and styling context.",
            "tags": [],
            "compatible_model_ids": [],
            "usage_status": "unverified",
        }
        for raw in image_files(scenes_dir, recursive=True)
    ]
    products = scan_products(products_dir)
    if not models or not scenes or not products:
        raise MasterPlanError("models, scenes, and products must each contain images")
    manifest = {
        "campaign_id": stable_id(args.campaign_id or products_dir.name),
        "target_count": args.target_count,
        "scene_reference_mode": "locked-composition",
        "models": [
            {**model, "description": "Describe face, hair, grooming, skin tone, body proportions, presentation, and styling vocabulary.", "tags": []}
            for model in models
        ],
        "scenes": scenes,
        "products": [
            {**product, "source_url": "", "notes": "Record exact silhouette, color, graphics, material, seams, hardware, and construction.", "tags": [], "usage_status": "unverified"}
            for product in products
        ],
        "looks": [],
        "pairings": [],
        "negative_requirements": [],
    }
    output = Path(args.output).expanduser().resolve()
    write_json(output, manifest)
    print(output)


def command_plan(args: argparse.Namespace) -> None:
    manifest_path = Path(args.manifest).expanduser().resolve()
    manifest = read_json(manifest_path)
    validate_manifest(manifest, manifest_path)
    products = {item["id"]: item for item in manifest["products"]}
    selected = choose_pairings(manifest)
    jobs: list[dict[str, Any]] = []
    for index, (scene, model, look) in enumerate(selected, 1):
        job = {
            "job_id": f"{stable_id(manifest['campaign_id'])}-{index:03d}-source-original",
            "artifact_count": 1,
            "scene_reference_mode": manifest.get("scene_reference_mode", "locked-composition"),
            "scene": scene,
            "model": model,
            "look": look,
            "attachments": build_attachments(scene, model, look, products),
        }
        job["prompt"] = build_prompt(manifest, job, products)
        jobs.append(job)
    fingerprint = hashlib.sha256(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    plan = {
        "planner": "pisr-aigc-master",
        "planner_version": PLANNER_VERSION,
        "campaign_id": manifest["campaign_id"],
        "manifest_fingerprint": fingerprint,
        "scene_reference_mode": manifest.get("scene_reference_mode", "locked-composition"),
        "pairing_count": len(jobs),
        "target_count": len(jobs),
        "jobs": jobs,
    }
    current_assets = {
        "campaign_id": manifest["campaign_id"],
        "models": manifest["models"],
        "scenes": manifest["scenes"],
        "products": manifest["products"],
        "looks": manifest["looks"],
    }
    output_dir = Path(args.output_dir).expanduser().resolve()
    write_json(output_dir / "plan.json", plan)
    write_json(output_dir / "current-assets.json", current_assets)
    prompts_path = output_dir / "prompts.jsonl"
    prompts_path.parent.mkdir(parents=True, exist_ok=True)
    prompts_path.write_text(
        "".join(
            json.dumps(
                {"job_id": job["job_id"], "prompt": job["prompt"], "attachments": job["attachments"]},
                ensure_ascii=False,
            )
            + "\n"
            for job in jobs
        ),
        encoding="utf-8",
    )
    print(json.dumps({"output_dir": str(output_dir), "jobs": len(jobs)}, indent=2))


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="PISR creative sourcing, styling, matching, and replacement planner")
    commands = result.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Create a starter three-input master manifest")
    init.add_argument("--models-dir", required=True)
    init.add_argument("--scenes-dir", required=True)
    init.add_argument("--products-dir", required=True)
    init.add_argument("--output", required=True)
    init.add_argument("--campaign-id", default="")
    init.add_argument("--target-count", type=int, default=48)
    init.set_defaults(func=command_init)
    plan = commands.add_parser("plan", help="Validate curated looks and build deterministic jobs")
    plan.add_argument("--manifest", required=True)
    plan.add_argument("--output-dir", required=True)
    plan.set_defaults(func=command_plan)
    return result


def main() -> None:
    try:
        args = parser().parse_args()
        args.func(args)
    except MasterPlanError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
