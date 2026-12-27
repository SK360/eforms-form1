# Changelog

What changed in each release. The version is shown on the home screen (and by `./atf --version`). To hear about new
releases, choose **Watch > Custom > Releases** on the GitHub repository page.

To update: from the next version on, the menu offers **⬆ Update to version …** when one is out. Before that: with
Git, `git pull` in the folder, then run `./install.sh` (Windows: `.\install.cmd`) again in case the requirements
changed. Without Git, download the new release's ZIP and copy your `data`, `forms` and `out` folders into the new copy.

## 1.7.7 (2026-12-27)

### Fixed
- **"Nothing was filed" after a form was submitted.** If your inventory file couldn't be saved right after eForms
  confirmed a Form 1 (open in Excel, for example), the helper said Sign & Submit wasn't clicked. It now tries again for a
  few seconds; if it still can't, it says the form WAS submitted and what to do, and stops the batch.
- **A locked `out/submissions.csv` no longer loses the application number.** It's shown as soon as eForms gives it, and
  goes into your inventory even when that log can't be written.
- **Phone page:** a serial opened right after "‹ Inventory" no longer jumps back to the list.

### Changed
- **Dated backups don't show when something was built.** The daily records ZIPs, and the inventory server's backups and
  history, leave out what you've built. The current builds are kept in one undated `builds.csv` and filled in again when
  you put a backup back, so you can't go back to an earlier day's builds. Only the server page's *Download a backup*, which
  you make yourself, includes the list of what's built at that moment. Backups made before this version are left as
  they are: delete them yourself if you don't want them.

### Inventory server
- Update the server too if you use one (`atf-server update`): it also takes builds out of the history it already has.
  The old version makes one last backup just before updating, and that one still says what's built.

### Tested
- In the automatic tests, on Windows, Linux and a Mac, with made-up locked files. **Not yet tried: a real filing with
  this version, or a file really held open by Excel.**

## 1.7.6 (2026-12-22)

### Fixed
- **An SBR, SBS or AOW no longer gets your suppressor documents** ([#19](https://github.com/SK360/eforms-form1/issues/19),
  thanks ajtish). The supporting documents in Settings used to be uploaded with every Form 1, so an SBR was sent
  with the paperwork for making a suppressor. They now go with suppressors only. **If you have an SBR queued and did
  want a document sent with it, add it to that SBR (below).**
- **An SBR's description can be 100 characters at most** (it was 120). The Form 1 PDF eForms makes prints only the
  first 100, as already fixed for suppressors in 1.6.2. A queued SBR with a longer one must be shortened before filing.

### New
- **Each SBR, SBS or AOW can have its own documents.** Optional: choose them when you add it, or later with Edit or
  remove a queued item > Change its documents. Files eForms won't take (wrong type, over 3 MB, more than 10) are
  caught right there. The markings photo works as before.
- The confirmation before filing says which documents go with each SBR and with the suppressors.
- **Remove several queued items at once.** Edit or remove a queued item > **Several at once** now also offers **Remove
  them from the queue**: tick them (space ticks one, `a` ticks all), check the list of serials, confirm. Pending,
  filed and approved items can't be removed.

### Inventory server
- Update the server too if you use one (`atf-server update`): an older server can't hold an SBR's own documents, and
  the helper says so instead of losing them. Everything else keeps working with it. The documents themselves stay on
  your computer; the server only keeps where they are, so file that SBR from the computer that has them.

### Tested
- In the automatic tests. **Not yet tried on eForms: an SBR filed with its own documents.** If you're the first, do a
  practice run (Advanced > Practice run) and check its documents on eForms before filing.

## 1.7.5 (2026-12-11)

### Fixed
- **Files eForms won't take are caught at the start** ([#16](https://github.com/SK360/eforms-form1/issues/16),
  thanks gtr47). eForms' document upload only accepts PDF, JPG, GIF, Word, Excel and PowerPoint files (not PNG,
  WEBP, HEIC or TXT). A supporting document of another type used to be refused by eForms, and after a 30-second
  wait the filing stopped with an unclear message. Now Settings won't take such a file, and Check my setup and the
  home screen say which one needs replacing. Filing doesn't start until it's replaced. The same check covers the
  trust document and an SBR's markings photo.

### New
- **Typing your SSN is easier** ([#3](https://github.com/SK360/eforms-form1/issues/3), thanks ajtish and gtr47).
  When the helper pauses for your SSN, the browser comes to the front, scrolls to the SSN box and puts the cursor
  in it, and the terminal beeps. The helper still never types the SSN.

### Tested
- In the automatic tests on Mac, Windows and Linux. Not yet tried on eForms: the SSN pause (the SSN box's name
  comes from a saved portal page).

## 1.7.4 (2026-12-11)

### Fixed
- **The eForms browser window can be resized, and the page fills it** ([#18](https://github.com/SK360/eforms-form1/pull/18),
  thanks Erik). The page inside the window was always 1280×720, whatever size the window was, so parts of eForms
  were cut off and making the window bigger didn't help. The page now follows the window, and the window opens at
  1525×1000 (shrunk to fit a smaller screen), so typing the SSN and checking the pages is easier.

### Tested
- In the automatic tests on Windows and Linux, and on a Mac: the page follows the window when it's resized, and a
  window too big for the screen is fitted to it. Not yet tried on a small Windows laptop screen.

## 1.7.3 (2026-12-08)

### New
- **Edit several queued items at once** ([#15](https://github.com/SK360/eforms-form1/pull/15), thanks Connor).
  **Edit or remove a queued item** now starts with **Several at once** when two or more are queued: tick the ones to
  change (`a` ticks all), choose the caliber or the overall length, type the new value once, check the table of each
  one's current and new value, and confirm. For example, ten suppressors queued as `9mm` that should say `9` are
  fixed in one go. Filed and approved items still can't be changed. On this computer, either every ticked item
  changes or none does. With the inventory server, each item is saved on its own, and any that couldn't be (changed
  on another device, server unreachable) are named in red; the others are saved.

### Fixed
- **Committing on Windows** (for people working on the code): the personal-data check run before each commit
  crashed on a Windows console while printing ✔ or ✖, which blocked every commit even when nothing was found.

### Tested
- In the automatic tests on Mac, Windows and Linux. Not yet tried with a real inventory server.

## 1.7.2 (2026-12-07)

### Fixed
- **Check my setup no longer warns about valid fingerprint files that use the older numbering.** Some EBTS (.eft)
  files start with `1.01:` instead of `1.001:`. eForms accepts them, but Check my setup said "doesn't look like an EBTS
  fingerprint file". It now accepts both, plus the XML version and a file with a byte-order mark or blank line at
  the start. The warning never stopped filing, and eForms' own "Valid EBTS Package" check is unchanged.

### Tested
- In the automatic tests on Mac, Windows and Linux, including the first bytes of a user's real file of that kind.

## 1.7.1 (2026-11-29)

### Fixed
- **File now has a way back** ([#9](https://github.com/SK360/eforms-form1/issues/9), thanks PooreH). Choosing **File N
  queued items** first asks "File which?": **All N queued items** (the default, so filing everything is still one
  Enter), **Let me choose which ones…** (the tick list, when more than one is queued) or **Back**. Before, the tick
  list was the only way out, and only Ctrl-C left it.
- **Esc goes back in tick lists** (File, Record builds, Make CLEO packets), the same as Ctrl-C. It used to do nothing.

### Tested
- In the automatic tests on Mac, Windows and Linux (Esc with a simulated keypress). Not yet tried by hand in a
  terminal.

## 1.7.0 (2026-11-26)

### New
- **File Form 1s for SBRs, SBSs and AOWs made from an existing receiver.** **Add suppressors or an SBR** > **An SBR, SBS or AOW made from an
  existing receiver/firearm** queues one alongside your suppressors. The receiver was made and serialized by a
  company (a commercial lower, a pistol you're turning into an SBR). You type only what's on the receiver: its serial,
  the manufacturer's name, city/state and country as marked, the model as engraved, one caliber or gauge, the barrel
  and overall length, and a description if needed (say, for a receiver marked MULTI). You can also add a photo of
  the markings (optional, up to 3 MB). The prompts explain how to measure each length. Filing then works like a
  suppressor: one confirmation, then the portal steps, the read-back, Sign & Submit, and the application number.
  - **Manufacturer:** found with eForms' own name search, then verified. If eForms lists several close names, you
    pick one in the terminal (or pick and verify it in the browser yourself). The code is kept with the row, so a
    re-file uses it.
  - **Model and caliber:** picked from eForms' lists for that manufacturer, preferring the exact spelling engraved
    (STAG-15, not STAG 15). If nothing matches, it shows the closest models and asks. Typing it in as "not in the
    list" (which makes ATF check it by hand) happens only if you say so.
  - **5320.23:** items 4a to 4c are stamped with the type, the original manufacturer's name and address, and the
    model, on every responsible person's copy and the CLEO copies.
  - Each answer is read back from the portal (type, model, caliber, serial, barrel and overall length) before
    anything is submitted.
- **Approved SBRs move to your SBR list.** Once Check approvals finds the approval, the SBR leaves the queue and is
  listed with your other approved NFA items.
- **Check approvals finds SBRs filed by hand.** An SBR in your queue that you submitted on eForms yourself is now
  matched by serial too (before, only suppressors were). A queued one is offered to be recorded as filed; a pending
  one is flagged so you can resolve it as filed.
- **Works with the inventory server.** If your inventory lives on the inventory server, update the server to 1.7.0
  too (`atf-server update` on the server, or rebuild the Docker image): queuing and filing SBRs needs it, and the
  helper says so if your server is older. Suppressors work as before either way.
- The phone page lists a waiting SBR as an SBR (type, model and barrel length), counts it with your SBRs, and shows
  no Built switch for it.
- The menu says **queued item** instead of "queued suppressor" (Edit or remove a queued item, File N queued items).

### Not yet supported
- **SBRs made on a receiver you made yourself** (manufacturer code FMI, such as a lower finished from an 80%
  receiver and serialized by you) aren't covered yet. We know this is a gap; it's coming in a future update. Until
  then, file those by hand on eForms.
- Destructive devices and machineguns aren't offered.

### Thanks
- ecrawshaw built SBR, SBS and AOW filing (#5), mapping the new eForms pages live. PooreH tested it on real Form 1s
  and reported each problem, all fixed before this release.

### Tested
- SBRs: a tester filed one with the helper (it reached the PIN step; they finished it by hand) and practice-ran a
  second up to Sign & Submit. That was before the inventory-server support. Filing an SBR with the inventory server
  is tested against the real server code, not yet live on eForms.
- Suppressors: a real trust filing went through on this code. The manufacturer and model steps were rewritten, so
  that was checked live before this release.
- Not yet live: a suppressor filed right after an SBR on the same eForms account, the barrel-length read-back on the
  verify page, and an approved SBR leaving the queue.

## 1.6.3 (2026-11-22)

### Fixed
- **Check approvals reads older Form 1s with 6-digit eForm IDs.** Before, only 7- and 8-digit IDs were read, so older
  approved forms were missed, and the run could stop with "couldn't get to results page 2" (a page that doesn't exist)
  or "no result rows could be read" for a disapproved form. The ID is now read from each row's own ID link, whatever
  its length. Thanks to the user who reported it and tested the fix.
- If eForms ever lists more forms on a page than the helper can read, you're told so, and a small file in `out/`
  describes each row without any of its values (only lengths and button labels), so it's safe to send for help.
- **Older approved suppressors are read as suppressors.** On older approval PDFs the type came out as "(SPECIFY)"
  (a printed hint on the form), so those suppressors were listed as other NFA items and never offered for your
  inventory. The type is now read from what was typed on the form, and the caliber, overall length and filed date
  are read on that older form (ATF's September 2007 revision) too, where ATF ticked "Approved" with an X instead of
  a check mark (those forms used to show "Approved box not ticked on the PDF"). The next Check approvals reads the PDFs already
  saved (nothing is downloaded again), takes them off the other NFA list and offers to add them to your inventory.
- Windows: saving an approval PDF no longer fails with "Access is denied" when another program holds the file for a
  moment (it's retried, and the helper no longer keeps the PDF open itself). If it still fails, the message says which
  file, in case it's open in a PDF viewer.
- Check approvals also waits for the whole results table before reading it, in case a slow PC draws it row by row.

### Tested
- Live on the reporting user's Windows PC: all his approved and disapproved Form 1s were found, and his older
  approvals (September 2007 form, 6-digit eForm IDs) were read as approved suppressors and added to his inventory.
  Also tested against a fake eForms dashboard with 6-digit IDs and serials in the Internal Control Number column.

## 1.6.2 (2026-11-21)

### Fixed
- **Born outside the United States? Setup now asks.** Setup used to assume everyone was born in the US and insisted on
  a state of birth, which blocked anyone born abroad (on a military base overseas, say). It now asks **Born in the
  United States?** first. Answer No and it asks for the country of birth instead, picks it in eForms' Birth Country
  list, and leaves Birth State empty, as eForms allows. This works for you and for each other responsible person
  in a trust. Type the country as eForms spells it (e.g. GERMANY); if eForms has no such choice, filing stops at that
  field and names the closest spellings it offers. A 5320.23 template that names a foreign country of birth fills
  this in for you. Settings saved before this version count as born in the US, as they always did. Thanks to
  Slingshot1808 for reporting it (#6).
- **The firearm description is now 100 characters at most.** The Form 1 PDF that eForms has made since about
  October 2026 prints only the first 100 characters of the description, even though the box on the firearm page
  takes more. The old default description was 102 characters, so it came out on the form as
  "...UNTIL A FORM 1 IS APPROV". The new default is 99 characters:
  "I POSSESS NO PARTS OR PLANS AND WILL NOT PURCHASE OR MANUFACTURE ANY PARTS UNTIL FORM 1 IS APPROVED".
  Setup won't take a longer one, and filing stops with "Fix these in Settings first" until a longer saved one is
  shortened. **If you kept the old default, shorten it in Settings > All settings before your next filing** (accept
  everything else as it is; at the description, type the new one or your own of up to 100 characters). Forms
  already filed were approved with the cut description. Thanks to An-8pound-Oreck for reporting it (#7).
- **The description is read back right after it's typed in**, like the serial and length on the verify page. If
  the box kept anything other than the whole description, nothing is submitted.

### Tested
- Not yet live: filing with a foreign country of birth (tested on a fake portal page only), and the description
  read-back on the real firearm page.
- The cut-off description was traced through approved and in-process Form 1 PDFs: forms filed before eForms changed
  its PDFs show the full text, and every one since stops at 100 characters. The helper itself types the whole text
  (checked in the browser it uses).

## 1.6.1 (2026-11-21)

### Fixed
- **No more screen full of "MuPDF error: format error: cannot find object in xref" lines** while Check approvals
  reads Form 1s still in process. They were harmless messages about the PDFs eForms sends, printed while each one was
  cut down to its first page. They're switched off now, the page is copied in a way that works on those PDFs, and if
  a PDF can't be cut down it's kept whole.

### Tested
- Check approvals' in-process search (1.6.0) worked live: a user's forms filed by hand were found and recorded as
  filed. The fix above is tested on a PDF with the same kind of broken references.

## 1.6.0 (2026-11-20)

Form 1s filed by hand show up before they're approved.

### Fixed
- **Check approvals now finds Form 1s still in process, not only approved ones.** Before, a suppressor you filed
  yourself on eForms (outside this helper) wasn't seen until ATF approved it. Check approvals now also looks at
  eForms' "Submitted/In Process" list. Any suppressor there that your records don't have as filed is shown and can be
  recorded as **filed**, with the filed date and eForm ID taken from the form (eForms doesn't list the application
  number). It then waits for approval like any other filing.
- **No more filing a suppressor twice by accident.** If a serial is already in process on eForms but queued in the
  helper (say you added it to have it in your inventory), Check approvals warns that filing it would file it twice
  and offers to record it as filed. A pending row that eForms shows in process gets a reminder to resolve it as filed,
  and a serial on more than one in-process form gets a warning.
- Only the first page of each in-process form is kept (`out/in-process/`), and each form is opened only once.
  The page is removed once the form leaves the list. Forms this helper filed itself aren't opened again.

### Inventory server
- Server API 4 (new operation `record_in_process`). If your inventory lives on the server, update the server too.
  Until you do, the helper says so instead of recording these forms.

### Tested
- Tested against a fake eForms dashboard and the real server in a temp folder. Not yet run against live eForms: it
  uses the same search and View PDF steps as the CLEO-copy fetch, which has worked live on submitted forms.

## 1.5.2 (2026-11-20)

Race/ethnicity matches eForms' list.

### Fixed
- **"American Indian or Alaskan Native" is now spelled the way eForms spells it.** Thanks to @ruinz89 for finding and
  fixing it (#4). Before, filing stopped at the race step for anyone who had picked it. Settings saved with the old spelling
  are corrected automatically; nothing to redo.

### New
- **All of eForms' race/ethnicity options, and more than one at a time.** Settings now lists the eight options eForms
  shows (Hispanic or Latino, Middle Eastern/North African and Unknown were missing) as a checklist, the same for
  every responsible person. Each ticked one is ticked on eForms. Settings with one race are unchanged.

### Tested
- With a fake eForms popup. The option names come from eForms' own list (seen 2026-11-20); not yet filed live with
  more than one race or with the new options.

## 1.5.1 (2026-11-19)

Disapproved forms can be filed again.

### New
- **Check approvals finds disapproved and returned Form 1s.** While any suppressor is filed and waiting, it also
  searches eForms for Form 1s that are disapproved or returned without action, saves their PDFs to
  `out/not-approved/`, and marks those suppressors *disapproved* (the home screen says how many). Returned for
  correction is reported, not marked. Only a serial's current filing counts: an old disapproved form of a serial
  that was filed again since is left alone.
- **Advanced > Re-file lists disapproved suppressors first**, with a reminder to fix what ATF disapproved them for
  (eForms has the letter) before filing again. Each re-filing is a new application. Until now a disapproved form
  stayed "filed", and deleting rows from the Excel export or the filing log didn't change that.

### Tested
- With a fake eForms dashboard, and against a real inventory server. Not yet seen live: a real disapproved or
  returned form in eForms (its PDF is expected to have the same item 4 as an approved one).

## 1.5.0 (2026-11-17)

Backups, and installing no longer needs Python.

### New
- **Backups.** On each day your records change, a small ZIP of them (inventory, settings, filing log) is kept in
  `out/backups/`, the last 60 days. For a copy that survives the computer, **Settings > Backups** takes a folder on a
  USB drive or in a cloud folder: everything is copied there (records, settings, templates, approval PDFs, CLEO
  copies, your fingerprint/photo/trust files), then only what's new or changed, whenever the menu is open and the
  folder is there. The home screen warns if it hasn't been reachable for a week. Check my setup shows it too.
  The server pairing key is never copied. `./atf backup` does it from the command line.

### Changed
- **New installs don't need Python installed first.** The installer downloads a pinned, checksum-verified copy of
  uv and uses it to put a private Python 3.13 in the folder's `.uv` folder (the `.venv` is made from it). Nothing is
  installed system-wide.
- **If uv can't be downloaded** (offline, blocked, an unsupported computer), the installer says why and uses a Python
  3.9 to 3.14 already on the computer, as before. A checksum that doesn't match stops the install instead.
- **Existing installs: nothing to do.** Re-running the installer keeps a `.venv` that already works, and updates from
  the menu behave as before (they never run the installer, and never touch `.uv`).
- Delete `.venv` and `.uv` together to reinstall from scratch.
- Tried live: a fresh install on a Windows PC (it got its own Python 3.13 although 3.11 was installed). Linux and the
  fallback only by the automated tests, which now install with no Python on Windows, Linux and macOS.
- Backups: only by the automated tests so far.

## 1.4.2 (2026-11-16)

Find your forms on eForms by serial.

**Updating:** from the menu (**⬆ Update to version 1.4.2**). No new packages. The inventory server doesn't need
updating.

### New
- **The serial goes in each Form 1's Internal Control Number.** That box is the filer's own reference on eForms; with
  the serial in it, the eForms home page's Internal Control Number search finds a form by serial, and its results
  list shows which suppressor each form is (it only showed eForm IDs). It's read back before going on, like
  everything else filled. Only forms filed from now on have it. Don't want it (you number your forms your own way)?
  **Settings > Internal control number on eForms > Leave it empty.**
- The CLEO's copies still never show the serial: eForms doesn't print the internal control number on the CLEO copy,
  and if it ever did, the saved copy would have it blanked out (and say so).

### Tested
- Live: a real trust filing (the number read back, shown in the eForms dashboard's column, and absent from the
  Form 1 CLEO copy). The Form 1 CLEO copy saved at the end of a real batch also worked live for the first time.

## 1.4.1 (2026-11-16)

A fix for filing as an individual with a UPIN.

**Updating:** from the menu (**⬆ Update to version 1.4.1**). No new packages. The inventory server doesn't need
updating.

### Fixed
- **Filing as an individual stopped at the UPIN (item 13)** with "'#14answer' is not a valid selector" whenever a
  UPIN was set in Settings. The step now finds the field.
- **"N/A" at the UPIN question means no UPIN.** N/A, NA, none and the like used to be saved as a UPIN and would have
  been typed into ATF's UPIN box; now the box is left empty, as with no answer. Settings saved before this are read
  the same way, so nothing needs changing.

### Tested
- In tests (the UPIN step, N/A and other blanks, and a check that no portal step uses that kind of selector again).
  Not yet on the live portal: a practice run as an individual with a real UPIN.

## 1.4.0 (2026-11-15)

A clearer message for a CLEO address the portal doesn't know, a safer updater, and a status screen, one-file backup
and update command for the inventory server.

**Updating:** from the menu (**⬆ Update to version 1.4.0**), the first update done that way. No new packages. The
inventory server is optional to update (the helper works with the one you have); its new Server screen, backup and
update command need it. This once by hand: `cd /opt/atf-inventory && git pull && systemctl restart atf-inventory`
(Docker: rebuild the image, see DOCKER.md). From then on: `atf-server update`.

### Fixed
- **A CLEO city, county or state the portal doesn't offer** stopped filing after 30 seconds with only "Timeout". The
  portal fills those dropdowns from the ZIP, so a misspelled county (or a city the ZIP doesn't cover) can't be
  picked. Now it stops within a few seconds, names the choices the page offers and says to check that setting and
  the ZIP in **Settings > All settings**. The county is the one CLEO question the 5320.23 template can't fill in,
  so it's the one to check first. Every other dropdown also says what it offers instead of timing out.
- **Updates:** when a new version needs new Python packages, they are installed before any program file is
  replaced. A failed install used to leave the new program with the old packages; now the folder stays on the old
  version and the update is offered again.
- **Inventory server:** uploads accept only proper checksums for PDF names (a paired device could otherwise name a
  file outside the server's upload folder).

### Inventory server
- **Server screen** on the server's page (footer: Server) and in **Check my setup**: its version and whether a newer
  one is out, the last backups, disk space, when its certificate runs out, and anything that needs attention (no
  backup for two days, a nearly full disk, a certificate about to expire, approval PDFs missing). The server now
  reports the same version number as the helper.
- **One backup file with everything**: the database and every approval PDF in one ZIP, from the Server screen or
  from the helper (**Settings > Where your inventory lives > Save a backup of the server on this computer**, keeps
  the newest 5). `atf-server restore <file>` takes it back, checking every PDF first. No certificates or keys in it.
- **`atf-server update`** (plain installs, as root): backs up, installs packages, moves to the newest release and
  restarts the service. `--check` only says whether one is out. There's no update button on the page on purpose:
  the server can't change its own program, and neither can a paired phone.

### Tested
- Live: a real trust filing with the new dropdown picking (CLEO city, county and state included). The new "isn't one
  of the choices" message only in tests so far.
- The server's status screen, backup file and restore in tests. Not yet live: `atf-server update` on a real server
  and the first update from the menu to a real release on Windows (macOS updates were tried with 1.3.0).

## 1.3.0 (2026-11-08)

Updates from the menu.

**Updating:** this once still by hand (`git pull`, or the new ZIP with your `data`, `forms` and `out` folders copied
in). No new packages. The inventory server doesn't need updating.

- **The helper tells you when a new version is out**: once a day it asks GitHub for the newest release (nothing
  personal is sent; offline, nothing happens) and the home screen says so.
- **⬆ Update to version …** in the menu shows what's new and, on your yes, updates the folder: with Git it moves to
  the released version (never unreleased changes); without Git it downloads the release and replaces the program
  files, keeping the old ones in `.update-backup`. Your `data`, `forms` and `out` folders are never touched. New
  Python packages and Chromium are installed when the new version needs them, then the menu starts again (Windows:
  start `.\atf.cmd` again). Not offered while a row is pending or a filing result waits for your inventory server.
- **Settings > New versions** turns the daily check off; **Advanced > Check for a new version now** and
  `./atf update` (`--check` only says) work either way.
- Tested on fake releases (a ZIP install, a git checkout, failures that put every file back); not yet tried on a real
  release, since the first one it can update to is the one after this.

## 1.2.4 (2026-11-06)

CLEO notification packets.

**Updating:** `git pull`, then run the installer again (`./install.sh`, Windows `.\install.cmd`). No new packages, and
your settings, inventory and files carry over unchanged. The inventory server doesn't need updating. For the 5320.23
CLEO copies (trusts), download the generator's CLEO copy of your template and add it in Settings.

- **One PDF to mail to your CLEO after each batch**: a cover page (your CLEO's address for a #10 window envelope, how
  many applications, the date filed), then each application's Form 1 copy and 5320.23 copy. Neither shows the serial:
  ATF leaves it off the CLEO's copies.
- **The Form 1 copy comes from eForms**: every submitted form's PDF ends with "CLEO Copy" pages. After a batch the
  helper opens the forms it just filed (read-only) and keeps those pages.
- **The 5320.23 copy is optional** (trusts): add the generator's CLEO copy in **Settings > CLEO copies of the
  5320.23**; it's stamped like the ATF copy (caliber, date, current CLEO official). Each other responsible person can
  add theirs and gets their own packet for their CLEO.
- **Advanced > Make CLEO packets** for forms filed earlier, while they're still in process. It ticks every filed form
  that isn't in a packet yet, so several batches can go out as one: turn off **Settings > CLEO packet after each
  batch** (the copies are still saved after each batch).
- Check my setup says whether each 5320.23 CLEO copy is set and stamps correctly. A CLEO copy picked as the ATF
  template (or the other way round) is now refused.

Tested live: Advanced > Make CLEO packets for 15 forms in process (a trust; Form 1 copies fetched from eForms,
5320.23 CLEO copies stamped, one packet). Not yet tried live: the automatic fetch at the end of a real batch, and an
individual's submitted form.

## 1.2.3 (2026-11-06)

Faster filing.

**Updating:** `git pull`, then run the installer again (`./install.sh`, Windows `.\install.cmd`). No new packages, and
your settings, inventory and files carry over unchanged. The inventory server doesn't need updating.

- **Checkboxes are ticked right away.** eForms hides its real checkboxes behind styled labels, and the helper used to
  spend about 4 seconds on each one before clicking the label. It now clicks the label first. That's several boxes
  per Form 1 (applicant type, tax paid, no FFL, manufacturer code, verify, certification).
- **The Certify page goes on as soon as eForms says the application validated** (it waits up to 15 seconds) instead
  of a fixed 1.5 seconds. If the message never shows, it still refuses to submit.

Tested live: 10 real filings for a trust, noticeably faster.

## 1.2.2 (2026-11-05)

How long ATF takes, and filed dates for suppressors you filed before using this helper.

**Updating:** `git pull`, then run the installer again (`./install.sh`, Windows `.\install.cmd`). No new packages, and
your settings, inventory and files carry over unchanged.
- **If you use the inventory server, update it too.** Helper and server now speak server API 3, so pairing a new
  device needs both updated. A helper that's already paired keeps working with an older server; filed dates from
  approvals then wait until the server is updated (the next start after that fills them in).

- **Approval times:** Inventory shows a **Days** column (filed to approved; "N so far" while a Form 1 is waiting),
  also in the Built and Approved, not built views, and a line under the table with the median and average wait of
  the last 12 months' approvals (all of them if none is that recent). The Excel export has a **Days to approve**
  column, and the phone page shows each suppressor's wait and the median wait. The home screen is unchanged. Nothing
  new is stored: the days come from the filed and approved dates.
- **Filed dates from approval PDFs:** a Form 1 filed outside this helper had no filed date. Check approvals now reads
  item 9 of each approval (the date you signed it, the day eForms submitted it) and fills a missing filed date. A
  filed date already recorded is never changed. The approvals already saved on your computer fill theirs when the
  helper starts, without logging in to eForms. Checked on real approvals: item 9 matched the filing log for every
  Form 1 this helper filed.

Tested live on a real inventory server: after updating it, the next start filled the filed date of every approved
suppressor that was missing one, from the approvals saved on the computer. Check approvals itself hasn't been run
with this version yet (no new approvals since); it uses the same item-9 reading.

## 1.2.1 (2026-11-05)

Easier setup on Linux. Nothing changes on Mac or Windows.

**Updating:** `git pull`, then run the installer again (`./install.sh`, Windows `.\install.cmd`). No new packages, and
your settings, inventory and files carry over unchanged. The inventory server doesn't need updating.

- **Linux:** `./install.sh` now checks that Chromium can start, and on Debian/Ubuntu installs the system libraries
  it needs (with apt; sudo asks for your password). If Python's venv module is missing, it says to install
  `python3-venv`. **Check my setup** also reports missing libraries on Linux. Filing on Linux is covered by the
  automated tests only so far, not by a live filing.

## 1.2.0 (2026-11-04)

Your inventory now keeps every type of approved Form 1, not only suppressors and SBRs. The helper still only files
suppressors.

**Updating:** `git pull`, then run the installer again (`./install.sh`, Windows `.\install.cmd`). No new packages, and
your settings, inventory and files carry over unchanged.

- **Check approvals** records short-barreled shotguns, any other weapons, destructive devices and machineguns along
  with SBRs, each with its type. Before, only SBRs were kept and the other types were just counted. A form whose type
  can't be read gets a warning and isn't recorded.
- The menu, the Excel export and the phone page show the type. The list is called SBRs if that's all you have, SBSs if
  you only have shotguns, and Other NFA items if you have a mix.
- Your existing rows carry over as SBRs. If one of them is really another type, run Check approvals to correct it.
- **If you use the inventory server, update it too** (it upgrades its database by itself, after a backup). Until you
  do, the helper records SBRs as before but won't record other types there: it says the server needs updating, and PDF
  uploads from that run wait until you run Check approvals again. Pairing a new device needs both on the same version.

Tested with made-up data for every type, and the server upgrade has been run on a real inventory holding SBRs. Types
other than SBRs haven't been read from a real approval PDF yet, and Check approvals hasn't recorded one on a live
server yet: if one comes out wrong, please say so.

## 1.1.0 (2026-10-28)

Your inventory on your phone, a setup checker, and an **optional** inventory server for keeping your records on a
machine at home. Nothing changes in how you file unless you choose the server.

**Updating:** `git pull`, then run the installer again (`./install.sh`, Windows `.\install.cmd`): there's one new
package (`segno`, for the QR code). Your settings, inventory and files carry over unchanged.

### New: your inventory on your phone
**Inventory > Open on my phone** (or `./atf serve`) shows your inventory in your phone's browser while you walk
through your safes and bags. Nothing to set up: the helper shows a QR code, you scan it on the same Wi-Fi.

- Search by typing a serial's digits on the number pad (`83` finds A083), or switch to letters (ABC) to search by
  design, caliber or model.
- Filters: All, Built, Not built, Waiting, Queued, SBRs. A summary line: how many suppressors, built, not built, SBRs.
- Each suppressor's details: caliber, length, filed and approval dates, the last 4 digits of its application number
  and eForm ID, any approval conditions, and its **approval PDF**.
- **Built** switch with the design, for approved suppressors (the only thing the page can change). Turning it off
  asks on the page first (Keep it / Clear).
- One screen at a time on a phone (the phone's back button and swipe return to the list), list and details side by
  side on a wider screen. Safari's Share > Add to Home Screen gives it an icon.
- It works only while you leave it open in the helper, with a new key in the link each time, and nothing goes to the
  internet. If the phone can't connect, allow Python through your computer's firewall.

### New: Check my setup
**Settings > Check my setup** (and `./atf check-setup`, which also shows the file paths) checks, without opening
eForms:
- that your settings are complete;
- every file (fingerprints, photo, trust document, supporting documents, each responsible person's): there,
  readable, the right kind (an EFT that looks like one, a JPG/PNG photo), and not an online-only OneDrive/iCloud
  placeholder;
- that each 5320.23 template (yours and each responsible person's) stamps correctly;
- that the browser is installed, and that the helper's folder isn't inside a syncing cloud folder;
- that the inventory isn't open in Excel and has no pending row waiting to be resolved.

Individuals now get a Settings menu too (All settings, Check my setup).

### New, optional: an inventory server
**You don't need it, and most people won't want it.** For people who'd rather keep their inventory in one place on
an always-on machine at home, with backups and a phone page that's always there. Full details:
[server/README.md](server/README.md). Without a server, the only thing you'll see is a new line in Settings, **Where
your inventory lives (this computer)**.

- **Runs on your own hardware, on your home network:** Docker Compose on a NAS or any Linux machine
  ([server/DOCKER.md](server/DOCKER.md)), or a Proxmox container ([server/LXC.md](server/LXC.md)). No cloud, no port
  forwarding, no internet. A VPN such as Tailscale is optional (for the phone page away from home); nothing needs it.
- **One inventory for every device:** the helper and every paired phone read and write the same records, with no
  syncing. Open pages update by themselves when something changes.
- **Your records, protected:** a database that enforces the rules itself (one row per serial, one application number
  each, only approved suppressors can be built, filed and approved rows can't be edited as queued); two devices can't
  overwrite each other (a stale change is refused and you're shown the current row); daily backups (30 kept) and a
  one-line restore.
- **A history of every change**, with the device that made it. **Builds excepted:** when something was built or
  un-built is never recorded anywhere (no history entry, no timestamp, no log line); only whether it's built and its
  design are kept.
- **The phone page, always on**, for every paired phone, with history, live updates, Devices (add one with a 6-digit
  code, remove a lost one) and a CSV export. Each phone trusts the server's own certificate once (the page walks you
  through it), then opens it with no warnings. That certificate authority can only vouch for home-network addresses.
- **Connecting the helper:** Settings > Where your inventory lives > Connect to my server (its address, a fingerprint
  to compare, a pairing code). Test the connection, or switch back to this computer at any time.
- **Moving your inventory there:** **Try it first** sends everything, checks every field of every row and every
  approval PDF, and takes it back: nothing changes. **Move it now** switches over only on an exact match, and keeps
  your computer's files (renamed `suppressors.moved-to-server-<date>.csv`). Switching back offers to copy the
  server's inventory to your computer first, checked the same way.
- **Filing and Check approvals with a server**, with extra safety: before the browser opens, the server must answer
  and every suppressor must still be queued there (if the phone changed one, nothing starts); just before Sign &
  Submit, the server must confirm "pending" or nothing is signed; each filing result is written to a file on your
  computer before it's sent, so a server that goes away mid-batch never loses one (it's sent again automatically,
  once, and the batch waits). Approvals, SBRs and new approval PDFs go to the server.
- **If the server can't be reached:** the helper shows the last inventory it saw, marked offline and read-only, and
  changes and filing wait.
- What never goes to the server: your settings, 5320.23 templates, fingerprints, photos, trust document, eForms login,
  and of course your password, SSN, codes and PIN (stored nowhere).

### Changed
- **README** reorganised: getting set up, using it (by task), your records, the optional server, troubleshooting,
  with a contents line. New: the phone page with screenshots (four new ones).
- **Settings** has a new item, **Where your inventory lives**.
- Inside the helper, adding, editing and removing queued suppressors, resolving a pending row, and the moment a
  filing is marked pending and then filed now go through one place each (so they work the same with or without a
  server). What they do without a server is unchanged; the automated tests cover it.

### Tested
- **For real:** the phone page on an iPhone (Safari); Check my setup on a Mac; the inventory server in a Proxmox
  container with an iPhone and a Mac: pairing, trusting its certificate, builds from the phone (also in a basement
  away from the computer), moving a real inventory onto it, a backup restored as a drill, a practice run and a real
  filing through it.
- **Automated** (on every change, on Windows with Python 3.9, 3.13 and 3.14, and on Linux): the whole helper, the
  phone page in Chrome's and Safari's engines, and the server (its rules, moving an inventory there and back, filing
  against a fake eForms with the server refusing at each step), including the server's Docker image starting up.
- **Not yet tried for real:** Check approvals through the server; the server with Docker on a NAS or Docker Desktop;
  the server with a Windows PC or an Android phone; a real filing without a server on this version (the changed
  parts are covered by the automated tests).

### For developers
- `tools/scan_personal.py` and git hooks (`git config core.hooksPath .githooks`) keep personal values from your own
  records out of commits and commit messages (the repository is public).
- Tests always run in a temporary folder and fail if your real `data/` folder changes.

## 1.0.0 (2026-10-27)

The first release: everything built so far.

### Filing
- **File Form 1s for suppressors** as a trust or as an individual. One confirmation per batch (your "I affirm" and
  your OK to sign), then each form is filled, read back against your records, certified and signed. You log in,
  optionally type your SSN, and enter the emailed code and your PIN for every submission; the helper never asks for,
  stores or types any of those.
- **Trusts:** each suppressor gets its own 5320.23, copied from one signed template you make once, with the caliber,
  serial and today's date stamped on it (and your current CLEO official).
- **Other responsible persons** in a trust (e.g. a co-trustee), each with their own template, photo and fingerprints.
- **Individuals:** ATF's questions 11.A-11.M are asked once in setup, filled on every form, read back on the verify
  page and shown in each batch's confirmation. It only files when every answer is No.
- **Safety checks:** nothing is signed unless every read-back matches, eForms says the form validated, and the
  fingerprint file shows "Valid EBTS Package". A form interrupted while signing is marked pending until you check the
  dashboard, so it's never filed twice. Ctrl-C and errors log you out of eForms.
- **Practice run** (Advanced): fills a whole form without submitting.

### Inventory
- **Add suppressors** one at a time or as a run of serials (A101 … A110) with the same caliber and length.
- **Inventory** of every suppressor (queued, filed, approved), with filed dates, days waiting and approval dates;
  views for approved, in progress, queued, built and not built; **export to Excel**.
- **Check approvals on eForms** (read-only): downloads your approved Form 1 PDFs, records approval dates, lengths,
  control numbers and conditions, and points out anything that differs from your records. Approved SBRs are kept in
  their own list.
- **Record builds:** mark approved suppressors as built, with what each one is.
- **Building one? Find the serial to use:** pick the caliber and the length you're building; it gives the first
  approved, not built serial of that caliber approved at that length or longer.

### Setup
- A setup wizard that fills in most of your settings from your 5320.23 template.
- Mac and Windows installers (Python 3.9-3.14); tests run on Windows and Linux for every change.

### Tested live vs. not yet
- **Filed live:** dozens of real trust filings (one responsible person) on Mac and Windows, by several people, and
  Check approvals across several pages of approvals.
- **Practice runs only, not filed for real yet:** filing as an individual; a trust with a second responsible person.
  Do a Practice run (Advanced) first and check every page.
