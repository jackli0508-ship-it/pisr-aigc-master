#!/usr/bin/env python3
"""Build deterministic PISR Master V3 plans from unified Source References."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import random
import re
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
SUBJECT_MODES = {"on-model", "product-only", "hybrid", "unclassified"}
REFERENCE_MODES = {"locked-composition", "vibe-reference"}
READY_SUBJECT_MODES = {"on-model", "product-only"}
PIPELINE_BRANCHES = {"on-model", "product-focused", "graphic-composite", "unclassified"}
READY_PIPELINE_BRANCHES = {"on-model", "product-focused", "graphic-composite"}
BACKENDS = {"imagen", "lovart"}
BRANCH_SKILLS = {
    "on-model": "pisr-aigc-on-model",
    "product-focused": "pisr-aigc-product-focused",
    "graphic-composite": "pisr-aigc-graphic-composite",
}
PLANNER_VERSION = 3
SALES_TIER_WEIGHTS = {"high": 3, "medium": 2, "low": 1, "unranked": 0}
SALES_REUSE_FACTORS = {"high": 0.5, "medium": 1.0, "low": 1.5, "unranked": 1.0}
COMBINATION_REUSE_PENALTY = 8
SALES_TIER_PREFIX = re.compile(
    r"^\s*(?:【\s*([高中低])\s*】|\[\s*([高中低])\s*\]|"
    r"\(\s*([高中低])\s*\)|（\s*([高中低])\s*）|"
    r"([高中低])(?=\s|[-_—–:：]))[\s\-_—–:：]*"
)
SALES_TIER_FROM_CHINESE = {"高": "high", "中": "medium", "低": "low"}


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


def parse_sales_tier(value: str) -> tuple[str, str]:
    """Return a clean official name and its filename-derived sales tier."""
    original = value.strip()
    match = SALES_TIER_PREFIX.match(original)
    if not match:
        return original, "unranked"
    marker = next(group for group in match.groups() if group)
    clean_name = original[match.end():].strip()
    if not clean_name:
        return original, "unranked"
    return clean_name, SALES_TIER_FROM_CHINESE[marker]


def product_record(
    name: str,
    images: list[str],
    category: str,
    product_package: dict[str, Any] | None = None,
) -> dict[str, Any]:
    clean_name, sales_tier = parse_sales_tier(name)
    record = {
        "id": stable_id(clean_name),
        "name": clean_name,
        "images": images,
        "category": category,
        "sales_tier": sales_tier,
        "sales_weight": SALES_TIER_WEIGHTS[sales_tier],
        "product_package_status": "prepared" if product_package else "legacy-fallback",
    }
    if product_package:
        record["product_package"] = product_package
        package_name = str(product_package.get("product_name") or "").strip()
        if package_name:
            record["name"] = package_name
            record["id"] = stable_id(package_name)
        package_priority = str(product_package.get("priority") or "").strip().lower()
        if package_priority in SALES_TIER_WEIGHTS:
            record["sales_tier"] = package_priority
            record["sales_weight"] = SALES_TIER_WEIGHTS[package_priority]
    return record


def product_sales_tier(product: dict[str, Any]) -> str:
    tier = str(product.get("sales_tier") or "unranked").strip().lower()
    if tier not in SALES_TIER_WEIGHTS:
        raise MasterPlanError(
            f"Product {product.get('id', 'unknown')} has unsupported sales_tier: {tier}"
        )
    return tier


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


def sha256_file(path_value: str) -> str:
    digest = hashlib.sha256()
    with Path(path_value).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_declared_sha256(path_value: str, declared: Any, label: str) -> None:
    expected = str(declared or "").strip().lower()
    if not expected:
        return
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise MasterPlanError(f"{label} has an invalid declared SHA-256")
    actual = sha256_file(path_value)
    if actual != expected:
        raise MasterPlanError(
            f"{label} SHA-256 mismatch: expected {expected}, found {actual}"
        )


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


def packaged_product_record(product_dir: Path, category: str) -> dict[str, Any] | None:
    manifest_path = product_dir / "product-views.json"
    if not manifest_path.is_file():
        return None
    payload = read_json(manifest_path)
    if payload.get("schema_version") != "product-view-contract-v1":
        raise MasterPlanError(f"Unsupported product package schema: {manifest_path}")
    view_contract = payload.get("view_contract")
    views = payload.get("views")
    derived = payload.get("derived_assets")
    if not isinstance(view_contract, dict) or view_contract.get("human_reviewed") is not True:
        raise MasterPlanError(f"Product package is not human-reviewed: {manifest_path}")
    if not isinstance(views, list) or not 4 <= len(views) <= 6:
        raise MasterPlanError(f"Product package must contain 4–6 semantic views: {manifest_path}")
    if not isinstance(derived, list):
        raise MasterPlanError(f"Product package has no derived assets: {manifest_path}")
    board_record = next(
        (
            item
            for item in derived
            if isinstance(item, dict)
            and item.get("type") == "generation-ready-product-board"
            and item.get("version") == "standard-v1"
        ),
        None,
    )
    if not board_record:
        raise MasterPlanError(f"Product package has no standard-v1 board: {manifest_path}")

    def resolve_package_path(raw: Any, fallback: Path | None = None) -> str:
        candidate = Path(str(raw)).expanduser() if raw else fallback
        if candidate is None:
            raise MasterPlanError(f"Missing product package path in {manifest_path}")
        if not candidate.is_absolute():
            candidate = product_dir / candidate
        return validate_image(str(candidate), f"Product package asset {manifest_path}")

    board_path = resolve_package_path(
        board_record.get("path"),
        product_dir / "_derived" / "product-board-standard-v1.jpg",
    )
    validate_declared_sha256(
        board_path,
        board_record.get("sha256"),
        f"Product package board {manifest_path}",
    )
    semantic_views: list[dict[str, Any]] = []
    for index, view in enumerate(views, start=1):
        if not isinstance(view, dict):
            raise MasterPlanError(f"Invalid semantic view {index} in {manifest_path}")
        role = str(view.get("role") or "").strip()
        if not role:
            raise MasterPlanError(f"Missing semantic role {index} in {manifest_path}")
        path_value = view.get("semantic_path")
        fallback = product_dir / "views" / str(view.get("semantic_filename") or "")
        path = resolve_package_path(path_value, fallback)
        validate_declared_sha256(
            path,
            view.get("sha256"),
            f"Semantic view {index} in {manifest_path}",
        )
        semantic_views.append({**view, "role": role, "semantic_path": path})
    package = {
        "manifest_path": str(manifest_path.resolve()),
        "standard_board_path": board_path,
        "schema_version": payload["schema_version"],
        "product_name": payload.get("product_name"),
        "priority": payload.get("priority"),
        "view_contract": view_contract,
        "semantic_views": semantic_views,
    }
    return product_record(product_dir.name, [board_path], category, package)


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
        "accessory": ("accessory", "accessories", "hat", "cap", "bag", "jewelry", "necklace", "帽", "包", "配饰"),
    }
    for category, candidates in keywords.items():
        if any(candidate in lowered for candidate in candidates):
            return category
    return "other"


def scan_products(path: Path) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    for child in sorted(
        value
        for value in path.iterdir()
        if value.is_dir() and not value.name.startswith((".", "_"))
    ):
        category = infer_category(child.name)
        nested = sorted(
            value
            for value in child.iterdir()
            if value.is_dir() and not value.name.startswith((".", "_"))
        )
        if category != "other" and nested:
            for product_dir in nested:
                packaged = packaged_product_record(product_dir, category)
                if packaged:
                    products.append(packaged)
                    continue
                images = image_files(product_dir, recursive=True)
                if images:
                    products.append(product_record(product_dir.name, images, category))
            continue
        packaged = packaged_product_record(child, category)
        if packaged:
            products.append(packaged)
            continue
        images = image_files(child, recursive=True)
        if images:
            products.append(product_record(child.name, images, category))
    for raw in image_files(path):
        image = Path(raw)
        products.append(product_record(image.stem, [raw], infer_category(image.stem)))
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


def flatten_product_ids(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        result: list[str] = []
        for item in value:
            result.extend(flatten_product_ids(item))
        return result
    if isinstance(value, dict) and isinstance(value.get("id"), str):
        return [value["id"]]
    raise MasterPlanError(f"Unsupported product reference in look.items: {value!r}")


def ordered_look_products(look: dict[str, Any]) -> list[tuple[str, str]]:
    items = look.get("items")
    if not isinstance(items, dict) or not items:
        raise MasterPlanError(f"Look {look.get('id', 'unknown')} needs a non-empty items object")
    result: list[tuple[str, str]] = []
    for slot in PRODUCT_SLOTS:
        if slot in items:
            result.extend((slot, product_id) for product_id in flatten_product_ids(items[slot]))
    for slot in items:
        if slot not in PRODUCT_SLOTS:
            raise MasterPlanError(f"Look {look.get('id', 'unknown')} has unsupported slot: {slot}")
    return result


def outfit_combination_signature(look: dict[str, Any]) -> str:
    """Return the batch-level core outfit/product-set signature for a look."""
    grouped: dict[str, list[str]] = {slot: [] for slot in PRODUCT_SLOTS}
    for slot, product_id in ordered_look_products(look):
        grouped[slot].append(product_id)

    # A repeated top+bottom base remains a repeat even when outerwear, shoes,
    # accessories, the model, or the reference changes.
    if grouped["top"] and grouped["bottom"]:
        signature_slots = ("top", "bottom")
    else:
        signature_slots = tuple(
            slot for slot in ("outerwear", "top", "bottom", "other") if grouped[slot]
        )
    if not signature_slots:
        signature_slots = tuple(slot for slot in PRODUCT_SLOTS if grouped[slot])

    return "|".join(
        f"{slot}:{product_id}"
        for slot in signature_slots
        for product_id in sorted(grouped[slot])
    )


def validate_placements(look: dict[str, Any], product_ids: set[str]) -> None:
    placements = look.get("placements", [])
    if not isinstance(placements, list):
        raise MasterPlanError(f"Look {look['id']}.placements must be a list")
    seen: set[str] = set()
    for placement in placements:
        if not isinstance(placement, dict):
            raise MasterPlanError(f"Look {look['id']} has a non-object placement")
        placement_id = required_text(placement, "placement_id", f"Look {look['id']} placement")
        if placement_id in seen:
            raise MasterPlanError(f"Look {look['id']} has duplicate placement {placement_id}")
        seen.add(placement_id)
        product_id = required_text(placement, "product_id", f"Placement {placement_id}")
        if product_id not in product_ids:
            raise MasterPlanError(f"Placement {placement_id} references unknown product {product_id}")


def validate_manifest(manifest: dict[str, Any], manifest_path: Path) -> None:
    if manifest_path.suffix.lower() != ".json":
        raise MasterPlanError("Manifest must be a .json file")
    if manifest.get("manifest_version") != 3:
        raise MasterPlanError("Master V3 requires manifest_version=3")
    required_text(manifest, "campaign_id", "Manifest")
    backend = str(manifest.get("backend") or "imagen").strip().lower()
    if backend not in BACKENDS:
        raise MasterPlanError(f"Unsupported backend: {backend}")
    target = manifest.get("target_count", 1)
    if not isinstance(target, int) or not 1 <= target <= 100:
        raise MasterPlanError("target_count must be an integer from 1 to 100")

    models = manifest.get("models", [])
    if not isinstance(models, list) or any(not isinstance(value, dict) for value in models):
        raise MasterPlanError("models must be a list of objects")
    references = manifest.get("source_references")
    products = manifest.get("products")
    if not isinstance(references, list) or not references or any(not isinstance(value, dict) for value in references):
        raise MasterPlanError("source_references must be a non-empty list of objects")
    if not isinstance(products, list) or not products or any(not isinstance(value, dict) for value in products):
        raise MasterPlanError("products must be a non-empty list of objects")

    model_ids = ensure_unique(models, "model")
    for model in models:
        model_id = required_text(model, "id", "Model")
        required_text(model, "name", f"Model {model_id}")
        required_text(model, "description", f"Model {model_id}")
        validate_image_list(model.get("images"), f"Model {model_id}")
        normalized_tags(model)

    reference_ids = ensure_unique(references, "source reference")
    resolved_on_model = False
    for reference in references:
        reference_id = required_text(reference, "id", "Source reference")
        required_text(reference, "name", f"Source reference {reference_id}")
        required_text(reference, "description", f"Source reference {reference_id}")
        validate_image(required_text(reference, "image", f"Source reference {reference_id}"), f"Source reference {reference_id}")
        subject_mode = required_text(reference, "subject_mode", f"Source reference {reference_id}")
        if subject_mode not in SUBJECT_MODES:
            raise MasterPlanError(f"Source reference {reference_id} has unsupported subject_mode {subject_mode}")
        pipeline_branch = required_text(reference, "pipeline_branch", f"Source reference {reference_id}")
        if pipeline_branch not in PIPELINE_BRANCHES:
            raise MasterPlanError(
                f"Source reference {reference_id} has unsupported pipeline_branch {pipeline_branch}"
            )
        expected_skill = BRANCH_SKILLS.get(pipeline_branch)
        branch_skill = str(reference.get("branch_skill") or "").strip()
        if expected_skill and branch_skill != expected_skill:
            raise MasterPlanError(
                f"Source reference {reference_id}.branch_skill must be {expected_skill}"
            )
        if pipeline_branch == "on-model" and subject_mode != "on-model":
            raise MasterPlanError(f"Source reference {reference_id}: on-model branch requires subject_mode=on-model")
        if pipeline_branch == "product-focused" and subject_mode != "product-only":
            raise MasterPlanError(
                f"Source reference {reference_id}: product-focused branch requires subject_mode=product-only"
            )
        required_text(reference, "format_type", f"Source reference {reference_id}")
        reference_mode = required_text(reference, "reference_mode", f"Source reference {reference_id}")
        if reference_mode not in REFERENCE_MODES:
            raise MasterPlanError(f"Source reference {reference_id} has unsupported reference_mode {reference_mode}")
        confidence = reference.get("classification_confidence")
        if confidence is not None and (not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1):
            raise MasterPlanError(f"Source reference {reference_id} classification_confidence must be 0..1 or null")
        if not isinstance(reference.get("requires_review", True), bool):
            raise MasterPlanError(f"Source reference {reference_id}.requires_review must be boolean")
        normalized_tags(reference)
        validate_compatible_ids(reference, "compatible_model_ids", model_ids, f"Source reference {reference_id}")
        resolved_on_model = resolved_on_model or (
            pipeline_branch in {"on-model", "graphic-composite"}
            and subject_mode in {"on-model", "hybrid"}
            and not reference.get("requires_review", True)
        )
    if resolved_on_model and not models:
        raise MasterPlanError("At least one model is required for resolved on-model references")

    product_ids = ensure_unique(products, "product")
    products_by_id = {product["id"]: product for product in products}
    for product in products:
        product_id = required_text(product, "id", "Product")
        required_text(product, "name", f"Product {product_id}")
        category = required_text(product, "category", f"Product {product_id}")
        if category not in PRODUCT_SLOTS:
            raise MasterPlanError(f"Product {product_id} has unsupported category: {category}")
        validate_image_list(product.get("images"), f"Product {product_id}")
        package_status = str(product.get("product_package_status") or "legacy-fallback")
        if package_status not in {"prepared", "legacy-fallback"}:
            raise MasterPlanError(f"Product {product_id} has invalid product_package_status")
        if package_status == "prepared":
            package = product.get("product_package")
            if not isinstance(package, dict):
                raise MasterPlanError(f"Prepared product {product_id} is missing product_package")
            validate_image(required_text(package, "standard_board_path", f"Product {product_id} package"), f"Product {product_id} standard board")
            manifest_path = Path(required_text(package, "manifest_path", f"Product {product_id} package"))
            if not manifest_path.is_absolute() or not manifest_path.is_file():
                raise MasterPlanError(f"Product {product_id} package manifest not found: {manifest_path}")
        normalized_tags(product)
        sales_tier = product_sales_tier(product)
        sales_weight = product.get("sales_weight", SALES_TIER_WEIGHTS[sales_tier])
        if sales_weight != SALES_TIER_WEIGHTS[sales_tier]:
            raise MasterPlanError(
                f"Product {product_id}.sales_weight must be {SALES_TIER_WEIGHTS[sales_tier]} "
                f"for sales_tier={sales_tier}"
            )

    looks = manifest.get("looks")
    if not isinstance(looks, list) or not looks:
        raise MasterPlanError("looks must contain curated outfits or product sets")
    look_ids = ensure_unique(looks, "look")
    for look in looks:
        look_id = required_text(look, "id", "Look")
        required_text(look, "name", f"Look {look_id}")
        required_text(look, "description", f"Look {look_id}")
        look_products = ordered_look_products(look)
        for slot, product_id in look_products:
            if product_id not in product_ids:
                raise MasterPlanError(f"Look {look_id} references unknown product: {product_id}")
            product = products_by_id[product_id]
            if slot != "other" and product["category"] != slot:
                raise MasterPlanError(
                    f"Look {look_id} puts {product_id} in {slot}, but its category is {product['category']}"
                )
        hero = required_text(look, "hero_product_id", f"Look {look_id}")
        if hero not in [product_id for _, product_id in look_products]:
            raise MasterPlanError(f"Look {look_id} hero_product_id must appear in look.items")
        validate_placements(look, product_ids)
        normalized_tags(look)
        validate_compatible_ids(look, "compatible_model_ids", model_ids, f"Look {look_id}")
        validate_compatible_ids(look, "compatible_reference_ids", reference_ids, f"Look {look_id}")

    pairings = manifest.get("pairings", [])
    if not isinstance(pairings, list):
        raise MasterPlanError("pairings must be a list")
    references_by_id = {item["id"]: item for item in references}
    looks_by_id = {item["id"]: item for item in looks}
    seen_pairings: set[tuple[str, str | None, str]] = set()
    for index, pairing in enumerate(pairings, 1):
        if not isinstance(pairing, dict):
            raise MasterPlanError(f"Pairing {index} must be an object")
        reference_id = str(pairing.get("reference_id", ""))
        look_id = str(pairing.get("look_id", ""))
        raw_model_id = pairing.get("model_id")
        model_id = str(raw_model_id) if raw_model_id not in (None, "") else None
        if reference_id not in reference_ids or look_id not in look_ids:
            raise MasterPlanError(f"Pairing {index} references an unknown reference or look")
        if model_id is not None and model_id not in model_ids:
            raise MasterPlanError(f"Pairing {index} references unknown model {model_id}")
        key = (reference_id, model_id, look_id)
        if key in seen_pairings:
            raise MasterPlanError(f"Duplicate pairing: {key}")
        seen_pairings.add(key)
        reference = references_by_id[reference_id]
        if reference.get("pipeline_branch") not in READY_PIPELINE_BRANCHES or reference.get("requires_review", True):
            raise MasterPlanError(f"Pairing {index} uses unresolved reference {reference_id}")
        if reference["pipeline_branch"] == "on-model" and model_id is None:
            raise MasterPlanError(f"Pairing {index} needs model_id for on-model branch")
        if reference["pipeline_branch"] == "product-focused" and model_id is not None:
            raise MasterPlanError(f"Pairing {index} must omit model_id for product-focused branch")
        if (reference["pipeline_branch"] == "graphic-composite"
                and reference["subject_mode"] in {"on-model", "hybrid"}
                and model_id is None):
            raise MasterPlanError(f"Pairing {index} needs model_id for person-containing graphic composite")
        validate_pairing_contract(reference, looks_by_id[look_id])


def validate_pairing_contract(reference: dict[str, Any], look: dict[str, Any]) -> None:
    look_products = ordered_look_products(look)
    branch = reference.get("pipeline_branch")
    if branch == "on-model":
        counts = Counter(slot for slot, _ in look_products)
        repeated = sorted(slot for slot, count in counts.items() if count > 1)
        if repeated:
            raise MasterPlanError(
                f"On-model look {look['id']} has multiple products in wearable slot(s): {repeated}"
            )
        return
    if branch == "graphic-composite":
        branch_plan = reference.get("branch_plan", {})
        if not isinstance(branch_plan, dict):
            raise MasterPlanError(f"Graphic-composite reference {reference['id']} needs object branch_plan")
        # Module-level mappings are specialist-owned; Master only verifies the
        # approved look remains present and the handoff is structurally valid.
        return
    placements = look.get("placements", [])
    if not placements:
        raise MasterPlanError(f"Product-only look {look['id']} needs placements")
    planned = Counter(product_id for _, product_id in look_products)
    placed = Counter(str(item.get("product_id", "")) for item in placements if isinstance(item, dict))
    if planned != placed:
        raise MasterPlanError(
            f"Product-only look {look['id']} placements must cover every look.items occurrence exactly once"
        )


def allowed(
    reference: dict[str, Any], model: dict[str, Any] | None, look: dict[str, Any]
) -> bool:
    if reference.get("pipeline_branch") not in READY_PIPELINE_BRANCHES or reference.get("requires_review", True):
        return False
    if reference["pipeline_branch"] == "on-model":
        if model is None:
            return False
        if reference.get("compatible_model_ids", []) and model["id"] not in reference["compatible_model_ids"]:
            return False
        if look.get("compatible_model_ids", []) and model["id"] not in look["compatible_model_ids"]:
            return False
    elif reference["pipeline_branch"] == "product-focused" and model is not None:
        return False
    elif reference["pipeline_branch"] == "graphic-composite":
        if reference["subject_mode"] in {"on-model", "hybrid"} and model is None:
            return False
    if look.get("compatible_reference_ids", []) and reference["id"] not in look["compatible_reference_ids"]:
        return False
    try:
        validate_pairing_contract(reference, look)
    except MasterPlanError:
        return False
    return True


def compatibility_score(
    reference: dict[str, Any], model: dict[str, Any] | None, look: dict[str, Any]
) -> int:
    reference_tags = normalized_tags(reference)
    look_tags = normalized_tags(look)
    if model is None:
        return 3 * len(reference_tags & look_tags)
    model_tags = normalized_tags(model)
    return (
        2 * len(reference_tags & model_tags)
        + 2 * len(model_tags & look_tags)
        + len(reference_tags & look_tags)
    )


def look_sales_priority(
    look: dict[str, Any], products: dict[str, dict[str, Any]]
) -> float:
    product_ids = [product_id for _, product_id in ordered_look_products(look)]
    weights = [SALES_TIER_WEIGHTS[product_sales_tier(products[item])] for item in product_ids]
    hero_weight = SALES_TIER_WEIGHTS[product_sales_tier(products[look["hero_product_id"]])]
    return 2 * hero_weight + (sum(weights) / len(weights))


def choose_pairings(
    manifest: dict[str, Any],
) -> list[tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]]:
    references = {item["id"]: item for item in manifest["source_references"]}
    models = {item["id"]: item for item in manifest.get("models", [])}
    looks = {item["id"]: item for item in manifest["looks"]}
    products = {item["id"]: item for item in manifest["products"]}
    target = manifest["target_count"]
    explicit = manifest.get("pairings", [])
    if explicit:
        selected = [
            (
                references[item["reference_id"]],
                models.get(item.get("model_id")),
                looks[item["look_id"]],
            )
            for item in explicit
        ]
        invalid = [item for item in selected if not allowed(*item)]
        if invalid:
            raise MasterPlanError("An explicit pairing violates classification or compatibility constraints")
        if len(selected) < target:
            raise MasterPlanError(f"Only {len(selected)} explicit pairings exist for target_count={target}")
        return selected[:target]

    candidates: list[tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]] = []
    for reference in references.values():
        candidate_models: list[dict[str, Any] | None]
        if reference.get("pipeline_branch") == "on-model" and not reference.get("requires_review", True):
            candidate_models = list(models.values())
        elif reference.get("pipeline_branch") == "product-focused" and not reference.get("requires_review", True):
            candidate_models = [None]
        elif (reference.get("pipeline_branch") == "graphic-composite"
              and not reference.get("requires_review", True)):
            candidate_models = (list(models.values())
                                if reference["subject_mode"] in {"on-model", "hybrid"}
                                else [None])
        else:
            continue
        for model, look in itertools.product(candidate_models, looks.values()):
            if allowed(reference, model, look):
                candidates.append((reference, model, look))
    if len(candidates) < target:
        unresolved = [
            item["id"]
            for item in references.values()
            if item.get("pipeline_branch") not in READY_PIPELINE_BRANCHES or item.get("requires_review", True)
        ]
        raise MasterPlanError(
            f"Only {len(candidates)} compatible resolved pairings exist for target_count={target}; "
            f"unresolved references: {unresolved}"
        )

    rng = random.Random(f"{manifest['campaign_id']}:master-v3-pairings")
    rng.shuffle(candidates)
    uses: dict[str, dict[str, int]] = {
        key: {} for key in ("reference", "model", "look", "product", "combination")
    }
    selected: list[tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]] = []
    remaining = list(candidates)
    while len(selected) < target:
        def rank(candidate: tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]) -> tuple[float, float]:
            reference, model, look = candidate
            product_reuse = sum(
                uses["product"].get(product_id, 0)
                * SALES_REUSE_FACTORS[product_sales_tier(products[product_id])]
                for _, product_id in ordered_look_products(look)
            )
            reuse = (
                4 * uses["reference"].get(reference["id"], 0)
                + (4 * uses["model"].get(model["id"], 0) if model else 0)
                + 2 * uses["look"].get(look["id"], 0)
                + COMBINATION_REUSE_PENALTY
                * uses["combination"].get(outfit_combination_signature(look), 0)
                + product_reuse
            )
            sales_priority = look_sales_priority(look, products)
            return (
                reuse - 3 * compatibility_score(reference, model, look) - sales_priority,
                reuse,
            )

        best = min(range(len(remaining)), key=lambda index: rank(remaining[index]))
        reference, model, look = remaining.pop(best)
        selected.append((reference, model, look))
        uses["reference"][reference["id"]] = uses["reference"].get(reference["id"], 0) + 1
        if model:
            uses["model"][model["id"]] = uses["model"].get(model["id"], 0) + 1
        uses["look"][look["id"]] = uses["look"].get(look["id"], 0) + 1
        signature = outfit_combination_signature(look)
        uses["combination"][signature] = uses["combination"].get(signature, 0) + 1
        for _, product_id in ordered_look_products(look):
            uses["product"][product_id] = uses["product"].get(product_id, 0) + 1
    return selected


def combination_diversity_records(
    manifest: dict[str, Any],
    selected: list[tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    seen: Counter[str] = Counter()
    records: list[dict[str, Any]] = []
    explicit = bool(manifest.get("pairings"))
    for _, _, look in selected:
        signature = outfit_combination_signature(look)
        seen[signature] += 1
        repeat_index = seen[signature]
        reason: str | None = None
        if repeat_index > 1:
            supplied = str(look.get("combination_repeat_reason") or "").strip()
            if supplied:
                reason = supplied
            elif explicit:
                reason = "Explicit pairing retained; review batch-level repeat rationale."
            else:
                reason = (
                    "Soft fallback after compatibility, product fidelity, sales priority, "
                    "and available unique combinations were scored."
                )
        records.append(
            {
                "combination_signature": signature,
                "combination_repeat_index": repeat_index,
                "combination_repeat_reason": reason,
            }
        )

    repeated = [
        {"combination_signature": signature, "job_count": count}
        for signature, count in sorted(seen.items())
        if count > 1
    ]
    summary = {
        "policy": "prefer-unique-core-combinations",
        "total_jobs": len(records),
        "unique_combinations": len(seen),
        "duplicate_job_count": sum(item["job_count"] - 1 for item in repeated),
        "repeated_combinations": repeated,
        "soft_guidance": "Prefer zero repeats; normally allow only one or two when constraints require.",
    }
    return records, summary


def attachment_range(start: int, count: int) -> str:
    return f"附件 {start}" if count == 1 else f"附件 {start}–{start + count - 1}"


def product_reference_paths(
    product: dict[str, Any], backend: str
) -> tuple[list[str], str, dict[str, str]]:
    """Compile executor-specific product references from one package lineage."""
    if backend not in BACKENDS:
        raise MasterPlanError(f"Unsupported backend: {backend}")
    if backend == "imagen":
        source = (
            "standard-product-board"
            if product.get("product_package_status") == "prepared"
            else "legacy-raw-product-images"
        )
        return list(product["images"]), source, {}

    package = (
        product.get("product_package")
        if product.get("product_package_status") == "prepared"
        else None
    )
    semantic_roles: dict[str, str] = {}
    if package:
        paths: list[str] = []
        for view in package.get("semantic_views", []):
            path = str(view.get("semantic_path") or "").strip()
            if not path:
                continue
            if "_derived" in Path(path).parts:
                raise MasterPlanError(
                    f"Lovart product {product['id']} semantic view points to _derived: {path}"
                )
            paths.append(path)
            semantic_roles[path] = str(view.get("role") or "original-view")
        if not paths:
            raise MasterPlanError(
                f"Lovart product {product['id']} has no original semantic views"
            )
        return paths, "original-product-views", semantic_roles

    candidates = [
        str(path)
        for path in product.get("images", [])
        if "_derived" not in Path(str(path)).parts
    ]
    view_candidates = [path for path in candidates if "views" in Path(path).parts]
    paths = view_candidates or candidates
    if not paths:
        raise MasterPlanError(
            f"Lovart product {product['id']} has no original product views; "
            "derived fallback requires explicit user approval"
        )
    return paths, "legacy-original-product-views", semantic_roles


def build_attachments(
    reference: dict[str, Any],
    model: dict[str, Any] | None,
    look: dict[str, Any],
    products: dict[str, dict[str, Any]],
    backend: str = "imagen",
) -> list[dict[str, Any]]:
    attachments = [
        {"index": 1, "role": "source-reference", "id": reference["id"], "path": reference["image"]}
    ]
    if model:
        for path in model["images"]:
            attachments.append(
                {"index": len(attachments) + 1, "role": "model-card", "id": model["id"], "path": path}
            )
    seen_products: set[str] = set()
    for slot, product_id in ordered_look_products(look):
        if product_id in seen_products:
            continue
        seen_products.add(product_id)
        product = products[product_id]
        paths, reference_source, semantic_roles = product_reference_paths(
            product, backend
        )
        for path in paths:
            package = product.get("product_package") if product.get("product_package_status") == "prepared" else None
            attachments.append(
                {
                    "index": len(attachments) + 1,
                    "role": f"product:{slot}",
                    "id": product_id,
                    "path": path,
                    "product_package_status": product.get("product_package_status", "legacy-fallback"),
                    "product_manifest": package.get("manifest_path") if package else None,
                    "product_reference_source": reference_source,
                    "semantic_view_role": semantic_roles.get(path),
                }
            )
    return attachments


def product_attachment_range(job: dict[str, Any], product_id: str) -> str:
    refs = [
        item for item in job["attachments"]
        if item["role"].startswith("product:") and item["id"] == product_id
    ]
    if not refs:
        raise MasterPlanError(f"Job {job['job_id']} has no attachments for product {product_id}")
    return attachment_range(refs[0]["index"], len(refs))


def build_prompt(
    manifest: dict[str, Any], job: dict[str, Any], products: dict[str, dict[str, Any]]
) -> str:
    reference = job["source_reference"]
    look = job["look"]
    pipeline_branch = reference["pipeline_branch"]
    reference_mode = reference["reference_mode"]
    subject_mode = reference["subject_mode"]
    format_type = reference["format_type"]
    if pipeline_branch == "graphic-composite":
        supplied = reference.get("branch_plan", {})
        copy = supplied.get("copy", {}) if isinstance(supplied, dict) else {}
        modules = supplied.get("modules", []) if isinstance(supplied, dict) else []
        lines = [
            f"附件 1 是 {format_type} 的 Graphic Composite 参考。",
            "由 pisr-aigc-graphic-composite 负责最终画布、比例专属布局、文字层、标注层、保护区和碰撞检测。",
            "不要把 1:1 画布非等比拉伸成 9:16；两个比例必须分别排版。",
            "先生成或提取干净的摄影模块，再以确定性的排版步骤加入所有文字和图形元素。",
        ]
        if subject_mode in {"on-model", "hybrid"}:
            model_refs = [item for item in job["attachments"] if item["role"] == "model-card"]
            if not model_refs:
                raise MasterPlanError(
                    f"Graphic-composite job {job['job_id']} needs model-card attachments for {subject_mode}"
                )
            model_range = attachment_range(model_refs[0]["index"], len(model_refs))
            lines.append(
                f"其中所有人物摄影模块统一使用{model_range}中的模特身份；具体人物数量、角度和穿搭遵循 branch_plan。"
            )
        if modules:
            lines.extend(["", "摄影与设计模块："])
            for number, module in enumerate(modules, 1):
                if isinstance(module, dict):
                    module_id = str(module.get("id") or module.get("module_id") or number)
                    module_type = str(module.get("type") or module.get("module_type") or "module")
                    description = str(module.get("description") or "").strip()
                    lines.append(f"{number}. {module_id} / {module_type}: {description}".rstrip())
                else:
                    lines.append(f"{number}. {module}")
        if copy:
            lines.extend(["", "最终文案必须由排版层精确加入，不让图像模型自行拼写："])
            if isinstance(copy, dict):
                for key, value in copy.items():
                    lines.append(f"- {key}: {value}")
            else:
                lines.append(f"- {copy}")
        lines.extend(
            [
                "",
                "涉及的商品素材如下；每个商品的具体模块、slot 或 callout 对应关系以 branch_plan 为准：",
            ]
        )
        for number, (_, product_id) in enumerate(ordered_look_products(look), 1):
            product = products[product_id]
            lines.append(
                f"{number}. {product_attachment_range(job, product_id)}：{product['name']}。"
            )
        lines.append("最终输出前执行文字边界、文字—主体、文字—文字、标注线—主体的碰撞检查。")
    elif subject_mode == "on-model":
        model_refs = [item for item in job["attachments"] if item["role"] == "model-card"]
        model_range = attachment_range(model_refs[0]["index"], len(model_refs))
        if reference_mode == "vibe-reference":
            opening = (
                f"附件 1 是 {format_type} 氛围参考，不是构图母版。继承材质、光线语言、色彩、颗粒与整体情绪，"
                "但创建明显不同的地点、构图、镜头和人物姿势。"
            )
            model_line = f"新画面主角使用{model_range}中同一个模特：{job['model']['description']}。"
        else:
            opening = f"附件 1 是唯一的 {format_type} 场景与构图母版。"
            model_line = (
                f"把附件 1 中原人物替换成{model_range}里的同一个模特：{job['model']['description']}。"
                "身份来自模卡，姿势与身体位置来自附件 1。"
            )
        lines = [opening, model_line, "", "逐项替换："]
        for number, (slot, product_id) in enumerate(ordered_look_products(look), 1):
            product = products[product_id]
            line = (
                f"{number}. 将原{SLOT_LABELS[slot]}替换为{product_attachment_range(job, product_id)}中的 "
                f"{product['name']}"
            )
            notes = str(product.get("notes") or "").strip().rstrip("。.")
            if notes:
                line += f"；{notes}"
            lines.append(line + "。")
        if reference_mode == "locked-composition":
            lines.extend(
                [
                    "",
                    "严格保留附件 1 的姿势、动作、表情、视线、手脚位置、人物大小、裁切、镜头、透视、背景、构图、光线、阴影、颗粒与整体质感。",
                    "服装只做适应该身体与姿势所需的透视、褶皱、张力和遮挡，不得重新设计产品或保留已分配 slot 的原服装。",
                ]
            )
        else:
            lines.append("新画面必须与附件 1 的空间、画面结构、镜头和姿势有清晰区别，同时保持相同氛围语言。")
    else:
        if reference_mode == "vibe-reference":
            opening = (
                f"附件 1 是 product-only / {format_type} 氛围参考。继承材质、光线语言、色彩、颗粒与整体情绪，"
                "但创建明显不同的产品构图。"
            )
        else:
            opening = f"附件 1 是唯一的 product-only / {format_type} 产品构图母版。"
        lines = [opening, "不使用模特，也不执行人物身份替换。", "", "逐个 placement 替换："]
        placements = look["placements"]
        for number, placement in enumerate(placements, 1):
            product_id = placement["product_id"]
            product = products[product_id]
            region = str(placement.get("source_region") or placement["placement_id"])
            line = (
                f"{number}. 将 {placement['placement_id']}（{region}）的原商品替换为"
                f"{product_attachment_range(job, product_id)}中的 {product['name']}"
            )
            notes = str(product.get("notes") or "").strip().rstrip("。.")
            if notes:
                line += f"；{notes}"
            lines.append(line + "。")
        if reference_mode == "locked-composition":
            lines.extend(
                [
                    "",
                    "严格保留附件 1 的商品数量、空间位置、旋转角度、相对尺寸、前后遮挡、layer order、裁切、表面、背景、镜头、透视、光线、阴影、褶皱与摄影质感。",
                    "产品只做适应该表面与摆放状态所需的自然褶皱、重力、接触阴影、遮挡和透视，不得融合不同产品或保留已分配 placement 的原商品。",
                ]
            )
        else:
            lines.append("创建新的产品构图，同时保持附件 1 的氛围、材质与光线语言。")
        lines.append("不得新增人物、身体、手、衣架、mannequin 或穿着状态，除非已解决的 reference contract 明确要求保留。")
    lines.append("只生成 1 张与该 pairing 对应的成片。")
    for requirement in manifest.get("negative_requirements", []):
        lines.append(f"不要：{requirement}")
    return "\n".join(lines)


def branch_skill(reference: dict[str, Any]) -> str:
    branch = reference["pipeline_branch"]
    try:
        return BRANCH_SKILLS[branch]
    except KeyError as exc:
        raise MasterPlanError(f"Reference {reference['id']} has unresolved pipeline_branch={branch}") from exc


def build_branch_plan(job: dict[str, Any]) -> dict[str, Any]:
    """Preserve specialist-owned enriched fields while providing a stable V3 shell."""
    reference = job["source_reference"]
    branch = reference["pipeline_branch"]
    supplied = reference.get("branch_plan", {})
    if supplied and not isinstance(supplied, dict):
        raise MasterPlanError(f"Reference {reference['id']}.branch_plan must be an object")
    base: dict[str, Any] = {
        "branch": branch,
        "ratio_strategies": supplied.get("ratio_strategies", {}),
        "acceptance_rules": supplied.get("acceptance_rules", []),
        "status": supplied.get("status", "ready"),
    }
    if branch == "on-model":
        base.update({"identity_structure": supplied.get("identity_structure", "single"),
                     "wearable_slots": supplied.get("wearable_slots", []),
                     "generation_modules": supplied.get("generation_modules", [])})
    elif branch == "product-focused":
        base.update({"placements": supplied.get("placements", job["look"].get("placements", [])),
                     "hero_product_id": job["look"].get("hero_product_id")})
    else:
        base.update({"modules": supplied.get("modules", []), "copy": supplied.get("copy", {}),
                     "layout_intent": supplied.get("layout_intent", {}),
                     "protected_zones": supplied.get("protected_zones", []),
                     "semantic_targets": supplied.get("semantic_targets", [])})
    return {**base, **supplied}


def command_init(args: argparse.Namespace) -> None:
    raw_references = args.references_dir or args.scenes_dir
    if not raw_references:
        raise MasterPlanError("Provide --references-dir (or deprecated --scenes-dir)")
    if args.references_dir and args.scenes_dir:
        raise MasterPlanError("Use only one of --references-dir or --scenes-dir")
    references_dir = Path(raw_references).expanduser().resolve()
    products_dir = Path(args.products_dir).expanduser().resolve()
    models_dir = Path(args.models_dir).expanduser().resolve() if args.models_dir else None
    for label, path in (("references", references_dir), ("products", products_dir)):
        if not path.is_dir():
            raise MasterPlanError(f"{label} directory not found: {path}")
    if models_dir and not models_dir.is_dir():
        raise MasterPlanError(f"models directory not found: {models_dir}")

    models = scan_groups(models_dir) if models_dir else []
    references = [
        {
            "id": stable_id(Path(raw).stem),
            "name": Path(raw).stem,
            "image": raw,
            "source_url": "",
            "subject_mode": "unclassified",
            "pipeline_branch": "unclassified",
            "branch_skill": "",
            "format_type": "unclassified",
            "reference_mode": "locked-composition",
            "classification_confidence": None,
            "classification_evidence": "",
            "requires_review": True,
            "description": "Describe subjects, replacement targets, count, crop, camera, occlusion, background, light, shadow, texture, and layout.",
            "tags": [],
            "compatible_model_ids": [],
            "usage_status": "unverified",
        }
        for raw in image_files(references_dir, recursive=True)
    ]
    products = scan_products(products_dir)
    if not references or not products:
        raise MasterPlanError("references and products must each contain images")
    manifest = {
        "manifest_version": 3,
        "campaign_id": stable_id(args.campaign_id or products_dir.name),
        "backend": args.backend,
        "target_count": args.target_count,
        "models": [
            {
                **model,
                "description": "Describe face, hair, grooming, skin tone, body proportions, presentation, and styling vocabulary.",
                "tags": [],
            }
            for model in models
        ],
        "source_references": references,
        "products": [
            {
                **product,
                "source_url": "",
                "notes": "Record exact silhouette, colorway, graphics, material, seams, hardware, and construction.",
                "tags": [],
                "usage_status": "unverified",
            }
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
    if args.backend:
        manifest["backend"] = args.backend
    validate_manifest(manifest, manifest_path)
    backend = str(manifest.get("backend") or "imagen").strip().lower()
    products = {item["id"]: item for item in manifest["products"]}
    selected = choose_pairings(manifest)
    diversity_records, diversity_summary = combination_diversity_records(manifest, selected)
    jobs: list[dict[str, Any]] = []
    for index, ((reference, model, look), diversity) in enumerate(
        zip(selected, diversity_records), 1
    ):
        job = {
            "job_id": f"{stable_id(manifest['campaign_id'])}-{index:03d}-source-original",
            "artifact_count": 1,
            "pipeline_branch": reference["pipeline_branch"],
            "branch_skill": branch_skill(reference),
            "subject_mode": reference["subject_mode"],
            "format_type": reference["format_type"],
            "reference_mode": reference["reference_mode"],
            "scene_reference_mode": reference["reference_mode"],
            "source_reference": reference,
            "scene": reference,
            "model": model,
            "look": look,
            **diversity,
            "attachments": build_attachments(
                reference, model, look, products, backend=backend
            ),
        }
        job["branch_plan"] = build_branch_plan(job)
        job["prompt"] = build_prompt(manifest, job, products)
        jobs.append(job)
    fingerprint = hashlib.sha256(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    unresolved = [
        item["id"]
        for item in manifest["source_references"]
        if item.get("pipeline_branch") not in READY_PIPELINE_BRANCHES or item.get("requires_review", True)
    ]
    plan = {
        "planner": "pisr-aigc-master",
        "planner_version": PLANNER_VERSION,
        "manifest_version": 3,
        "campaign_id": manifest["campaign_id"],
        "manifest_fingerprint": fingerprint,
        "backend": backend,
        "product_reference_policy": {
            "mode": (
                "original-product-views"
                if backend == "lovart"
                else "standard-product-board"
            ),
            "derived_assets_allowed": backend != "lovart",
            "missing_original_views_action": (
                "error" if backend == "lovart" else "legacy-fallback"
            ),
        },
        "pairing_count": len(jobs),
        "target_count": len(jobs),
        "timing": {
            "schema_version": 1,
            "path": str((Path(args.output_dir).expanduser().resolve() / "timings.json")),
        },
        "combination_diversity": diversity_summary,
        "unresolved_reference_ids": unresolved,
        "jobs": jobs,
    }
    current_assets = {
        "manifest_version": 3,
        "campaign_id": manifest["campaign_id"],
        "backend": backend,
        "models": manifest.get("models", []),
        "source_references": manifest["source_references"],
        "scenes": manifest["source_references"],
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
    print(
        json.dumps(
            {"output_dir": str(output_dir), "jobs": len(jobs), "unresolved_references": unresolved},
            indent=2,
            ensure_ascii=False,
        )
    )


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="PISR Master V3 branch-routing creative planner"
    )
    commands = result.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create a Master V3 unified-reference manifest")
    init.add_argument("--references-dir")
    init.add_argument("--scenes-dir", help="deprecated alias for --references-dir")
    init.add_argument("--models-dir")
    init.add_argument("--products-dir", required=True)
    init.add_argument("--output", required=True)
    init.add_argument("--campaign-id", default="")
    init.add_argument("--backend", choices=sorted(BACKENDS), default="imagen")
    init.add_argument("--target-count", type=int, default=48)
    init.set_defaults(func=command_init)
    plan = commands.add_parser("plan", help="validate curated V3 looks and build routed jobs")
    plan.add_argument("--manifest", required=True)
    plan.add_argument("--output-dir", required=True)
    plan.add_argument("--backend", choices=sorted(BACKENDS))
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
