"""Builds `equipment-catalogue.json` from `data/` and writes the release notes.

    python3.14 -m ecat.build --out build/equipment-catalogue.json \
        [--previous last.json] [--notes build/notes.md] [--firmware fw.json]

The build validates what it writes and refuses to write an invalid file.
With `--previous` (the last release's file) it lists what changed in the
notes, and exits with NOTHING_CHANGED when the records are identical, so the
release workflow publishes nothing new.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from . import catalogue
from .validate import load_firmware_ids, validate_data_dir, validate_document

NOTHING_CHANGED = 3


def _by_id(document: dict | None) -> dict[str, dict]:
    if not document:
        return {}
    return {r["id"]: r for r in document.get("records", []) if isinstance(r, dict) and "id" in r}


def _label(item: dict) -> str:
    return f"{item['manufacturer']} {item['model']}"


def changes(previous: dict | None, current: dict) -> list[str]:
    """One line per change between two catalogues, for the release notes."""
    before, after = _by_id(previous), _by_id(current)
    lines = []
    for record_id, item in sorted(after.items(), key=lambda kv: catalogue.sort_key(kv[1])):
        old = before.get(record_id)
        if old is None:
            lines.append(f"Added {_label(item)}")
        elif old != item:
            lines.append(f"{_label(item)}: details corrected")
    for record_id in sorted(set(before) - set(after)):
        lines.append(f"Removed {_label(before[record_id])}")
    return lines


def notes_text(lines: list[str], document: dict) -> str:
    count = len(document["records"])
    makers = len({r["manufacturer"] for r in document["records"]})
    linked = sum(1 for r in document["records"] if r.get("links"))
    body = [f"{count} models from {makers} makers; {linked} with manufacturer links.", ""]
    if lines:
        body.append("Changes since the last release:")
        body.append("")
        body.extend(f"- {line}" for line in lines)
    else:
        body.append("First release.")
    return "\n".join(body) + "\n"


def build(out: Path, previous: Path | None = None, notes: Path | None = None,
          data_dir: Path = catalogue.DATA_DIR, firmware_ids: set[str] | None = None) -> int:
    errors = validate_data_dir(data_dir, firmware_ids=firmware_ids)
    if errors:
        for error in errors:
            print(f"data/: {error}")
        return 1
    records = [item for _, item in catalogue.load_records(data_dir)]
    document = catalogue.build_document(records)
    errors = validate_document(document, strict=True, firmware_ids=firmware_ids)
    if errors:
        for error in errors:
            print(f"built catalogue: {error}")
        return 1

    old = catalogue.load_json(previous) if previous else None
    lines = changes(old, document)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(catalogue.dump(document), encoding="utf-8")
    if notes:
        notes.parent.mkdir(parents=True, exist_ok=True)
        notes.write_text(notes_text(lines if old else [], document), encoding="utf-8")
    print(f"wrote {out} ({len(document['records'])} records)")
    if old is not None and not lines:
        print("nothing changed since the previous release")
        return NOTHING_CHANGED
    return 0


def next_tag(existing: list[str], today: date) -> str:
    """The next free date tag: YYYY.MM.DD, then .2, .3 on the same day."""
    base = today.strftime("%Y.%m.%d")
    if base not in existing:
        return base
    n = 2
    while f"{base}.{n}" in existing:
        n += 1
    return f"{base}.{n}"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--firmware", type=Path, help="a local firmware-catalogue.json")
    arguments = parser.parse_args(argv)
    return build(arguments.out, arguments.previous, arguments.notes,
                 firmware_ids=load_firmware_ids(arguments.firmware))


if __name__ == "__main__":
    sys.exit(main())
