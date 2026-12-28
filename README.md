# eForms Form 1 Helper (Suppressors and SBR/SBS/AOWs filed by a trust or by you as an individual)

*Made by [@sk360.3d2a on Instagram](https://www.instagram.com/sk360.3d2a/) · [u/StruggleFearless2947 on Reddit](https://www.reddit.com/user/StruggleFearless2947/). Helped you out? Give me a follow on Instagram.*

Fills and submits ATF Form 1s in eForms for suppressors you make, either through your trust (it prepares the 5320.23
Responsible Person Questionnaire for each one) or as an individual. After a batch it makes the CLEO notification
packet to print and mail. It also keeps your inventory: approvals read back from eForms, builds, and a page for your
phone. You stay in the loop: you log in, optionally type your SSN, and enter the emailed code and your PIN for every
submission.

> **Disclaimer.** Unofficial, provided as-is with no warranty, not affiliated with or endorsed by ATF. You are solely
> responsible for every application it files for you: each submission is your certification under penalty of perjury.
> Review what it fills, check ATF's eForms terms of use, and stop if anything looks wrong. It never asks for, stores or
> types your password, SSN, emailed code or PIN.

Currently supports: a trust with one or more responsible persons (U.S. citizens), or yourself as an individual
(U.S. citizen); suppressors and SBRs/SBSs/AOWs made from an existing receiver (Form 1); on a Mac, Linux or Windows PC.

**Contents:** [What it looks like](#what-it-looks-like) ·
Getting set up: [Before you start](#before-you-start), [Get it](#get-it), [Install](#install-once),
[Your 5320.23 template](#making-your-532023-template-once-trusts-only),
[Other responsible persons](#other-responsible-persons-trusts), [CLEO copies](#cleo-copies-optional),
[First run](#first-run-check-my-setup-and-a-practice-run) ·
[Using it](#using-it): [Adding](#adding-and-editing-suppressors-and-sbrs), [Filing](#filing), [Approvals](#checking-approvals),
[Inventory](#your-inventory), [Builds](#builds), [On your phone](#on-your-phone), [Settings](#settings),
[Advanced](#advanced) ·
[Your records](#your-records-and-where-they-live) ·
[Optional: an inventory server](#optional-an-inventory-server) · [Troubleshooting](#troubleshooting) · [License](#license)

## What it looks like
(Made-up serials, numbers and dates.)

**Home:** your queue and recent filings, and a menu.

![Home screen](docs/screenshots/01-home.png)

**Add suppressors:** one, or a run of serials with the same caliber and length.

![Adding ten suppressors](docs/screenshots/02-add.png)

**File:** one confirmation for the whole batch, then each form is filled, read back and checked before it's signed.
You enter the emailed code and your PIN.

![Confirming a batch](docs/screenshots/03-file.png)
![Filing a form](docs/screenshots/04-filing.png)

After the batch: one PDF to mail to your CLEO, cover page first, then each application's CLEO copies (see
[CLEO copies](#cleo-copies-optional)).

**Filing as an individual:** the same, without the 5320.23 and trust document. Your answers to questions 11.A-11.M
are shown in the confirmation, then read back on the verify page, with your citizenship, before it signs.

![Confirming a batch as an individual](docs/screenshots/08-individual-confirm.png)
![Read-back as an individual](docs/screenshots/09-individual-readback.png)

**Inventory** (suppressors, plus any SBRs and other NFA items you've had approved), **builds**, **Check approvals** (reads your approved Form 1s from eForms and
compares them with your records) and **Check my setup**. Your inventory on your phone is [further down](#on-your-phone).

![Inventory](docs/screenshots/05-inventory.png)
![Other NFA items](docs/screenshots/06-sbrs.png)
![Finding the serial for a build](docs/screenshots/11-build-serial.png)
![Recording builds](docs/screenshots/10-builds.png)
![Check approvals](docs/screenshots/07-approvals.png)
![Check my setup](docs/screenshots/12-check-setup.png)

## Getting set up

### Before you start
- An eForms account, your fingerprint file (`.eft`) and a photo of you (JPG/PNG; eForms requires it).
- **Through a trust:** also your trust document (PDF) and **one signed 5320.23 template** (see
  [below](#making-your-532023-template-once-trusts-only)).
- **As an individual:** nothing else. Setup asks ATF's questions 11.A-11.M once (in ATF's own words) and saves your
  answers; they're filled in on each form, checked on the verify page, and shown for you to confirm before every
  batch. The helper only files when every answer is No (otherwise file that application yourself in eForms).
- **A trust with other responsible persons** (e.g. a co-trustee): each of them goes on every Form 1 with their own
  signed 5320.23 template, photo and `.eft` (see [Other responsible persons](#other-responsible-persons-trusts)).
- Optional: supporting documents for your suppressors (e.g. photos of the tools/materials you'll use; an SBR, SBS or
  AOW gets its own instead, chosen when you add it), and (trusts) the
  generator's CLEO copy of your 5320.23 template, for the [CLEO packets](#cleo-copies-optional).

### Get it
- **With Git** (Mac: built in; Windows: install https://git-scm.com/download/win):
  `git clone https://github.com/SK360/eforms-form1.git`.
- **Without Git:** download the ZIP of the latest release from https://github.com/SK360/eforms-form1/releases and
  unzip it.

**Updates:** when a new version is out, the home screen says so and the menu offers **⬆ Update to version …**. It
shows what's new, asks, and then updates the folder itself: with Git it moves to the released version, without Git
it downloads the release from GitHub and replaces the program files (the old ones are kept in `.update-backup`). Your
`data`, `forms` and `out` folders are never touched, new Python packages are installed if needed, and the menu
starts again (Windows: start `.\atf.cmd` again). It won't update while a row is pending. The helper asks GitHub at
most once a day and sends nothing personal; turn that off in **Settings > New versions**, and check by hand with
**Advanced > Check for a new version now** (or `./atf update`). Version 1.2.4 and older don't have this yet: update
those once by hand (`git pull`, or the new ZIP with your `data`, `forms` and `out` folders copied in).
[CHANGELOG.md](CHANGELOG.md) lists what's new in each release; to hear about releases on GitHub too, choose
**Watch > Custom > Releases** on the repository page.

### Install (once)
You don't need to install Python first. The installer downloads a small tool called uv (checked against a built-in
checksum) and uses it to put a private copy of Python 3.13 in this folder's `.uv` folder; nothing is installed
system-wide. If that download isn't possible (offline, a blocked download, an unusual computer), it says so and uses
a Python 3.9 to 3.14 already on your computer instead (3.13 recommended; a brand-new Python such as 3.15 doesn't have
ready-built copies of all the packages yet, so the installer skips it). Already installed it before? Nothing to do:
re-running the installer keeps a working `.venv` as it is, and updates from the menu are unaffected. Don't delete
`.uv` by itself, because `.venv` depends on it; to start the install over, delete both `.venv` and `.uv` and run the
installer again.

**Mac or Linux** (Terminal, in the folder):
```bash
./install.sh
```
On **Linux**, use a desktop session: filing opens a browser window that you log in through. The installer also
checks that Chromium can start. On Debian/Ubuntu it installs the system libraries Chromium needs with apt (sudo asks
for your password). If it has to use your own Python, you may first need `sudo apt install python3-venv`. On other
distributions, if the installer says libraries are missing, install them with your package manager. Filing has been
tested live on Mac and Windows; on Linux, so far only by the automated tests.

**Windows:**
1. Put this folder somewhere outside OneDrive/Dropbox (e.g. `C:\Users\<you>\eforms-form1`): it will hold your
   personal records and a large browser profile that shouldn't sync.
2. In the folder, right-click > Open in Terminal, and run:
```
.\install.cmd
```
If the installer says it couldn't get its own Python and found none on your computer, install **Python 3.13** (not
the newest: 3.15 doesn't work with this yet, and it's what python.org's big Download button gives you now) and run it
again. Easiest way: on https://www.python.org/downloads/ click Download to get the **Python install manager**, install
it, then open a terminal and run `py install 3.13` (having 3.15 as well is fine). Or, from
https://www.python.org/downloads/windows/, any 3.13 or 3.14 release that has a "Windows installer (64-bit)"; tick
**"Add python.exe to PATH"** when installing.

### Making your 5320.23 template (once, trusts only)
You make one signed 5320.23 with placeholder caliber and serial; for each suppressor the helper copies it, replaces
the caliber and serial, and stamps the date you file.

At https://jakepro716.github.io/atf-5320-generator/ fill in a **single form** (not the CSV/batch mode):

1. **Form:** ATF Form 1.
2. **Applicant:** your trust's name and address. **Responsible person:** your own details.
3. **SSN:** optional. Whatever you enter is printed on every 5320.23 made from this template (and kept in `out/`);
   leaving it blank is the more private choice.
4. **Photo:** skip it; it isn't needed on the PDF (your photo is uploaded to eForms separately).
5. **Firearm:** type silencer; maker = your trust's name and address; model as you'll set it in the helper (e.g. N/A);
   **caliber `00`** and **serial `TEMPLATE`**. Fill these in; don't leave them blank, the helper looks for them.
6. **CLEO:** agency, official's name and title, and the agency's full mailing address.
7. **Questions, citizenship, place of birth:** answer them truthfully; they carry into every filing unchanged.
8. **Sign, date it, download** the **ATF copy** (the 2-page questionnaire) and, if you want the helper to make your
   CLEO notification packets, the **CLEO copy** too (see [CLEO copies](#cleo-copies-optional)).

On the first run of `./atf`, the helper asks for this PDF first (drag it into the window) and reads your answers
from it: trust name, date of birth, states, CLEO details and model come pre-filled, so you mostly press Enter (it
never reads the SSN). It also test-stamps the template: "✔ your 5320.23 template stamps correctly" means you're
set. Before your first filing, look at one result: Advanced > Regenerate a 5320.23 writes it to `out/`.

- Each filing re-stamps the signature date next to the signature you made once. If you'd rather sign fresh, remake
  the template in the generator before a batch (a couple of minutes), then in `./atf` choose Settings and answer
  **No** to "Keep your current 5320.23 template?".
- Remake it whenever something on it changes: your address, the model, the CLEO agency or address. (A new official
  at the same agency only needs Settings: the helper stamps the current official's name on every copy.)

### Other responsible persons (trusts)
eForms lists you (from your account) as the first responsible person. Everyone else your trust names as a responsible
person is added to each Form 1 with eForms' "Add Responsible Person", and each of them needs their own 5320.23.

1. Each of them makes **their own** template in the generator, the same way as yours (step list above) but with
   **their** details and the **CLEO where they live**, caliber `00`, serial `TEMPLATE`, signed by them.
2. In `./atf`, **Settings > Other responsible persons in the trust**, choose **Add a responsible person** and drag in
   their template. Their name, address, email, date of birth and place of birth are read from it (never the SSN);
   add their title in the trust, fingerprint file and photo. Change or remove them there too.
3. For each suppressor, their template gets the serial, caliber and filing date stamped like yours (their CLEO line
   is left as they made it). Make sure they agree to that, as you do for your own.

Filing then adds each of them on the responsible-persons page (typing their name and address, uploading their
5320.23, photo and fingerprints), reads the list back (their row is there, and nobody else), and the confirmation says
how many go on each form. If you choose to type SSNs, it pauses for each person's. It has been through a full
Practice run on the live portal, but not a real filing yet: do a Practice run (Advanced) first with your trust's
people and check their rows on the responsible-persons page.

### CLEO copies (optional)
Your CLEO gets a copy of each application: the Form 1 and each responsible person's 5320.23. The helper can make one
PDF per batch to print and mail, cover page first (your CLEO's address placed for a #10 window envelope), then for
each application its Form 1 copy and its 5320.23 copy.

- **The Form 1 copy:** eForms makes its own "CLEO Copy" pages of every submitted form. After a batch, in the same
  session, the helper opens each form it just filed (read-only, the same way Check approvals does) and keeps those
  pages. Nothing to set up; as an individual, that's your whole packet. An approved form's PDF no longer has them, so
  Advanced > Make CLEO packets gets missed ones only while the forms are still in process.
- **The 5320.23 copy (trusts):** download the generator's **CLEO copy** of your signed template along with the ATF copy,
  and add it in **Settings > CLEO copies of the 5320.23**. Like the ATF copy, it gets each suppressor's caliber and
  the filing date (and the current CLEO official's name). Each other responsible person can add theirs: they get a
  packet of their own for the CLEO where **they** live, to mail themselves.
- **Neither copy shows the serial number**: ATF leaves it off the CLEO's copies, and so does the packet (the cover
  page gives the number of applications and the date filed).
- **Several batches, one packet:** Settings > **CLEO packet after each batch** > "Later, when I ask". The copies are
  still saved after each batch; Advanced > Make CLEO packets then ticks every filed form that isn't in a packet yet.
- Without a CLEO copy set, filing works as before; the packet then has the Form 1 copies only, and Check my setup
  says no CLEO copy is made. Mailing it is up to you.

### First run, Check my setup and a practice run
Start it with `./atf` on a Mac, `.\atf.cmd` on Windows (always with the `.cmd`).

The first run asks whether you file through a trust or as an individual, then for your details, CLEO and files
(Settings; change them any time, including switching between trust and individual).

Then run **Settings > Check my setup**: without opening eForms, it checks that your settings are complete, every
file (fingerprints, photo, trust document, supporting documents, each person's) is there, readable, the right kind and
not an online-only OneDrive/iCloud copy, that each 5320.23 template (and CLEO copy, if you use one) stamps correctly,
and that the browser is installed. Run it again whenever something changes. (`./atf check-setup` shows the same with the file paths.)

**Before your first real batch, do a practice run:** add a suppressor (a test serial like `TEST1` is fine), then
Advanced > **Practice run**. It fills a whole Form 1 in eForms and shows the read-back table, then stops: it never
signs or submits. Every row should have a ✔. Afterwards remove the test row (Edit or remove a queued item) and
delete the draft in your eForms dashboard (drafts are also deleted after 90 days).

## Using it
Everything is in the menu (`./atf`). Questions that open the browser or file something take **y and then Enter** (a
key on its own doesn't count, so a stray keypress can't start anything). Ctrl-C is safe at any point: it logs you out
of eForms first (eForms allows one session at a time).

### Adding and editing suppressors and SBRs

#### Suppressors
- **Add suppressors**: asks how many (Enter = 1), then the (first) serial, caliber and overall length, suggesting the
  next serial and your last caliber and length. For several, it numbers them in sequence (e.g. A101 … A110) with the
  same caliber and length, shows the range to confirm, and adds nothing if any of those serials already exist.
- **Edit or remove a queued item**: fix a serial, caliber or length, or take it out of the queue. Filed and
  approved ones are your record of what was submitted, so they can't be changed here. **Several at once** (with two
  or more queued): tick them (space ticks one, `a` ticks all), then type the new caliber or
  overall length once, or remove them all from the queue, and confirm.

#### SBRs, SBSs and AOWs made from an existing receiver
You can queue and file Form 1s for short barreled rifles, short barreled shotguns, and any other weapons (AOWs) made
by modifying an existing receiver. The receiver must be one that was manufactured and serialized by a commercial
company (a commercial lower receiver, a pistol you're converting into an SBR, etc.). **SBRs made from a receiver you
finished yourself (from an 80% receiver or similar) aren't yet supported; file those by hand on eForms.**

**How to add one:**

1. Gather the information from the receiver itself—this is what appears as markings on it:
   - **Manufacturer:** the company that made and serialized the receiver (e.g. ANDERSON MANUFACTURING, COLT, SPIKES TACTICAL)
   - **Manufacturer's location:** city, state/province and country as marked on the receiver
   - **Serial number:** the receiver's serial number
   - **Model:** the model number or name as engraved (e.g. M4, ST-15)
   - **Caliber or gauge:** the one caliber or gauge you'll build in (a receiver marked MULTI: enter the caliber you'll build in, and put MULTI in the description)
   - **Barrel length:** measure from the front of the receiver to the tip of the muzzle (flash hider removed if detachable), in inches to one decimal place (e.g. 10.5)
   - **Overall length:** measure from the back of the receiver to the tip of the muzzle (flash hider removed), in inches to one decimal place
   - **Description:** optional (e.g. "PISTOL LOWER", "MULTI-CALIBER PLATFORM"). Leave it blank or type at most 100 characters.
   - **Photo of the markings:** optional (JPG or PNG, up to 3 MB). Include manufacturer, serial, model, and caliber as marked. This helps if markings are unclear on the PDF.

2. From the menu: **Add suppressors or an SBR** > **An SBR, SBS or AOW made from an existing receiver/firearm**.

3. The helper will ask for each piece of information. The prompts say how to measure barrel and overall length. If
   you have a photo, the helper will ask for it and check that it's the right size.

4. The row goes into your queue with the type (Short Barreled Rifle, Short Barreled Shotgun, or Any Other Weapon),
   ready to file alongside any suppressors you've queued.

**Editing an SBR, SBS, or AOW:**

- Select **Edit or remove a queued item**, pick the row, and change any field: manufacturer name, model, caliber,
  barrel length, overall length, description, or photo. The serial can't be changed (it's your record key). If you
  remove it, it's gone until you add it again.
- If the row is filed or approved, you can't change it here (it's your record of what was submitted).

**How it works with the inventory and phone page:**

- Each SBR, SBS and AOW shows in your inventory with its type, model, barrel and overall length, and status (queued,
  filed, approved, etc.). Once it's approved, it moves to the separate **SBRs and other NFA items** list (the menu
  calls it "Show another view" in Inventory).
- On your phone, an SBR, SBS or AOW shows the same details as a suppressor (type, model, barrel/overall length,
  approval date), but **it has no "Built" switch**: only suppressors can be marked as built. After approval, it's
  counted separately in the totals and tagged "SBR/SBS/AOW · …".
- With an inventory server: everything works the same; the server must be version 1.7.0 or later.

### Filing
- **File N queued items**: pick the rows you want to file (suppressors and/or SBRs/SBSs/AOWs), and say whether you want
  to type your SSN on each form. For suppressors, the helper makes each one's 5320.23, dated today. For SBRs/SBSs/AOWs,
  the original manufacturer's name and address are stamped on each person's 5320.23 (items 4a–4c of the form).
  
  One confirmation lists the batch (suppressors and SBRs separately) and says whether you're filing as your trust or as
  an individual (with your saved answers to questions 11.A-11.M); confirming is your "I affirm" and your OK to Sign &
  Submit each one once every check passes. A browser opens: log in (MFA included), wait for the eForms home page, press
  Enter; it checks you're really logged in before it starts.
  
  **For each queued item:**
  - **Suppressors** are filled as before: type, model, caliber, serial, overall length, and read back.
  - **SBRs/SBSs/AOWs** (new in 1.7.0):
    - The helper looks up the manufacturer by name on eForms (a few seconds). If eForms has that exact manufacturer in
      its list, it's picked automatically. If not, or if eForms lists several close names, the helper shows them in the
      terminal and asks you to pick one (or type another spelling to search again). It then picks and verifies it on
      the firearm page in eForms.
    - The model is picked from eForms' list for that manufacturer, preferring the exact spelling you entered (if
      "STAG-15" is on the list, it picks that, not "STAG 15"). If nothing matches exactly, it shows the closest models
      and asks. You can confirm one or search again. Only if you say to does it use "not in the list" (this tells ATF to
      check it by hand).
    - The caliber (or gauge) is then picked from eForms' list (this varies by manufacturer and model).
    - **Each answer is read back:** the type, model, caliber, serial, barrel length, and overall length are read from
      eForms' form and checked against what you entered. Only if everything matches does it continue.
  
  It then fills the applicant page (your answers and citizenship), uploads your fingerprints and photo, and the RP
  popup (the same as a suppressor). After that, the read-back table compares what eForms will certify with what you
  meant (all fields). Only if everything matches does it sign; then a yellow **"Your turn in the browser"** box: enter
  the emailed code, Verify, enter your PIN, Submit. The row is marked filed, and eForms gives you an application
  number.
  
  After the batch it saves each form's CLEO copy (suppressors and SBRs/SBSs/AOWs both show the CLEO copy pages from
  eForms) and makes the [CLEO packet](#cleo-copies-optional) to mail.
  
- **⚠ Resolve a pending row**: only if a confirmation was missed. Check the eForms dashboard, then say whether it was
  filed.

### Checking approvals
- **Check approvals on eForms**: read-only. After you log in (and press Enter) it lists your approved Form 1s, saves
  each one's PDF to `out/approved/` (only new ones on later runs), reads the serial, caliber and overall length (or
  barrel/overall length for SBRs/SBSs/AOWs) from each, and reports your suppressors: matching your records, differing
  (caliber/length), approved but not in your records, and filed but not approved yet. Everything else you've had
  approved on a Form 1 (SBR, SBS, AOW, destructive device, machinegun) goes into a separate list (`data/sbrs.csv`:
  type, caliber or gauge, model, barrel and overall length, approval date); a form whose type can't be read gets a
  warning instead of being recorded. Approvals are recorded in your inventory, and it offers to add approved suppressors
  that aren't in it yet (e.g. ones you filed before using this tool). Once an SBR/SBS/AOW you queued is approved, it
  leaves the queue and joins the SBR list. A suppressor with no filed date (filed before this tool) gets the date you
  signed it, item 9 of the approval; a recorded filed date is never changed.
- **Forms still in process:** Check approvals also reads your submitted/in process Form 1s, so a form you finished by
  hand on eForms is found by serial (suppressors, and SBRs and other items in your queue). A queued one is offered to
  be recorded as filed (filed date and eForm ID from the form); a *pending* one is flagged so you can resolve it as
  filed. eForms doesn't list the application number there: it's on the confirmation after you submit, so type it in
  under **Resolve a pending row** if you want it recorded.
- **Disapproved or returned forms:** while any suppressor is filed and waiting, Check approvals also looks for Form 1s
  that eForms lists as **disapproved** or **returned without action** (PDFs saved to `out/not-approved/`). Those
  suppressors are marked *disapproved*, and the home screen says so. Find out why (eForms has ATF's letter) and fix
  it first, or the new one will be disapproved too: for example, an address that doesn't match your trust document
  means a new 5320.23 template (Settings). Then file them again with **Advanced > Re-file**, which lists them
  first; each becomes a new application. Only the current filing counts: once a serial is filed again, its old
  disapproved form is ignored. Forms **returned for correction** are only reported (open them in eForms).
  Don't delete rows from `inventory.xlsx` or `out/submissions.csv` to re-file: the first is an export and the second
  a log, so neither changes your inventory.

### Your inventory
- **Inventory**: every queued item (suppressors and SBRs/SBSs/AOWs) in serial order (A1, A2 … A10) with type (for
  SBRs/etc.), caliber or gauge, length, status (queued, filed, approved, disapproved), filed date, approval date, how
  many days ATF took (or has taken so far), and a ⚠ for approvals with conditions. For suppressors, the inventory also
  shows whether it's built (with its design). Below the table: the median and average wait of the last 12 months'
  approvals. **Show another view** filters by Approved / In progress / Queued / Built / Approved, not built, or shows
  your other approved items (SBRs if that's all you have; "Other NFA items" if you have a mix of SBRs, SBSs, AOWs, or
  other types). From there you can also open any approved Form 1 PDF and **export to Excel** (`out/inventory_<date>.xlsx`,
  with a sheet for those items). The home screen shows a one-line summary.

### Builds
- **Record builds** (in Inventory): mark approved suppressors as built, with what each one is. Name them as a range
  and/or list (`A101-A110, A115`) or tick them in a list; it then asks the design of each one (typed in, e.g. "PCC
  Short"), shows them all, and saves when you confirm. Only approved suppressors can be marked built. The design can
  be changed, or the build record cleared, later.
- **Building one? Find the serial to use**: pick the caliber (from your inventory) and type the overall length of what
  you're building; it gives the first approved, not built serial of that caliber approved at that length **or longer**
  (an approval for 12" is good for a 5" build), lists the others that fit, and can record it as built right there.
  Calibers match exactly (`.22` = `22`); approvals with no recorded length are left out and named.

### On your phone
**Inventory > Open on my phone** (or `./atf serve`) shows your inventory in your phone's browser. Nothing to set up:
the helper shows a QR code, you scan it with your phone's camera (on the same Wi-Fi), and the page opens.

![Open on my phone](docs/screenshots/15-phone-qr.png)

<img src="docs/screenshots/13-phone-list.png" alt="Inventory on a phone" width="260"> <img src="docs/screenshots/14-phone-detail.png" alt="One suppressor on a phone" width="260">

- Search by typing a serial's digits on the number pad (`83` finds A083), or switch to letters (ABC) to search by
  design; filter (All, Built, Not built, Waiting, Queued, and SBRs or Other NFA); open one to see its details and its approval PDF.
- **For suppressors:** switch **Built** on or off with its design, for walking through your safes and bags.
- **For SBRs/SBSs/AOWs:** no Built switch (only suppressors track builds). The page shows the type, model, barrel and
  overall length. These items are counted separately in the inventory totals and tagged "SBR", "SBS", or "AOW" in the list.
- It works **only while you leave it open**: press Enter in the helper and the link stops working. Each time, the
  link carries a new key, so an old link or a photo of the QR code is no use later.
- It comes from your computer over your home Wi-Fi; nothing goes to the internet. If the phone can't connect, allow
  Python through your computer's firewall when it asks.
- On a wide screen (a tablet, another computer) the list and the details sit side by side. In Safari, Share > Add to
  Home Screen gives it an icon.

(If you'd like this page always available, on every phone, without the helper running: that's one of the things the
optional [inventory server](#optional-an-inventory-server) does.)

### Settings
- **All settings**: the setup questions again (trust or individual, your 5320.23 template, your details, CLEO,
  firearm, files). Everything is pre-filled; press Enter to keep each answer.
- **Other responsible persons in the trust** (trusts): add, change or remove them.
- **CLEO copies of the 5320.23** (trusts): add, replace or remove the CLEO copy of each person's template.
- **CLEO packet after each batch**: on (the default), or later, for one packet covering several batches.
- **Where your inventory lives**: this computer, or your own [inventory server](#optional-an-inventory-server).
- **Backups**: choose a backup folder on a USB drive or a cloud folder; see [Backups](#backups).
- **Check my setup**: see [above](#first-run-check-my-setup-and-a-practice-run).

### Advanced
- **Advanced**: **practice run** (fills a form in eForms and stops before signing; nothing is submitted, the row
  stays queued); preview the steps without a browser; regenerate a 5320.23 with another date (trusts); **make CLEO
  packets** for forms already filed (while they're still in process); re-file a disapproved or filed row; capture portal pages if ATF changes
  the site.
- The plain command line is still underneath: `./atf fill-form1 --help` (Windows: `.\atf.cmd fill-form1 --help`).

## Your records and where they live
`data/suppressors.csv` is your inventory, one row per queued or filed item (suppressor, SBR, SBS, or AOW): type (blank
for suppressors), caliber or gauge, serial, overall length, barrel length (for SBRs/etc.), status, application number,
filed date, approval date, eForm ID, control number, any approval conditions, and whether it's built (with its design,
for suppressors only). The app keeps it up to date; you can also open it in Excel (close it again before filing).
`out/submissions.csv` is a log of every filing. `out/approved/` holds your approved Form 1 PDFs, and `out/cleo/` the
CLEO copies and the packets (`CLEO packet <date> <time>.pdf`).

Everything personal lives in `data/`, `forms/`, `out/` and `.browser-profile/` (your logged-in session), which are
never committed. **Never zip or copy this folder to share it**; share the git repository instead. (With the optional
[inventory server](#optional-an-inventory-server), your inventory and approval PDFs live on that machine, at home.)

### Backups
These files are the only copy of your records, so the helper backs them up by itself:
- **On this computer:** on each day your records change (inventory, settings, filing log), a small ZIP of them goes in
  `out/backups/` (`records-<date>.zip`, the last 60 days). That undoes a bad change, but not a dead computer.
- **Dated backups don't show when something was built.** Those ZIPs leave out what you've built. The current builds are
  kept in one undated file, `out/backups/builds.csv`, and filled in again if you put a ZIP's records back. So you can't
  go back to an earlier day's builds.
- **In a backup folder** (Settings > Backups): choose a folder on a USB drive or in iCloud Drive, OneDrive, Dropbox...
  Everything is copied into an `eForms Form 1 backup` folder there: your records, settings, 5320.23 templates,
  approval PDFs, CLEO copies, and the fingerprint, photo and trust files your settings use. After the first copy,
  only what's new or changed is copied, whenever the menu is open and the folder is there. Nothing is ever deleted
  from it. If the folder hasn't been reachable for a week, the home screen says so.
- It holds personal files (fingerprints, signed 5320.23s): keep that folder private.
- **Putting it back** on a new computer: install the helper, then copy the `data`, `forms` and `out` folders from the
  backup's `files` folder into the helper's folder. The `README.txt` in the backup folder says the same.

## Optional: an inventory server
**Not needed, and most people won't want it.** Everything above works without it.

If you'd like your inventory in one central place on an always-on machine at home (a Proxmox container, Docker, any
Linux box), the helper can keep it on your own **inventory server** (a small database program you run yourself)
instead of in `data/suppressors.csv`. What you get: daily backups and restore, a history of every change (but never
when something was built), rules the database enforces itself, the same inventory on every paired phone and computer,
and its own always-on phone page. Filing and Check approvals still run on your computer, with extra safety checks;
your settings, templates and files never leave it. It works on your home network alone (no internet, no VPN needed),
you can try it with made-up data first, and you can move your inventory back at any time.

Why you might (or might not) want it and what it does: **[server/README.md](server/README.md)**. Installing it:
with **Docker Compose** on a NAS or any machine that runs Docker ([server/DOCKER.md](server/DOCKER.md)), or in a
**Proxmox** container ([server/LXC.md](server/LXC.md)).

### Connecting the helper
Settings > **Where your inventory lives** > Connect to my server: its address, a fingerprint to compare, a pairing
code. Then **Move this computer's inventory to the server** (**Try it first** changes nothing; moving only happens if
every field and every approval PDF arrives exactly). The home screen then says "On your server", and everything in the
menu works on the server's inventory. Switching back offers to copy the server's inventory to this computer first.

### The server's phone page
The server serves the same page as [On your phone](#on-your-phone), but **always**, at `https://<the server's
address>:8765`, for every phone you pair, whether or not your computer is on. It also shows each suppressor's history,
updates by itself when anything changes (on another phone or the helper), and has a Devices page. Set it up once per
phone:

1. **Open the address.** The first time, the browser warns that the connection isn't private (the server has its own
   certificate). On an iPhone: Show Details, then visit this website.
2. **Trust the server, once** (optional, but it stops that warning for good): open **Trust this server on this
   device** and follow it. Download the certificate. On an iPhone, Settings > Profile Downloaded > Install, **then
   turn it on** in Settings > General > About > Certificate Trust Settings > ATF inventory server CA (installing alone
   isn't enough). On Android, install it as a CA certificate under Settings > Security. Close the tab and open the
   address again.
3. **Pair it**: enter a 6-digit code made under **Devices > Add a device** on a phone that's already paired (or with
   `atf-server pair-code` on the server, for the first one). Give it a name you'll recognise.

<img src="docs/screenshots/16-server-pair.png" alt="Pairing a phone with the server, Trust this server open" width="260"> <img src="docs/screenshots/17-server-detail.png" alt="A suppressor with its history" width="260"> <img src="docs/screenshots/18-server-devices.png" alt="Devices, with a pairing code" width="260">

- **Devices** lists every paired phone and computer; **Remove** (tap twice) cuts one off at once, for a lost phone.
- A browser pairs per address: if you also reach the server another way (for example through your own VPN), pair
  there too.
- **History** lists what happened to a suppressor and from which device. When something was built is never recorded:
  only whether it's built, and its design.
- Away from home it works only if you add your own VPN; nothing needs one.

## Troubleshooting
- Start with **Settings > Check my setup**: most problems before a filing (a moved or online-only file, a template
  that doesn't stamp, a missing browser) show up there.
- "The browser isn't logged in to eForms yet": you pressed Enter before the login (MFA included) finished. Finish
  logging in until your eForms home page shows, then press Enter again (or type q to stop).
- "Another user is logged in": a previous run didn't log out; wait ~15-30 min or log out in the other browser.
- "no dialog said 'Valid EBTS Package'": eForms didn't confirm your fingerprint file within 60 seconds, so nothing is
  submitted. Check the message in the browser; on Windows, make sure the `.eft` isn't an online-only OneDrive file.
- A ✖ in the read-back table: eForms shows something other than what you meant, so it doesn't sign. Look at that
  field in the browser.
- A step fails: the browser stays open on that page; press Enter to log out. Check the eForms dashboard before filing
  that serial again. If ATF changed the site, the selectors in `config/mapping.yaml` need updating (see CLAUDE.md).
- The CLEO packet says a Form 1 copy is missing: eForms didn't show that form under "Submitted/In process" right
  after filing. Advanced > Make CLEO packets tries again; it works only while the form is still in process.
- Windows: if a step says a file is in use, close `suppressors.csv` in Excel and try again.
- Phone page from the helper doesn't load: same Wi-Fi? Allow Python through the computer's firewall.
- With an inventory server: [server/README.md](server/README.md) covers what happens when it can't be reached.

## License
MIT (see [LICENSE](LICENSE)): use, change and share it freely; it comes as is, with no warranty. The PDF library it
installs, PyMuPDF, has its own license (AGPL-3.0); that matters only if you bundle it into something you distribute.
