# Submersion equipment catalogue

The curated catalogue of dive gear models that
[Submersion](https://github.com/submersion-app/submersion) reads: what each
model is, the facts its maker publishes, and the maker's product, manual and
support pages. In the app, the gear editor suggests brand and model names
from it, and once a name is a catalogue model it offers that model's details
for review, field by field, before anything is saved. A linked item shows the
manufacturer's links on its page.

Firmware releases are not here; they live in
[firmware-catalogue](https://github.com/submersion-app/firmware-catalogue).
A record carries that catalogue's id for the same model as `firmwareId`.

## How the app gets it

Each app release bundles a copy. The app also downloads the asset of this
repository's latest release, at most once a day, with no query parameters
and nothing about the diver or their gear, and uses whichever copy is newer
by `generatedAt`. The web build uses the bundled copy only.

    https://github.com/submersion-app/equipment-catalogue/releases/latest/download/equipment-catalogue.json

## Format 1

`schema/format-1.schema.json` is the contract; `schema/sample.json` is the
app's test fixture byte for byte, pinned by a test on both sides.

    {
      "format": 1,
      "generatedAt": "2026-11-27T00:00:00Z",
      "records": [
        {
          "id": "shearwater-perdix-2",
          "manufacturer": "Shearwater",
          "manufacturerAliases": ["Shearwater Research"],
          "model": "Perdix 2",
          "aliases": ["Perdix2"],
          "equipmentType": "computer",
          "attributes": { "connectivity": "ble" },
          "links": { "product": "https://...", "manual": "https://...", "support": "https://..." },
          "firmwareId": "shearwater-perdix-2",
          "sources": [
            { "url": "https://...", "publisher": "manufacturer", "checked": "2026-11-27",
              "fields": ["links.product", "links.manual", "links.support"] }
          ]
        }
      ]
    }

- `id` is permanent once published. A new id is `<maker>-<model>`; a model
  sold as two types is two records, the later one with a `-<type>` suffix.
- `equipmentType` is one of the app's `EquipmentType` names.
- `attributes` holds only the curated keys of that type listed in
  `schema/attribute-keys.json` (copied from the app), in storage units:
  metres, bar, kilograms.
- Every field a record gives is named by a source. A source's `url` is the
  page the fields were read on; a printed catalogue or an old manual that is
  not on the web gives none. `publisher` is
  `manufacturer`, `libdivecomputer` or `thirdParty`; a field two sources give
  is given by the manufacturer.
- The app ignores keys it does not know. A change older apps would misread
  bumps `format`.

## Sourcing rules

- The maker's own page or document comes first, read for the change that
  adds the fact. A document need not be on the web: a printed catalogue or
  an old manual counts, so gear of any age can be captured.
  A retailer, review site or marketplace is never a source.
- A maker whose site terms restrict scraping, automated access or linking is
  included only on the maintainer's decision, made per maker and recorded in
  the pull request that adds it. Whatever the terms, pages are read one at a
  time, never crawled, and a CAPTCHA, challenge page, login wall or
  certificate error is never got around.
- Values are restated facts, never copied prose. No images or documents are
  copied: manuals and support pages are links.
- The dive computer names, types and connectivity come from
  libdivecomputer's descriptor table (`python3.14 -m ecat.seed_libdc`).
  Its SERIAL flag covers both cables and Bluetooth Classic, so a model whose
  only transports are serial or Bluetooth Classic has no connectivity value
  unless a maker's page gives one.
- Everything else is captured per maker as described in
  [docs/capturing-records.md](docs/capturing-records.md): a value only when
  the maker states it for the whole model, in the maker's own words for a
  choice, and with a quote naming the page.

## Suggesting a change

Divers suggest changes from the app, which opens a prefilled issue here in
their browser; the app sends nothing itself. A model page's "Suggest a
correction" fills `.github/ISSUE_TEMPLATE/catalogue-correction.yml`
(label `correction`), and "Suggest a model", from the catalogue browser or a
gear item the catalogue does not name, fills `new-model.yml` (label
`new-model`). The forms' field ids are the query keys the app writes; a
change to either side keeps them in step.

A suggestion becomes a record change only under the sourcing rules above:
the values a diver reports are a lead to the maker's page, not a source.

## Layout

- `data/<maker>.json`: `{"records": [...]}`, one file per maker.
- `ecat/validate.py`: the schema, then the rules a schema cannot say.
- `ecat/seed_libdc.py`: writes and refreshes the libdivecomputer records.
- `ecat/assemble.py`: turns capture files (`docs/capturing-records.md`) into
  records in `data/`.
- `ecat/build.py`: builds the published file and its release notes.
- `ecat/format.py`, `ecat/no_dashes.py`: the JSON spelling and the
  writing-style check.

## Releases

`.github/workflows/release.yml` builds `equipment-catalogue.json` when a
change to `data/` reaches main and publishes it as the asset of a
`YYYY.MM.DD` release, unless its records match the last release's.

## Checks

    python3.14 tests/run_tests.py
    python3.14 -m ecat.validate
    python3.14 -m ecat.no_dashes

## Licence

GPL-3.0, like Submersion. The dive computer names come from
[libdivecomputer](https://github.com/libdivecomputer/libdivecomputer).
