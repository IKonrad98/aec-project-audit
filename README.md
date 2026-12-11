# AEC Project Audit (synthetic demo)

[![tests](https://github.com/IKonrad98/aec-project-audit/actions/workflows/tests.yml/badge.svg)](https://github.com/IKonrad98/aec-project-audit/actions/workflows/tests.yml)

A small, offline CLI that shows one workflow: scan project folders, check expected
documents and stale revisions, compare the result with a published document list,
and write an Excel report.

> **Synthetic demo. No employer code or data.**
> Every project, document, date and name here is generated. All project and
> organization names are fictional placeholders (any resemblance to real entities
> is coincidental).
> The `.pdf`, `.docx` and `.xlsx` sample files are plain-text placeholders, not
> real documents.

## Problem

AEC project folders collect drawings, specifications, cost estimates and permits
from many people. Two things tend to drift:

- a folder keeps several revisions of the same document, and someone works from
  an outdated one;
- the "published / transmitted" list no longer matches what is actually in the
  project folder.

Checking this by hand is slow and easy to get wrong. This demo automates a first
pass and turns the findings into a spreadsheet.

## What it does

1. Scans every direct subfolder of `--root` that contains a `project.json`.
2. Parses document names in the form `DOC_YYYY-MM-DD_rN.ext`.
3. Checks that every document type required for the project type is present.
4. Flags older revisions when a newer revision of the same document exists.
5. Compares each local document with `--published` (CSV) and reports:
   - local revision missing from the published list, or published at an older revision;
   - published entry with no matching local document;
   - published entry pointing to a project that does not exist locally.
6. Writes `out/report.xlsx` with a **Summary** sheet and an **Issues** sheet.

| Issue type | Meaning | Severity |
|---|---|---|
| Missing required document | A required document type has no file | high |
| Published, no local file | The published list is ahead of the folder | high |
| Stale version | An older revision is still stored next to a newer one | medium |
| Not in published list | The local revision is not covered by the published list | medium |
| Unrecognized file name | A file does not follow the naming contract | low |

## Folder contract

Expected documents by project type:

| Project type | Required documents |
|---|---|
| `office` | `PLAN`, `SPEC`, `COST` |
| `residential` | `PLAN`, `SPEC`, `PERMIT` |
| `infrastructure` | `PLAN`, `SURVEY`, `COST` |

A scanned project looks like this:

```text
samples/projects/
└── P-101_harborview_offices/
    ├── project.json
    ├── design/
    │   ├── PLAN_2024-08-28_r1.pdf
    │   ├── PLAN_2024-09-27_r2.pdf
    │   ├── SPEC_2024-03-16_r1.docx
    │   └── SPEC_2024-04-15_r2.docx
    └── cost/
        ├── COST_2024-05-25_r1.xlsx
        └── COST_2024-06-24_r2.xlsx
```

`project.json`:

```json
{
  "project_id": "P-101",
  "name": "Harborview Offices",
  "type": "office"
}
```

The published list is a CSV with `project_id`, `doc`, `revision` (an extra
`published_on` column is allowed and ignored):

```csv
project_id,doc,revision,published_on
P-101,PLAN,2,2025-05-06
P-101,SPEC,1,2025-03-07
```

## Quick start

Requirements: Python 3.11+ and `openpyxl` (installed from `requirements.txt`).
The audit itself makes no network requests.

```bash
python -m pip install -r requirements.txt
python samples/generate_sample.py
python -m audit --root samples/projects --published samples/published.csv --out out/report.xlsx
```

The generator is deterministic (`seed=20261210`), so the numbers below are
reproducible. It creates 12 project folders, 57 files and 32 published rows. It
replaces `samples/projects/` on each run, but refuses to touch a directory that
was not created by itself.

CLI output for the default sample:

```text
scanned 12 projects, 55 documents
  Missing required document      6
  Stale version                 19
  Not in published list         13
  Published, no local file       2
  Unrecognized file name         2
report: out\report.xlsx
```

## Example report

`out/report.xlsx` opens with two sheets.

**Summary**

| | |
|---|---|
| Generated (UTC) | 2026-12-11 11:43 |
| Projects scanned | 12 |
| Documents found | 55 |
| Issues found | 42 |

| Issue type | Count | Severity |
|---|---:|---|
| Missing required document | 6 | high |
| Stale version | 19 | medium |
| Not in published list | 13 | medium |
| Published, no local file | 2 | high |
| Unrecognized file name | 2 | low |

The Summary sheet also carries the synthetic-data disclaimer: all names are
fictional; any resemblance to real entities is coincidental.

**Issues** (first rows, shortened)

| Project ID | Document | Issue | Detail | File |
|---|---|---|---|---|
| P-101 | COST | Not in published list | local COST 2024-06-24 r2 has no published entry | cost/COST_2024-06-24_r2.xlsx |
| P-101 | SPEC | Not in published list | local r2, latest published r1 | design/SPEC_2024-04-15_r2.docx |
| P-101 | COST | Stale version | COST 2024-05-25 r1 superseded by COST 2024-06-24 r2 | cost/COST_2024-05-25_r1.xlsx |
| P-102 | SPEC | Missing required document | required specification is absent | |

The **Issues** sheet has frozen headers, an autofilter, sized columns and
severity-colored rows.

## Tests

```bash
python -m pytest -q
```

9 tests cover name parsing, project type rules, scanning, stale revisions,
missing and unrecognized files, comparison with the published list, workbook
generation, generator determinism, and one end-to-end generator + CLI run.

## Project layout

```text
audit/
  __init__.py
  __main__.py     # python -m audit
  cli.py          # argument parsing and summary output
  scanner.py      # project folder discovery and document parsing
  rules.py        # naming rules, required documents, issue model
  compare.py      # comparison with the published CSV
  report.py       # openpyxl workbook writer
samples/
  generate_sample.py
tests/
  conftest.py
  test_audit.py
```

## Notes and limits

- The naming contract is intentionally strict: `DOC_YYYY-MM-DD_rN.ext`, upper-case
  document code, lower-case extension.
- Dates and revisions are used only as version markers; the tool does not read
  file contents.
- Excel output is generated with `openpyxl`; no other runtime dependency.
- This is a demonstration, not a production document-control system.

## License

MIT. See [LICENSE](LICENSE).

Synthetic demo. No employer code or data.
