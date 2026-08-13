#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "master_plan.py"
SPEC = importlib.util.spec_from_file_location("master_plan", SCRIPT)
assert SPEC and SPEC.loader
MASTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MASTER)

class BranchRoutingTests(unittest.TestCase):
    def test_branch_skill_mapping(self):
        expected = {
            "on-model": "pisr-aigc-on-model",
            "product-focused": "pisr-aigc-product-focused",
            "graphic-composite": "pisr-aigc-graphic-composite",
        }
        for branch, skill in expected.items():
            with self.subTest(branch=branch):
                self.assertEqual(MASTER.branch_skill({"id":"r", "pipeline_branch":branch}), skill)

    def test_graphic_composite_accepts_hybrid_with_model(self):
        reference={"id":"r","pipeline_branch":"graphic-composite","subject_mode":"hybrid",
                   "requires_review":False,"compatible_model_ids":[],"tags":[]}
        model={"id":"m","tags":[]}
        look={"id":"l","items":{"top":"p"},"hero_product_id":"p","placements":[],
              "compatible_model_ids":[],"compatible_reference_ids":[],"tags":[]}
        self.assertTrue(MASTER.allowed(reference,model,look))
        self.assertFalse(MASTER.allowed(reference,None,look))

    def test_product_focused_rejects_model(self):
        reference={"id":"r","pipeline_branch":"product-focused","subject_mode":"product-only",
                   "requires_review":False,"compatible_model_ids":[],"tags":[]}
        model={"id":"m","tags":[]}
        look={"id":"l","items":{"other":"p"},"hero_product_id":"p",
              "placements":[{"placement_id":"center","product_id":"p"}],
              "compatible_model_ids":[],"compatible_reference_ids":[],"tags":[]}
        self.assertFalse(MASTER.allowed(reference,model,look))
        self.assertTrue(MASTER.allowed(reference,None,look))

    def test_graphic_composite_prompt_does_not_require_flatlay_placements(self):
        reference={
            "id":"r","pipeline_branch":"graphic-composite","subject_mode":"hybrid",
            "reference_mode":"locked-composition","format_type":"editorial-layout",
            "branch_plan":{"copy":{"headline":"NEW SEASON"},"modules":[{"id":"hero","type":"on-model"}]},
        }
        look={"id":"l","items":{"top":"p"},"hero_product_id":"p"}
        job={
            "job_id":"j","source_reference":reference,"look":look,
            "attachments":[
                {"index":1,"role":"source-reference","id":"r","path":"r.png"},
                {"index":2,"role":"model-card","id":"m","path":"m.png"},
                {"index":3,"role":"product:top","id":"p","path":"p.png"},
            ],
        }
        products={"p":{"name":"Product","notes":""}}
        prompt=MASTER.build_prompt({"negative_requirements":[]},job,products)
        self.assertIn("Graphic Composite",prompt)
        self.assertIn("NEW SEASON",prompt)
        self.assertIn("碰撞检查",prompt)

if __name__ == '__main__': unittest.main()
