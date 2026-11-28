import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from ecat import build, catalogue


def item(record_id: str, maker: str, model: str, **extra) -> dict:
    record = {
        "id": record_id, "manufacturer": maker, "model": model, "equipmentType": "computer",
        "sources": [{"url": "https://maker.example.org/x", "publisher": "manufacturer",
                     "checked": "2026-11-27", "fields": ["manufacturer", "model", "equipmentType"]}],
    }
    record.update(extra)
    return record


def write_data(data: Path, files: dict[str, list[dict]]) -> None:
    for name, records in files.items():
        (data / f"{name}.json").write_text(catalogue.dump({"records": records}), encoding="utf-8")


class BuildTest(unittest.TestCase):
    def run_build(self, files, previous=None):
        with tempfile.TemporaryDirectory() as tmp:
            data, out = Path(tmp) / "data", Path(tmp) / "out.json"
            data.mkdir()
            write_data(data, files)
            prev_path = None
            if previous is not None:
                prev_path = Path(tmp) / "prev.json"
                prev_path.write_text(json.dumps(previous), encoding="utf-8")
            with mock.patch.object(catalogue, "DATA_DIR", data):
                code = build.build(out, previous=prev_path, data_dir=data, firmware_ids=None)
            return code, (json.loads(out.read_text()) if out.exists() else None)

    def test_build_merges_and_sorts(self):
        code, document = self.run_build({
            "zeta": [item("zeta-one", "Zeta", "One")],
            "alpha": [item("alpha-two", "Alpha", "Two"), item("alpha-one", "Alpha", "One")],
        })
        self.assertEqual(code, 0)
        self.assertEqual([r["id"] for r in document["records"]], ["alpha-one", "alpha-two", "zeta-one"])
        self.assertEqual(document["format"], 1)

    def test_build_refuses_invalid_data(self):
        code, document = self.run_build({"bad": [item("a-b", "A", "B", links={"manual": "http://x.example.org"})]})
        self.assertEqual(code, 1)
        self.assertIsNone(document)

    def test_unchanged_records_detected(self):
        records = [item("alpha-one", "Alpha", "One")]
        previous = {"format": 1, "generatedAt": "2020-01-01T00:00:00Z", "records": records}
        code, _ = self.run_build({"alpha": records}, previous=previous)
        self.assertEqual(code, build.NOTHING_CHANGED)

    def test_changes_lists_added_removed_corrected(self):
        before = {"records": [item("a-one", "A", "One"), item("a-two", "A", "Two")]}
        after = {"records": [item("a-one", "A", "One", aliases=["1"]), item("a-three", "A", "Three")]}
        self.assertEqual(build.changes(before, after), [
            "A One: details corrected", "Added A Three", "Removed A Two",
        ])

    def test_next_tag(self):
        day = date(2026, 11, 27)
        self.assertEqual(build.next_tag([], day), "2026.11.27")
        self.assertEqual(build.next_tag(["2026.11.27"], day), "2026.11.27.2")
        self.assertEqual(build.next_tag(["2026.11.27", "2026.11.27.2"], day), "2026.11.27.3")


if __name__ == "__main__":
    unittest.main()
