"""Turns capture files into catalogue records.

    python3.14 -m ecat.assemble CAPTURE.json [...]

A capture file is what a pass over one maker's pages produces
(docs/capturing-records.md): records with the values and links the maker
states, and a quote naming the page each one came from. Each record becomes
a catalogue record in data/<maker>.json:

- an id from the maker and model, with a -<type> suffix when that plain id
  is already taken;
- only the attributes the type allows (schema/attribute-keys.json) whose
  value fits the key's kind, and only https links;
- one manufacturer source per page its quotes name, listing the fields that
  page gave, and one source without a url for the quotes that name no page
  (a printed catalogue or an old manual that is not on the web).

A value or link without a quote is dropped: nothing uncited ships. A quote
needs its text; its url is optional, but a url that is given must be a
well-formed https URL. A maker
the catalogue already has under another spelling ("Aqualung" for "Aqua
Lung") files under the existing one. A model already in the catalogue (by
name or alias, same maker and type) is skipped, and existing records are
never changed. A record missing its maker, model or type is reported and
left out. Prints what each file
kept and dropped; run ecat.validate afterwards.
"""

import json
import math
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from ecat import catalogue
from ecat.makers import slug
from ecat.normalise import key as name_key
from ecat.validate import url_problem

WHOLE_NUMBER_KEYS = {"lp_ports", "hp_ports", "o2_cell_count"}
LINK_KINDS = ("product", "manual", "support")
ORDER = ["id", "manufacturer", "manufacturerAliases", "model", "aliases", "equipmentType",
         "attributes", "links", "firmwareId", "sources"]


@dataclass
class FileReport:
    name: str
    kept: int = 0
    dropped: int = 0
    notes: list[str] = field(default_factory=list)


def _finite(value) -> bool:
    # json.loads reads NaN and Infinity, which the app's JSON reader rejects.
    return isinstance(value, (int, float)) and math.isfinite(value)


def _fits(spec: dict, value) -> bool:
    kind = spec["kind"]
    if isinstance(value, bool):
        return kind == "flag"
    if kind == "number":
        return _finite(value)
    if kind == "flag":
        return False
    if kind == "choice":
        return isinstance(value, str) and value in spec.get("choices", [])
    if kind == "focalLength":
        return _finite(value) or (isinstance(value, str) and value.strip() != "")
    return isinstance(value, str) and value.strip() != ""


def _quote_ok(quote) -> bool:
    """Whether `quote` cites: it has text, and any url it gives is https.
    A null url is no url."""
    if not isinstance(quote, dict):
        return False
    text = quote.get("text")
    if not isinstance(text, str) or not text.strip():
        return False
    return quote.get("url") is None or url_problem(quote["url"]) is None


def _build(raw: dict, keys: dict, checked: str, report: FileReport) -> dict | None:
    """The catalogue record for one captured record, without its id; None
    when nothing in it is cited."""
    model = raw["model"].strip()
    etype = raw["equipmentType"]
    quotes = raw.get("quotes") or {}
    # The fields each page gave; None collects the quotes that name no page.
    by_url: dict[str | None, list[str]] = {}
    attributes = {}
    for attr, value in (raw.get("attributes") or {}).items():
        spec = keys[etype].get(attr)
        quote = quotes.get(f"attributes.{attr}")
        if spec is None or not _fits(spec, value) or not _quote_ok(quote):
            report.notes.append(f"{model}: dropped attributes.{attr}")
            continue
        if attr in WHOLE_NUMBER_KEYS:
            if value != int(value):
                report.notes.append(f"{model}: dropped non-whole {attr}")
                continue
            value = int(value)
        attributes[attr] = value
        by_url.setdefault(quote.get("url"), []).append(f"attributes.{attr}")
    links = {}
    for kind in LINK_KINDS:
        url = (raw.get("links") or {}).get(kind)
        if not url:
            continue
        if url_problem(url) or not _quote_ok(quotes.get(f"links.{kind}")):
            report.notes.append(f"{model}: dropped links.{kind}")
            continue
        links[kind] = url
        by_url.setdefault(url, []).append(f"links.{kind}")
    if not attributes and not links:
        return None
    # The identity is stated by the product page, else the first page cited,
    # and by a document without a url only when no page is cited.
    first = links.get("product") or next((u for u in by_url if u is not None), None)
    by_url[first] = ["manufacturer", "model", "equipmentType"] + by_url.get(first, [])
    item = {"model": model}
    aliases = sorted({
        a.strip() for a in raw.get("aliases") or []
        if isinstance(a, str) and a.strip() and name_key(a) != name_key(model)
    })
    if aliases:
        item["aliases"] = aliases
    item["equipmentType"] = etype
    if attributes:
        item["attributes"] = attributes
    if links:
        item["links"] = links
    item["sources"] = [
        {**({"url": url} if url is not None else {}),
         "publisher": "manufacturer", "checked": checked, "fields": fields}
        for url, fields in by_url.items()
    ]
    return item


def assemble(data_dir: Path, capture_paths: list[Path]) -> list[FileReport]:
    """Adds the captured records to data_dir; returns a report per file."""
    keys = catalogue.load_attribute_keys()
    by_file: dict[Path, list[dict]] = {}
    for path, item in catalogue.load_records(data_dir):
        by_file.setdefault(path, []).append(item)
    records = {item["id"]: item for items in by_file.values() for item in items}
    makers: dict[str, str] = {}
    # The names each maker's records of a type already answer to.
    known: dict[tuple[str, str], dict[str, str]] = {}

    def remember(item: dict) -> None:
        names = known.setdefault((name_key(item["manufacturer"]), item["equipmentType"]), {})
        for name in [item["model"], *(item.get("aliases") or [])]:
            names.setdefault(name_key(name), item["id"])

    for item in records.values():
        makers.setdefault(name_key(item["manufacturer"]), item["manufacturer"])
        remember(item)
    changed: set[Path] = set()
    reports = []
    for capture in capture_paths:
        doc = json.loads(Path(capture).read_text())
        checked = doc.get("checked") or date.today().isoformat()
        report = FileReport(Path(capture).name)
        reports.append(report)
        for raw in doc.get("records", []):
            missing = [f for f in ("manufacturer", "model", "equipmentType")
                       if not isinstance(raw.get(f), str) or not raw[f].strip()]
            if missing:
                report.dropped += 1
                report.notes.append(f"{raw.get('model', '(no model)')}: missing {', '.join(missing)}")
                continue
            spelled = raw["manufacturer"].strip()
            maker = makers.get(name_key(spelled), spelled)
            if raw.get("equipmentType") not in keys:
                report.dropped += 1
                report.notes.append(f"{raw.get('model')}: unknown type {raw.get('equipmentType')}")
                continue
            built = _build(raw, keys, checked, report)
            if built is None:
                report.dropped += 1
                report.notes.append(f"{raw['model']}: nothing cited, not kept")
                continue
            etype = built["equipmentType"]
            names = known.get((name_key(maker), etype), {})
            already = next((names[n] for n in (name_key(built["model"]),
                            *(name_key(a) for a in built.get("aliases", []))) if n in names), None)
            if already:
                report.notes.append(f"{built['model']}: already in the catalogue as {already}, skipped")
                continue
            base = f"{slug(maker)}-{slug(built['model'])}"
            rid = base if base not in records else f"{base}-{slug(etype)}"
            if rid in records:
                n = 2
                while f"{rid}-{n}" in records:
                    n += 1
                rid = f"{rid}-{n}"
            item = {"id": rid, "manufacturer": maker, **built}
            makers.setdefault(name_key(maker), maker)
            remember(item)
            records[rid] = item
            target = data_dir / f"{slug(maker)}.json"
            by_file.setdefault(target, []).append(item)
            changed.add(target)
            report.kept += 1
    for path in changed:
        # Known keys in format order, then any others as they were, so a
        # rewrite never drops a key an existing record carries.
        out = sorted(
            ({**{k: i[k] for k in ORDER if k in i}, **{k: v for k, v in i.items() if k not in ORDER}}
             for i in by_file[path]),
            key=catalogue.sort_key,
        )
        path.write_text(catalogue.dump({"records": out}), encoding="utf-8")
    return reports


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    for report in assemble(catalogue.DATA_DIR, [Path(a) for a in argv]):
        print(f"{report.name}: kept {report.kept}, dropped {report.dropped}")
        for note in report.notes:
            print(f"  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
