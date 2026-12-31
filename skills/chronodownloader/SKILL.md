---
name: chronodownloader
description: >-
  Use ChronoDownloader to find and download digitized books, prints or manuscripts
  from digital libraries, resolve a needs_review queue, check editions, resume or
  verify downloads, classify pages, read title pages or inspect
  chronodownloader.sqlite and index.csv.
---

# ChronoDownloader

Run the tool from a clone set up under "Installation" in `<clone>/README.md`.
Look up the named README sections there, wherever the skill is installed.
Pass absolute paths because uv runs the command in the clone. Read the JSON
line on stdout and the tables and warnings on stderr. Use `<command> --help`
for flags. Restore temporary settings changes after the run, even on failure.

```bash
uv --directory <clone> run chronodownloader <command> [options] --json
```

For an existing review queue or a `no_match` recheck, follow [review.md](review.md).
For a status request, use `status --output <root>` or query the views in "Store"
read-only. The database records each work's state. `index.csv` is an export.
Get consent before `drop` or `--force`. Preview deletions with `drop --dry-run`.
Replacing a copy with `fetch --force` deletes the previous copy's files.

## Search and download

1. Establish which editions and languages the user accepts. Read "Matching"
   for `--edition-policy` and the limits of fuzzy matching. Run `providers --json`.
   Check each required provider for missing keys, open breakers and spent
   quotas. For exclusions or empty searches consult "Library coverage".
2. Read "Works CSV" for input columns and "Output Folders" for naming and
   path limits. Keep the configured providers and concurrency unless the user
   requests a change. For page checks or classification, request `--format images`
   or `both`. A PDF alone supplies no page images. Add `--dry-run` to the command
   and check for exit 0 and the expected selection in `items_total`.
3. For a collection, run `search --input <csv> --output <root>` first. Check
   `items_accepted`, `items_needs_review` and `items_no_match`. Use the same root
   and policy for `download` to reuse the judgments. For a known item use `fetch`
   after checking the edition against the request.
4. Run long commands in the background and collect the final JSON. Check
   "Exit Codes and JSON Summary" and reconcile the requested IDs with `status`.
   Report every partial, failed, blocked, deferred, unmatched or review item,
   including open works on exit 0. For recovery read "Agent Workflow".

## Check existing files and page evidence

- For files, read "verify". Use `verify --dry-run` for a read-only comparison.
  Report missing files, size mismatches, skipped works and any page checks
  that failed. A live verification can change stored statuses.
- For a requested gate or classification, read "Agent Workflow" before running
  `download --decisions shadow`, `download --classify` or `classify --output <root>`.
  Estimate model use from a sample before a large run. Account separately for
  gate checks, page labels and title readings. Name each gap and its cause.
  Check suspect editions against the title page itself.
