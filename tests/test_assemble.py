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

    def test_a_quote_without_a_url_is_kept_as_a_source_without_one(self):
        raw = captured(links={})
        raw["quotes"] = {
            "attributes.bcd_style": {"text": "a jacket BCD", "page": 12},
            "attributes.lift_capacity_kg": {"url": PAGE, "text": "Lift 30 lb"},
        }
        report = assemble(self.data, [self.capture(raw)])
        item = self.records()["maker-reef-2"]
        self.assertEqual(item["attributes"], {"bcd_style": "jacket", "lift_capacity_kg": 13.6})
        self.assertEqual(item["sources"], [
            {"publisher": "manufacturer", "checked": "2026-11-29",
             "fields": ["attributes.bcd_style"]},
            {"url": PAGE, "publisher": "manufacturer", "checked": "2026-11-29",
             "fields": ["manufacturer", "model", "equipmentType", "attributes.lift_capacity_kg"]},
        ])
        self.assertEqual(report[0].notes, [])

    def test_a_record_cited_only_without_urls_is_kept(self):
        raw = captured(links={})
        raw["quotes"] = {
            "attributes.bcd_style": {"text": "a jacket BCD"},
            "attributes.lift_capacity_kg": {"text": "Lift 30 lb"},
        }
        assemble(self.data, [self.capture(raw)])
        self.assertEqual(self.records()["maker-reef-2"]["sources"], [{
            "publisher": "manufacturer", "checked": "2026-11-29",
            "fields": ["manufacturer", "model", "equipmentType",
                       "attributes.bcd_style", "attributes.lift_capacity_kg"],
        }])

    def test_a_quote_with_a_bad_url_is_still_dropped(self):
        raw = captured()
        raw["quotes"]["attributes.lift_capacity_kg"] = {"url": "http://maker.example.org", "text": "Lift 30 lb"}
        report = assemble(self.data, [self.capture(raw)])
        self.assertNotIn("lift_capacity_kg", self.records()["maker-reef-2"]["attributes"])
        self.assertIn("Reef 2: dropped attributes.lift_capacity_kg", report[0].notes)

    def test_a_quote_without_text_is_dropped(self):
        raw = captured()
        raw["quotes"]["attributes.lift_capacity_kg"] = {"url": PAGE}
        report = assemble(self.data, [self.capture(raw)])
        self.assertNotIn("lift_capacity_kg", self.records()["maker-reef-2"]["attributes"])
        self.assertIn("Reef 2: dropped attributes.lift_capacity_kg", report[0].notes)

    def test_a_link_quote_needs_no_url(self):
        # The link is itself the page; its quote only needs text.
        raw = captured()
        raw["quotes"]["links.product"] = {"text": "Reef 2"}
        assemble(self.data, [self.capture(raw)])
        self.assertEqual(self.records()["maker-reef-2"]["links"], {"product": PAGE})

    def test_a_link_quote_without_text_drops_the_link(self):
        raw = captured()
        raw["quotes"]["links.product"] = {"url": PAGE, "text": " "}
        report = assemble(self.data, [self.capture(raw)])
        self.assertNotIn("links", self.records()["maker-reef-2"])
        self.assertIn("Reef 2: dropped links.product", report[0].notes)

    def test_a_null_url_counts_as_no_url(self):
        raw = captured(links={})
        raw["quotes"] = {
            "attributes.bcd_style": {"url": None, "text": "a jacket BCD"},
            "attributes.lift_capacity_kg": {"url": None, "text": "Lift 30 lb"},
        }
        report = assemble(self.data, [self.capture(raw)])
        item = self.records()["maker-reef-2"]
        self.assertEqual(item["attributes"], {"bcd_style": "jacket", "lift_capacity_kg": 13.6})
        self.assertNotIn("url", item["sources"][0])
        self.assertEqual(report[0].notes, [])

    def test_the_identity_is_credited_to_a_page_before_a_document_without_one(self):
        raw = captured(links={})
        raw["quotes"] = {
            "attributes.bcd_style": {"text": "a jacket BCD"},
            "attributes.lift_capacity_kg": {"url": PAGE, "text": "Lift 30 lb"},
        }
        assemble(self.data, [self.capture(raw)])
        self.assertEqual(self.records()["maker-reef-2"]["sources"], [
            {"publisher": "manufacturer", "checked": "2026-11-29",
             "fields": ["attributes.bcd_style"]},
            {"url": PAGE, "publisher": "manufacturer", "checked": "2026-11-29",
             "fields": ["manufacturer", "model", "equipmentType", "attributes.lift_capacity_kg"]},
        ])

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

    def test_existing_records_in_a_file_gaining_records_stay_the_same(self):
        assemble(self.data, [self.capture(captured(manufacturer="Aqua Lung", model="Pro HD"))])
        self.assertEqual(self.records()["aqua-lung-i300c"], existing())

    def test_a_key_outside_the_known_order_survives_a_rewrite(self):
        (self.data / "aqua-lung.json").write_text(
            catalogue.dump({"records": [existing(futureField=1)]}), encoding="utf-8"
        )
        assemble(self.data, [self.capture(captured(manufacturer="Aqua Lung", model="Pro HD"))])
        self.assertEqual(self.records()["aqua-lung-i300c"]["futureField"], 1)

    def test_a_non_finite_number_is_dropped(self):
        path = self.root / "capture-nan.json"
        path.write_text(json.dumps({"records": [captured(attributes={
            "bcd_style": "jacket", "lift_capacity_kg": float("nan")})]}))
        assemble(self.data, [path])
        self.assertNotIn("lift_capacity_kg", self.records()["maker-reef-2"]["attributes"])

    def test_a_record_missing_its_name_is_reported_not_fatal(self):
        broken = captured()
        del broken["model"]
        report = assemble(self.data, [self.capture(broken, captured(model="Reef 3"))])
        self.assertIn("maker-reef-3", self.records())
        self.assertEqual(report[0].dropped, 1)

    def test_a_model_known_by_alias_or_spelling_is_skipped(self):
        (self.data / "aqua-lung.json").write_text(catalogue.dump({"records": [
            existing(),
            existing(id="aqua-lung-pro-hd-2", model="Pro HD", aliases=["ProHD Classic"],
                     equipmentType="bcd"),
        ]}), encoding="utf-8")
        for name in ("PRO-HD", "ProHD Classic"):
            report = assemble(self.data, [self.capture(captured(manufacturer="Aqua Lung", model=name))])
            self.assertIn("already in the catalogue", " ".join(report[0].notes), name)
        self.assertEqual(len(self.records()), 2)

    def test_an_alias_equal_to_the_model_is_left_out(self):
        assemble(self.data, [self.capture(captured(aliases=["REEF 2", "Reef II"]))])
        self.assertEqual(self.records()["maker-reef-2"]["aliases"], ["Reef II"])

    def test_a_dropped_record_does_not_set_the_makers_spelling(self):
        assemble(self.data, [self.capture(
            captured(manufacturer="maker", equipmentType="nonsense"),
            captured(manufacturer="Maker"),
        )])
        self.assertEqual(self.records()["maker-reef-2"]["manufacturer"], "Maker")


if __name__ == "__main__":
    unittest.main()
