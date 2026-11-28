"""libdivecomputer's vendor spellings that differ from the maker's own.

The maker's spelling becomes a record's `manufacturer`; libdivecomputer's
stays as a `manufacturerAliases` entry, so a name a dive computer download
wrote still finds the record.
"""

import re

MAKER_SPELLING = {
    "Aqualung": "Aqua Lung",
    "DiveSystem": "Dive System",
}


def maker(vendor: str) -> str:
    return MAKER_SPELLING.get(vendor, vendor)


def slug(value: str) -> str:
    """An id part: lowercase letters and digits joined by single hyphens."""
    value = value.casefold().replace("+", " plus ")
    return "-".join(part for part in re.split(r"[^a-z0-9]+", value) if part)
