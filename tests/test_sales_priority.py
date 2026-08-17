#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "master_plan.py"
SPEC = importlib.util.spec_from_file_location("master_plan", SCRIPT)
assert SPEC and SPEC.loader
MASTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MASTER)


class SalesPriorityTests(unittest.TestCase):
    def test_sales_prefixes_are_removed_from_official_names(self) -> None:
        examples = {
            "【高】Hero Jacket": ("Hero Jacket", "high"),
            "[中] Core Tee": ("Core Tee", "medium"),
            "（低）Long Tail Skirt": ("Long Tail Skirt", "low"),
            "高_Product": ("Product", "high"),
            "中-Product": ("Product", "medium"),
            "低 Product": ("Product", "low"),
            "Plain Product": ("Plain Product", "unranked"),
        }
        for raw, expected in examples.items():
            with self.subTest(raw=raw):
                self.assertEqual(MASTER.parse_sales_tier(raw), expected)

    def test_product_inventory_preserves_structured_priority(self) -> None:
        with tempfile.TemporaryDirectory() as raw_tmp:
            root = Path(raw_tmp)
            product_dir = root / "tops" / "【高】Hero Jacket"
            product_dir.mkdir(parents=True)
            (product_dir / "front.jpg").write_bytes(b"test")
            products = MASTER.scan_products(root)
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]["name"], "Hero Jacket")
        self.assertEqual(products[0]["sales_tier"], "high")
        self.assertEqual(products[0]["sales_weight"], 3)

    def test_plural_accessories_folder_keeps_products_separate(self) -> None:
        with tempfile.TemporaryDirectory() as raw_tmp:
            root = Path(raw_tmp)
            for name in ("【高】Hero Hat", "【低】Supporting Scarf"):
                product_dir = root / "accessories" / name
                product_dir.mkdir(parents=True)
                (product_dir / "front.jpg").write_bytes(b"test")
            products = MASTER.scan_products(root)
        self.assertEqual(len(products), 2)
        self.assertEqual({item["category"] for item in products}, {"accessory"})
        self.assertEqual(
            {item["sales_tier"] for item in products}, {"high", "low"}
        )

    def test_high_tier_look_wins_an_otherwise_equal_pairing(self) -> None:
        reference = {
            "id": "reference-a",
            "subject_mode": "product-only",
            "pipeline_branch": "product-focused",
            "branch_skill": "pisr-aigc-product-focused",
            "requires_review": False,
            "compatible_model_ids": [],
            "tags": [],
        }
        products = [
            {"id": "high-product", "sales_tier": "high"},
            {"id": "low-product", "sales_tier": "low"},
        ]
        looks = []
        for tier in ("high", "low"):
            product_id = f"{tier}-product"
            looks.append(
                {
                    "id": f"{tier}-look",
                    "items": {"other": product_id},
                    "hero_product_id": product_id,
                    "placements": [
                        {"placement_id": "center", "product_id": product_id}
                    ],
                    "compatible_model_ids": [],
                    "compatible_reference_ids": [],
                    "tags": [],
                }
            )
        manifest = {
            "campaign_id": "sales-priority-test",
            "target_count": 1,
            "source_references": [reference],
            "models": [],
            "products": products,
            "looks": looks,
            "pairings": [],
        }
        selected = MASTER.choose_pairings(manifest)
        self.assertEqual(selected[0][2]["id"], "high-look")

    def test_core_signature_ignores_shoes_and_accessories(self) -> None:
        first = {
            "items": {
                "top": "top-a",
                "bottom": "bottom-a",
                "shoes": "shoes-a",
                "accessory": "bag-a",
            }
        }
        second = {
            "items": {
                "top": "top-a",
                "bottom": "bottom-a",
                "shoes": "shoes-b",
                "accessory": "bag-b",
            }
        }
        self.assertEqual(
            MASTER.outfit_combination_signature(first),
            MASTER.outfit_combination_signature(second),
        )

    def test_automatic_pairing_prefers_a_new_core_combination(self) -> None:
        references = []
        for suffix in ("a", "b"):
            references.append(
                {
                    "id": f"reference-{suffix}",
                    "subject_mode": "on-model",
                    "pipeline_branch": "on-model",
                    "branch_skill": "pisr-aigc-on-model",
                    "requires_review": False,
                    "compatible_model_ids": [],
                    "tags": [],
                }
            )
        model = {"id": "model-a", "tags": []}
        products = [
            {"id": "top-a", "sales_tier": "medium"},
            {"id": "bottom-a", "sales_tier": "medium"},
            {"id": "bottom-b", "sales_tier": "medium"},
            {"id": "bag-a", "sales_tier": "medium"},
            {"id": "bag-b", "sales_tier": "medium"},
        ]
        common = {
            "hero_product_id": "top-a",
            "placements": [],
            "compatible_model_ids": [],
            "compatible_reference_ids": [],
            "tags": [],
        }
        looks = [
            {
                **common,
                "id": "look-a",
                "items": {
                    "top": "top-a",
                    "bottom": "bottom-a",
                    "accessory": "bag-a",
                },
            },
            {
                **common,
                "id": "look-a-accessory-change",
                "items": {
                    "top": "top-a",
                    "bottom": "bottom-a",
                    "accessory": "bag-b",
                },
            },
            {
                **common,
                "id": "look-b",
                "items": {
                    "top": "top-a",
                    "bottom": "bottom-b",
                    "accessory": "bag-a",
                },
            },
        ]
        manifest = {
            "campaign_id": "combination-diversity-test",
            "target_count": 2,
            "source_references": references,
            "models": [model],
            "products": products,
            "looks": looks,
            "pairings": [],
        }
        selected = MASTER.choose_pairings(manifest)
        signatures = {
            MASTER.outfit_combination_signature(look) for _, _, look in selected
        }
        self.assertEqual(len(signatures), 2)

    def test_repeat_remains_a_soft_fallback_with_a_recorded_reason(self) -> None:
        look = {
            "id": "only-compatible-look",
            "items": {"top": "top-a", "bottom": "bottom-a"},
        }
        selected = [
            ({"id": "reference-a"}, {"id": "model-a"}, look),
            ({"id": "reference-b"}, {"id": "model-a"}, look),
        ]
        records, summary = MASTER.combination_diversity_records(
            {"pairings": []}, selected
        )
        self.assertEqual(summary["duplicate_job_count"], 1)
        self.assertEqual(records[1]["combination_repeat_index"], 2)
        self.assertIsNotNone(records[1]["combination_repeat_reason"])


if __name__ == "__main__":
    unittest.main()
