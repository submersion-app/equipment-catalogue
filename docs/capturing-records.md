# Capturing gear for the catalogue

How to record a maker's dive gear for this catalogue, by hand or with a
research pass. The result is a capture file: the values and links the maker
states, each with a quote from the page or document it came from.
`ecat.assemble` turns capture files into records in `data/`, and
`ecat.validate` checks them.

## The file

One JSON file per maker:

```json
{
  "maker": "Example Diving",
  "checked": "2026-11-29",
  "records": [
    {
      "manufacturer": "Example Diving",
      "model": "Reef 2 Jacket",
      "equipmentType": "bcd",
      "aliases": ["Reef II Jacket"],
      "attributes": {
        "bcd_style": "jacket",
        "lift_capacity_kg": 13.6
      },
      "links": {
        "product": "https://example-diving.com/bcd/reef-2-jacket",
        "manual": "https://example-diving.com/manuals/bcd-manual.pdf"
      },
      "quotes": {
        "attributes.bcd_style": {"url": "https://example-diving.com/bcd/reef-2-jacket", "text": "a classic jacket-style BCD"},
        "attributes.lift_capacity_kg": {"url": "https://example-diving.com/bcd/reef-2-jacket", "text": "Lift: 30 lb (converted: 13.6 kg)"},
        "links.product": {"url": "https://example-diving.com/bcd/reef-2-jacket", "text": "Reef 2 Jacket"},
        "links.manual": {"url": "https://example-diving.com/manuals/bcd-manual.pdf", "text": "Covers Reef 2 Jacket and Reef 2 Travel"}
      }
    }
  ],
  "dropped": ["Reef 2 Kit: a package of separately sold parts"]
}
```

`checked` is the date you read the pages or documents. `dropped` (optional)
notes what you left out and why, which helps whoever reviews the PR.

## Per record

| Field | What goes in it |
|---|---|
| `manufacturer` | The maker's own spelling, the same in every record. If the catalogue already has the maker under another spelling (say "Aqua Lung" for "Aqualung"), `ecat.assemble` files the records under the existing one |
| `model` | The maker's product name, without size, colour or gender: one record per product, not per size |
| `equipmentType` | One of the type names below, exactly as written |
| `aliases` | Other names the maker itself has used for this product, such as a previous name (optional) |
| `attributes` | Only the keys listed for that type below, and only when the maker states the value |
| `links` | `product` (its page), `manual` (a PDF or manual page on the maker's site, or the host the maker links to), `support` (if it has one); https only; leave out any that do not load |
| `quotes` | For every attribute and every link: a short `text` (under 20 words) copied from the page or document that states it, and the `url` of that page when it has one. A printed catalogue or an old manual that is not on the web gives no `url`; add its `page` number so a reviewer can find the value (assembly ignores it). A value or link without a quote is dropped, so this is what makes it count |

## Sources

- **The maker's own pages only:** product pages, spec tables, manuals,
  datasheets, and catalogues the maker publishes. A retailer, review site,
  marketplace or forum is never a source, even when it copies the maker's
  specs.
- **A maker sometimes lives somewhere else:** a brand-owner's shop, a
  regional site, a new domain after the old one lapsed. That counts when it
  is plainly the maker's or the brand owner's; say so in `dropped` or a
  note.
- **A maker whose site is gone:** a web archive's copy of the maker's own
  page (a `web.archive.org/web/<timestamp>/<page>` URL) counts as that page.
  Quote and cite the archive URL, pinned to the snapshot you read, and leave
  out a `product` link that no longer loads. A snapshot of anything but the
  maker's own site is still not a source.
- **Documents that are not on the web:** a printed or downloaded catalogue,
  or a manual for a model too old to have a page, is a source like any
  other. Its quotes give no `url`, and the record's source for them carries
  none. Name the document in the pull request so a reviewer can find it.
- **Copy no prose, images or documents:** values and links only. A manual is
  a link, never a copy.

## Rules (what got values removed in earlier batches)

- **Whole model only:** leave a value out when it differs by size, version
  or option. Examples: a weight given for size L, a DIN figure when the model
  is also sold as yoke, a burn time that depends on the battery pack, lift
  for one size of a BCD, a depth rating that needs an optional module.
- **Two figures:** if the product page and the manual (or two parts of one
  page) disagree, leave the value out.
- **Choice values in the maker's own words:** only pick a choice when the
  maker says it, or uses a plain synonym ("mechanical rebreather" for mCCR).
  Never infer from a photo, a beam angle, an adjective ("focused beam" is not
  "spot") or a category you guessed.
- **A figure in a product name is not a stated spec:** a gauge called "300
  bar" is not a 300 bar dial unless the page says the scale.
- **Units:** store metres, bar, kilograms, hours, millilitres. Convert feet,
  psi, pounds and ounces exactly (1 ft = 0.3048 m, 1 psi = 0.0689475729 bar,
  1 lb = 0.45359237 kg, 1 oz = 0.028349523125 kg; minutes to hours) and keep
  the original in the quote. Keep four decimals, so the app shows the maker's
  figure again in either unit: 0.85 lb is 0.3856 kg, not 0.39, and 55 minutes
  is 0.9167 h, not 0.92 (which shows as 55.2 min). A metric figure is stored
  as the maker gives it: 288 g is 0.288 kg.
- **Thickness:** text in mm, thickest panel first, no unit: `"5"`, `"7/5"`,
  `"5/4/3"`.
- **Focal length:** text in mm: `"60"` or a range, wide end first, `"15-45"`.
- **Gauge range:** the dial's stated scale ("0 to 360 bar"), never a working
  pressure or rating.
- **Buoyancy:** net in water, positive floats. An "underwater weight" of
  +0.2 kg is buoyancy -0.2.
- **Not models:** packages, kits and sets of parts also sold on their own,
  spare parts and replacement bladders, accessories, kids' snorkel sets,
  swimwear and casual clothing. Weight pockets, gear pockets and tank bands
  are the exception: the app tracks them as gear, so they are captured.
- **Age:** any model the maker has sold, current or discontinued, however
  old, as long as a page or document of the maker's states it.
- **Two types, two records:** if the maker sells the same product in two
  categories (a light listed under both dive lights and video lights),
  capture it once per type, each with the keys its type allows. The second
  gets a `-<type>` suffix on its id.

## Before you start

- **Already in the catalogue:** a model that is already there (same maker,
  model and type) is skipped at assembly. Check `data/<maker>.json` first so
  no time goes on it. Dive computers are all there already, from
  libdivecomputer.
- **Terms of use:** if a maker's terms forbid scraping, automated access or
  linking, raise it before collecting; the maintainer decides per maker (see
  the README's sourcing rules). Whatever the terms, a page is read one at a
  time, never crawled or fetched through a bulk endpoint, and a CAPTCHA,
  challenge page, login wall or certificate error is never got around.

## Types and their keys

| `equipmentType` | Keys (kind) |
|---|---|
| `regulator` | connection (din/yoke), cold_water_rated (true/false), environmentally_sealed (true/false), lp_ports (whole number), hp_ports (whole number), buoyancy_kg, dry_weight_kg |
| `firstStage` | same as regulator |
| `secondStage` | cold_water_rated, buoyancy_kg, dry_weight_kg |
| `instrument` | instrument_type (spg/depth_gauge/bottom_timer/console/gas_analyzer/thermometer), gauge_max_pressure_bar, depth_rating_m, mount (wrist/console/hud), buoyancy_kg, dry_weight_kg |
| `compass` | compass_type (analog/digital), balance_zone (northern/southern/global), tilt_tolerance_deg, mount (wrist/console/hud), buoyancy_kg, dry_weight_kg |
| `bcd` | bcd_style (jacket/back_inflate/wing/sidemount), lift_capacity_kg, pocket_capacity_kg (both pockets together), buoyancy_kg, dry_weight_kg |
| `wing` | lift_capacity_kg, buoyancy_kg, dry_weight_kg |
| `backplate` | plate_material (steel/aluminum/titanium/carbon_fiber), buoyancy_kg, dry_weight_kg |
| `harness` | buoyancy_kg, dry_weight_kg |
| `wetsuit` | thickness_mm (text), suit_style (full/shorty/two_piece/semi_dry), buoyancy_kg, dry_weight_kg |
| `drysuit` | shell_material (trilaminate/neoprene/crushed_neoprene/vulcanized_rubber), seal_type (latex/silicone/neoprene, only if it ships with one), buoyancy_kg, dry_weight_kg |
| `undersuit` | insulation_level (light/mid/heavy/extreme), fill_material (thinsulate/primaloft/hollowfibre/fleece/merino/polypropylene), buoyancy_kg, dry_weight_kg |
| `hood` | thickness_mm (text), buoyancy_kg, dry_weight_kg |
| `gloves` | thickness_mm (text), glove_type (five_finger/three_finger/mitt/dry/dry_liner/utility), buoyancy_kg, dry_weight_kg |
| `boots` | thickness_mm (text), sole_type (hard/soft), buoyancy_kg, dry_weight_kg |
| `socks` | thickness_mm (text), sock_type (neoprene/drysuit), fill_material (as undersuit), buoyancy_kg, dry_weight_kg |
| `weightPocket` | weight_style (belt/integrated/trim), pocket_capacity_kg (what the product holds as sold, a pair counted together), buoyancy_kg, dry_weight_kg |
| `gearPocket` | pocket_mount (harness/waist_belt/thigh), buoyancy_kg, dry_weight_kg |
| `tankBand` | band_style (cam_strap/stainless_band), buoyancy_kg, dry_weight_kg |
| `rashGuard` | sleeve_length (short/long/sleeveless), upf_rating, buoyancy_kg, dry_weight_kg |
| `vest` | thickness_mm (text), hooded (true/false), vest_layer (over_suit/under_suit), vest_closure (front_zip/side_zip/pullover), buoyancy_kg, dry_weight_kg |
| `shorts` | thickness_mm (text), shorts_type (neoprene/tech/board), buoyancy_kg, dry_weight_kg |
| `fins` | heel_type (open_heel/full_foot), blade_style (paddle/split/vented), buoyancy_kg, dry_weight_kg (say per fin or per pair in the quote) |
| `mask` | lens_config (single/twin/frameless), internal_volume_ml, buoyancy_kg, dry_weight_kg |
| `snorkel` | snorkel_type (classic/semi_dry/dry/foldable), purge_valve (true/false), buoyancy_kg, dry_weight_kg |
| `light` | lumens (full power), beam_type (spot/flood/adjustable), burn_time_h (full power), depth_rating_m, buoyancy_kg, dry_weight_kg |
| `videoLight` | lumens, beam_type, depth_rating_m, buoyancy_kg, dry_weight_kg |
| `strobe` | depth_rating_m, guide_number_m, buoyancy_kg, dry_weight_kg |
| `housing` | depth_rating_m, buoyancy_kg, dry_weight_kg |
| `port` | port_type (dome/flat/macro), depth_rating_m, buoyancy_kg, dry_weight_kg |
| `lens` | lens_type (camera_lens/wet_lens/diopter), focal_length_mm (text), buoyancy_kg, dry_weight_kg |
| `rebreather` | unit_type (eccr/mccr/hccr/scr_cmf/scr_pascr/scr_escr), mount_configuration (back/chest/sidemount), scrubber_type (axial/radial), scrubber_duration_h, o2_cell_count (whole number), diluent_cylinder_l, o2_cylinder_l, depth_rating_m, buoyancy_kg, dry_weight_kg |
| `dpv` | dpv_style (tow_behind/ride_on/handheld), burn_time_h (full speed), battery_type (lithium_ion/nimh/lead_acid/alkaline/lithium_primary), battery_capacity_wh, motor_type (brushless/brushed), speed_mps, depth_rating_m, buoyancy_kg, dry_weight_kg |
| `transmitter` | buoyancy_kg, dry_weight_kg |
| `smb` | smb_type (open/closed), length_m, buoyancy_kg, dry_weight_kg |
| `reel` | reel_type (spool/ratchet), line_length_m, buoyancy_kg, dry_weight_kg |
| `tank` | volume_l (water capacity, never cubic feet), working_pressure_bar, tank_material (aluminum/steel/carbon_composite), valve_type (din/yoke/convertible, only if sold with one), buoyancy_kg (empty), dry_weight_kg (without valve) |

The table covers the types that have captured records.
`schema/attribute-keys.json`, copied from the app, has more, and
`ecat.assemble` accepts whatever it lists: the types `hose`, `baselayer`,
`weights`, `camera`, `trayHandle`, `armClamp`, `floatArm`, `knife`, `tool`,
`bag`, `o2Cell`, `battery` and `other`, none of which has a record yet;
`computer`, whose records come from libdivecomputer; and two more `dpv` keys,
`tow_speed_factor` and `tow_burn_factor`. The schema is the authority where
the two differ.

## From capture file to pull request

1. `python3.14 -m ecat.assemble capture.json` adds the records to `data/`
   and prints what each file kept and dropped. Read the dropped lines: a
   value without a quote, a key the type does not have, or a value that does
   not fit its key never ships. It writes `data/` in the repository's JSON
   spelling; after any edit by hand, run `python3.14 -m ecat.format`, because
   `ecat.validate` fails a file that is not in that spelling.
2. `python3.14 -m ecat.validate`, `python3.14 -m ecat.no_dashes` and
   `python3.14 tests/run_tests.py` must pass. Fix or drop what fails; never
   force it.
3. Spot-check about one record in ten against the pages and documents its
   sources name. A wrong value means that maker's records are re-checked in
   full.
4. Open a pull request per batch listing the makers covered, what was left
   out and why, and the spot-check result. Keep capture files out of the
   repository: the sources in each record are the record of where its facts
   came from.
