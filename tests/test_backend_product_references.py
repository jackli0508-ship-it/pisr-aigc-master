#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "master_plan.py"
SPEC = importlib.util.spec_from_file_location("master_plan", SCRIPT)
assert SPEC and SPEC.loader
MASTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MASTER)


class BackendProductReferenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reference = {"id": "reference-a", "image": "/tmp/reference.jpg"}
        self.look = {"id": "look-a", "items": {"top": "product-a"}}
        self.product = {
            "id": "product-a",
            "images": ["/products/product-a/_derived/product-board-standard-v1.jpg"],
            "product_package_status": "prepared",
            "product_package": {
                "manifest_path": "/products/product-a/product-views.json",
                "semantic_views": [
                    {
                        "role": "worn-front",
                        "semantic_path": "/products/product-a/views/01_worn-front.jpg",
                    },
                    {
                        "role": "product-back",
                        "semantic_path": "/products/product-a/views/02_product-back.jpg",
                    },
                ],
            },
        }

    def test_imagen_uses_standard_product_board(self) -> None:
        attachments = MASTER.build_attachments(
            self.reference,
            None,
            self.look,
            {"product-a": self.product},
            backend="imagen",
        )
        product_paths = [item["path"] for item in attachments[1:]]
        self.assertEqual(product_paths, self.product["images"])
        self.assertEqual(
            attachments[1]["product_reference_source"], "standard-product-board"
        )

    def test_lovart_uses_original_semantic_views(self) -> None:
        attachments = MASTER.build_attachments(
            self.reference,
            None,
            self.look,
            {"product-a": self.product},
            backend="lovart",
        )
        product_paths = [item["path"] for item in attachments[1:]]
        self.assertEqual(
            product_paths,
            [
                "/products/product-a/views/01_worn-front.jpg",
                "/products/product-a/views/02_product-back.jpg",
            ],
        )
        self.assertTrue(all("_derived" not in Path(path).parts for path in product_paths))
        self.assertEqual(attachments[1]["semantic_view_role"], "worn-front")

    def test_lovart_legacy_path_excludes_derived_assets(self) -> None:
        legacy = {
            "id": "product-a",
            "images": [
                "/products/product-a/views/front.jpg",
                "/products/product-a/_derived/board.jpg",
            ],
            "product_package_status": "legacy-fallback",
        }
        paths, source, _ = MASTER.product_reference_paths(legacy, "lovart")
        self.assertEqual(paths, ["/products/product-a/views/front.jpg"])
        self.assertEqual(source, "legacy-original-product-views")


if __name__ == "__main__":
    unittest.main()
