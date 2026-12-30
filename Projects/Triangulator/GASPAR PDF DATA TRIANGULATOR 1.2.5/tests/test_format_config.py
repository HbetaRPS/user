import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from openpyxl import load_workbook

from core12 import migrate12, models
from format_config import (contract_for, field_delete_dependencies, rename_field,
                           save_field_configuration, save_output_contract)
from learning import RuleStore
from template_catalog import install
from triangulator import Repository
from engine_compare import export_comparison


class FormatConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "profiles.sqlite3"
        self.repo = Repository(self.db)
        migrate12(self.repo, self.db)

    def tearDown(self):
        self.repo.close()
        self.tmp.cleanup()

    def profile(self, profile_id):
        return next(profile for profile in models(self.repo, True) if profile["id"] == profile_id)

    def test_field_configuration_reorders_contract_and_syncs_positions(self):
        profile_id = self.repo.create_profile("Test format")
        self.repo.save_field(profile_id, "FIRST", "", "", [])
        self.repo.save_field(profile_id, "SECOND", "", "", [])
        profile = self.profile(profile_id)
        first, second = profile["fields"]
        save_field_configuration(self.repo, profile_id, first["id"],
            output={"type": "string", "position": 3, "allow_empty": False,
                    "not_detected": "MISSING", "normalization": "UPPER"},
            required=True, cardinality="SINGLE", validation_pattern=r"^[A-Z ]+$")
        updated = self.profile(profile_id)
        self.assertEqual(updated["output_contract"]["columns"], ["PDF FILENAME", "SECOND", "FIRST"])
        outputs = {field["name"]: field["output"] for field in updated["fields"]}
        self.assertEqual(outputs["FIRST"]["position"], 3)
        self.assertEqual(outputs["SECOND"]["position"], 2)
        first = next(field for field in updated["fields"] if field["name"] == "FIRST")
        self.assertTrue(first["required"])
        self.assertEqual(first["validation_pattern"], r"^[A-Z ]+$")
        self.assertFalse(updated["output_contract"]["column_metadata"]["FIRST"]["allow_empty"])
        self.assertEqual(updated["output_contract"]["column_metadata"]["FIRST"]["default"], "MISSING")

    def test_creating_field_adds_a_default_output_mapping_with_internal_identity(self):
        profile_id = self.repo.create_profile("Automatic output")
        self.repo.save_field(profile_id, "REFERENCE", "", "", [])
        profile = self.profile(profile_id)
        field = profile["fields"][0]
        metadata = profile["output_contract"]["column_metadata"]["REFERENCE"]
        self.assertEqual(metadata["field_id"], field["id"])
        self.assertEqual(metadata["field"], "REFERENCE")
        self.assertEqual(field["output"]["position"], 2)
        self.assertTrue(field["output"]["enabled"])

    def test_rename_preserves_identity_and_updates_contract_and_rule_references(self):
        profile_id = self.repo.create_profile("Rename field")
        self.repo.save_field(profile_id, "SOURCE", "", "", [])
        self.repo.save_field(profile_id, "DERIVED", "", "", [])
        source, derived = self.profile(profile_id)["fields"]
        rule_id = RuleStore(self.repo).save(derived["id"], "TEMPLATE_RULE",
            {"steps": [{"kind": "field", "field": "SOURCE"}]})
        rename_field(self.repo, profile_id, source["id"], "SOURCE ID")
        updated = self.profile(profile_id)
        renamed = next(field for field in updated["fields"] if field["id"] == source["id"])
        self.assertEqual(renamed["name"], "SOURCE ID")
        self.assertEqual(updated["output_contract"]["column_metadata"]["SOURCE ID"]["field_id"],
                         source["id"])
        self.assertIn("SOURCE ID", updated["output_contract"]["columns"])
        rule = next(row for row in updated["fields"] if row["name"] == "DERIVED")["rules"][0]
        self.assertEqual(rule["id"], rule_id)
        self.assertEqual(__import__("json").loads(rule["config_json"])["steps"][0]["field"], "SOURCE ID")

    def test_delete_removes_mapped_column_and_blocks_dependent_rules(self):
        profile_id = self.repo.create_profile("Delete field")
        self.repo.save_field(profile_id, "SOURCE", "", "", [])
        self.repo.save_field(profile_id, "DERIVED", "", "", [])
        source, derived = self.profile(profile_id)["fields"]
        RuleStore(self.repo).save(derived["id"], "TEMPLATE_RULE",
            {"steps": [{"kind": "field", "field": "SOURCE"}]})
        dependencies = field_delete_dependencies(self.repo, profile_id, source["id"])
        self.assertEqual(dependencies["columns"], ["SOURCE"])
        self.assertEqual(len(dependencies["rules"]), 1)
        with self.assertRaisesRegex(ValueError, "reglas dependen"):
            self.repo.delete_field(source["id"])
        self.repo.delete_field(derived["id"])
        self.repo.delete_field(source["id"])
        updated = self.profile(profile_id)
        self.assertNotIn("SOURCE", updated["output_contract"]["columns"])
        self.assertEqual([field["name"] for field in updated["fields"]], [])

    def test_duplicate_preserves_contract_and_rebinds_internal_field_ids(self):
        profile_id = self.repo.create_profile("Source format")
        self.repo.save_field(profile_id, "REFERENCE", "", "", [])
        source = self.profile(profile_id)
        duplicate_id = self.repo.duplicate_profile(profile_id, "Copied format")
        duplicate = self.profile(duplicate_id)
        source_field = source["fields"][0]
        copied_field = duplicate["fields"][0]
        self.assertEqual(duplicate["output_contract"]["columns"], source["output_contract"]["columns"])
        self.assertNotEqual(source_field["id"], copied_field["id"])
        self.assertEqual(
            duplicate["output_contract"]["column_metadata"]["REFERENCE"]["field_id"],
            copied_field["id"])
        self.assertEqual(copied_field["output"], source_field["output"])

    def test_native_export_uses_saved_headers_order_and_field_mapping(self):
        profile_id = self.repo.create_profile("Export format")
        self.repo.save_field(profile_id, "CASE_NUMBER", "", "", [])
        profile = self.profile(profile_id)
        contract = contract_for(profile)
        contract["columns"][1] = "Case ID"
        contract["column_metadata"]["Case ID"] = contract["column_metadata"].pop("CASE_NUMBER")
        contract["column_metadata"]["Case ID"]["field"] = "CASE_NUMBER"
        contract["columns"].insert(1, "Review")
        contract["column_metadata"]["Review"] = {
            "source": "diagnostic", "type": "string", "allow_empty": True, "default": "Checked"}
        save_output_contract(self.repo, profile_id, contract)
        profile = self.profile(profile_id)
        destination = Path(self.tmp.name) / "configured.xlsx"
        export_comparison({
            "mode": "NATIVE",
            "documents": [{"id": "doc-1", "path": str(Path(self.tmp.name) / "sample.pdf")}],
            "options": [{"key": "native-1", "engine": "NATIVE", "profile": profile,
                         "label": "Export format"}],
            "option_results": {"native-1": {"doc-1": {"result": {"CASE_NUMBER": "HECI201500090"}}}},
            "comparison": [], "metrics": {},
        }, destination)
        workbook = load_workbook(destination, read_only=True)
        try:
            sheet = workbook["Resultados"]
            self.assertEqual([cell.value for cell in sheet[1]],
                             ["PDF FILENAME", "Review", "Case ID"])
            self.assertEqual([cell.value for cell in sheet[2]],
                             ["sample.pdf", "Checked", "HECI201500090"])
        finally:
            workbook.close()

    def test_contract_alias_and_column_settings_sync_to_field(self):
        profile_id = self.repo.create_profile("Aliased format")
        self.repo.save_field(profile_id, "CASE_NUMBER", "", "", [])
        profile = self.profile(profile_id)
        field = profile["fields"][0]
        contract = contract_for(profile)
        contract["columns"][1] = "Case ID"
        contract["column_metadata"]["Case ID"] = contract["column_metadata"].pop("CASE_NUMBER")
        contract["column_metadata"]["Case ID"].update(
            {"field": "CASE_NUMBER", "type": "integer", "allow_empty": False, "default": 0})
        save_output_contract(self.repo, profile_id, contract)
        updated = self.profile(profile_id)
        saved = updated["fields"][0]
        self.assertEqual(updated["output_contract"]["columns"], ["PDF FILENAME", "Case ID"])
        self.assertEqual(saved["output"]["position"], 2)
        self.assertEqual(saved["output"]["type"], "integer")
        self.assertFalse(saved["output"]["allow_empty"])
        self.assertEqual(saved["output"]["not_detected"], 0)

    def test_builtin_historical_contract_cannot_be_changed(self):
        profile_id = install(self.repo)
        profile = self.profile(profile_id)
        headers = list(profile["output_contract"]["columns"])
        contract = copy.deepcopy(profile["output_contract"])
        contract["worksheet"] = "Changed"
        with self.assertRaisesRegex(ValueError, "histórico"):
            save_output_contract(self.repo, profile_id, contract)
        self.repo.save_field(profile_id, "EXPERIMENTAL FIELD", "", "", [])
        updated = self.profile(profile_id)
        self.assertEqual(updated["output_contract"]["columns"], headers)
        protected_field = next(field for field in updated["fields"]
                               if field["name"] == "DEMANDADO")
        with self.assertRaisesRegex(ValueError, "histórico"):
            rename_field(self.repo, profile_id, protected_field["id"], "NEW NAME")

    def test_contract_style_values_are_validated(self):
        profile_id = self.repo.create_profile("Styled format")
        self.repo.save_field(profile_id, "VALUE", "", "", [])
        contract = contract_for(self.profile(profile_id))
        contract["styles"] = {"header_fill": "not-a-color"}
        with self.assertRaisesRegex(ValueError, "hexadecimal"):
            save_output_contract(self.repo, profile_id, contract)

    def test_nonempty_output_column_requires_default_before_save(self):
        profile_id = self.repo.create_profile("Required output")
        self.repo.save_field(profile_id, "VALUE", "", "", [])
        contract = contract_for(self.profile(profile_id))
        contract["column_metadata"]["VALUE"]["allow_empty"] = False
        contract["column_metadata"]["VALUE"].pop("default")
        with self.assertRaisesRegex(ValueError, "requiere un valor predeterminado"):
            save_output_contract(self.repo, profile_id, contract)

    def test_v4_database_migrates_duplicated_rule_output_settings(self):
        profile_id = install(self.repo)
        expected_contract = self.profile(profile_id)["output_contract"]
        with self.repo.lock, self.repo.connection:
            self.repo.connection.execute("DROP TABLE field_output_settings")
            self.repo.connection.execute("DROP TABLE format_output_settings")
            self.repo.connection.execute("DELETE FROM schema_migrations WHERE version=5")
        migrate12(self.repo, self.db)
        migrated = self.profile(profile_id)
        self.assertEqual(migrated["output_contract"], expected_contract)
        available = next(field for field in migrated["fields"] if field["name"] == "Disponible")
        self.assertEqual(available["output"]["default"], "NO")
        self.assertEqual(available["output"]["position"], 1)
        backups = list((Path(self.tmp.name) / "backups").glob("profiles_before_format_designer_*.sqlite3"))
        self.assertTrue(backups)
        with closing(sqlite3.connect(backups[0])) as backup:
            self.assertEqual(backup.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
