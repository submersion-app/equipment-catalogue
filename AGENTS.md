# Instructions for AI agents working in this repository

## Attribution

No output written to this repository or to GitHub may mention the AI tool,
its maker or its model in any form: no co-author or other trailers naming
them, no "generated with" lines, no session links, in commits, PR titles and
bodies, issues, comments, review replies or release notes. Write the
substantive summary only.

## Writing style

Never use an em-dash or an en-dash as punctuation, in any file, commit or
comment. Rewrite the sentence with commas, a colon, a semicolon or two
sentences.

## Data

- A record's `id` never changes and is never reused once published: the
  app stores it on every item linked to the record.
- Every fact is read on a page or in a document for this change, and that
  page or document is a source naming the fields it gives. A source has the
  page's `url` when there is one; a printed catalogue or an old manual that
  is not on the web has none. Never guess a value.
- The maker's own page comes first. A field two sources give is given by
  the manufacturer. A maker whose terms restrict scraping or linking is
  included only on the maintainer's decision for that maker; never decide it
  yourself, and never get around a CAPTCHA, challenge page or login wall.
- New gear is captured as `docs/capturing-records.md` describes and added
  with `python3.14 -m ecat.assemble`.
- Values are restated facts, never copied prose.
- Attribute keys and choices come from `schema/attribute-keys.json`, which is
  copied from the app; a new key is an app change first.
- `python3.14 -m ecat.seed_libdc` refreshes only what libdivecomputer gives;
  it never touches a field another source covers.
- An entry that fails `python3.14 -m ecat.validate` is fixed or dropped,
  never forced.

## Working

- Python 3.14, standard library only.
- Run `python3.14 tests/run_tests.py`, `python3.14 -m ecat.validate` and
  `python3.14 -m ecat.no_dashes` before committing.
- Stage explicit paths. Commit only when asked.
