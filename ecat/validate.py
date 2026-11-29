"""Checks the catalogue: the schema, then the rules a schema cannot say.

    python3.14 -m ecat.validate                    # data/ (strict) and the sample
    python3.14 -m ecat.validate --file out.json    # any built catalogue
    python3.14 -m ecat.validate --firmware fw.json # a local firmware catalogue

The rules guard the app's promises: an item links to one model, a value
offered to a diver traces to a page or document, and a manufacturer's word
wins.

- every `id` is unique;
- no two records could match one item: they may not share a maker name, a
  model name and the equipment type after the app's normalising;
- every URL is a well-formed https URL (a source may give none: a printed
  catalogue or an old manual has no page on the web);
- every field a record gives is named by at least one source, and a field
  two sources give is given by the manufacturer;
- every attribute is a curated key of the record's type
  (schema/attribute-keys.json), with a value of that key's kind, and port
  and cell counts are whole numbers;
- every `firmwareId` exists in the firmware catalogue's latest release,
  when that release can be read.
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from . import catalogue
from .normalise import key as normalise_name
from .schema_lite import SchemaChecker

FIRMWARE_URL = (
    "https://github.com/submersion-app/firmware-catalogue/releases/latest/download/"
    "firmware-catalogue.json"
)
LINK_KINDS = ("product", "manual", "support")
# Number attributes that count whole things.
WHOLE_NUMBER_KEYS = {"lp_ports", "hp_ports", "o2_cell_count"}
_HOST = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


def url_problem(value) -> str | None:
    """Why `value` is not a well-formed https URL, or None when it is."""
    if not isinstance(value, str):
        return "is not a string"
    if any(ch.isspace() for ch in value) or any(ord(ch) < 32 for ch in value):
        return "holds whitespace or a control character"
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as error:
        return f"does not parse ({error})"
    if parts.scheme != "https":
        return "is not https"
    if parts.username or parts.password:
        return "carries credentials"
    if port is not None:
        return "names a port"
    if not parts.hostname or not _HOST.match(parts.hostname):
        return "has no valid host name"
    return None


def _names(item: dict, name_key: str, aliases_key: str) -> set[str]:
    names = []
    if isinstance(item.get(name_key), str):
        names.append(item[name_key])
    names.extend(x for x in item.get(aliases_key, []) or [] if isinstance(x, str))
    return {normalise_name(n) for n in names if normalise_name(n)}


def _given_fields(item: dict) -> list[str]:
    fields = ["manufacturer", "model", "equipmentType"]
    fields += [f"attributes.{k}" for k in (item.get("attributes") or {})]
    fields += [f"links.{k}" for k in (item.get("links") or {})]
    return fields


def _value_problem(value, spec: dict) -> str | None:
    kind = spec["kind"]
    if kind == "number":
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        return None if ok else "must be a number"
    if kind == "flag":
        return None if isinstance(value, bool) else "must be true or false"
    if kind == "focalLength":
        ok = isinstance(value, str) or (isinstance(value, (int, float)) and not isinstance(value, bool))
        return None if ok else "must be a number or a range"
    if not isinstance(value, str):
        return "must be text"
    if kind == "choice" and value not in spec.get("choices", []):
        return f"{value!r} is not one of {spec.get('choices', [])}"
    return None


def semantic_errors(document: dict, firmware_ids: set[str] | None = None,
                    attribute_keys: dict | None = None) -> list[str]:
    """Every rule the schema cannot express. Assumes the schema passed."""
    attribute_keys = attribute_keys if attribute_keys is not None else catalogue.load_attribute_keys()
    errors: list[str] = []
    records = document.get("records", [])

    seen_ids: dict[str, int] = {}
    for index, item in enumerate(records):
        where = f"record {item.get('id', index)!r}"
        record_id = item.get("id")
        if record_id in seen_ids:
            errors.append(f"{where}: id is also used by record #{seen_ids[record_id]}")
        else:
            seen_ids[record_id] = index

        for kind, url in (item.get("links") or {}).items():
            problem = url_problem(url)
            if problem:
                errors.append(f"{where}: links.{kind} {problem}")

        by_field: dict[str, list[str]] = {}
        for source in item.get("sources", []):
            problem = url_problem(source["url"]) if "url" in source else None
            if problem:
                errors.append(f"{where}: source url {problem}")
            for field in source.get("fields", []):
                by_field.setdefault(field, []).append(source.get("publisher"))
        for field in _given_fields(item):
            publishers = by_field.get(field, [])
            if not publishers:
                errors.append(f"{where}: {field} is given but no source names it")
            elif len(publishers) > 1 and "manufacturer" not in publishers:
                errors.append(
                    f"{where}: {field} comes from two sources and neither is the "
                    "manufacturer; keep one"
                )

        allowed = attribute_keys.get(item.get("equipmentType"), {})
        for attr_key, value in (item.get("attributes") or {}).items():
            spec = allowed.get(attr_key)
            if spec is None:
                errors.append(
                    f"{where}: attribute {attr_key!r} is not a catalogue key of "
                    f"{item.get('equipmentType')!r}"
                )
                continue
            problem = _value_problem(value, spec)
            if problem is None and attr_key in WHOLE_NUMBER_KEYS and value != int(value):
                problem = "must be a whole number"
            if problem:
                errors.append(f"{where}: attribute {attr_key!r} {problem}")

        firmware_id = item.get("firmwareId")
        if firmware_id and firmware_ids is not None and firmware_id not in firmware_ids:
            errors.append(f"{where}: firmwareId {firmware_id!r} is not in the firmware catalogue")

    for i, first in enumerate(records):
        for second in records[i + 1:]:
            if first.get("equipmentType") != second.get("equipmentType"):
                continue
            makers = _names(first, "manufacturer", "manufacturerAliases") & _names(
                second, "manufacturer", "manufacturerAliases"
            )
            names = _names(first, "model", "aliases") & _names(second, "model", "aliases")
            if makers and names:
                errors.append(
                    f"records {first.get('id')!r} and {second.get('id')!r} could match the "
                    f"same item (maker {sorted(makers)[0]!r}, name {sorted(names)[0]!r}, "
                    f"type {first.get('equipmentType')!r})"
                )
    return errors


def validate_document(document, *, strict: bool, firmware_ids: set[str] | None = None) -> list[str]:
    checker = SchemaChecker(catalogue.load_schema())
    errors = checker.check(document, strict=strict)
    if errors:
        return errors  # the semantic rules assume a well-shaped document
    return semantic_errors(document, firmware_ids)


def validate_data_dir(data_dir: Path = catalogue.DATA_DIR,
                      firmware_ids: set[str] | None = None) -> list[str]:
    """The repository's data files, checked strictly and as one catalogue."""
    errors: list[str] = []
    files = catalogue.data_files(data_dir)
    if not files:
        return [f"{data_dir}: no data files"]
    records = []
    for path in files:
        try:
            content = catalogue.load_json(path)
        except ValueError as error:
            errors.append(f"{path.name}: not valid JSON ({error})")
            continue
        if not isinstance(content, dict) or set(content) != {"records"}:
            errors.append(f"{path.name}: must be an object holding only 'records'")
            continue
        if not isinstance(content["records"], list) or not content["records"]:
            errors.append(f"{path.name}: 'records' must be a non-empty list")
            continue
        if path.read_text(encoding="utf-8") != catalogue.dump(content):
            errors.append(
                f"{path.name}: not in the repository's JSON spelling; "
                "run python3.14 -m ecat.format"
            )
        records.extend(content["records"])
    if errors:
        return errors
    return validate_document(catalogue.build_document(records), strict=True,
                             firmware_ids=firmware_ids)


def firmware_ids_from(document) -> set[str]:
    return {m["id"] for m in document.get("models", []) if isinstance(m, dict) and "id" in m}


def load_firmware_ids(path: Path | None) -> set[str] | None:
    """The firmware catalogue's model ids, or None when it cannot be read."""
    try:
        if path is not None:
            return firmware_ids_from(catalogue.load_json(path))
        with urllib.request.urlopen(FIRMWARE_URL, timeout=30) as response:
            return firmware_ids_from(json.loads(response.read().decode("utf-8")))
    except (OSError, ValueError, urllib.error.URLError) as error:
        print(f"WARN firmwareId not checked: the firmware catalogue could not be read ({error})")
        return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--file", type=Path, help="check one built catalogue instead")
    parser.add_argument("--firmware", type=Path, help="a local firmware-catalogue.json")
    arguments = parser.parse_args(argv)
    firmware_ids = load_firmware_ids(arguments.firmware)

    if arguments.file:
        results = {str(arguments.file): validate_document(
            catalogue.load_json(arguments.file), strict=False, firmware_ids=firmware_ids)}
    else:
        results = {
            "data/": validate_data_dir(firmware_ids=firmware_ids),
            "schema/sample.json": validate_document(
                catalogue.load_json(catalogue.SAMPLE_PATH), strict=False),
        }
    failed = False
    for name, errors in results.items():
        for error in errors:
            print(f"FAIL {name}: {error}")
        failed = failed or bool(errors)
        if not errors:
            print(f"{name}: ok")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
