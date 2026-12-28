# ATF eForms Form 1 automation (suppressors, SBRs, SBSs and AOWs, filed by a trust or an individual)

Fills and submits ATF Form 1s in the eForms portal (https://eforms.atf.gov) for suppressors, and SBRs/SBSs/AOWs made from an existing receiver, made by the user's trust
(stamping the 5320.23 Responsible Person Questionnaire required with each submission) or by the user as an individual. Run `./atf` (menu,
`src/ui.py`); the engine and plain CLI is `src/atf.py`. Python 3.9+ (developed on 3.14), Playwright, PyMuPDF, PyYAML,
rich + questionary. Built interactively 2026-10-08/09. Personal status for a given checkout is in `CLAUDE.local.md`
(gitignored) if present.

## How a user runs it
- **Setup:** Mac/Linux `./install.sh`, Windows `.\install.cmd`. Rules (same in both): `ATF_PYTHON` or `ATF_NO_UV=1` =
  the legacy path (system Python 3.9-3.14, preferring 3.13; a brand-new 3.15 is refused because PyYAML etc. had no
  Windows wheels yet and pip wanted a C++ compiler). Otherwise a WORKING `.venv` (runs, 3.9-3.14, made by anything) is
  KEPT and uv is never fetched (existing users unchanged; the menu updater never runs the installer, only `.venv`'s
  `pip install -r` when requirements.txt changed, and `.uv` is in its PERSONAL/SKIP_PARTS). A broken/out-of-range
  `.venv` is rebuilt. Else a pinned uv (SHA-256 hard-coded in the script; mismatch = stop, no fallback) goes in
  `.uv/bin`, installs a private Python 3.13 in `.uv/python` and makes `.venv` with `--seed` (pip for the updater); any
  other uv/download failure prints one line and falls back to the legacy path. Test hooks: `ATF_NO_UV=1`,
  `ATF_UV_BASE=<url>` (CI's fallback step points it at a dead port). Deleting `.uv` breaks `.venv`: delete both. Then
  packages + Chromium; Linux: test-launches Chromium and, if it can't start, runs `playwright
  install-deps chromium` via apt/sudo, and explains a missing `python3-venv`; launchers `./atf` / `.\atf.cmd`
  (unchanged; Windows: always say `atf.cmd`; PowerShell may try to open the extensionless `atf` shell script as a
  document). CI: job `test` (ATF_PYTHON, legacy path) and `install-uv` (no Python, all three OSes, keep-.venv and
  fallback steps).
  First run = setup wizard (disclaimer, trust, responsible person, CLEO, firearm defaults, files, other responsible
  persons) -> `data/trust.yaml`. Right after the disclaimer (first run only, never from Settings; the user's rule,
  2026-11-29): "Do you own a RareBreed product?" (`ui._rare_breed_check`, default No, needs Enter). Yes = "SHAME" and
  setup stops, nothing saved or deleted, so the next start asks again. (A first version deleted the helper; reverted.)
- **Normal use:** `./atf` -> Add suppressors -> File N queued. The menu stamps the 5320.23s (dated today), asks once
  per batch whether to pause for the SSN, shows one confirmation (= "I affirm" + authorization to Sign & Submit),
  opens the browser, the user logs in, then per row: open a new Form 1 (home page `#FORM53201LinkId`), fill, read back,
  certify, sign, wait for the user's emailed code + PIN, record the application number; after the batch, save each
  form's Form 1 CLEO copy and make the CLEO packet to mail. Pending rows are resolved
  from the menu. Settings (a trust: All settings | Other responsible persons) and Advanced (preview steps, re-date a
  5320.23, re-file, practice run, capture portal pages) are in the menu.
- **5320.23 template:** the user makes ONE signed 5320.23 with https://jakepro716.github.io/atf-5320-generator/
  (Form 1, their details, the CLEO, signature, placeholder serial `TEMPLATE` and caliber `00`); the wizard copies it to
  `forms/5320.23.pdf` and test-stamps it. The wizard asks for the template FIRST and `read_template()` pre-fills
  trust name, DOB, residence/birth state, CLEO (agency, official, title, street/city/state/ZIP) and model from it
  (never the SSN: not read, and SSN-shaped values are dropped). A newly chosen template's values win over saved
  settings; a kept one only fills gaps; the template is copied in only on save. Stamping and reading rely on that
  generator's layout: typed text in Nimbus fonts, positioned relative to readable printed labels (`_near()`; some
  labels are font-garbled), the item-5 CLEO "NAME, TITLE" line found by position right of the agency name. ATF's own fillable PDF was rejected:
  digital-signature field (refilling after signing breaks it), image field for the photo, hybrid XFA form.

## Commands
`./atf` with no arguments opens the menu. `./atf <command> ...` (= `.venv/bin/python src/atf.py <command> ...`) is the
plain CLI, kept for debugging/scripting:

| Command | What it does |
|---|---|
| `fill-5320 [row] [--date MM/DD/YYYY]` | Stamps caliber (4d), serial (4e), signature date and the CLEO official line onto `forms/5320.23.pdf` -> `out/5320.23_<serial>.pdf`, and each other responsible person's template -> `out/5320.23_<serial>.<first-last>.pdf` (no CLEO line). Plus each CLEO copy that's set -> `out/cleo/5320.23_<serial>[.<first-last>].cleo.pdf` (no serial). No row = all unfiled rows. |
| `fill-form1 [row] [--dry] [--auto-affirm] [--skip-ssn] [--submit] [--capture] [--force] [--all] [--count N] [--cleo]` | Runs the portal steps. No row = first unfiled row. `--all`/`--count N` loop over unfiled rows in one browser session. `--force` re-files a filed/pending row. `--dry` prints the steps, no browser. `--cleo` saves each filed form's Form 1 CLEO copy after the batch. The menu's "File" = `--auto-affirm --submit --cleo` (+ `--skip-ssn` unless the user chose to type the SSN). |
| `update [--check] [--yes]` | Updates this folder to the newest GitHub release (`src/update.py`); `--check` only says (exit 2 = newer exists). Menu: home "⬆ Update to version …", Advanced > Check for a new version now. |
| `check-setup` | Checks settings, files, templates, Chromium and the inventory without eForms (menu: Settings > Check my setup); exit 1 if something must be fixed. |
| `serve` | The phone page (src/phone.py) on the home network until Ctrl-C (menu: Inventory > Open on my phone). |
| `inspect` | Dumps controls + visible text + dialog text of the page you're on, to map new/changed steps. |
| `fields <pdf>` | Lists AcroForm fields (only for a fresh fillable PDF; generator output is flattened). |

## Code structure
- `config/mapping.yaml` (tracked, shared, NO personal data): portal steps with `{placeholders}` filled from settings by
  `_row_context()`; placeholders work in selectors too (e.g. `:has-text('{rp_race}')`). Step options: `section`
  (progress marker), `repeat` over a list setting (docs), `optional`,
  `skip_if_disabled`, `tag: ssn`, `label`/`private` on `expect`. `new_form_steps` opens a Form 1 from the home page.
- **`data/suppressors.csv` = the inventory** (single source of truth; `COLS` in atf.py): caliber, serial_number,
  overall_length (per suppressor; empty = settings default, recorded at filing), status ("" queued | pending | filed |
  approved | disapproved; `SKIP` = never (re)filed without --force), application_number (from the filing confirmation),
  filed_date (set at Sign & Submit; `backfill_filed_dates()` from out/submissions.csv), approved_date, eform_id,
  control_number, conditions (from approvals), built ("yes" | ""; `is_built`), design (free text: what it is, e.g.
  "PCC Short"). Builds: `record_builds({serial: design})` / `record_build(serials, design)` (APPROVED rows only, else ValueError and nothing saved; a Form 1 must be
  approved before making), `clear_build`, `serials_in("A101-A110, A115")`; menu
  Inventory > Record builds (`builds_flow`), views Built / Approved, not built (`build_table`). Home "Building one?
  Find the serial to use" (`build_serial_flow`, shown while any approved row isn't built): caliber picked from the
  inventory's calibers (`caliber_key`: case, leading dot ignored) + build length -> `available_for_build` = approved,
  not built, same caliber, recorded length >= build length (a longer approval covers a shorter build; no length = left
  out and named), serial order; the first is "next"; can record it (or another fit) as built. Deliberately NOT
  tracked (the user's call): build date, print file, marked/engraved (markings are printed with the part). The
  design is typed every time, separately for each serial (no pick-from-previous list; one batch is not one design),
  all shown together, saved only on the confirmation. `load_rows()` tolerates older files with fewer columns.
  `apply_approvals(records, import_unknown)` records approvals (fills an empty length AND an empty filed_date from the
  PDF, never overwrites either), optionally adds approved suppressors missing from the inventory, and then re-sorts by `serial_key` (natural
  order); sorting happens ONLY there (never during filing: file_rows holds row indices). out/submissions.csv stays a
  write-only filing log. There is no approved.csv any more. `backfill_from_approval_pdfs()` (menu start, every mode,
  errors ignored): approved rows without a filed_date get item 9 from their PDF saved on THIS computer
  (`_saved_approved_pdf`: out/approved via index.csv or `<serial>.pdf`; the PDF's serial must match; no login).
  **Approval times** are computed, never stored: `wait_days(row)` (approved: filed -> approved; filed/pending: so
  far; else None), `approval_waits(rows)` (median/average/shortest/longest of the last 365 days' approvals, else all;
  rounded half up like the phone page). Shown as the Days column of `inventory_table` and `build_table`, `wait_line`
  under the Inventory views (not on home), Excel "Days to approve" (approved only), phone page "ATF wait" + "median
  wait" in `#sum` (computed in JS from `filed`/`approved`; /api/inventory unchanged).
- **Other NFA items being filed** (SBR/SBS/AOW from an existing receiver): queued in `data/suppressors.csv` too, so
  filing/pending/resolve/CLEO work unchanged. `NFA_QUEUE_COLS` (type, mfr_code, mfr_name, mfr_address, mfr_country,
  model, barrel_length, unit, description, photo, documents) are written only when such a row exists (`save_rows` keeps a
  suppressor-only file's old header). `is_nfa_row` (type set and not SILENCER). The user types only what's MARKED on the receiver (name, city/state
  in `mfr_address`, model, serial); no ATF code: `pick_manufacturer` (mapping action -> `_pick_manufacturer`) uses
  the row's code if it has one (FMI for suppressors), else eForms' own name search (PrimeNG autocomplete
  `p-autocomplete#manufacturerName input`, real keystrokes, matches any part of a name; list
  `.ui-autocomplete-panel li.ui-autocomplete-list-item`; nothing listed = no match; `_mfr_queries`: first search = the
  name without punctuation and company suffix (INC, LLC...), then a word shorter: "SIG SAUER INC." listed nothing
  live 2026-11-25 and cost an 8 s wait before "SIG SAUER"): an exact match (case and
  punctuation ignored) is picked, else the list is shown in the terminal (`ask`: number, another spelling, q);
  exact-text click (PALMETTO STATE ARMORY vs ... LLC); Verify; code read from `#manufacturerCodeFromName` and saved
  to the row by `_file_one` (mapped live 2026-11-19 in a clean browser). `nfa_row_problems` (all markings,
  ONE caliber: "MULTI" refused per Form 1 instruction K(3), description <= `DESCRIPTION_MAX` (100; the server still
  accepts 120), optional markings photo exists and <= 3 MB, its documents, `nfa_server_problem()` in server mode) is checked by the menu and by `file_rows` before the browser. `_row_context` adds
  `nfa`, `product_type`, `mfr_code` (FMI for suppressors), `mfr_country`, `unit`, `barrel_length`, the row's model and
  description, and `docs` = its OWN documents + the photo ("PHOTO OF RECEIVER MARKINGS"), never the settings' `docs`
  (issue #19, 2026-12-14: those describe making a suppressor). **Own documents** (per serial, the user's call: each SBR
  is a different thing): column `documents` = JSON [{path, description}] (`row_documents` / `documents_text`), optional;
  `_row_document_problems` (exists, `UPLOAD_TYPES`, 3 MB each, 10 files with the photo, no two alike names:
  the upload waits for the name to be listed). Menu: add_nfa_flow, Edit > Change its documents
  (`_edit_row_documents`); screens show descriptions, not file names, before filing. Server: schema 6 / API 6
  (`NFA_DOCS_API`; `nfa_server_problem(documents=True)`: an API 5 server would drop them, so it's refused by name; an SBR
  without documents still works there); paths stay on the PC that files, like the photo. Not yet filed live. Mapping: `#productType`,
  then (if_set: nfa) tick `#descriptionNotListed` so `#weaponModel`/`#weaponCaliber` are text inputs, `#barrelLength`,
  read-back `#weaponType` = type and `#barrelLength` (assumed id). `stamp_5320` also stamps 4a type, 4b the ORIGINAL
  manufacturer's name + address (two lines over the template's 1-3), 4c model (decided 2026-11-19: 4b matches Form 1
  item 4a). `record_sbrs` drops a filed/pending NFA queue row once its approval is in sbrs.csv. **Server mode**
  (added 2026-11-25 before releasing it, the user's rule: no feature released that doesn't work with the server):
  server schema 5 adds `db.NFA_QUEUE_COLS` to the suppressors table (empty = a suppressor; `db.is_nfa`), API 5
  (`atf.NFA_SERVER_API`; `nfa_server_problem()` = too old / unreachable, then adding, filing and moving an SBR are
  refused naming it; suppressors unaffected). add_queued / edit_queued / import / export / `/api/rows` carry them
  (`_nfa_fields` checks type, unit, barrel inches, description 120); `mark_pending` takes `mfr_code` (an SBR's code
  found on eForms during this filing; fills only an empty one: `_file_one` doesn't save it in server mode, since a
  write there would change the row's version before mark_pending); server `record_sbrs` deletes a filed/pending NFA
  queue row with that serial (history row, after = null). The markings photo stays a PATH on the PC that files
  (the user's choice): another PC gets "markings photo not found" before the browser. Phone page (both): queued
  NFA rows carry type/model/barrel, are counted with the SBRs (`isNfa`), tagged "SBR · ..." in the list, no Built
  switch; server status counts them as "other". Menu: Add > "An SBR, SBS or AOW..." (`add_nfa_flow`). Tests:
  `tests/test_sbr.py`, `tests/test_sbr_server.py` (real server), `server/tests/test_nfa_queue.py`.
- **`data/sbrs.csv` = every approved non-suppressor** (`SBR_COLS`; the file, table and function names date from when
  it held only SBRs): `type` as the PDF and the portal's `#productType` print it (`NFA_TYPES`: SHORT BARRELED RIFLE,
  SHORT BARRELED SHOTGUN, ANY OTHER WEAPON, DESTRUCTIVE DEVICE, MACHINEGUN; live PDFs seen only for SILENCER and the
  rifle, the rest from a portal capture), filled by `record_sbrs()` from Check approvals (`is_other_nfa`: a type was
  read and isn't SILENCER; keyed by eForm ID; no duplicates; a changed type is corrected); never filed or queued by this
  tool. A blank type = `NFA_DEFAULT_TYPE` (the rifle: rows saved before types). Screens use `nfa_counts` ("2 SBRs, 1
  SBS"), `nfa_label` ("SBRs" if one known type, else "Other NFA items"), `nfa_short`; `phone.html` has its own `NFA`.
  Path via `_sbrs_path()` (resolved at call time so tests' sandbox redirects it). Inventory > Show another view, Excel
  sheet. Server: schema 4 adds `sbrs.type`, API 2. `remote.API` must equal the server's to pair; an already paired app
  on an API 1 server records SBRs but `record_sbrs` refuses any other type (`ServerReadOnly`), since that server would
  drop the type and show it as an SBR. API 3: record_approvals may fill an empty filed_date (`_server_fills_filed_dates`
  asks /api/hello; on an older server apply_approvals leaves filed_date out and the backfill sends nothing).
- **Development and tests must never write the real records** (`data/`, `forms/`, `out/submissions.csv`,
  `out/approved/`: production data, the user's only copy). The `sandbox` fixture is autouse (every test runs in a temp
  folder) and asserts the real data/ folder is unchanged after each test (a module-level path once leaked fake rows
  into data/sbrs.csv). New paths under DATA/OUT/FORMS must be looked up at call time or patched in conftest. No ad-hoc
  scripts that import atf/phone/ui: on 2026-10-28 one set only `atf.DATA` (`atf.SUPP` is module-level) and overwrote
  the real inventory. Write a pytest test instead. `.claude/hooks/protect_data.py` (PreToolUse, `.claude/settings.json`)
  enforces this for Claude: it denies Edit/Write of those paths, shell writes/moves/deletes of them, Python outside
  pytest that imports the app, and `./atf` except read-only commands (--version, check-setup, fill-form1 --dry, fields).
  A change the user wants in their records is theirs to make (the menu); Claude says exactly what to change.
- **Applicant type** (`applicant_type: trust | individual` in trust.yaml; missing = trust, so older settings are
  unchanged; `atf.applicant_type()`). Individual (mapped from a live capture 2026-10-11): applicant-type `#Individual`;
  no trust name/title/trust document/5320.23 (the RP popup's `#formFile` and `#citizenType` are locked for individuals:
  `only: trust` / `skip_if_disabled`); the APPLICANT page asks questions `[id='11.A']`..`[id='11.M.1']` (No/Yes) and
  `11.M.2` (only "N/A" once M.1 is No), `[id='13answer']` alien number (locked), `[id='14answer']` = item 13 UPIN (`if_set: upin`; `atf.upin()`:
  "N/A"/none = no UPIN; `#14answer` was invalid CSS and failed live 2026-11-16, a test now refuses `#<digit>`),
  `[id='17.Aanswer']` US/NON-US (US only); the verify page shows the answers again (read back by `expect`). Answers are
  saved in `individual.answers` (`QUESTIONS_11` holds ATF's wording; the wizard shows it); `settings_problems` refuses
  filing unless every answer is No; the menu's confirmation lists them and the user affirms they're true today.
  Mapping step options `only: trust|individual` (checked before placeholders are filled) and `if_set: <ctx key>`.
  The same RP popup carries the individual's photo, EFT, DOB, birthplace, sex, race (responsible_persons[0] settings).
- **Other responsible persons** (trust only; `responsible_persons[1:]`, `atf.other_rps()`): each has title, first/middle/
  last name, suffix (portal "Cadence"), email, dob, sex, race, place_of_birth {country, state}, home_address {street, zip, city,
  state}, eft, photo, and `template` = their own signed 5320.23 copied to `forms/5320.23_<first-last>.pdf` (on save).
  `stamp_5320(row, when, person=p)` -> `out/5320.23_<serial>.<first-last>.pdf` (serial, caliber, date; NOT their CLEO
  line: item 5 is the CLEO where THEY live); `stamp_all()` = you + them (menu, practice, redate, fill-5320).
  Menu Settings (`settings_menu`): a trust picks "All settings" (the wizard, which also ends with this list) or
  "Other responsible persons" (`rps_flow`: just the list, saved via `_save_settings`). `read_person()` prefills them from their template (3a name/address, 3c email; never the SSN). `OTHER_RP_REQUIRED`;
  problems are numbered ("responsible person 2: ...") and screens show titles, never their names (Settings excepted).
  Mapping: `repeat: other_rps` after your popup: `#addResponsiblePerson`, the same popup fields (ids from the 10/11
  capture, where they were locked), ZIP -> `#state` / `select[name='city']`, then read back row `[id='{n-1}Edit']`
  (private expect on the row's text = last name) and `expect count` of `input[id$='Edit']` = 1 + others (a leftover RP
  blocks submitting). `_shown_value` reads a non-form element's text. Live: a practice run (2026-10-22, the user
  added as RP 2 with their own files) went all the way through; not yet filed for real with a different person.
- `data/trust.yaml` (personal): see `examples/trust.example.yaml`. `REQUIRED` + `settings_problems()` in atf.py list
  what must be set; filing refuses to start until it's complete.
- `src/atf.py` engine: `stamp_5320(row, when, out_dir)`, `file_rows(rows, todo, opts)` (prechecks, browser, per-row
  `_start_form` + `_file_one` + `_submit`, logout in `finally`), `_run_steps` (mapping interpreter), `log_submission`.
  All user-facing output goes through `emit(kind, text, **data)` and prompts through `ask(prompt)`; the CLI prints,
  the menu (`src/ui.py` `Progress`) renders them (page ticks from `section`, read-back table from `expect` events, a
  code/PIN panel on `banner`).
- `src/ui.py` menu: home table + `summary()`, `inventory_flow` (serial order, filters behind one "Show another view…"; `open_approved_flow` via
  `atf.approved_pdf_for`, `export_flow` -> `atf.export_inventory()` .xlsx (openpyxl), `edit_queued_flow`: queued rows
  only; filed/approved are locked; an SBR etc. also offers manufacturer, city/state, country, model, barrel length, description and photo (PR #5,
  2026-11-25), checked with `nfa_row_problems`; `edit_queued` drops `mfr_code` when the name changes; "Several at once" =
  `_edit_many_queued`: tick rows, then Remove them (`_remove_many_queued` -> `atf.remove_queued_many`, same rules, stops at
  the first Unreachable) or caliber / overall_length typed once, -> `atf.edit_queued_many` (this PC: one save,
  all or nothing; server: one edit_queued op per row, returns {serial: problem} for those that failed)), `file_flow`, `add_flow` (how many -> first serial, caliber, length; `serial_run`
  counts up the last digit group; any clash = nothing added), `resolve_flow`, `approvals_flow`, `settings_flow`
  (wizard), `advanced_flow`. `open_file()` uses open / os.startfile / xdg-open. `settings_menu`: All settings, Other
  responsible persons (trust), Check my setup (`check_setup_flow`).
- **Phone page** (`src/phone.py` + `src/phone.html`; menu `phone_flow` until Enter, CLI `serve` until Ctrl-C): stdlib
  `ThreadingHTTPServer` on 0.0.0.0:8765 (else any free port), `lan_address()` for the link, QR via `segno`
  (requirements; `qr_text` returns None without it). Every request needs `?k=<secrets.token_urlsafe(16)>` made per
  run (403 otherwise); `log_message` is silenced (it would print the key). GET `/` (the page, strict CSP, loads
  nothing external), `/api/inventory` (suppressors + SBRs; application/eForm as last 4), `/pdf/<serial>`
  (`approved_pdf_for`); POST `/api/build` {serial, built, design} -> `record_builds` / `clear_build`, approved rows
  only (400 otherwise; 409 if saving fails, e.g. Excel lock). The user chose: no locations, no "seen"/audit system;
  search defaults to the number pad (digits match a serial's digit group by value or ending: `83` -> A083), ABC
  switches to letters. One screen at a time under 760 px (hash = selected serial, so back works), side by side above.
  Turning Built off asks on the page (Keep it / Clear), not with `confirm()`: on the user's iPhone (2026-10-28) the
  switch couldn't be turned off with the pop-up.
- **Inventory server** (`server/`, on main since v1.1.0; design doc "Inventory server design" on claude.ai, 5 phases;
  phase 1 = read-only server with made-up data). Optional, never imported by the app; FastAPI + uvicorn + cryptography
  (`server/requirements.txt`; dev: `server/.venv`, `requirements-dev.txt`). `atf_server/db.py`: SQLite (WAL, schema =
  PRAGMA user_version, `MIGRATIONS`, backup before migrating, newer schema refused), tables suppressors (app CSV
  columns; status queued/pending/filed/approved/disapproved/skip, "" in CSV = queued; ISO dates inside, MM/DD/YYYY
  out; built only while approved; version bumped by trigger), sbrs, approval_pdfs (files `<data>/approved/<sha256>.pdf`),
  history (append-only by trigger), devices (key hashes), meta (server_id, pair_code). Writes are named operations
  in one transaction with a history row: `import_inventory` (empty server only, all or nothing) and, since phase 3,
  `operate(conn, name, body, device)` with `OPERATIONS` set_built {items: [{serial, design, version}]} (approved
  only, all or nothing), clear_built, add_queued {rows}, edit_queued {serial, changes, version} (queued only;
  serial_number/caliber/overall_length), remove_queued. `version` given and stale = `Conflict` (409 + the rows as they
  are now); `request_id` seen before = the stored answer (table `requests`, schema 2). **Builds leave no record of
  when** (the user's rule, 2026-10-28: "it could be self incriminating"): anything with a DATE leaves builds out
  (schema 7, 2026-12-27: `_log` drops built/design/version, `requests` keep serials only, every backup goes through
  `copy_to` -> `_scrub`; the current builds are in one undated `backups/builds.csv` with a fixed file time, which
  `restore` puts back: a builds.csv beside the backup first, else the same server's current ones, else the list inside a
  page download; the page's `/api/backup?builds=1` includes one, the app's plain `/api/backup` doesn't: the user's
  choice). `PRIVATE_OPS` (set_built, clear_built)
  write no history row, don't touch updated_at/updated_by, keep no request row, and the API doesn't log them
  (`PRIVATE_PATHS`); schema 3 deleted earlier ones and VACUUMed; `secure_delete` is on. Never add a build date,
  build log or build audit anywhere. `last_change` = a time-free counter in meta (`changes`, bumped by every
  operation and import; what `/api/events` watches, 1 s, so CLI writes show too). And
  pairing (6-digit code, 5 min, one use, 5 wrong tries kill it). `app.py`: the page is `src/phone.html` (copied into
  the image), auth = `Authorization: Bearer` (the app) or the HttpOnly cookie a browser gets when pairing; POSTs
  must be JSON (CSRF); `/api/inventory` = the PC page's shape + `version` + `can_build: true` + `server`; `POST /api/ops/<name>`;
  `/api/events` (server-sent events: `change` when the history grows; the page reloads, but not over a design being
  typed or a Keep/Clear question); `/api/rows` = full CSV
  shape. The page, when `data.server` is set: pairing screen on 401, history per serial, Devices (`#:devices`: add a
  device = code, remove = tap twice), Export CSV. **No tailnet is ever required** (the user's rule, 2026-10-28):
  everything, the phone page included, works at the home-network address; Tailscale (`tailscale serve`) is an
  optional second address. `tls.py`: the server's own CA (`tls/ca.pem`, key 0600, 20 years, critical name
  constraints = private IP ranges + .local/.lan/.home.arpa/.internal/localhost, so a stolen key can't vouch for real
  sites) signs its server certificate (800 days, Apple's 825 limit; SAN = this machine's private addresses +
  host.local/.lan/.home.arpa + ATF_NAMES; re-issued at start when an address is new, it's due, or it wasn't signed
  by this CA, e.g. phase 1's self-signed one; the CA stays). `/ca.crt` (no auth) + the page's "Trust this server"
  (`trustHelp`, only on the server's own HTTPS, not *.ts.net): a phone installs the CA once, then no warnings.
  CLI `python -m atf_server serve|pair-code|devices|revoke|fingerprint|import <app folder>|demo|backup`. Deploy:
  `server/Dockerfile` (repo-root context), `compose.yaml` + `DOCKER.md` (Docker users must set `ATF_NAMES` = the host's
  home-network address: inside a container the server only sees its own; the log's "HTTPS for:" = `tls.covered`),
  `atf-inventory.service` + `LXC.md` (Proxmox), `server/README.md` (what/why, for users). Tests: `server/tests`
  (`server/.venv/bin/python -m pytest -q tests` from server/; root `pytest.ini` keeps the app's run to tests/); CI
  job `server` also builds and starts the image.
  **Phase 2 (the app reads from the server):** `src/remote.py` (stdlib only): `normalize` (bare address -> port
  8765, *.ts.net -> 443), `probe` (unverified connect: /api/hello + /ca.crt; fingerprint = the CA's; checks the
  served certificate really is signed by it; an older server without /ca.crt = its certificate's fingerprint), `pair`, `Server` (addresses in
  order, first that answers is kept in `Server.working` for the run; with `ca` only certificates that CA signed
  pass (hostname not checked: addresses change), else the pinned fingerprint; failing that, one that verifies
  normally (a tailnet name); a different server_id at an address = skipped; `Unreachable` falls through to the next
  address, other refusals don't). `data/server.yaml` (server id, addresses, fingerprint, ca, key, device_id; chmod 600)
  = server mode: `load_rows`/`load_sbrs` read `/api/rows` (reused 2 s), cached to `data/server_cache.json`, shown
  with `SERVER_STATE` online/offline (offline = last data seen, read-only; nothing seen = `remote.ServerError`,
  the menu offers Try again / Settings); `save_rows`/`save_sbrs` raise `ServerReadOnly` (so do record_builds etc.);
  `approved_pdf_for` fetches into `out/server-pdfs/`; backfill is skipped; Check my setup has an "Inventory server"
  line instead of the local inventory check. **Phase 3:** `record_builds`, `clear_build` and the new `add_queued`,
  `edit_queued`, `remove_queued` (local: load/save as before; the menu's add/edit flows use them) call `_server_op`
  (fresh request_id; version from `_seen_version` = the last read, or the row's own `version`). Menu in server mode:
  everything except File, Resolve a pending row, Check approvals, Advanced and Open on my phone (filing and
  approvals = phase 5; `save_rows` still raises `ServerReadOnly` for them). **Phase 4 (moving):**
  `atf.move_to_server(try_only)`: `local_for_move()` (the CSVs + out/approved PDFs, read directly whatever the mode)
  -> `POST /api/import` (empty server only; PDFs base64) -> read back `/api/rows` + `/api/pdfs`, `_differences`
  field by field (`_norm`: status/built lower, dates padded; SBRs keyed by serial + eForm ID) and PDF checksums ->
  any difference or try_only = `POST /api/import/undo` (server: allowed only while `meta import_mark` = the newest
  change; empties the server again) -> else the CSVs are renamed `.moved-to-server-<date>.csv` (`_move_aside`, never
  deleted). `copy_from_server()`: writes the CSVs (a non-empty one renamed `.replaced-by-server-<date>.csv` first),
  fetches PDFs it doesn't have by checksum (`GET /api/pdfs/<sha>`) into out/approved + index, compares. Menu:
  Settings > Where your inventory lives offers Move (when the server is empty), and on switching back Copy first /
  Keep. **Phase 5 (filing + approvals):** server ops mark_pending (queued only; `force` = deliberate re-file),
  mark_filed (pending/filed; "UNKNOWN" = filed without a number), unmark_pending, record_approvals ({updates:
  [{serial, fields}] approval fields only, a length or filed_date only fills an empty one, an update left with nothing
  to change is skipped (no history row); added: [rows]}), record_sbrs (upsert
  by eForm ID, fills in); `POST /api/approval-pdfs` (uploaded first via /api/import/pdf). App: `_submit` calls
  `_set_pending` (server: `mark_pending` with the row's version; ANY failure = "NOT submitting", Sign & Submit not
  clicked); after the confirmation `log_submission` (out/submissions.csv) then `_set_filed`: server mode writes
  `data/outbox.jsonl` (fsync) FIRST, then sends; `outbox_replay()` runs before every server call/read and removes an
  entry only when the server confirms (request_id = harmless repeat); a waiting entry stops the batch before the next
  row and blocks new filing (`_server_precheck`, before the browser opens: server reachable, outbox empty, every row
  still queued there at the same version). `resolve_pending(serial, number)`. `apply_approvals`/`record_sbrs` send
  their changes as ops in server mode; `send_approval_pdfs(records)` uploads PDFs the server lacks. The menu offers
  everything in server mode except Open on my phone; the home screen shows waiting filing results. Tests:
  `tests/test_server_filing.py` (fake portal + REAL server: pending refused = not submitted, result kept and
  replayed, another device's change, unreachable, resolve, approvals); the `server` fixture lives in conftest. Server console: `reset` (type RESET; backup first; devices/certs stay) and `restore <file>`. Tests:
  `tests/test_move.py` runs the REAL server from server/.venv in a temp folder (skipped without it) for the round
  trip; `server/tests/test_move.py`. The test sandbox uses its own MonkeyPatch (a test's `monkeypatch.undo()` once
  pointed atf at the real data/); use `monkeypatch.context()` in tests.
  Settings > Where your inventory lives (`server_flow`): connect (address, compare fingerprint with the server
  page's Devices, optional tailnet name, name "PC", pairing code) / Test the connection / Use this computer's
  inventory again (revokes this device, `forget_server`). The local CSVs are never touched. Tests:
  `tests/test_server_mode.py` (fake HTTPS server, `tests/fixtures/test_server_*.pem` test-only cert) and
  `server/tests/test_app_client.py` (remote.py against the real server).
  **Server status, backup file, update (added 2026-11-09):** the server's `__version__` (server/atf_server/
  __init__.py) = the helper's, bumped together (a test in tests/test_move.py fails otherwise; it said 0.1.0 until
  then). `status.py`: `GET /api/status` (version, `update` = newer release from `<data>/update_check.json`, counts,
  backups, certificate expiry, storage, `missing_pdfs`, and `problems`: lines worded once for the page and the app;
  nothing about builds or when anything was done) and `GET /api/backup` = one ZIP (inventory.db via online backup +
  approved/<sha>.pdf + README; built in `<data>/outgoing`, deleted once sent; no certificates/keys);
  `restore <file>` takes that ZIP too (`restore_backup`: every PDF checked against its checksum before anything is
  written). Page: `#:server` (`STATUS`, `renderServer`, footer "Server"). App: `remote.Server.status()` (None on
  404 = older server) / `.backup()`, `atf.server_status()`, `atf.save_server_backup()` -> `out/server-backups/`
  (newest 5; menu: Where your inventory lives > Save a backup of the server on this computer), Check my setup adds
  the server's problems + an "Inventory server version" line. `server/atf_server/update.py`: the running server asks
  GitHub's latest release at most daily (`_housekeeping`, off with ATF_UPDATE_CHECK=0); `atf-server update
  [--check] [--yes]` (plain install = git checkout; the launcher runs it as the folder's owner, root, NOT via
  runuser): refuses local changes/other branch/not a fast-forward, backs up the database AS THE DATA FOLDER'S OWNER
  (`_backup`: a database opened by root could leave files the atf user can't open), pip install of the tag's
  server/requirements.txt BEFORE the merge, `git merge --ff-only <tag>`, `systemctl restart atf-inventory` if that
  unit is active. Docker (no .git in the image) = told how to rebuild. **No update button on the page** (decided
  2026-11-09: the service can't write its own code, ProtectSystem=strict; a paired phone mustn't either).
  Tests: `server/tests/test_status.py`. Live 2026-11-25: the real container updated itself 1.5.0 -> 1.6.3 with
  `atf-server update --yes` (backup, fetch, pip, merge, restart; same server id and CA).
- **Updates** (`src/update.py`, stdlib; added 2026-11-08): `check()` = GitHub `releases/latest` of SK360/eforms-form1
  (drafts/pre-releases never count), at most every 20 h, answer in `out/update_check.json`; `menu()` starts it in a
  thread (`check_in_background`, only when due; joined up to 2 s before the first home screen), so `home()` only reads the file (`available()`: newer than `__version__`) and shows
  a line + the menu item "⬆ Update to version …" (`ui.update_flow`: release notes, `blockers()` = a pending row or a
  server outbox entry, confirm with `auto_enter=False`, `apply()`, then `restart()` = os.execv on POSIX; Windows
  returns "quit" and the user starts atf.cmd again). Off = `update_check: false` (Settings > New versions,
  `update_setting_flow`); Advanced > Check for a new version now forces it. `apply()`: `.git` present = `git fetch
  REPO_URL tag` + `merge --ff-only <tag>` (refused: tracked changes, a branch other than main/detached, local
  commits); else the tag's source ZIP (github.com -> codeload.github.com only, 60 MB cap, `_read_zip` refuses
  absolute/`..` paths, skips links and `PERSONAL` (data, out, forms, .browser-profile, .venv, .git, .update-backup,
  CLAUDE.local.md) and checks `__version__` in src/atf.py) -> only differing files written (tmp + os.replace), old ones
  to `.update-backup/<old version>/`, any failure restores all. Files a release deleted stay (ZIP). requirements.txt
  changed = pip install -r (the NEW list, from a temp file) + playwright install chromium BEFORE any program file
  changes (`_git_prepare`/`_zip_download`, `_install_packages`, then `_git_merge`/`_zip_write`): a failed install
  leaves the folder on the old version (it used to say "Not updated" of new code on old packages); a different `API =` in src/remote.py in server mode = told
  to update the server. `atf.cmd` ends its python line with `& exit /b` so cmd never reads on into a file an update
  replaced while it ran. Tests: `tests/test_update.py`; the sandbox fixture sets `update.APP` = tmp/app and makes
  `update._get` raise (never GitHub, never the real folder). Live 2026-11-08: a git checkout at the updater commit (still 1.2.4) updated itself to the real v1.3.0 release
  from the menu on macOS, and the real v1.3.0 ZIP set back to 1.2.4 updated itself with `./atf update` (only
  differing files replaced and backed up; records untouched). Not yet live: Windows.
- **After eForms' confirmation** (`_record_filed`, 2026-12-27): the number is shown first, then the log and the inventory
  are each written with `_keep_trying` (~8 s for a locked file), neither stopping the other. `_submit`'s `state` dict
  ("clicked", "number", "unsaved") is what `_file_one` reports from, never the row's status in memory; "unsaved" stops the
  batch. Server mode: a retry file that can't be written = `mark_filed` sent directly. Tests: `tests/test_recording.py`.
- **No builds in dated backups** (2026-12-27): `_records` gives the records ZIPs an inventory without the built/design
  columns (`_without_builds`; and no `suppressors.<moved...>.csv`), signed by content, so a build makes no ZIP. The current
  builds are in `out/backups/builds.csv` (undated, fixed file time); `load_rows()` fills them in when the inventory has no
  "built" column (`_with_builds`: a ZIP was put back). Not covered: the Excel export (the user makes it).
- **Backups** (added 2026-11-17 for 1.5.0; `run_backups(force, now)` in atf.py, never raises; called by the menu
  before EVERY home screen: cheap, compares sizes/mtimes via `_signature`). Two kinds: (1) records ZIP
  `out/backups/records-<date>.zip` = the CSV/YAML/JSON(L) files only (KB), written only when their signature changed
  (state in `out/backups/state.json`), today's rewritten, newest `BACKUP_KEEP_DAYS` (60) kept; (2) with
  `backup_folder` in trust.yaml (Settings > Backups, `backup_flow`; refuses a folder inside ROOT): `_mirror` copies
  `_backup_sources` (data/ minus server.yaml + server_cache.json, forms/, out/submissions.csv, out/approved/,
  out/cleo/ minus "CLEO packet *" PDFs, and settings files outside data/forms as `elsewhere/<label>-<name>`, labels
  name no one) into `<folder>/eForms Form 1 backup/files/` (tmp + replace, mtime kept, 2 s slack for FAT, NEVER
  deletes), plus the same records ZIPs in `records/` and a README on restoring. Why not whole ZIPs: approval PDFs +
  CLEO copies are ~270 MB for the user and never change. `backup_stale_days` (folder set, not reached for 7+ days,
  counted from `note_backup_folder_set`) = a yellow line under home. Check my setup "Backups" line (no folder =
  ok, saying it's optional: users must not be bugged to set one up; only a CHOSEN folder that's missing warns). CLI `backup`. Screens show the folder's name only (`_folder_name`). Tests: `tests/test_backup.py`.
- **Check my setup** (`atf.check_setup()` -> [(ok|warn|fail, label, detail, path)]; CLI `check-setup`, exit 1 on a
  fail): Python version, Chromium (`_chromium_path`; on Linux also `_chromium_start_problem`, a headless launch, for
  missing system libraries), helper folder in a cloud folder (`CLOUD_FOLDERS`), missing
  settings (settings_problems minus the file lines), each file via `_check_file` (exists, `_online_only`: Windows
  OFFLINE/RECALL attributes, macOS SF_DATALESS, not read then; not empty; readable; `FILE_KINDS` header: EFT starts
  `1.001:` or `1.01:` (older numbering: a user's file eForms took as valid, 2026-12) or `<` (XML), after an optional
  BOM/whitespace, JPG/PNG, PDF = warn only), each 5320.23 template test-stamped (`template_problems`, also used by the
  wizard), inventory not locked by Excel (`r+b` open) and pending rows. Labels name no one ("Responsible person 2:
  photo") and the menu shows no paths; the CLI prints them.
- **Check approvals** (`fetch_approved` -> `read_approved` -> `approval_report`; CLI `check-approved`), READ-ONLY:
  home page search `#form-type-search` = "ATF Form 1 (5320.1)", `#form-status-search` = APPROVED, `#queryBtn`; results
  rows (`tr` with a "View Form" button; cells: eForm ID, Permit/Control #, ICN, Created By, Created, Submitted,
  Finalized), 10 per page, "Total Rows: N", page links by number. Per new row: View Form -> form page `#viewFormBtn`
  ("View PDF": the portal builds a Blob and opens it in a new tab; `_HOOK_JS` wraps URL.createObjectURL to keep the
  Blob, `_READ_BLOB_JS` reads it) -> saved as `out/approved/<serial>.pdf` (`_file_by_serial`; `<serial>_2.pdf` for a
  repeated serial, `eForm-<id>.pdf` if unreadable) with `out/approved/index.csv` mapping eForm ID -> file (the results
  list shows only eForm IDs, so that is how later runs skip forms already saved) -> `#goHomeBtn` -> search again.
  Older `<eForm ID>.pdf` files are renamed by `_migrate_approved_names`. `read_approved_pdf()` reads item 4 (type, serial, caliber, model, barrel/overall length) and
  ATF's decision block (Approved checkbox = ZapfDingbats glyph left of the "Approved" label ON the "Disapproved" line:
  older approvals also carry a banner "APPROVED WITH CONDITIONS - SEE CONDITIONS ON THE LAST PAGE OF PDF" that a plain
  search finds first; conditions = last-page text above its "Approval Conditions" heading; approval date under the
  "Date" label below the decision line; `filed_date` = item 9, the applicant's signature date under the "Date" label
  that has a "9." just left of it (~10 pt below; checked on every saved real approval 2026-11-05: always found, and
  equal to the filing log's date for every one this tool filed; page 2 repeats a signature date but isn't used))
  by position relative to labels, ignoring the label font. Report = SUPPRESSORS (type contains SILENCER) matched to
  suppressors.csv by serial; other types go to `record_sbrs`, and `skipped` counts only forms with an unreadable type. eForm IDs (6-8 digits; older forms 6) and control numbers (11) do NOT
  equal the 9-digit application numbers recorded at filing, hence matching by serial. Report only; nothing imported.
  Results-table rows are found from each VISIBLE "View Form" button (the page has hidden duplicates whose innerText
  still reads "View Form"), climbing to the smallest ancestor with one such button that is a `tr`, holds the row's
  `eformId-link` or a 7+ digit number; buttons are tagged data-atf-row so the click hits that row. The eForm ID = that
  link's text, ANY length (1.6.3: a user's older forms have 6-digit IDs; only 7-8 were read, so 1 of his 7 approvals
  showed as "7 page(s)" + "couldn't get to results page 2" and his disapproved one "no result rows could be read");
  without a link a 7-8 digit number, never shorter (a serial like TD261122 in the ICN column has 6 digits in a row).
  Pages = total / `RESULTS_PER_PAGE` (10; page 1's rows only when more: `_page_count`). A page where eForms lists
  more than were read = a problem line + `out/results_rows_*.txt` (`_save_row_shapes`: per row the ID length, digit
  group lengths, button labels, NO values; users can send it) and `_fetch_status` returns False (in-process deletes
  nothing). `settle()` reads until 10 rows or unchanged for 0.5 s (a precaution for a table drawn row by row; not
  seen live). The `dashboard` test fixture sets RESULTS_PER_PAGE = its `per`; `draw=ms` draws rows one at a time.
  **Older approval PDFs** (same user, 1.6.3; layout: "e. Of Barrel:", "f. Overall:", "g. Serial Number (See
  instruction 2i.)", "Size (Specify)"): the type window read only the printed hint "(SPECIFY)", so 6 suppressors were
  "6 (SPECIFY)" other NFA items in data/sbrs.csv and never offered for the inventory. Now `value()` ignores spans
  wholly in brackets, and a type that isn't a known one (`_known_type`: SILENCER + NFA_TYPES, `_loose` letters only)
  falls back to the page-1 span that is exactly a type name in capitals (printed text is mixed case). `is_other_nfa`
  refuses a bracketed type (an unknown real type is still kept as printed). `drop_misread_nfa(records)` (menu + CLI,
  local only: the server has no remove) takes sbrs rows whose eForm ID now reads as SILENCER off that list; the saved
  PDFs are re-read, never downloaded again. That layout is ATF Form 1 "Revised September 2007" (the user sent a
  scan of the blank form + a clip of item 4): caliber = `c. Caliber,` (value ~58 pt below, under "(Specify)", dx
  -10..45 so the serial column isn't caught), `e. Of Barrel:` / `f. Overall:` (5..25 pt below), item 9 is one label
  "9. Date" (date window dx from -12), and ATF ticks its boxes with a bold "X" (`ticked()` takes an X up to 30 pt
  left of the label, or the newer ZapfDingbats check; his first run said "Approved box not ticked" for all six). `older_approval_pdf()` in tests/test_approvals.py rebuilds it (positions from
  the scan, pt = px / 1.9). Live 2026-11-22: his six were read (caliber, length, X tick) and added, on his PC. Windows "Access is denied" (WinError 5) renaming a downloaded PDF: `_replace`
  retries ~10 s and names the file; `read_approved_pdf`, `_keep_first_page`, `save_form1_cleo` open PDFs from bytes
  (no open handle).
  The home page shows "Total Rows: 0" before any search: wait for rows.
  Overall length is compared with the row's recorded length (else the settings default) only for suppressors in your
  records (older builds differ). Older control numbers are 10 digits (newer 11); also read from the PDF's last page.
  Approvals from Oct 2026 on print the date as "October 15, 2026" ~4.5 pt below the "Date" label (older: 08/15/2026,
  ~10 pt); `_mmddyyyy` stores MM/DD/YYYY. Their PDFs have dangling refs: MuPDF warnings ("cannot find object in xref")
  are switched off in `read_approved_pdf`, harmless. Paginator (from a capture): icon-only first/prev anchors, page
  numbers, icon-only next/last, a "10" rows box; live 2026-10-19 with 7 pages the "6" link never showed (only some
  numbers shown). Each results row's eForm ID is ALSO a numeric link (`<span><a id="eformId-link"> 1234567 </a>`):
  page numbers = 1-3 digit links. `_PAGER_JS` tags the shown numbers and the empty anchor right after them (next); `_approved_results`
  clicks the target, else the highest shown number below it, else next (tests: block/sliding windows, current page
  marked or not); unreachable = error + `out/paginator_*.html`. Never click Search while results show (the old
  table reads as the new results, then the search resets to page 1): page n is reached from page n-1
  (`search=False`), Search only after Go Home; a failed page is retried once from a reloaded home page; if it still
  fails, paging stops with a problem line (✖) and the report covers every PDF already saved (index.csv).
  **Disapproved/returned** (added 2026-11-19, after a user's Form 1s were disapproved for an RPQ address and they
  couldn't re-file: nothing ever set `disapproved` and Re-file listed only `filed`): `fetch_approved(others)` (menu and
  CLI pass a list) runs `_fetch_status` for each `NOT_APPROVED` status (DISAPPROVED, RETURNED WITHOUT ACTION, RETURNED
  FOR CORRECTION; eForms' `#form-status-search` options from the captures) after APPROVED, only while a row is
  filed/pending (`_anything_waiting`), each from a reloaded home page, `wait=NOT_APPROVED_WAIT` (15 s: an empty
  search can't be told from a slow one); PDFs into `out/not-approved/<status-slug>/` (own index.csv); result rows
  get "status"; a failed status search is one problem line, the approvals are kept. `not_approved_report(records,
  rows)`: a form counts only for a filed/pending row whose filed_date <= the form's item 9 (else the results'
  submitted date) = its CURRENT filing (eForms keeps listing the old form after a re-file); no dates = "unsure";
  RETURNED FOR CORRECTION = reported only. `record_disapprovals(serials)` -> status disapproved (server:
  `record_approvals` with status disapproved; mark_pending `force` already allowed disapproved). Menu: table + home
  line "N Form 1s disapproved", Advanced > Re-file lists disapproved rows first ("File it again?", reminder to fix
  the cause: the re-file uses the settings/template as they are now). Not yet seen live: a real disapproved form's
  View PDF (assumed to have item 4 like an approved one).
  **In process / filed by hand** (added 2026-11-20, after a user reported that Form 1s they filed by hand outside the tool
  showed up only once approved; before this, Check approvals never searched SUBMITTED, and a hand-filed serial added
  via Add suppressors was QUEUED, so File would have submitted it a second time): `fetch_approved(others, in_process)` (menu
  and CLI pass a list) runs `_fetch_in_process` after APPROVED, ALWAYS (not only while something is waiting; wait 30 s
  if a row is filed/pending, else NOT_APPROVED_WAIT): `_fetch_status(SUBMITTED, skip=_tracked_eform_ids(),
  first_page=True)` saves page 1 only (`_keep_first_page`) to `out/in-process/<serial>.pdf` + index.csv. Skipped (never
  opened): eForm IDs already in suppressors.csv and form1_index.csv eForms whose serial is filed/pending/approved here.
  Once every results page was read, files of forms no longer listed are deleted. `in_process_report(records, rows)`:
  unknown (not in records), queued (status "" or disapproved here = would be filed twice), pending (hint: Resolve as
  filed; never changed automatically), duplicates (serial on 2+ in-process forms; left out of the rest), other NFA
  types: matched by serial against NFA queue rows only (`is_nfa_row`; an SBR never matches a suppressor with the same
  serial) into queued/pending the same way (PR #5, 2026-11-24: a tester's hand-submitted SBR stayed pending); one not
  in the queue stays in "other" (recorded once approved, record_sbrs). `record_in_process(recs)` -> status filed, filed_date = item 9 else the results'
  submitted date, eform_id, no application number, caliber/length only fill gaps; new rows re-sorted. Server: op
  `record_in_process` (API 4; app checks /api/hello api >= 4, else ServerReadOnly "too old"; queued/disapproved only,
  all or nothing, `_loose_inches`). Menu `_in_process_lines` (asks before recording; declining warns that queued ones
  would be filed again); CLI records them only with `--import-unknown`. Live 2026-11-21 (a user's first run, 84 in process: imported fine); it printed one "MuPDF error: cannot find object in xref" line per object while trimming (`_keep_first_page` ran before anything switched MuPDF's messages off; 1.6.1: switched off there, page 1 copied with insert_pdf since select() is undone by MuPDF's repair, whole PDF kept if trimming fails).
- **CLEO notification copies** (added 2026-11-06; optional; files in `out/cleo/`, path via `_cleo_dir()`). The CLEO
  gets the Form 1 and each RP's 5320.23, and **neither shows the serial** (ATF leaves it off the CLEO's copies; so must
  everything made for the CLEO, the packet's cover included). 5320.23: the generator's CLEO copy = ATF's CLEO-copy
  pages (same labels/values at the same places, minus SSN/UPIN, photo box, item 4e label+value, page-2
  instructions; footer "CLEO Copy"; compared with a real pair). `cleo_template(person)` = `forms/5320.23.cleo.pdf` /
  `forms/5320.23_<tag>.cleo.pdf` (file present = on; no settings key), `copy_kind(path)` (footer), `stamp_5320(...,
  cleo=True)` (4d, date, your CLEO line; no 4e), `_check_5320(cleo=True)` (caliber there, serial absent),
  `stamp_cleo_all(row, when)` (never raises; refuses a non-CLEO copy), `template_problems(person, cleo)` (also refuses
  a CLEO copy as the ATF template). Menu Settings > CLEO copies of the 5320.23 (`cleo_flow`, trusts; outside the
  wizard so its positional test scripts stay valid). Form 1: a SUBMITTED form's View PDF (live capture 2026-11-06) is
  ATF copy (pp 1-3) + instructions (4-7) + "CLEO Copy" (8-10, no serial); an approved form's PDF is only the 3-page
  registrant copy, so it's fetched while in process. `_fetch_form1_cleo(page, ctx, {serial: filed date})` (search
  `SUBMITTED` = "SUBMITTED/IN PROCESS" via `_approved_results(status=)`; rows have View Form + **Withdraw Form**;
  opens only unopened rows submitted on a wanted date; serial from the ATF copy via `read_approved_pdf`;
  `save_form1_cleo` keeps the CLEO pages as `Form1_<serial>.cleo.pdf`, the full PDF is deleted;
  `out/cleo/form1_index.csv` eForm ID -> serial) runs at the end of `file_rows` with `args.cleo` (menu: always), same
  session, a failure is a warning; `fetch_cleo_form1s` logs in for it (Advanced > Make CLEO packets,
  `cleo_packets_flow`, which re-stamps 5320.23 CLEO copies with each row's filed_date). `cleo_packets(serials)` ->
  `CLEO packet <date> <time>[.<tag>].pdf`: cover (`_cleo_cover`: address at a #10 window, count, filed date, no
  serials; others' CLEO address read from their CLEO copy) + per serial Form 1 copy (yours only) + 5320.23 copy;
  missing pieces listed; `out/cleo/packets.csv` (serial -> packet) records what each packet included, `cleo_unpacked()`
  = filed/pending rows in none (Make CLEO packets pre-ticks them). Menu `_show_packets` after filing, unless
  `cleo_packet_after_batch: false` in trust.yaml (`cleo_packet_after_batch()`, Settings > CLEO packet after each
  batch, `cleo_packet_flow`; trusts and individuals): then only a reminder; the Form 1 copies are fetched either way. Tests: `tests/test_cleo.py`,
  `tests/fixtures/fake_5320_cleo.pdf` (`make_fake_5320.py --cleo` derives it from the fake ATF copy); the `portal`
  fixture stubs `_fetch_form1_cleo` (no search page there; `state["cleo_fetches"]`).
- questionary gotcha: `Choice(title, None)` returns the TITLE as the value; menu items use explicit string values.
  Tick lists (`checkbox`) have no room for a Back line: use `ui._checkbox` (Esc = None, like Ctrl-C; issue #9). File
  first asks "File which?" (All N / Let me choose which ones… / Back); test scripts answer it with "all".
- Keep code Python 3.9-compatible (stock macOS python3): no `X | Y` types, no backslashes inside f-string expressions.
- **Screenshot-safe menu (users share screenshots):** no trust name anywhere in `ui.py`; application numbers shown as
  last 4 digits (`short()`); `expect` steps with `private: true` (the trust name) show only matches/differs.
  Full values stay in the CSVs and the plain CLI output. Keep it that way when adding screens.
- **Tests:** `tests/` (pytest), all on FAKE data: sandboxed folders, `tests/fixtures/fake_5320.pdf` (ATF's blank form
  + made-up answers in the generator's font/positions, incl. a fake SSN that must never be read; rebuild with
  `tests/fixtures/make_fake_5320.py`), a fake portal page in headless Chromium, scripted questionary answers.
  Run `.venv/bin/python -m pytest -q -n auto` (pip install pytest pytest-xdist; -n auto = in parallel). The fake
  dashboard (`tests/test_approvals.py`) runs at 10x speed except with `draw`. CI: `.github/workflows/tests.yml` installs
  via install.cmd/install.sh and runs them on Windows (Python 3.9, 3.13, 3.14), Linux and macOS on every push to main;
  the Windows/Linux "install without Python" jobs run only a few.
- Cross-platform: all text files are read/written as UTF-8 (reads tolerate Excel's BOM); `_clean_path` unescapes
  `\ ` only off Windows; `.gitattributes` keeps `.cmd` CRLF and shell scripts LF.

## What is automated vs. manual
Automated: applicant pages, responsible-person popup (uploads of 5320.23/photo/EFT, DOB, birth/residence,
sex, race), the trust's other responsible persons (Add Responsible Person: name, address, email, the same uploads/fields), CLEO page, firearm (manufacturer code FMI, silencer, model, caliber, serial, overall length, description),
supporting documents, trust document, read-back verification, verify-and-Next, certification, Sign & Submit, logging,
CLEO copies (Form 1 CLEO pages saved after the batch, 5320.23 CLEO copies stamped) and the mail packet. Mailing it is manual.

**Always manual (by design, do not automate):** logging in/MFA; typing the **SSN** (optional; the user chooses per
batch whether to pause for it); the **6-digit emailed verification code**; the **eForms PIN**. Credentials, SSN, codes
and PINs must never be read, stored, or typed by Claude or the script. (A user once asked for the script to type the
SSN from a file; declined, same as passwords/codes/PINs.)

## Safety design (keep these)
- Submitting is opt-in (CLI `--submit`, or the menu's confirmation) and gated: it verifies the on-page summary against
  the intended values (`expect` steps), ticks verify, goes to Certify, requires "validated successfully" on the page,
  only then ticks the certification and clicks Sign & Submit. Any mismatch or missing validation = does not submit.
- Auto-affirm is opt-in (CLI `--auto-affirm`, or the menu's confirmation, which lists each serial and says so): the
  "I affirm" popup is the user's per-application legal affirmation.
- A row is marked `pending` (saved to the CSV) just before Sign & Submit is clicked, and `filed` only after the
  portal's confirmation popup is read. Pending rows are skipped by every command until resolved (menu: Resolve a
  pending row; `--force` overrides): **check the dashboard** to avoid duplicate filings.
- Before opening the browser: settings must be complete, and every queued row's 5320.23 (each responsible person's) must
  have the serial on page 1 and today's signature date (the menu regenerates them each time). The newest PDF for a serial is used.
- The fingerprint `dismiss_dialog` step has `require: "Valid EBTS Package"`: any other dialog text counts as a
  mismatch and blocks submitting.
- Step failures leave the browser open and log out cleanly (eForms allows ONE session; a crash without logout locks
  the account until the old session times out, ~15-30 min). The session is wrapped in `try/finally`, and the browser
  is launched with `handle_sigint=False` so **Ctrl-C also logs out** (by default Playwright kills Chromium on Ctrl-C).
- **Dashboard rows have a "Submit Void" button and form pages have "Save"/"Cancel"/"Next".** Read-only browsing goes
  through `_safe_click(loc, expected)`: clicks only if the visible text is exactly the expected one and matches none of
  `UNSAFE` (void/withdraw/delete/save/submit/sign/cancel/amend/copy/edit/abandon). Never click by position alone.
- Claude never clicks Sign & Submit / enters credentials itself; the user runs the commands. Claude watches the terminal
  and fixes the script.
- Yes/no questions that open the browser or re-file ("Confirm and open the browser?", "Open the browser?", "Re-file it
  anyway?") use `auto_enter=False`: y/n alone doesn't answer, Enter does. questionary normally answers on the key, and
  an Enter typed after it then answered "Log in ... then press Enter" before the user had logged in. `Progress.ask`
  also drops typed-ahead keys (`_drop_typeahead`: termios flush / msvcrt) before every prompt.
- First run shows a disclaimer the user must accept (unofficial, as-is, user responsible for every filing).

## Layout
- `LICENSE` (MIT, copyright SK360). `atf` launcher, `install.sh` installer, `src/ui.py` menu, `src/atf.py` engine + CLI, `config/mapping.yaml` portal steps,
  `examples/` sanitized samples, `requirements.txt`.
- Personal, gitignored, never shared: `data/` (trust.yaml, suppressors.csv queue, trust PDF, .eft, photos),
  `forms/5320.23.pdf` (signed template), `out/` (stamped 5320.23s, submissions.csv log, capture_*.jsonl),
  `.browser-profile/` (logged-in eForms session cookies), `CLAUDE.local.md`. Never zip/copy the folder to share it:
  share the git repo.

## Gotchas learned (read before debugging)
- **Login wait:** after "log in, then press Enter", `_wait_for_login()` only goes on once a tab shows a Log Out link
  (eForms logs in through app.atf.gov/adfs; pressing Enter there used to time out on `#form-type-search` with a
  traceback). It warns and asks again; q stops. The menu turns any unexpected error into one red line plus
  `out/last_error.txt` (traceback) and returns to the menu.
- **Dropdown picks** (`_select`): by label (else value), checked once right away. Inside a `check_picks` mapping
  block (the individual's applicant-page answers + citizenship) they're picked quickly and `_check_picks` reads them
  all back after 1 s, re-picking lost ones (2 rounds, then the step fails). First live individual run (2026-10-11):
  every 11.A-11.M answer and the item-16 citizenship (`17.Aanswer`) came out BLANK in the saved draft although the
  script had selected them; blank citizenship made the RP popup show NON U.S.CITIZEN (locked) and `#birthCountry` then timed out. The mapping now waits for the
  applicant page, picks, and reads every answer back on that page (`exact: true`) before Next; the verify page checks
  `#question17a` = exactly "UNITED STATES" (second live run: everything else read back ✔; the verify page spells
  it out). Practice runs: Advanced > "Practice run" (= `fill-form1 --auto-affirm`, submit=False). The menu's
  File path ALWAYS submits after the checks: never suggest it for testing. `expect` reads a dropdown's selected TEXT (`_shown_value`), not its value code.
- **Selectors:** IDs starting with a digit are invalid CSS: use `[id='0Edit']`, not `#0Edit`.
- **Step failures save the page:** `_save_failure()` writes `out/failed_<time>.jsonl` (like a capture, + `failed_step`)
  and `.html` (outermost open dialogs, else the page): read those first. `fill` goes through `_fill()`: an id that is a
  dropdown gets picked, a wrapper gets its inner field filled (first live trust RP-2 try, 2026-10-22: "#title ... is
  not an <input>").
- **Adding documents is asynchronous:** after Add Document the portal saves in the background, lists the file, THEN
  clears the form. A fixed 1 s wait once let the next file go in first (2026-10-22: only the 2nd doc listed, under the
  2nd description; form wiped; Add disabled -> timeout). Each add now waits for `td:has-text(<file name>)` (names
  JSON-quoted in `doc_file` / `trust_doc_file`). The failure record also has `last_steps`.
- **Hidden checkboxes:** the portal hides real inputs behind styled labels; `_tick()` clicks a visible label first
  (else `.check()`, else a DOM click). The `check` action uses it. Playwright's plain `.check()` times out here: trying
  it first cost 4 s per box (fixed 2026-11-06; the Certify page also waits for "validated successfully" instead of a
  fixed 1.5 s; 10 real filings faster).
- **Locked/prefilled fields** hang `select`/`fill` for 30s: use `skip_if_disabled: true` (done for the firearm popup
  country); the CLEO country is locked so its step was removed. Applicant address/phone/email are prefilled.
- **Race/Ethnicity** is a PrimeNG multiselect (`#raceEthnicity .ui-multiselect`, option panel is an overlay, stays open
  while ticking). `atf.RACES` = eForms' 8 options (uppercase there; list seen in a user's screenshot 2026-11-20).
  Settings `race` = a string (one) or a list (several; wizard `ui._race` checklist); `atf.races(person)` reads either
  and fixes the pre-1.5.2 "Alaska Native" spelling (PR #4: it never matched "ALASKAN NATIVE"). The mapping repeats
  over `rp_races`; `rp_race` = them joined. Only "White" has been filed live.
- **Photo:** eForms requires a photo for the responsible person (`#photoFile`); the 5320.23 PDF itself doesn't need one.
- **Document upload types** (issue #16, 2026-12-11): eForms' `#file-upload` (supporting documents, trust document, an
  SBR's markings photo) takes only `atf.UPLOAD_TYPES` (its accept= list from a saved page: doc/docx/docm, pdf,
  xls/xlsx/xlsm, ppt/pps/pptx/pptm, jpg/jpeg, gif; **no PNG**). Anything else was refused by the portal and the step
  timed out after 30 s. `upload_type_problem(path)` is checked by the wizard (`ui._upload_file`, kept docs warned),
  `settings_problems` (blocks filing; no file names), Check my setup (`_check_file(upload=True)`, on the file's own
  line) and `nfa_row_problems`. The RP photo (`#photoFile`) is a different box; its accept list isn't captured.
- **SSN pause** (issue #3, 2026-12-11): a `pause` step's `focus` selector (`#socialNumber`, from a capture; assumed
  the same in the other-RP popup) -> `_point_at`: browser to front, the visible field scrolled into view and focused
  (skipped at once if not there), terminal bell (`\a`). Never types anything.
- **Fingerprint popup:** attaching the EFT opens an info dialog ("Valid EBTS Package", Ok); the `dismiss_dialog` step
  WAITS (up to 60 s, `value`) for a dialog matching `require`, prints it and clicks Ok. It used to wait a fixed 1.5 s:
  on the friend's first live run (Windows, folder in OneDrive) the message hadn't appeared yet, the only dialog was the
  responsible-person form itself (Save & Close / Cancel) and the user was told to "click it yourself". Other dialogs
  are now ignored (only ones mentioning `about: EBTS` are shown) and the user is never asked to close the RP form.
  If no Valid message appears, submitting is refused (see `require`); look at it.
- **birthState is disabled until birthCountry is chosen** (800 ms wait step). Caliber is free text for silencers;
  barrel length is hidden for silencers. Citizenship is fixed to US in the mapping. **Place of birth** (issue #6,
  1.6.2): `place_of_birth: {country, state}`; `atf.born_in_us(person)` = no country or a US spelling (`_US_SPELLINGS`;
  settings before 1.6.2 always said "United States of America"); `birth_country()` (US = `US_COUNTRY`, else the
  setting uppercased) and `birth_state()` ("" abroad) feed `rp_birth_country`/`rp_birth_state`; the mapping picks the
  country and skips `#birthState` (`if_set`) when born abroad, as the portal allows. State of birth is required in
  `settings_problems` only when born in the US (no longer in COMMON_/OTHER_RP_REQUIRED). The wizard asks "Born in the
  United States?" (`ui._birthplace`), then the state, else the country as free text (a US spelling is turned away).
  The portal's country list isn't bundled (captures keep only the first 40 options): a spelling it doesn't offer fails
  at that step, and `_pick` then names the closest options (difflib) when there are more than 12. `read_template`
  reads 9c Country of Birth; a foreign one sets the country and drops the state.
- **Manufacturer code is `FMI`** for a Form 1 suppressor (`{mfr_code}` defaults to it); an SBR etc. made from an
  existing receiver uses the ORIGINAL manufacturer's code (the portal's own popup text says so).
  **Firearm description: at most `atf.DESCRIPTION_MAX` = 100 characters** (issue #7, 1.6.2). The portal's textarea
  takes more, but the Form 1 PDF eForms has made since about Oct 2026 (pdf-lib; earlier ones were OpenPDF and printed
  it whole) prints only the first 100: the old 102-character default came out "...IS APPROV" on every form from then
  on. The wizard refuses longer ones (`ui._description`); `settings_problems` blocks filing on a longer saved one
  (`description_problem`, names the last words that would print). The default is now 99 characters (`DEFAULT_DESCRIPTION`
  in ui.py); users may edit it. The mapping reads `#description` back right after filling it (exact,
  case-insensitive: the portal uppercases), so a box that kept less is a mismatch and nothing is submitted.
- **CLEO city/county/state are dropdowns** populated from the ZIP (1500 ms wait); `_row_context` uppercases them.
  The county is never on the 5320.23, so the wizard's county question is the only empty one when a template is read.
  A value the dropdown doesn't offer = `NoSuchOption` after ~3 s naming the page's choices + the step's `fix` hint
  (`_pick`; it used to be a bare 30 s Playwright timeout: a county typed "MONORE" for MONROE, 2026-11-15). Live
  2026-11-15: a real trust filing went through with the new `_pick`; the failure message itself not yet seen live.
- **Internal Control Number** (added 2026-11-16 on a user's request): the Application page's `#internalControlNumber`
  (the user's own reference) gets the serial (`{icn}`, `atf.icn_is_serial()`, `icn_serial: false` in trust.yaml =
  left empty; Settings > Internal control number on eForms, `icn_flow`) and is read back there (`exact`). The eForms
  home page has an "Internal Control Number" search box (`#internal-control-num-search`) and results column, so the
  dashboard becomes searchable by serial (Check approvals / CLEO fetch could match by it instead of opening PDFs: not
  done). The CLEO's copies must never show the serial: `save_form1_cleo` blanks it out wherever it's printed as a
  word (`_redact_serial`, warns). Live 2026-11-16 (a real trust filing): filled + read back, shown in the dashboard's
  ICN column, NOT printed on the Form 1 CLEO copy (identical layout to one filed without it); length limit unknown.
- **"validated successfully"** appears only on the Certify page, after ticking verify (`#binary`) and Next.
- The portal shows the trust name uppercased on the summary; `expect` compares case-insensitively as a whole token
  (`22` matches `22`/`CAL 22` but not `223`; `S101` not `S1015`). Note `12` would still match `12.5`.
- **5320.23 stamping:** the template is flattened (no form fields). `stamp_5320` redacts the old typed text and inserts
  new text at the same spot (located by label/known text). Photo and signature image are untouched. The signature
  date is just stamped text (a pre-existing signature image stays); each signer decides whether that's acceptable.
- **Signature-date spot:** the blank form has a second "Date" label lower on page 2; the stamper tries each "Date"
  label and uses the one with a typed date just above it (generator output may only have one).
- `fill-form1` finds the PDF by **serial** (`out/5320.23_<serial>.pdf`, or the older `5320.23_<row>_<serial>.pdf`,
  newest if several). `stamp_5320` re-reads each PDF it writes and flags any value not found.
- **CLEO details** live only in `data/trust.yaml`. The stamper replaces the template's item-5 official line with
  `official, title` from settings on every copy (found by position), so a new official needs only Settings; a new
  agency/address needs a new template (agency and address lines are not restamped).
- Responsible person fields (name, title, street, zip) are prefilled from the user's eForms account.

## Screenshots (docs/screenshots/*.png)
`.venv/bin/python docs/make_screenshots.py` regenerates them from the REAL menu code (rich's SVG export, made into PNG
with Playwright) in a temp folder with a fake trust and made-up serials A101... (no real serials, not even last 4:
the user posts these publicly). The browser part of filing and approvals is replayed as engine events; no eForms.
Re-run after changing any screen.

## Personal-data scan (the repo is PUBLIC)
`tools/scan_personal.py` compares text with the values in the real `data/trust.yaml` (identifying keys only: names,
DOB, email, addresses, CLEO, file paths and telling file names; not sex/race/state/title/description/model),
`data/suppressors.csv`, `data/sbrs.csv`, `out/submissions.csv` (serials, application/eForm/control numbers, designs),
plus SSN-shaped numbers (not the fixture's 123-45-6789) and emails (not example.com). It prints where and what kind,
never the value; exit 1 on a hit. No args = staged added lines (`.githooks/pre-commit`); a file arg = that file
(`.githooks/commit-msg` scans the message); `--all` = every tracked file. Hooks are on per checkout:
`git config core.hooksPath .githooks` (set in this one 2026-10-27). PNGs can't be read: `docs/make_screenshots.py`
scans each screen's text (`svg_text`, pieces placed by column) and refuses to save one with a hit. A false alarm:
check it, then `git commit --no-verify`. Generic file-name words (`GENERIC_FILE_WORDS`) keep "photo.jpg" etc. quiet.

## Releases
`__version__` in `src/atf.py` (shown in the home title, `./atf --version`), the same number in
`server/atf_server/__init__.py`, and `CHANGELOG.md` (user-facing: what's
new, fixed, and what is or isn't tested live; never real serials or names). To release: bump all three, regenerate the
screenshots (the home title shows the version), commit, wait for CI to pass on main, then
`git tag -a vX.Y.Z -m vX.Y.Z && git push origin vX.Y.Z` and `gh release create vX.Y.Z --title vX.Y.Z --notes-file
<that version's CHANGELOG section>`. Public (people Watch releases): run the personal-data scan first, and only with
the user's OK.

## When the portal changes
Run `./atf` > Advanced > Capture portal pages (= `inspect`), click through the Form 1, press Enter on each page (it
records each field's question text (`context`), dropdown options and selected answer, and the newest tab to `out/capture_*.jsonl` and saves any PDF the portal sends to `out/captures/`); Claude reads those; update selectors in `config/mapping.yaml`. Advanced > Preview (= `fill-form1 --dry`)
prints steps without a browser. `--capture` records screens after the automated part into `out/capture_*.jsonl`
(includes page text, may contain PII; do not share).

## Open items / known caveats
- 5320.23 template revision: the generator (and ATF's PDF it embeds) was the Jan 2023 revision (OMB expiry
  12/31/2025) when checked; ATF had a revision pending. If the generator updates, re-check stamping on a new template.
- Early test drafts may remain in the eForms dashboard (auto-delete after 90 days); not submissions.
- Other responsible persons (added 2026-10-21 on request): practice run passed 2026-10-22 with the user as RP 2 (own
  EFT); a real second person (their own EFT/name) not yet. Verify page RP read-back not mapped. U.S. citizens only.
- Individuals: U.S. citizens answering No to every question 11 only; not yet filed live (mapped from a capture).
- CLEO packets: Advanced > Make CLEO packets worked live 2026-11-06 (15 in-process trust forms); the fetch at the end
  of a real batch (`file_rows` with `cleo`) worked live 2026-11-16. Not yet live: an individual's submitted PDF (assumed to carry the
  same "CLEO Copy" pages).
- **SBR / SBS / AOW filing (branch `sbr-research`, 2026-11-19)**: a tester (PR #5) ran one through to the PIN on
  2026-11-24 (af44fdf) and submitted it by hand; a second went through as a practice run. A user's SBR filed with the
  released tool was approved (issue #19, 2026-12); no SBS or AOW, and no SBR with its own documents, reported yet. Known
  gap: `not_approved_report` skips other NFA types, so a disapproved SBR isn't noticed (README says so). Model pick: no exact match =
  closest entries (`_close_models`, difflib on the tail after the maker's name) + number / another spelling / "none"
  (typed in as not listed) / q; Enter alone never falls back to not listed. see "Other NFA items" above and
  docs/sbr-research.md. Popups mapped live on a throwaway draft; the verify page's barrel-length id is assumed
  (`#barrelLength`): the first practice run must confirm it (Capture portal pages). Works with the inventory server since 1.7.0.
- Windows: filing proven live by multiple testers (user confirmed 2026-10-27), and install/launcher/tests run on
  GitHub's Windows runners. Ctrl-C logout is tested by simulating the interrupt, not by a real console Ctrl-C on Windows.
- Bulk edit of queued rows ("Several at once", PR #15, 1.7.3), small things left from review: (1) the prompt
  always says "Caliber", even for an SBS whose `unit` is GAUGE (the single-row edit says Gauge); (2) server mode
  tries every ticked row even after one fails with `remote.Unreachable`, so N rows = N timeouts (stop at the first
  Unreachable and report the rest as not tried); (3) a value equal to what every row already has is still saved
  (harmless; could say "nothing to change"). Not yet tried against a real inventory server.
- Ideas: Google Sheet as single source of truth (queue + write-back + status sync from the eForms dashboard);
  reusing eForms "Saved Line items".
- Legal: each submission is a certification under 18 U.S.C. 924 / 26 U.S.C. 5861 by the user. Check ATF's eForms
  terms of service on automation; the tool does not bypass CAPTCHAs or bot checks and the user stays in the loop.
