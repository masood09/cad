# Coding standards

Read when reviewing a diff. These are the judgement calls; anything mechanical is a check in
`just lint` (ruff, the glossary lint for distinctive Avoid phrases, and the recipe check) or
`just gate-tests`, and CI runs both.

## Vocabulary

- Prose uses `GLOSSARY.md` terms: comments, docstrings, docs, page text, CLI help, test labels and
  commit messages. The glossary lint catches the distinctive Avoid phrases; you catch the everyday
  Avoid words, judged by meaning. "run" for a command is fine; "result" or "status" for a **Verdict**
  is not. "size" for a **Dimension** is not. "model" means the **Model** (the LLM), never geometry.
- Names in code follow the same terms when they name the concept, and stay honest about what they
  hold: a function that can return "not checked" does not claim to return a **Verdict**.
- A glossary entry is defined without the words on its own Avoid list.

## The gate stays the gate

- Nothing about the **Preview** or the **Part listing** can move a **Verdict** or an exit code. A
  failure there is a Report warning or a stderr note, caught broadly.
- A broad `except Exception` that swallows the error carries `# noqa: BLE001 — <why it must not fail
  the run>`. ruff refuses one without the marker; you judge whether the reason is true. One that
  re-raises needs no marker: it fails the run as it should.
- Printer numbers come only from `gate.toml` (ADR 0002); page and Python code take them from the
  config or the Part listing.
- Paths under `parts/` and `build/` come from `src/cadgate/paths.py`, and anything that deletes takes
  a Slug through `cadgate`, which validates it. `just lint` refuses a recipe that passes its argument
  to `rm`; you catch the same mistake anywhere else.

## Tests

- Tests drive the public commands and check what comes out: exit codes, `report.json`, files under
  `build/`, the Part listing, what the server serves. They never grep the source.
- New behaviour in the check flow gets a gate decision test using temporary `t-*` Parts.

## Deliberately kept (do not flag)

- "plate" for the surface under the Part; the `view` command, which issue #3 names.
- The JSON key `gate` in `report.json` and the Part listing, and the listing's "not checked" and
  "report unreadable" values, which are the absence of a Verdict.
- `preview.exists` beside `preview.path`, and the Build Envelope repeated on each listing entry: issue
  #3 asks for both.
- three.js's version in four places: `_vendor/three-0.170.0/VENDORED.md` lists them for an upgrade.
