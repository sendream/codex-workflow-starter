from __future__ import annotations

import json
import math
import unittest
from pathlib import Path

from tools.ghb_phase1b.materials import (
    MaterialsError,
    canonical_material_bytes,
    canonical_material_digest,
    load_materials_template,
    validate_materials_draft,
)
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest


TEMPLATE = Path(__file__).parents[3] / "docs/evidence/20260804-ghb-stage-d-canary-materials-template.json"


class MaterialsTests(unittest.TestCase):
    def test_canonical_material_digest_is_deterministic_and_rejects_nan(self) -> None:
        first = {"b": 2, "a": ["x", 1]}
        second = {"a": ["x", 1], "b": 2}
        self.assertEqual(canonical_material_bytes(first), canonical_material_bytes(second))
        self.assertEqual(canonical_material_digest(first), canonical_material_digest(second))
        with self.assertRaises(MaterialsError):
            canonical_material_bytes({"value": math.nan})

    def test_committed_template_is_a_non_authorizing_draft(self) -> None:
        value = load_materials_template(TEMPLATE)
        result = validate_materials_draft(value)
        self.assertEqual(result["status"], "prepared-not-authorized")
        self.assertEqual(result["identity"]["stage_d_source_digest"], stage_d_source_digest(Path.cwd()))
        self.assertFalse(result["authorization_drafts"]["canary"]["user_authorized"])
        self.assertIsNone(result["authorization_drafts"]["canary"]["authorization_scope_digest"])

    def test_contract_digest_drift_is_rejected(self) -> None:
        value = load_materials_template(TEMPLATE)
        value["contracts"]["configuration"]["artifact"] = {
            "record_type": "stage_d_configuration_contract_v1",
            "model": "gpt-5.6-sol",
        }
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_authorization_or_secret_material_is_rejected(self) -> None:
        value = load_materials_template(TEMPLATE)
        value["authorization_drafts"]["canary"]["user_authorized"] = True
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = load_materials_template(TEMPLATE)
        value["runtime"]["provider_home"]["api_key"] = "sk-test"
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_loader_rejects_non_object_json(self) -> None:
        path = TEMPLATE.with_name(".materials-invalid-test.json")
        path.write_text(json.dumps(["not-an-object"]), encoding="utf-8")
        try:
            with self.assertRaises(MaterialsError):
                load_materials_template(path)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
