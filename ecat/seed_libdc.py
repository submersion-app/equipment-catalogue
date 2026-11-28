"""Writes the dive computers libdivecomputer knows into data/.

    python3.14 -m ecat.seed_libdc --descriptor path/to/src/descriptor.c

One record per vendor and product (rows that differ only in libdivecomputer's
model number are one model to a diver). A record already in data/ keeps its
id and every field another source gives; the seed only refreshes what its
own source covers: the names, the type and the connectivity.

Connectivity: BLE gives `ble`; USB or USB HID gives `usb`; IrDA gives
`infrared`. libdivecomputer's SERIAL flag covers both cables and Bluetooth
Classic (Shearwater Petrel, Ratio iX3M GPS), so a model whose only transports
are SERIAL or BLUETOOTH gets no value rather than a wrong one.
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from . import catalogue
from .makers import MAKER_TYPE, maker, slug
from .normalise import key

SOURCE_URL = "https://github.com/submersion-app/libdivecomputer"
TYPE = "computer"
_ROW = re.compile(
    r'^\s*\{\s*"(?P<vendor>[^"]+)"\s*,\s*"(?P<product>[^"]+)"\s*,\s*DC_FAMILY_\w+\s*,'
    r'\s*[^,]+,\s*(?P<transports>[^,]+),',
    re.MULTILINE,
)


@dataclass
class Row:
    vendor: str
    product: str
    transports: set[str] = field(default_factory=set)


def parse_descriptors(text: str) -> list[Row]:
    """The descriptor table's rows, one per vendor and product."""
    rows: dict[tuple[str, str], Row] = {}
    for match in _ROW.finditer(text):
        name = (match["vendor"].strip(), match["product"].strip())
        row = rows.setdefault(name, Row(*name))
        row.transports |= set(re.findall(r"DC_TRANSPORT_(\w+)", match["transports"]))
    return list(rows.values())


def connectivity(transports: set[str]) -> str | None:
    if "BLE" in transports:
        return "ble"
    if transports & {"USB", "USBHID"}:
        return "usb"
    if "IRDA" in transports:
        return "infrared"
    return None


def _names(item: dict, name_key: str, aliases_key: str) -> set[str]:
    return {key(n) for n in [item.get(name_key, ""), *item.get(aliases_key, [])] if key(n)}


def _type(row: Row) -> str:
    return MAKER_TYPE.get((row.vendor, row.product), (TYPE, None))[0]


def _find(records: list[dict], row: Row) -> dict | None:
    makers = {key(row.vendor), key(maker(row.vendor))}
    for item in records:
        if (item.get("equipmentType") == _type(row)
                and makers & _names(item, "manufacturer", "manufacturerAliases")
                and key(row.product) in _names(item, "model", "aliases")):
            return item
    return None


def _covered_by_others(item: dict, field_name: str) -> bool:
    return any(field_name in s.get("fields", []) for s in item.get("sources", [])
               if s.get("publisher") != "libdivecomputer")


def _snapshot(item: dict) -> tuple:
    return (item.get("manufacturer"), item.get("model"), item.get("equipmentType"),
            tuple(item.get("manufacturerAliases", [])),
            (item.get("attributes") or {}).get("connectivity"))


def _apply(item: dict, row: Row, today: str, before: tuple | None = None) -> None:
    override = MAKER_TYPE.get((row.vendor, row.product))
    fields = ["manufacturer", "model"] if override else ["manufacturer", "model", "equipmentType"]
    if row.vendor != item["manufacturer"]:
        aliases = item.setdefault("manufacturerAliases", [])
        if row.vendor not in aliases:
            aliases.append(row.vendor)
    if override and not _covered_by_others(item, "equipmentType"):
        item.setdefault("sources", []).append({
            "url": override[1], "publisher": "manufacturer", "checked": today,
            "fields": ["equipmentType"],
        })
    if item["equipmentType"] == TYPE and not _covered_by_others(item, "attributes.connectivity"):
        value = connectivity(row.transports)
        attributes = item.get("attributes", {})
        if value is None:
            attributes.pop("connectivity", None)
        else:
            attributes["connectivity"] = value
            fields.append("attributes.connectivity")
        if attributes:
            item["attributes"] = attributes
        else:
            item.pop("attributes", None)
    others = [s for s in item.get("sources", []) if s.get("publisher") != "libdivecomputer"]
    previous = next((s for s in item.get("sources", []) if s.get("publisher") == "libdivecomputer"), None)
    ours = {"url": SOURCE_URL, "publisher": "libdivecomputer", "checked": today, "fields": fields}
    if previous is not None and previous.get("fields") == fields and before == _snapshot(item):
        # Nothing it gives changed: keep the date, so a re-run publishes no release.
        ours["checked"] = previous["checked"]
    item["sources"] = [ours, *others]


def _ordered(item: dict) -> dict:
    order = ["id", "manufacturer", "manufacturerAliases", "model", "aliases", "equipmentType",
             "attributes", "links", "firmwareId", "sources"]
    return {k: item[k] for k in order if k in item} | {k: v for k, v in item.items() if k not in order}


def seed(descriptor: Path, data_dir: Path = catalogue.DATA_DIR, today: str | None = None) -> int:
    today = today or datetime.now(UTC).date().isoformat()
    by_file: dict[Path, list[dict]] = {}
    for path, item in catalogue.load_records(data_dir):
        by_file.setdefault(path, []).append(item)
    every = [item for items in by_file.values() for item in items]
    ids = {item["id"] for item in every}

    added = 0
    for row in parse_descriptors(descriptor.read_text(encoding="utf-8")):
        item = _find(every, row)
        before = None if item is None else _snapshot(item)
        if item is None:
            name = maker(row.vendor)
            new_id = f"{slug(name)}-{slug(row.product)}"
            if new_id in ids:
                new_id = f"{new_id}-{_type(row)}"
            item = {"id": new_id, "manufacturer": name, "model": row.product,
                    "equipmentType": _type(row)}
            ids.add(new_id)
            every.append(item)
            by_file.setdefault(data_dir / f"{slug(name)}.json", []).append(item)
            added += 1
        _apply(item, row, today, before)

    for path, items in by_file.items():
        records = sorted((_ordered(i) for i in items), key=catalogue.sort_key)
        path.write_text(catalogue.dump({"records": records}), encoding="utf-8")
    print(f"seeded {len(every)} records ({added} new) into {data_dir}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--descriptor", type=Path, required=True)
    arguments = parser.parse_args(argv)
    return seed(arguments.descriptor)


if __name__ == "__main__":
    sys.exit(main())
