import json
import tempfile
import unittest
from pathlib import Path

from ecat import catalogue
from ecat.assemble import assemble


def existing(**overrides) -> dict:
    item = {
        "id": "aqua-lung-i300c",
        "manufacturer": "Aqua Lung",
        "model": "i300C",
        "equipmentType": "computer",
        "sources": [{
            "url": "https://github.com/submersion-app/libdivecomputer",
            "publisher": "libdivecomputer",
            "checked": "2026-11-27",
            "fields": ["manufacturer", "model", "equipmentType"],
        }],
    }
    item.update(overrides)
    return item


PAGE = "https://maker.example.org/reef-2"


def captured(**overrides) -> dict:
    raw = {
        "manufacturer": "Maker",
        "model": "Reef 2",
        "equipmentType": "bcd",
        "attributes": {"bcd_style": "jacket", "lift_capacity_kg": 13.6},
        "links": {"product": PAGE},
        "quotes": {
            "attributes.bcd_style": {"url": PAGE, "text": "a jacket BCD"},
            "attributes.lift_capacity_kg": {"url": PAGE, "text": "Lift 30 lb"},
            "links.product": {"url": PAGE, "text": "Reef 2"},
        },
    }
    raw.update(overrides)
    return raw


class AssembleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / "data"
        self.data.mkdir()
        (self.data / "aqua-lung.json").write_text(
            catalogue.dump({"records": [existing()]}), encoding="utf-8"
        )

    def capture(self, *records, checked="2026-11-29") -> Path:
        path = self.root / f"capture-{len(list(self.root.glob('capture-*')))}.json"
        path.write_text(json.dumps({"checked": checked, "records": list(records)}))
        return path

    def records(self) -> dict:
        return {item["id"]: item for _, item in catalogue.load_records(self.data)}

    def test_a_cited_record_becomes_a_catalogue_record(self):
        report = assemble(self.data, [self.capture(captured())])
        item = self.records()["maker-reef-2"]
        self.assertEqual(item["attributes"], {"bcd_style": "jacket", "lift_capacity_kg": 13.6})
        self.assertEqual(item["links"], {"product": PAGE})
        self.assertEqual(item["sources"], [{
            "url": PAGE,
            "publisher": "manufacturer",
            "checked": "2026-11-29",
            "fields": [
                "manufacturer", "model", "equipmentType",
                "attributes.bcd_style", "attributes.lift_capacity_kg", "links.product",
            ],
        }])
        self.assertEqual(report[0].kept, 1)
        self.assertTrue((self.data / "maker.json").exists())

    def test_a_value_without_a_quote_is_dropped(self):
        raw = captured()
        del raw["quotes"]["attributes.lift_capacity_kg"]
        report = assemble(self.data, [self.capture(raw)])
        self.assertNotIn("lift_capacity_kg", self.records()["maker-reef-2"]["attributes"])
        self.assertIn("Reef 2: dropped attributes.lift_capacity_kg", report[0].notes)

    def test_a_key_the_type_does_not_have_is_dropped(self):
        raw = captured(attributes={"bcd_style": "jacket", "lumens": 900})
        raw["quotes"]["attributes.lumens"] = {"url": PAGE, "text": "900 lumens"}
        assemble(self.data, [self.capture(raw)])
        self.assertEqual(self.records()["maker-reef-2"]["attributes"], {"bcd_style": "jacket"})

    def test_a_record_with_nothing_cited_is_not_kept(self):
        raw = captured(attributes={}, links={}, quotes={})
        report = assemble(self.data, [self.capture(raw)])
        self.assertNotIn("maker-reef-2", self.records())
        self.assertEqual(report[0].dropped, 1)

    def test_a_maker_files_under_the_catalogues_existing_spelling(self):
        raw = captured(manufacturer="Aqualung", model="Pro HD")
        assemble(self.data, [self.capture(raw)])
        item = self.records()["aqua-lung-pro-hd"]
        self.assertEqual(item["manufacturer"], "Aqua Lung")
        self.assertIn("aqua-lung-pro-hd", {
            i["id"] for i in json.loads((self.data / "aqua-lung.json").read_text())["records"]
        })

    def test_a_model_already_in_the_catalogue_is_skipped(self):
        raw = captured(manufacturer="Aqua Lung", model="i300C", equipmentType="computer",
                       attributes={}, quotes={"links.product": {"url": PAGE, "text": "i300C"}})
        report = assemble(self.data, [self.capture(raw)])
        self.assertEqual(self.records()["aqua-lung-i300c"], existing())
        self.assertIn("already in the catalogue", " ".join(report[0].notes))

    def test_a_second_type_of_the_same_model_takes_a_type_suffix(self):
        assemble(self.data, [self.capture(captured())])
        wing = captured(equipmentType="wing", attributes={"lift_capacity_kg": 13.6},
                        quotes={"attributes.lift_capacity_kg": {"url": PAGE, "text": "Lift 30 lb"},
                                "links.product": {"url": PAGE, "text": "Reef 2"}})
        assemble(self.data, [self.capture(wing)])
        self.assertEqual(self.records()["maker-reef-2-wing"]["equipmentType"], "wing")

    def test_existing_records_are_left_as_they_were(self):
        before = (self.data / "aqua-lung.json").read_text()
        assemble(self.data, [self.capture(captured())])
        self.assertEqual((self.data / "aqua-lung.json").read_text(), before)


if __name__ == "__main__":
    unittest.main()
