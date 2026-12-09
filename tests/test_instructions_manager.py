import os
import json
import tempfile
import unittest
from unittest.mock import patch
from src.instructions_manager import InstructionsManager, PRESET_FILE_TYPES

class TestInstructionsManager(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.instructions_file = os.path.join(self.temp_dir.name, "test_instructions.json")
        self.mgr = InstructionsManager(instructions_file=self.instructions_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_default_initialization(self):
        # File should have been saved
        self.assertTrue(os.path.exists(self.instructions_file))
        self.assertEqual(len(self.mgr.file_types), len(PRESET_FILE_TYPES))
        prompt = self.mgr.get_system_prompt()
        self.assertIn("CATEGORIZATION RULES:", prompt)
        self.assertIn("Statement of Account", prompt)
        self.assertIn("Corporate Officer & Secretary Pattern", prompt)
        self.assertIn("SEC Filings & Reports", prompt)
        self.assertIn("GIS_1Sample Inc_2025.pdf", prompt)
        self.assertIn("EXAMPLE RESPONSES:", prompt)

    def test_re_letters_rule_outranks_statement_of_account(self):
        by_id = {t["id"]: t for t in self.mgr.file_types}
        self.assertIn("re_letters", by_id)
        self.assertLess(by_id["re_letters"]["priority"], by_id["statement_of_account"]["priority"])
        self.assertGreater(by_id["re_letters"]["priority"], by_id["liquidation_of_deposit"]["priority"])
        prompt = self.mgr.get_system_prompt()
        self.assertIn("Your Outstanding Account in the Amount of Php 12,345.67 02_06_2024.pdf", prompt)
        self.assertLess(prompt.index("Letters Titled by 'Re:' Line"), prompt.index("Statement of Account / SOA"))

    def test_add_and_update_custom_rule(self):
        custom_rule = {
            "id": "court_pleadings",
            "name": "Court Pleadings & Motions",
            "is_preset": False,
            "enabled": True,
            "priority": 1,
            "match_keywords": ["Motion for Reconsideration", "Entry of Appearance", "Pleading"],
            "naming_format": "Pleading <Case_No> MM_DD_YYYY.pdf",
            "instructions": "Extract court branch and case docket number."
        }
        current_types = list(self.mgr.file_types)
        current_types.insert(0, custom_rule)
        
        self.mgr.update_instructions({
            "file_types": current_types
        })

        # Reload from disk to verify persistence
        new_mgr = InstructionsManager(instructions_file=self.instructions_file)
        self.assertEqual(len(new_mgr.file_types), len(PRESET_FILE_TYPES) + 1)
        self.assertEqual(new_mgr.file_types[0]["id"], "court_pleadings")
        
        prompt = new_mgr.get_system_prompt()
        self.assertIn("Court Pleadings & Motions", prompt)
        self.assertIn("Motion for Reconsideration", prompt)

    def test_native_match_custom_rule(self):
        custom_rule = {
            "id": "tax_clearance",
            "name": "Tax Clearance Certificate",
            "is_preset": False,
            "enabled": True,
            "priority": 1,
            "match_keywords": ["Tax Clearance", "Certificate of Tax Clearance"],
            "naming_format": "Tax Clearance Certificate.pdf",
            "instructions": "Standard tax clearance certificate."
        }
        self.mgr.update_instructions({
            "file_types": [custom_rule] + list(self.mgr.file_types)
        })

        matched = self.mgr.match_custom_rule_native(
            text_p1="This is to certify that Tax Clearance has been issued.",
            text_full="",
            file_basename="scan101.pdf"
        )
        self.assertEqual(matched, "Tax Clearance Certificate.pdf")

    def test_reset_to_defaults(self):
        # Modify rules
        self.mgr.update_instructions({
            "file_types": [{
                "id": "temp_rule",
                "name": "Temporary Document",
                "is_preset": False,
                "enabled": True,
                "priority": 1,
                "match_keywords": ["temp"],
                "naming_format": "Temp.pdf",
                "instructions": "Temp instructions."
            }]
        })
        self.assertEqual(len(self.mgr.file_types), 1)

        # Reset
        self.mgr.reset_to_defaults()
        self.assertEqual(len(self.mgr.file_types), len(PRESET_FILE_TYPES))
        self.assertTrue(any(r["id"] == "statement_of_account" for r in self.mgr.file_types))

    def test_empty_rules_persist_and_preview_does_not_save(self):
        saved_prompt = self.mgr.get_system_prompt()
        draft = {"file_types": [], "global_instructions": {"system_role": "Draft role"}}
        preview = self.mgr.get_system_prompt(draft)

        self.assertIn("Draft role", preview)
        self.assertNotIn("Statement of Account / SOA:", preview)
        self.assertEqual(self.mgr.get_system_prompt(), saved_prompt)
        self.assertEqual(InstructionsManager(self.instructions_file).get_system_prompt(), saved_prompt)

        self.mgr.update_instructions(draft)
        self.assertEqual(InstructionsManager(self.instructions_file).file_types, [])

    def test_failed_save_preserves_live_and_on_disk_rules(self):
        before = self.mgr.get_system_prompt()
        with patch("src.instructions_manager.os.replace", side_effect=PermissionError("locked file")):
            with self.assertRaises(PermissionError):
                self.mgr.update_instructions({"file_types": []})
        self.assertEqual(self.mgr.get_system_prompt(), before)
        self.assertEqual(InstructionsManager(self.instructions_file).get_system_prompt(), before)
        self.assertEqual(os.listdir(self.temp_dir.name), ["test_instructions.json"])

    def test_native_rule_fills_date_and_skips_unresolved_fields(self):
        self.mgr.update_instructions({"file_types": [
            {"name": "Lease", "match_keywords": ["Lease Agreement"],
             "naming_format": "Lease <Lease_No>.pdf"},
            {"name": "Dated lease", "match_keywords": ["Lease Agreement"],
             "naming_format": "Lease Agreement MM_DD_YYYY.pdf"},
        ]})
        self.assertEqual(
            self.mgr.match_custom_rule_native("Lease Agreement dated July 3, 2026", "", "scan.pdf"),
            "Lease Agreement 07_03_2026.pdf",
        )
        self.assertIsNone(self.mgr.match_custom_rule_native("Lease Agreement", "", "scan.pdf"))

if __name__ == "__main__":
    unittest.main()
