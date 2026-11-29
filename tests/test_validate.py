import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from ecat import catalogue
from ecat.validate import validate_data_dir, validate_document

LIBDC = "https://github.com/submersion-app/libdivecomputer"


def sample() -> dict:
    return catalogue.load_json(catalogue.SAMPLE_PATH)


def record(**overrides) -> dict:
    item = {
        "id": "maker-thing",
        "manufacturer": "Maker",
        "model": "Thing",
        "equipmentType": "computer",
        "sources": [{
            "url": "https://maker.example.org/thing",
            "publisher": "manufacturer",
            "checked": "2026-11-27",
            "fields": ["manufacturer", "model", "equipmentType"],
        }],
    }
    item.update(overrides)
    return item


def document(*records) -> dict:
    return {"format": 1, "generatedAt": "2026-11-27T00:00:00Z", "records": list(records)}


def errors_of(*records, firmware_ids=None) -> list[str]:
    return validate_document(document(*records), strict=True, firmware_ids=firmware_ids)


class SharedSampleTest(unittest.TestCase):
    def test_the_shared_sample_is_valid(self):
        self.assertEqual(validate_document(sample(), strict=False), [])

    def test_the_sample_carries_an_unknown_key_the_app_ignores(self):
        errors = validate_document(sample(), strict=True)
        self.assertEqual(len(errors), 1)
        self.assertIn("futureField", errors[0])

    def test_the_sample_is_the_app_repositorys_file_byte_for_byte(self):
        # Pinned to submersion's test/fixtures/equipment_catalogue/sample.json,
        # whose contract test pins the same SHA-256.
        digest = hashlib.sha256(catalogue.SAMPLE_PATH.read_bytes()).hexdigest()
        self.assertEqual(digest, "803f9d488dea5dac1be7fecfe18e2494ea37d3b5aa4d9fe6fa32d3c01a8fdd0c")


class RecordRulesTest(unittest.TestCase):
    def test_a_good_record_passes(self):
        self.assertEqual(errors_of(record()), [])

    def test_duplicate_id(self):
        errors = errors_of(record(), record(model="Other"))
        self.assertTrue(any("id is also used" in e for e in errors), errors)

    def test_two_records_same_match_key(self):
        errors = errors_of(
            record(),
            record(id="maker-thing-2", model="Other", aliases=["THING"]),
        )
        self.assertTrue(any("could match the same item" in e for e in errors), errors)

    def test_a_plus_sign_makes_a_different_model(self):
        self.assertEqual(errors_of(record(), record(id="maker-thing-plus", model="Thing +")), [])

    def test_same_name_of_another_type_is_allowed(self):
        self.assertEqual(errors_of(record(), record(id="maker-thing-light", equipmentType="light")), [])

    def test_non_https_link(self):
        errors = errors_of(record(links={"manual": "http://maker.example.org/m.pdf"}))
        self.assertTrue(any("links" in e for e in errors), errors)

    def test_link_with_credentials(self):
        errors = errors_of(record(links={"manual": "https://u:p@maker.example.org/m.pdf"}))
        self.assertTrue(any("credentials" in e for e in errors), errors)

    def test_record_without_source(self):
        errors = errors_of(record(sources=[]))
        self.assertTrue(errors)

    def test_a_source_without_a_url_passes(self):
        # A printed catalogue or an old manual may have no page on the web.
        source = {"publisher": "manufacturer", "checked": "2026-11-29",
                  "fields": ["manufacturer", "model", "equipmentType"]}
        self.assertEqual(errors_of(record(sources=[source])), [])

    def test_a_source_url_that_is_given_is_still_checked(self):
        # The schema's https pattern accepts this; only the semantic check
        # catches the credentials, so this reaches the code that skips a
        # missing url.
        source = {"url": "https://u:p@maker.example.org/thing", "publisher": "manufacturer",
                  "checked": "2026-11-29", "fields": ["manufacturer", "model", "equipmentType"]}
        errors = errors_of(record(sources=[source]))
        self.assertTrue(any("source url carries credentials" in e for e in errors), errors)

    def test_field_given_by_no_source(self):
        errors = errors_of(record(links={"manual": "https://maker.example.org/m.pdf"}))
        self.assertTrue(any("links.manual" in e and "no source" in e for e in errors), errors)

    def test_unknown_attribute_key_for_type(self):
        errors = errors_of(record(attributes={"lumens": 900}))
        self.assertTrue(any("lumens" in e for e in errors), errors)

    def test_choice_value_not_in_choices(self):
        errors = errors_of(record(attributes={"connectivity": "wifi"}))
        self.assertTrue(any("wifi" in e for e in errors), errors)

    def test_number_attribute_given_text(self):
        light = record(id="maker-quad", equipmentType="light", attributes={"lumens": "lots"})
        errors = errors_of(light)
        self.assertTrue(any("lumens" in e and "number" in e for e in errors), errors)

    def test_attribute_without_source_field(self):
        errors = errors_of(record(attributes={"connectivity": "ble"}))
        self.assertTrue(any("attributes.connectivity" in e for e in errors), errors)

    def test_manufacturer_source_must_win_for_a_shared_field(self):
        both = record(
            attributes={"connectivity": "ble"},
            sources=[
                {"url": LIBDC, "publisher": "libdivecomputer", "checked": "2026-11-27",
                 "fields": ["manufacturer", "model", "equipmentType", "attributes.connectivity"]},
                {"url": "https://forum.example.org/t", "publisher": "thirdParty",
                 "checked": "2026-11-27", "fields": ["attributes.connectivity"]},
            ],
        )
        errors = errors_of(both)
        self.assertTrue(any("two sources" in e for e in errors), errors)

    def test_manufacturer_and_libdivecomputer_may_share_a_field(self):
        both = record(sources=[
            {"url": LIBDC, "publisher": "libdivecomputer", "checked": "2026-11-27",
             "fields": ["manufacturer", "model", "equipmentType"]},
            {"url": "https://maker.example.org/thing", "publisher": "manufacturer",
             "checked": "2026-11-27", "fields": ["model"]},
        ])
        self.assertEqual(errors_of(both), [])

    def test_port_counts_are_whole_numbers(self):
        reg = record(id="maker-reg", equipmentType="firstStage",
                     attributes={"lp_ports": 4.5, "hp_ports": 2},
                     sources=[{"url": "https://maker.example.org/r", "publisher": "manufacturer",
                               "checked": "2026-11-28",
                               "fields": ["manufacturer", "model", "equipmentType",
                                          "attributes.lp_ports", "attributes.hp_ports"]}])
        errors = errors_of(reg)
        self.assertTrue(any("lp_ports" in e and "whole" in e for e in errors), errors)
        self.assertFalse(any("hp_ports" in e for e in errors), errors)

    def test_firmware_id_missing_from_firmware_catalogue(self):
        errors = errors_of(record(firmwareId="maker-nothing"), firmware_ids={"maker-thing"})
        self.assertTrue(any("firmwareId" in e for e in errors), errors)

    def test_firmware_id_not_checked_when_firmware_catalogue_unknown(self):
        self.assertEqual(errors_of(record(firmwareId="maker-nothing"), firmware_ids=None), [])

    def test_strict_mode_unknown_key_in_data(self):
        errors = errors_of(record(colour="red"))
        self.assertTrue(any("colour" in e for e in errors), errors)


class DataDirTest(unittest.TestCase):
    def test_data_files_must_be_in_the_repository_spelling(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "maker.json"
            path.write_text(json.dumps({"records": [record()]}), encoding="utf-8")
            errors = validate_data_dir(Path(tmp))
            self.assertTrue(any("ecat.format" in e for e in errors), errors)

    def test_a_good_data_dir_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "maker.json"
            path.write_text(catalogue.dump({"records": [copy.deepcopy(record())]}), encoding="utf-8")
            self.assertEqual(validate_data_dir(Path(tmp)), [])


if __name__ == "__main__":
    unittest.main()
