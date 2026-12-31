# ChronoDownloader review queue

Use this procedure for the `needs_review` queue of one output root and for
the `no_match` works the user wants rechecked. Give a reviewer the absolute
paths to `<root>` and `<clone>`, the selected IDs and the user's edition and
language requirements. Run commands as in [SKILL.md](SKILL.md).

Before choosing a copy, read "Matching" in `<clone>/README.md` and check the
edition policy used for the search. Apply the user's requirements even if the
search allowed a wider set. If a candidate falls outside the agreed scope,
leave it in review unless the user approves the substitution. `fetch` bypasses
matching.

## Steps

1. **List the queue.** Run `status --output <root> --only needs_review --json`.
   Record each selected entry ID and the reason in the stderr table.
2. **Inspect each work.** For a shadow run, check `gate_checks` for the
   candidate's `same_work`, `title_page_of_sought` and `relation`. Compare
   that evidence with the catalog records in `work_candidates`. Run
   `inspect --entry-ids <id> --output <root> --first 6 --json` to sample the
   current candidates. Use `--providers` to narrow the selection. Each sampled
   candidate costs one page-model call. Read the title page or first pages
   under `<root>/_inspect/<id>/<provider>_<item>/` yourself. Account for each
   candidate you could inspect and flag any without usable evidence.
3. **Decide.** Among eligible copies prefer the same edition, then the nearest
   year in the requested language, then the more complete copy. If only a
   translation or adaptation qualifies, verify that the user accepts it.
   Leave doubtful matches open and record why. Before fetching, note the
   evidence from the sampled pages because `fetch` removes the samples. Use
   `fetch --entry-id <id> --provider <key> --id <item> --output <root> --reason
   "<page, title, imprint, edition>" --json`. A `metadata_only` reason names
   where the item is held. For a supported item URL or IIIF manifest, replace
   `--provider <key> --id <item>` with `--url <url>`. A work held only by
   HathiTrust stays in review. Replacing an existing copy requires the user's
   consent to delete its files with `--force`.
4. **Check.** Check the exit code of each fetch and confirm that the work is
   `complete`. Reconcile `status --output <root> --only needs_review` with the
   initial selection. Give a reason for each selected work left open.

## Rechecking a no_match work

Check for provider fixes in `<clone>/CHANGELOG.md` before retrying an older
search with `--research`. For an alternate title or spelling, `search --title
"<title>" --creator <name> --year <year>` prints candidates without changing
the store. Try the title without its additions or use the catalog's spelling.
SBB searches word by word, so "Brandenbursche" can miss "Brandenburgische".
Read "Library coverage" in the repository README for other search rules. Inspect
new candidates with `inspect --provider <key> --id <item>` and apply the same
eligibility and evidence checks before fetching.

## Stop and report

Stop without retrying when `providers` shows an open breaker for the next
fetch's provider, `last_stopped` is `breaker_open` or `quota_spent`, or a command
exits 2. Report the decision for each selected work, the item, the reason,
the exit code and anything that still needs the user's judgment.
