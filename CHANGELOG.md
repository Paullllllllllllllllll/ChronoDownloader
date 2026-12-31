# Changelog

- **v1.13.0** (31 December 2026) -- Update curl-cffi to 0.18 and require Soup Sieve
  4.1 or later when resolving with uv. This keeps releases affected by slow selector
  matching out of new environments.
- **v1.12.0** (27 December 2026) -- Refresh dependencies within their current majors,
  among them curl-cffi 0.17.1, urllib3 2.8.1 and PyYAML 6.0.5, and mypy 2.5 for
  development. The commands, settings and outputs do not change.
- **v1.11.0** (24 December 2026) -- Faster runs at the same request rates. The libraries
  of a work are searched at the same time instead of one after another, and its
  candidates are judged at the same time, within `judge.network.slots`, whose default
  rises from 4 to 8. The threads of a process share one connection to the coordination
  database and take turns on it; before, they refused one another at its lock and slept.
  On a fake network, searching 30 works in 5 libraries takes 20 s instead of 55, and
  downloading 600 pages takes 4.1 s instead of 9.8; four processes with 10 threads each
  now use the whole permitted rate and still keep every pause and slot limit. Gallica
  searches and manifests follow BnF's quotas more closely (6.1 and 12.1 s apart), and a
  Gallica search may queue for 600 s instead of 180, so that several runs at once do not
  time out while they wait. An MDZ search without hits, which v1.10.0 reported as an
  invalid response, is an empty result again; works it left `failed` are searched again
  on a rerun. The skill points to the README for what each library offers.
- **v1.10.2** (24 December 2026) -- Documentation pass. The README links the packaged
  example settings instead of copying their 248 lines, describes the `decisions` and
  `title_pages` blocks it had left out, and lists every core module under Architecture.
  A test that assumed two parallel works finish in a fixed order no longer does. No
  change to the tool.
- **v1.10.1** (24 December 2026) -- Removes code no command reached and tests that
  guarded nothing of their own. Gone from the package are helpers left over from the
  shared Chrono code (option conditions, item progress, manifest summaries, a second
  candidate writer in the store) and notes in docstrings about the 1.x code; commands,
  flags, settings, the store and its views are unchanged. The suite falls from 2,327 to
  1,787 tests. The README corrects how many libraries delivered pages in the check of
  v1.10.0: 11, not 12, since no DDB item tried had files to download. The skill covers
  bot checks, libraries without files and `no_match` works from earlier versions.
- **v1.10.0** (24 December 2026) -- Provider repairs after a live check of every
  library. MDZ and e-rara challenge clients that call themselves a browser, and MDZ
  searches had been reading the challenge page as "no hits": requests now name the
  HTTP library as the client, a challenge page counts as `blocked`, and MDZ's dead
  HTML fallback is gone. Works that ended `no_match` may have copies there; run them
  again with `--research`. Gallica moves to BnF's API hosts
  (`openapi.bnf.fr`) without browser impersonation, paced per operation within the
  published quotas and with pages at up to 1,500 pixels; it offers no PDF there. SBB
  searches return digitized items only. New providers: `e_manuscripta` (Swiss
  manuscripts) and `nb_norway` (National Library of Norway). The new provider setting
  `enabled` leaves a library out of every search; Anna's Archive, the British
  Library, the Library of Congress, BNE and Google Books are off by default and keep
  their adapters. The decision model is `typesafe/jev-1.16`, at half the price of
  jev-1.14; with it `same_work_reject` moves from .1 to .05, which on the 294
  evaluation pairs leaves 6 works for review instead of 14 and makes no wrong
  automatic decision. Judgments of the earlier model are not reused.
- **v1.9.0** (6 December 2026) -- Refreshed dependencies within their current majors:
  `pyyaml` from 6.0.3 to 6.0.4 and the dev stub package `types-pyyaml` from
  6.0.12.20261103 to 6.0.12.20261122, with both `>=` floors in `pyproject.toml`
  raised to match. No dependency was removed, and no major release was held.
- **v1.8.3** (29 November 2026) -- The lockfile moves soupsieve, which Beautiful
  Soup pulls in, from 2.10 to 4.1.3 for GHSA-6655-6qjp-jx7x (exponential ReDoS in
  selector compilation), GHSA-7g44-g9rc-x53w (unbounded recursion on nested
  pseudo-classes) and GHSA-mmhr-3c5m-f64f (polynomial-time descendant-combinator
  matching). The 2.x line has no fixed release, and no runtime code calls a CSS
  selector. No source change.
- **v1.8.2** (15 November 2026) -- The lockfile moves soupsieve, which Beautiful
  Soup pulls in, from 2.9.2 to 2.10 for GHSA-4j63-6c4x-wfg4 (quadratic-time
  matching of a general-sibling combinator inside `:has()`). No source change.
- **v1.8.1** (14 November 2026) -- The README's Matching section no longer gives
  a score range for other editions observed in use; it states that the default
  judge places most of them in the review band. Nothing else changed.
- **v1.8.0** (14 November 2026) -- The repository ships a skill for coding agents
  in `skills/chronodownloader/`. `SKILL.md` gives the steps of a job (provider
  check, dry run, search, run, verify), the conventions for settings, output roots
  and the store, and a troubleshooting table; `review.md` is the brief for an agent
  that settles a review queue. The skill defers to the README and `--help` for
  flags and behavior, and the README's Agent Workflow section says how to install
  it. The tool's code and behavior are unchanged.
- **v1.7.1** (14 November 2026) -- A search repeated without the creator no
  longer sends requests the first search already sent. Within one provider
  search, a GET repeated with the same URL, parameters and headers gets its
  first answer, and nothing is sent, paced or recorded for it; a failed request
  is sent again as before. For a work a provider does not hold, SBB receives 3
  requests instead of 5, BNE 1 instead of 2 and Google Books 18 to 21 instead of
  24. The other providers repeated none.
- **v1.7.0** (14 November 2026) -- Performance release after an audit; pacing,
  slots, breakers, quota and leases are unchanged. The store is schema version 5:
  two indexes on the candidate foreign keys, added by an in-place migration from
  versions 1 to 4, cut a `drop` of 600 works in a store of 10,000 from 94.5 s
  under the write lock to 0.14 s. An older install refuses a version 5 root, so
  let its runs finish before opening their root with this version. `verify`,
  `classify` and `inspect` read the store once per root instead of once per work,
  and every store open reconciles from one directory listing per work folder: at
  10,000 works `verify` takes 8.2 s instead of 41.5 s, a `classify` re-run with
  nothing to ask 17.4 s instead of 45.2 s (it takes no lease for such a work),
  and a store open 1.5 s instead of 4.4 s. The coordinator pools its connections
  in place of keeping one per search thread, which held 1,278 MB after 8,000
  searches. Within an item, a IIIF page is asked first for the size form that
  worked for the previous page, which halves the requests for Internet Archive
  page images, and the connection survives a refused size. A search that passes
  its timeout is cancelled and sends nothing further. After three timeouts in a
  row in which a provider's requests were in flight for at least half the
  timeout, the run leaves that provider out of its searches for the provider's
  breaker cooldown; a provider with a `min_search_timeout_s` (Gallica) is exempt,
  and a work found nowhere else stays `failed` for a later run. An HTTP 402 from
  the judge endpoint opens the judge breaker like a 401 or 403.
- **v1.6.0** (7 November 2026) -- Refreshed dependencies within their current
  majors: upgraded the dev-group stub package `types-pyyaml` from 6.0.12.20261030
  to 6.0.12.20261103 and raised its floor to match. No dependencies were removed
  or added, and no major-version upgrades were held.
- **v1.5.0** (1 November 2026) -- Refreshed dependencies within their current
  majors: `curl_cffi` 0.15.0 to 0.17.0, `mypy` 2.1.0 to 2.4.1, `pytest` 9.1.1 to
  9.2.0, `types-pyyaml` 6.0.12.20260906 to 6.0.12.20261030, and `types-requests`
  2.33.0.20260518 to 2.33.0.20261030, with the `pyproject.toml` floors raised to
  match and `uv.lock` regenerated. No dependency was removed and no major bump
  was held.
- **v1.4.1** (30 October 2026) -- The vendored `common/decisions.py` matches
  ChronoTranscriber v1.2.0: a score answer outside its levels is rejected as
  malformed, and a malformed answer carries the usage its response reported.
  ChronoDownloader asks no score questions and raises its own masked error for
  a malformed answer, so its behavior is unchanged.
- **v1.4.0** (30 October 2026) -- `download` can run the gate in shadow mode.
  With `--decisions shadow`, a post-phase starts once the last download of the
  run has finished and before `index.csv` is written: every work the run left
  `complete` or `partial` is checked on the first 10 page images of its selected
  candidate, read from disk, and every work left `needs_review` by the decision
  policy is checked on the first 10 pages of its review-band candidate, sampled
  into its `inspect` folder. One Decisions request per candidate sends the
  sought work and the numbered pages at 1,500 pixels and asks the predicates
  `title_page_of_sought` and `same_work`, the five-way `relation` and each
  page's type, with the question texts of the measured `jev_or` condition, under
  the `classify` model, key and network key. The answers go to the new
  `page_checks` table and the read-contract view `gate_checks` (store schema
  version 4, migrated in place from versions 1 to 3, the endpoint stored
  without userinfo or query). A check is committed under the work's lease
  without touching the work's `last_run_id` or `updated_at`, and dropped as
  stale when the candidate, its leading files, the work's status or the sought
  work changed meanwhile. An answer is reused while its model, endpoint,
  questions, sought work, item and page hashes match, as a new row naming the
  check it copies. Shadow mode changes no status, decision, download order or
  exit code: an unreadable page, a failed request or a store error counts the
  check `failed`, and an error that stops the gate keeps its report and lets
  `--classify` run. An `apply` mode comes with the veto once a holdout
  validates a threshold.
  `--classify` labels and reads the title pages of the works the run
  downloaded, and the JSON summary of `download` adds the gate counts, the gate
  usage and the `classify` fields. `inspect` and `verify --pages` take
  `--decision-model`, `--decision-provider` and `--decision-endpoint` to ask the
  page check of another model in either dialect, and the guided `download` and
  `verify` ask these options.
- **v1.3.0** (30 October 2026) -- `classify` now has a chat model read the
  title page it picks. Once a work's leading pages all carry current labels and
  `title_page_picks` names a page, that page alone goes at 1,500 pixels on the
  longer side to `anthropic/claude-haiku-5.5` through OpenRouter's chat
  endpoint, with low reasoning effort and a strict JSON schema, under the
  work's lease and the `classify` network key. The model answers whether the
  page is the title page and gives the title as printed, the place, the year as
  an integer and the date as printed; author and printer are not asked until a
  holdout shows they can be trusted. The prompt is the measured title pipeline's
  without those two fields; on its 47 evaluation pages the OpenRouter route
  matched the direct Anthropic API on years (38 of 39 exact, 3 invented on 8
  undated pages) and came close on titles (median token-set similarity 97
  against 98) and places (39 of 43 against 42), at USD 0.00025 a page. The
  readings go to the new `title_pages` table and the read-contract view
  `title_page_readings`, which shows a reading only while its page is the
  current pick and its file the one read; every field is a model reading, not
  catalog data. A rerun reads a page again only when the pick, its file, the
  model or the prompt version changed, or under `--force`, and a work whose pick
  is gone loses its reading. A failed or off-schema reading fails the work, and
  an outage defers it. The new `title_pages:` settings block sets the model
  (null turns the step off), endpoint, image size, effort and timeout, and the
  JSON summary adds the readings and their usage. The store moves to schema
  version 3: version 1 and 2 stores are migrated in place, and a reading is
  deleted with its file as page labels are.
- **v1.2.0** (30 October 2026) -- The new `classify` command asks a decision
  model for the page type of every page image the store records, under the
  shared page taxonomy of `common/page_types.py`, and stores one label per
  page in the new `page_labels` table. Pages go in source order at 768 pixels
  on the longer side, up to 20 to a request, with the work's stored input
  fields as context, through the run's network as provider `classify`, which
  takes the policy and slot limit of `judge.network` but keeps its own pacing
  and breaker, so a refused classify model never defers a download. The
  model, provider, endpoint, image size, grouping, profile and
  timeout come from the new `decisions:` settings block or the
  `--decision-model`, `--decision-provider` and `--decision-endpoint` flags; a
  `vendor/model` id goes to OpenRouter and any other to OpenAI, whose key
  variable `api_keys.openai` is new. A label records the attempt of its file
  and the request fingerprint, so a rerun asks only pages without a current
  label (`--force` asks all), a work's labels of other request settings are
  deleted before its pages are asked again, and a label whose file was
  replaced while it was asked never lands. `classify` holds each work's lease
  while it asks, never changes a status or an input field, and reports the
  requests and their token usage in its JSON summary. The store moves to
  schema version 2: a version 1 store is migrated in place when opened, or
  refused with exit 2 while a run of an older version holds a work's lease;
  the labels of replaced, removed, missing and dropped files are deleted with
  their rows; and the view `title_page_picks` names each work's title page by
  the shared rule (the highest `title_page` probability among the first ten
  source pages, if it reaches .5), counting only labels of the current files,
  with `pages_leading` against `pages_labelled` to show a gap or an
  unfinished run. The judge masks its key in every string of a response
  before parsing it. Pillow is a new dependency.
- **v1.1.4** (29 October 2026) -- The security floor of urllib3, the
  transitive dependency of requests, is raised from 2.7 to 2.8, the first
  release outside the ranges of the current urllib3 advisories. The lock
  already held 2.8.0.
- **v1.1.3** (29 October 2026) -- The decision-model judge builds its
  questions and reads its answers through the OpenRouter dialect of the
  decision modules shared with ChronoTranscriber, ChronoMiner and
  AutoExcerpter, vendored unchanged in `chronodownloader/common/`. The work
  request keeps its measured state object and the page check its parts, and
  every recorded jev_eval answer parses as before. A choice answer now needs
  probabilities that sum to at most 1, a declined question is a malformed
  answer, and some malformed-answer messages read differently.
- **v1.1.2** (27 October 2026) -- The cross-process pacing test no longer
  fails under `pytest -n auto`. Its lower bounds on the arrival gap and span
  equaled the lateness the coordinator allows and left no budget for connect
  and accept latency at the test server; both asserts now subtract a 0.05 s
  `ARRIVAL_SLACK`. No change to the package.
- **v1.1.1** (27 October 2026) -- Ruff now checks docstrings with its
  pydocstyle rules under the Google convention, outside tests. Every
  docstring opens with a one-line summary, the provider, event-protocol and
  parser methods that lacked a docstring have one, and docstrings with
  backslashes are raw strings. Behavior is unchanged.
- **v1.1.0** (24 October 2026) -- A provider block takes `min_search_timeout_s`,
  which raises the run's `--search-timeout` for that provider unless the run sets
  0. Gallica's built-in profile sets 180 s, since the searches of several runs queue
  behind its 8 s pacing and exceeded the 60 s default. A page-image size the server
  refuses with HTTP 400, 404 or 410 is now an expected answer, logged at INFO while
  another size remains, so Polona no longer logs one warning per page; a page that
  no size delivers still warns.
- **v1.0.1** (24 October 2026) -- Security patch: the lockfile moves certifi to
  2026.10.23, which closes GHSA-6q48-6c7w-9gw2, and urllib3 to 2.8.0, which closes
  GHSA-8988-9cw3-xx77, GHSA-vxq7-64xx-v4gw and GHSA-gh4c-6fx4-qh6g. Dependency versions
  only; no code changes.
- **v1.0.0** (24 October 2026) -- Rewrite of ChronoDownloader as one `chronodownloader`
  package on the architecture of ChronoTranscriber, ChronoMiner and AutoExcerpter,
  extended for agents. It replaces the `api/` and `main/` packages of the 1.x line with
  their `config.json`, `api_keys.json` and JSON state file; old state and old output
  folders are not migrated. The core in `run.py` plans and runs nine commands,
  `download`, `fetch`, `search`, `inspect`, `verify`, `status`, `drop`, `providers` and
  `ui`, each built from an option table in `spec.py`, from which the argparse parser,
  the wizard steps of the guided UI and the README tables follow. The core never prints,
  prompts or exits; every network command offers `--dry-run` and a one-line `--json`
  summary, and the exit codes are 0, 1, 2 and 130, with works left `no_match`,
  `needs_review`, `deferred` or `blocked` counted as open rather than failed. One YAML
  settings file (`config/settings.yaml`, `--settings FILE`, else the packaged example)
  holds the key variables, the judge, the coordination limits, one block per provider,
  size limits, naming, the state and log folders and a `defaults:` block of run options;
  unknown keys are errors. The 17 providers are classes behind one `Provider` protocol
  with declared capabilities (IIIF, required key, image size cap, HathiTrust
  metadata-only, Anna's Archive quota) and explicit completeness, so a work is complete
  only when every expected page or file within the page limit is present. Provider
  changes: MDZ highlight tags stripped, Wellcome images capped at 1,024 px, refusals and
  timeouts of Gallica, the Library of Congress, BNE, the British Library and SBB
  reported with their cause instead of as empty results, Internet Archive pages from its
  page service, item and viewer URLs resolved for 16 providers, DPLA records without a
  manifest reported as metadata-only with the holding library's page, Gallica and BNE
  requests sent with a Chrome fingerprint through curl_cffi (now a required dependency)
  past Cloudflare, Gallica searched by `dc.title`, Europeana's Gallica records
  downloaded through Gallica's own manifest, BNE digital copies read from the current
  `OP3001` link, SBB searched on `sru.k10plus.de` with its word indexes, and a creator
  search without records repeated without the creator. Matching has three modes: `judge`
  (default), in which the OpenRouter decision model `typesafe/jev-1.14` answers
  `same_work` and a five-way edition relation for every candidate, accepting at .9 and
  rejecting at .1; `fuzzy`, the text score alone, which accepts nothing on its own and
  sends its matches to review; and `hybrid`, which drops low text scores before the
  judge. The edition policies `any_edition`, `same_edition` and `any_language` decide
  which relations pass without review, a preference order (relation, banded probability,
  IIIF, provider order) picks the copy, and the next acceptable candidate is downloaded
  when the preferred one yields no file. A judge outage defers works with `retry_after`,
  and `inspect` and `verify --pages` ask the page model `openai/gpt-6-luna-decisions`
  about the title page and imprint year over the first pages. Each output root holds
  `chronodownloader.sqlite` (schema 1: runs, works, candidates with their judgments,
  attempts with their completeness, files), whose views `work_status` and
  `work_candidates` are the read contract and from which `index.csv` is rendered after
  each run. Per-work leases, a lease-checked commit of staged downloads, reconciliation
  when a store opens and the release of leases held by dead processes let several runs
  share one root, and `<state_dir>/coordination.sqlite` keeps pacing, download slots,
  circuit breakers and quota across all processes of a machine, the judge endpoint
  included. Metadata files are named by item (`metadata/{stem}_{slug}_{item}.json`);
  work folder, page image and rendering names are unchanged. Logs are redacted (stderr
  at WARNING, the log file at INFO), and `download`, `search` and `fetch` write the
  launcher heartbeat. Verification: in the live round of 23.-24.10.2026 from one
  machine, Internet Archive, MDZ, DDB, Polona, Wellcome, SLUB, e-rara, SBB, Gallica,
  Europeana and BNE completed downloads; the Library of Congress, the British Library,
  Google Books and Anna's Archive met external blocks; HathiTrust returned metadata and
  a clean metadata-only outcome; on 294 evaluation pairs the default judge reached .975
  accuracy with 193 automatic decisions and no error under the production request;
  `--matching fuzzy` ran without a key and accepted nothing; two concurrent processes on
  one root kept the pacing and slot limits and downloaded no page image twice; and four
  agents running `download`, `search`, `inspect`, `fetch`, `verify` and `drop` on one
  root at once, and a fetch killed mid-download and resumed, left no lease held, no item
  recorded twice, no staged leftover and no recorded file missing.
