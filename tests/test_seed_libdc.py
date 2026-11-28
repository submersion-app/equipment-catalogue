import tempfile
import unittest
from pathlib import Path

from ecat import catalogue
from ecat.seed_libdc import parse_descriptors, seed

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "descriptor_sample.c"


def seeded(existing: dict[str, list[dict]] | None = None) -> dict[str, dict]:
    """Seeds into a temporary data directory; record id to record."""
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp)
        for name, records in (existing or {}).items():
            (data / f"{name}.json").write_text(catalogue.dump({"records": records}), encoding="utf-8")
        seed(FIXTURE, data, today="2026-11-27")
        return {r["id"]: r for _, r in catalogue.load_records(data)}


class ParseTest(unittest.TestCase):
    def test_one_row_per_vendor_product_with_transports_combined(self):
        rows = parse_descriptors(FIXTURE.read_text(encoding="utf-8"))
        i200c = [r for r in rows if r.product == "i200C"]
        self.assertEqual(len(i200c), 1)
        self.assertEqual(i200c[0].transports, {"SERIAL", "BLE"})


class SeedTest(unittest.TestCase):
    def test_connectivity_ble(self):
        self.assertEqual(seeded()["shearwater-perdix-2"]["attributes"], {"connectivity": "ble"})

    def test_ble_wins_over_serial(self):
        self.assertEqual(seeded()["mares-puck-pro"]["attributes"], {"connectivity": "ble"})

    def test_connectivity_usb_for_usb_and_usbhid(self):
        records = seeded()
        self.assertEqual(records["heinrichs-weikamp-ostc-2"]["attributes"], {"connectivity": "usb"})
        self.assertEqual(records["scubapro-g2"]["attributes"], {"connectivity": "ble"})

    def test_connectivity_infrared(self):
        self.assertEqual(seeded()["uwatec-aladin-tec-2g"]["attributes"], {"connectivity": "infrared"})

    def test_no_connectivity_for_serial_only_and_bluetooth_classic(self):
        records = seeded()
        self.assertNotIn("attributes", records["suunto-solution"])
        self.assertNotIn("attributes", records["shearwater-petrel"])
        fields = records["suunto-solution"]["sources"][0]["fields"]
        self.assertNotIn("attributes.connectivity", fields)

    def test_record_shape(self):
        record = seeded()["shearwater-perdix-2"]
        self.assertEqual(record["manufacturer"], "Shearwater")
        self.assertEqual(record["model"], "Perdix 2")
        self.assertEqual(record["equipmentType"], "computer")
        self.assertEqual(record["sources"], [{
            "url": "https://github.com/submersion-app/libdivecomputer",
            "publisher": "libdivecomputer",
            "checked": "2026-11-27",
            "fields": ["manufacturer", "model", "equipmentType", "attributes.connectivity"],
        }])

    def test_plus_sign_in_a_model_name_gets_its_own_id(self):
        records = seeded()
        self.assertIn("mares-puck-pro-plus", records)
        self.assertEqual(records["mares-puck-pro-plus"]["model"], "Puck Pro +")

    def test_a_maker_type_overrides_libdivecomputer(self):
        # The Liberty is a rebreather whose handsets are not sold on their
        # own: the maker's word wins over libdivecomputer's "computer".
        record = seeded()["divesoft-liberty"]
        self.assertEqual(record["equipmentType"], "rebreather")
        self.assertNotIn("attributes", record)
        self.assertNotIn("divesoft-liberty-computer", seeded())

    def test_an_unchanged_record_keeps_its_checked_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            seed(FIXTURE, data, today="2026-11-01")
            seed(FIXTURE, data, today="2026-11-27")
            records = {r["id"]: r for _, r in catalogue.load_records(data)}
        self.assertEqual(records["shearwater-perdix-2"]["sources"][0]["checked"], "2026-11-01")

    def test_names_are_trimmed(self):
        self.assertEqual(seeded()["ratio-ix3m-gps-pro"]["model"], "iX3M GPS Pro")

    def test_vendor_spelling_becomes_alias(self):
        record = seeded()["aqua-lung-i200c"]
        self.assertEqual(record["manufacturer"], "Aqua Lung")
        self.assertEqual(record["manufacturerAliases"], ["Aqualung"])

    def test_id_type_suffix_on_collision(self):
        rebreather = {
            "id": "shearwater-perdix-2", "manufacturer": "Shearwater", "model": "Perdix 2",
            "equipmentType": "rebreather",
            "sources": [{"url": "https://shearwater.example.org/p2", "publisher": "manufacturer",
                         "checked": "2026-11-01", "fields": ["manufacturer", "model", "equipmentType"]}],
        }
        records = seeded({"shearwater": [rebreather]})
        self.assertEqual(records["shearwater-perdix-2"]["equipmentType"], "rebreather")
        self.assertEqual(records["shearwater-perdix-2-computer"]["equipmentType"], "computer")

    def test_existing_id_never_changes(self):
        old = {
            "id": "shearwater-perdix-ii", "manufacturer": "Shearwater", "model": "Perdix 2",
            "equipmentType": "computer",
            "sources": [{"url": "https://github.com/submersion-app/libdivecomputer",
                         "publisher": "libdivecomputer", "checked": "2026-01-01",
                         "fields": ["manufacturer", "model", "equipmentType"]}],
        }
        records = seeded({"shearwater": [old]})
        self.assertIn("shearwater-perdix-ii", records)
        self.assertNotIn("shearwater-perdix-2", records)
        self.assertEqual(records["shearwater-perdix-ii"]["attributes"], {"connectivity": "ble"})

    def test_researched_fields_untouched(self):
        researched = {
            "id": "shearwater-perdix-2", "manufacturer": "Shearwater", "model": "Perdix 2",
            "equipmentType": "computer",
            "attributes": {"connectivity": "usb", "mount": "wrist"},
            "links": {"manual": "https://shearwater.example.org/manual.pdf"},
            "sources": [{"url": "https://shearwater.example.org/p2", "publisher": "manufacturer",
                         "checked": "2026-11-01",
                         "fields": ["attributes.connectivity", "attributes.mount", "links.manual"]}],
        }
        record = seeded({"shearwater": [researched]})["shearwater-perdix-2"]
        self.assertEqual(record["attributes"], {"connectivity": "usb", "mount": "wrist"})
        self.assertEqual(record["links"], {"manual": "https://shearwater.example.org/manual.pdf"})
        libdc = [s for s in record["sources"] if s["publisher"] == "libdivecomputer"]
        self.assertEqual(libdc[0]["fields"], ["manufacturer", "model", "equipmentType"])

    def test_a_seeded_data_dir_validates(self):
        from ecat.validate import validate_data_dir
        with tempfile.TemporaryDirectory() as tmp:
            seed(FIXTURE, Path(tmp), today="2026-11-27")
            self.assertEqual(validate_data_dir(Path(tmp)), [])


if __name__ == "__main__":
    unittest.main()
