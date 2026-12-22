#!/usr/bin/env python3
"""Menu interface for the eForms Form 1 helper. Run ./atf (no arguments).
./atf <command> ... runs the plain CLI in atf.py instead (fill-form1, fill-5320, inspect, fields)."""
import os
import re
import subprocess
import sys
import traceback
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("PROMPT_TOOLKIT_NO_CPR", "1")  # some terminals (e.g. IDE panes) can't answer cursor queries; skip the warning
import questionary
import yaml
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.padding import Padding
from rich.panel import Panel
from rich.table import Table

import atf
import remote
import update

con = Console(highlight=False)
STATUS = {"approved": "[green]✔ approved[/]", "filed": "[blue]● filed[/]", "pending": "[bold yellow]⚠ pending[/]",
          "": "[cyan]○ queued[/]", "disapproved": "[bold red]✖ disapproved[/]"}
IN_PROGRESS = ("filed", "pending")
SHOW_FILED = 5  # most recent filed rows shown on the home screen


def short(num):
    """Last 4 digits of an ATF application number (the screen gets shared; full numbers stay in the CSVs)."""
    num = str(num or "")
    return f"…{num[-4:]}" if num.isdigit() and len(num) > 4 else num


def _drop_typeahead():
    """Throw away keys typed before a prompt appeared, so they can't answer it. E.g. an Enter pressed after 'y' on
    "Open the browser?" used to answer "Log in ... then press Enter" at once, before the user had logged in."""
    try:
        if os.name == "nt":
            import msvcrt
            while msvcrt.kbhit():
                msvcrt.getwch()
        elif sys.stdin.isatty():
            import termios
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
    except Exception:  # not a console (tests, pipes): nothing to drop
        pass


# ---------- Live output for a filing run (replaces atf.emit / atf.ask) ----------
class Progress:
    """Turns the engine's events into a ticked list of pages, a read-back table and a code/PIN banner."""

    def __init__(self):
        self.verbose, self.section, self.status, self.reads = False, None, None, []

    def _stop(self):
        if self.status:
            self.status.stop()
            self.status = None

    def _start(self, text):
        self._stop()
        self.status = con.status(text, spinner="dots")
        self.status.start()

    def _close(self, mark="[green]✔[/]"):
        """End the current page: tick it off and show any read-back results collected on it."""
        self._stop()
        if self.section and mark:
            con.print(f"  {mark} {escape(self.section)}")
        self.section = None
        if self.reads:
            t = Table(box=box.SIMPLE_HEAD, padding=(0, 1))
            for col in ("Field", "Expected", "Portal shows", ""):
                t.add_column(col)
            for label, want, got, ok in self.reads:
                t.add_row(escape(label), escape(want), escape(got), "[green]✔[/]" if ok else "[bold red]✖ MISMATCH[/]")
            con.print(Padding(t, (0, 0, 0, 4)))
            self.reads = []

    def emit(self, kind, text, **d):
        msg = escape(text.strip("\n").strip("* ").strip())
        if kind == "section":
            self._close()
            self.section = d["name"]
            self._start(f"[cyan]{escape(d['name'])}[/]…")
        elif kind == "step":
            if self.verbose:
                con.print(f"      [dim]{msg}[/]")
        elif kind == "expect":
            if d.get("private"):  # e.g. the trust name: checked, but not printed
                self.reads.append((d["label"], "(hidden)", "matches" if d["ok"] else "differs (see browser)", d["ok"]))
            else:
                self.reads.append((d["label"], d["want"], d["got"], d["ok"]))
        elif kind == "row":
            self._close()
            con.print()
            con.rule(f"[bold]{escape(d['serial'])}[/]  ·  caliber {escape(d['caliber'])}")
        elif kind == "banner":
            self._close()
            con.bell()
            con.print(Panel("[bold]1.[/] Enter the 6-digit code from your email, click [bold]Verify[/]\n"
                            "[bold]2.[/] Enter your eForms PIN, click [bold]Submit[/]",
                            title="✋ Your turn in the browser", border_style="yellow", expand=False, padding=(1, 3)))
            self._start("[yellow]Waiting for the confirmation (up to 15 min)…[/]")
        elif kind == "done":
            self._close()  # tick off Certify before the Filed line
            con.print(f"  [bold green]✔ Filed: application #{escape(short(d['number']))}[/]")
        elif kind == "error":
            self._close(mark="[red]✖[/]")
            con.print(f"  [bold red]✖ {msg}[/]")
        elif kind == "warn":
            con.print(f"  [yellow]⚠ {msg}[/]")
        else:
            con.print(f"    [dim]{msg}[/]")

    def ask(self, prompt):
        section = self.section
        self._stop()
        _drop_typeahead()
        try:
            return con.input(f"  [bold yellow]›[/] {escape(prompt.strip())} ")
        finally:
            if section and self.section == section:
                self._start(f"[cyan]{escape(section)}[/]…")

    def finish(self):
        self._close()


P = Progress()


# ---------- Screens ----------
def queue_table(rows, only=None, title=None):
    t = Table(box=box.ROUNDED, header_style="bold", title=title, title_justify="left", border_style="blue")
    for col in ("Serial", "Caliber", "Length", "Status", "Application #"):
        t.add_column(col)
    idx = range(len(rows)) if only is None else only
    if only is None:
        done = [i for i in idx if rows[i]["status"] not in ("", "pending")]
        hidden = set(done[:-SHOW_FILED])
        if hidden:
            t.add_row(f"[dim]… {len(hidden)} earlier[/]", "", "", "[dim](Inventory)[/]", "")
        idx = [i for i in idx if i not in hidden]
    for i in idx:
        r = rows[i]
        kind = f" [magenta]{escape(atf.nfa_short(r['type'].upper()))}[/]" if atf.is_nfa_row(r) else ""
        t.add_row(escape(r["serial_number"]) + kind, escape(r["caliber"]), escape(r["overall_length"]), STATUS.get(r["status"], escape(r["status"])),
                  escape(short(r["application_number"])))
    return t


def summary(rows):
    nfa_queue = [r for r in rows if atf.is_nfa_row(r)]
    rows = [r for r in rows if not atf.is_nfa_row(r)]
    n = lambda *st: sum(1 for r in rows if r["status"] in st)  # noqa: E731
    built = sum(1 for r in rows if atf.is_built(r))
    parts = [f"[bold]{len(rows)}[/] suppressors", f"[green]{n('approved')} approved[/]"] + ([f"[green]{built} built[/]"] if built else []) + [
             f"[blue]{n(*IN_PROGRESS)} in progress[/]", f"[cyan]{n('')} queued[/]"] + ([f"[red]{n('disapproved')} disapproved[/]"] if n("disapproved") else [])
    sbrs = atf.load_sbrs()
    return " · ".join(parts + ([f"[magenta]{escape(atf.nfa_counts(sbrs))}[/]"] if sbrs else [])
                      + ([f"[magenta]{len(nfa_queue)} other NFA item{'s' if len(nfa_queue) != 1 else ''} queued or in progress[/]"]
                         if nfa_queue else []))


INSTAGRAM = "https://www.instagram.com/sk360.3d2a/"


def home(rows):
    con.clear()
    # Its own line, not the table's title: that wraps at the table's width. No trust name: the screen gets shared.
    con.print(f"[bold]eForms Form 1[/] [dim]v{atf.__version__} · Helped you out? Follow "
              f"[link={INSTAGRAM}]@sk360.3d2a[/link] on Instagram[/]", soft_wrap=True, highlight=False)
    con.print(queue_table(rows))
    con.print(f"  {summary(rows)}")
    rejected = sum(1 for r in rows if r["status"] == "disapproved")
    if rejected:
        con.print(f"  [red]✖ {rejected} Form 1{'s' if rejected != 1 else ''} disapproved by ATF: fix why, then file "
                  f"{'them' if rejected != 1 else 'it'} again (Advanced > Re-file).[/]")
    server_line()
    new = update.available()
    if new:
        con.print(f"  [cyan]⬆ Version {escape(new['version'])} is out (you have {atf.__version__}): "
                  "choose Update in the menu below.[/]")


def server_line():
    """With an inventory server: where the data came from (or that it's the offline copy). Nothing without one."""
    if not atf.server_settings():
        return
    st = atf.SERVER_STATE
    if st.get("online"):
        con.print(f"  [dim]On your server ({escape(st.get('address') or '')})[/]")
    elif st.get("seen"):
        con.print(f"  [yellow]⚠ Your server can't be reached: this is the last data seen ({escape(st['seen'])}), read-only.[/]"
                  f"\n  [dim]{escape(st.get('problem') or '')}[/]")
    for e in atf.outbox():  # filing results the server hasn't confirmed yet
        con.print(f"  [bold yellow]⚠ The filing result for {escape(e['serial'])} (#{escape(short(e['number']))}) hasn't reached "
                  "your server yet:[/] kept on this computer and sent again automatically. Filing waits until it has."
                  + (f"\n    [dim]{escape(e['problem'])}[/]" if e.get("problem") else ""))


def days_cell(r):
    """How long ATF took (filed -> approved), or "N so far" while it's waiting."""
    n = atf.wait_days(r)
    if n is None:
        return ""
    return str(n) if r["status"] == "approved" else f"[dim]{n} so far[/]"


def wait_line(rows):
    """One line on how long approvals take, from the filed and approved dates; "" without any."""
    w = atf.approval_waits(rows)
    if not w:
        return ""
    spread = f" ({w['shortest']}–{w['longest']})" if w["shortest"] != w["longest"] else ""
    which = "in the last 12 months" if w["recent"] else "in your records"
    return (f"[dim]Filed → approved:[/] median [bold]{w['median']}[/] days, average {w['average']}{spread} "
            f"[dim]· {w['count']} approval{'s' if w['count'] != 1 else ''} {which}[/]")


def inventory_table(rows, title):
    t = Table(box=box.ROUNDED, header_style="bold", title=title, title_justify="left", border_style="blue")
    for col in ("Serial", "Caliber", "Length", "Status", "Filed", "Approved", "Days", "Built", "App # / eForm"):
        t.add_column(col, justify="right" if col == "Days" else "left")
    for r in sorted(rows, key=lambda r: atf.serial_key(r["serial_number"])):
        when = r["approved_date"] + (" [yellow]⚠ conditions[/]" if r["conditions"] else "") if r["status"] == "approved" else ""
        ident = short(r["application_number"]) or (f"eForm {short(r['eform_id'])}" if r["eform_id"] else "")
        kind = f" [magenta]{escape(atf.nfa_short(r['type'].upper()))}[/]" if atf.is_nfa_row(r) else ""
        t.add_row(escape(r["serial_number"]) + kind, escape(r["caliber"]), escape(r["overall_length"]), STATUS.get(r["status"], escape(r["status"])),
                  escape(r["filed_date"]), when, days_cell(r), "[green]✔[/]" if atf.is_built(r) else "", escape(ident))
    return t


def build_table(rows, title):
    """Approved suppressors, built or not, and what each one is (for the Built / Approved, not built views)."""
    t = Table(box=box.ROUNDED, header_style="bold", title=title, title_justify="left", border_style="blue")
    for col in ("Serial", "Caliber", "Length", "Approved", "Days", "Built", "Design"):
        t.add_column(col, justify="right" if col == "Days" else "left")
    for r in sorted(rows, key=lambda r: atf.serial_key(r["serial_number"])):
        t.add_row(escape(r["serial_number"]), escape(r["caliber"]), escape(r["overall_length"]), escape(r["approved_date"]), days_cell(r),
                  "[green]✔ built[/]" if atf.is_built(r) else "[dim]not built[/]", escape(r["design"]))
    return t


def sbr_table(rows, title):
    """Same look as the suppressor inventory, for the other NFA types (SBRs, SBSs, ...); they add Type, Model and Barrel.
    They come only from approvals (always approved, no filed date), so there is no Filed or waiting column."""
    t = Table(box=box.ROUNDED, header_style="bold", title=title, title_justify="left", border_style="blue")
    for col in ("Serial", "Type", "Caliber/gauge", "Model", "Barrel", "Length", "Status", "Approved", "eForm"):
        t.add_column(col)
    for r in sorted(rows, key=lambda r: atf.serial_key(r["serial_number"])):
        t.add_row(escape(r["serial_number"]), escape(atf.nfa_short(r["type"])), escape(r["caliber"]), escape(r["model"]), escape(r["barrel_length"]),
                  escape(r["overall_length"]), STATUS["approved"],
                  escape(r["approved_date"]) + (" [yellow]⚠ conditions[/]" if r["conditions"] else ""),
                  f"eForm {escape(short(r['eform_id']))}" if r["eform_id"] else "")
    return t


def sbr_summary(sbrs):
    return f"[bold]{escape(atf.nfa_counts(sbrs))}[/] · [green]{len(sbrs)} approved[/]"


def inventory_flow():
    view = "all"
    filters = {"all": ("All", lambda r: True), "approved": ("Approved", lambda r: r["status"] == "approved"),
               "progress": ("In progress", lambda r: r["status"] in IN_PROGRESS), "queued": ("Queued", lambda r: r["status"] == ""),
               "built": ("Built", atf.is_built), "unbuilt": ("Approved, not built", lambda r: r["status"] == "approved" and not atf.is_built(r))}
    while True:
        rows = atf.load_rows()
        con.clear()
        if view == "sbrs":
            sbrs = atf.load_sbrs()
            con.print(sbr_table(sbrs, f"[bold]Inventory[/] · {atf.nfa_label(sbrs)} ({len(sbrs)})"))
            con.print(f"  {sbr_summary(sbrs)}")
            cond, where = [r["serial_number"] for r in sbrs if r["conditions"]], "on your server" if atf.server_settings() else "in data/sbrs.csv"
        else:
            name, keep = filters[view]
            shown = [r for r in rows if keep(r)]
            table = build_table if view in ("built", "unbuilt") else inventory_table
            con.print(table(shown, f"[bold]Inventory[/] · {name} ({len(shown)})"))
            con.print(f"  {summary(rows)}")
            if wait_line(rows):
                con.print(f"  {wait_line(rows)}")
            cond = [r["serial_number"] for r in shown if r["status"] == "approved" and r["conditions"]]
            where = "in data/suppressors.csv"
        if atf.server_settings():
            where = "on your server"
            server_line()
        if cond:
            con.print(f"  [yellow]⚠ approved with conditions: {escape(', '.join(cond))}[/] [dim](conditions are {where})[/]")
        views = [questionary.Choice(label, key) for key, (label, _) in filters.items() if key != view]
        if view != "sbrs" and atf.load_sbrs():
            views.append(questionary.Choice(atf.nfa_label(atf.load_sbrs()), "sbrs"))
        choices = [questionary.Choice("Show another view…", "show")]
        server = atf.server_settings()  # with a server, its own page is the phone's
        if any(r["status"] == "" for r in rows):
            choices.append(questionary.Choice("Edit or remove a queued item", edit_queued_flow))
        if any(r["status"] == "approved" for r in rows):
            choices.append(questionary.Choice("Record builds", builds_flow))
            choices.append(questionary.Choice("Open an approved PDF", open_approved_flow))
        if not server:
            choices.append(questionary.Choice("Open on my phone (same Wi-Fi)", phone_flow))
        choices.append(questionary.Choice("Export to Excel", export_flow))
        what = questionary.select("Inventory:", choices=choices + [questionary.Choice("Back", "back")]).ask()
        if what in (None, "back"):
            return
        if what == "show":
            view = questionary.select("Show:", choices=views + [questionary.Choice("Back", view)]).ask() or view
        else:
            what()


def phone_flow():
    """Serve the inventory to a phone on the same Wi-Fi until Enter. The QR code and link carry this run's key."""
    import phone
    server, link = phone.start(on_event=lambda text: con.print(f"  [green]✔[/] Phone: {escape(text)}"))
    try:
        qr = phone.qr_text(link)
        con.print(Panel((escape(qr) if qr else "") + f"\nScan it with your phone's camera, or open:\n[bold]{escape(link)}[/]\n\n"
                        "Your phone must be on the same Wi-Fi. The page can mark approved suppressors built (or clear that);\n"
                        "everything else is view only. The link stops working when you press Enter here.\n"
                        "[dim]Safari: Share > Add to Home Screen. If nothing loads, allow Python through the firewall.[/]",
                        title="Your inventory on your phone", border_style="cyan", expand=False))
        con.input("[dim]Press Enter to stop sharing…[/] ")
    finally:
        server.shutdown()
        server.server_close()


def open_file(path):
    """Open a file in the OS default app (PDF viewer, Excel)."""
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    elif os.name == "nt":
        os.startfile(str(path))  # noqa: S606 (Windows only)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


def edit_queued_flow():
    """Change or remove a QUEUED row. Filed/approved rows are the record of what was submitted, so they stay locked."""
    rows = atf.load_rows()
    queued = sorted((i for i, r in enumerate(rows) if r["status"] == ""), key=lambda i: atf.serial_key(rows[i]["serial_number"]))
    if not queued:
        con.print("  Nothing is queued.")
        return pause()
    choices = [questionary.Choice(f"{rows[i]['serial_number']}  (caliber {rows[i]['caliber']}, {rows[i]['overall_length'] or '?'}\")", i)
               for i in queued]
    if len(queued) > 1:
        choices.insert(0, questionary.Choice("Several at once: tick them, then change the caliber or length, or remove them", "many"))
    i = questionary.select("Which queued item?", choices=choices + [questionary.Choice("Back", "back")]).ask()
    if i in (None, "back"):
        return
    if i == "many":
        return _edit_many_queued(rows, queued)
    r = rows[i]
    nfa = atf.is_nfa_row(r)
    unit = "Gauge" if (r.get("unit") or "").upper() == "GAUGE" else "Caliber"
    fields = [("serial_number", "the serial"), ("caliber", "the " + unit.lower()), ("overall_length", "the overall length")]
    if nfa:  # an SBR etc.: everything typed from the receiver's markings can be corrected before filing
        fields += [("mfr_name", "the manufacturer"), ("mfr_address", "the manufacturer's city and state"),
                   ("mfr_country", "the manufacturer's country"), ("model", "the model"),
                   ("barrel_length", "the barrel length"), ("description", "the description"), ("photo", "the markings photo"),
                   ("documents", "its documents")]
    what = questionary.select(f"{r['serial_number']}:", choices=[questionary.Choice(f"Change {t}", k) for k, t in fields] + [
        questionary.Choice("Remove it from the queue", "remove"), questionary.Choice("Back", "back")]).ask()
    if what in (None, "back"):
        return
    if what == "remove":
        if questionary.confirm(f"Remove {r['serial_number']} from the queue?", default=False).ask():
            atf.remove_queued(r["serial_number"], r.get("version"))
            con.print(f"  [green]✔[/] Removed {escape(r['serial_number'])}")
            pause()
        return
    if what == "documents":
        return _edit_row_documents(r)
    others = {x["serial_number"].upper() for j, x in enumerate(rows) if j != i}
    need = lambda v: bool(v.strip()) or "Required"  # noqa: E731
    check = {"serial_number": lambda v: (bool(v.strip()) or "Enter a serial number") if v.strip().upper() not in others
             else "That serial is already in the list",
             "caliber": _one_caliber if nfa else (lambda v: bool(v.strip()) or "Enter a caliber"), "overall_length": _inches,
             "mfr_name": need, "mfr_address": need, "mfr_country": need, "model": need, "barrel_length": _inches,
             "description": _nfa_description, "photo": lambda v: True}[what]
    label = {"serial_number": "Serial number (exactly as engraved):" if nfa else "Serial number:",
             "caliber": f"{unit} (one only):" if nfa else "Caliber:",
             "overall_length": "Overall length in inches (stock fully extended):" if nfa else "Overall length (inches):",
             "mfr_name": "Manufacturer's name as marked on the receiver:",
             "mfr_address": "Manufacturer's city and state as marked:", "mfr_country": "Manufacturer's country:",
             "model": "Model as engraved on the receiver (none marked: the maker's model name, or N/A):",
             "barrel_length": "Barrel length in inches:",
             "description": f"Description ({atf.DESCRIPTION_MAX} characters max; Enter on an empty line = none):",
             "photo": "Photo of the receiver's markings (JPG/PDF up to 3 MB; drag it here; empty = none):"}[what]
    v = questionary.text(label, default=r.get(what) or "", validate=check).ask()
    if v is None:
        return
    v = v.strip()
    if what == "photo":
        v = _clean_path(v) if v else ""
    elif nfa and what in ("mfr_name", "mfr_address", "mfr_country", "model", "description"):
        v = v.upper()  # as add_nfa_flow saves them
    probs = atf.nfa_row_problems(dict(r, **{what: v})) if nfa else []
    if probs:
        con.print("  [bold red]✖ " + escape("; ".join(probs)) + "[/]")
        return pause()
    atf.edit_queued(r["serial_number"], {what: v}, r.get("version"))
    r[what] = v
    con.print(f"  [green]✔[/] Updated {escape(r['serial_number'])}")
    pause()


def _nfa_description(v):
    return len(v.strip()) <= atf.DESCRIPTION_MAX or f"{len(v.strip())} characters: {atf.DESCRIPTION_MAX} max"


def _ask_row_document(docs, photo=""):
    """One more document for a queued SBR: {"path", "description"}, or None if cancelled. Checked as it's typed."""
    names = {Path(x).name.lower() for x in [d["path"] for d in docs] + [photo] if x}

    def check(s):
        path = _clean_path(s)
        if not s.strip():
            return "Required (drag the file into this window; Ctrl-C to go back)"
        if Path(path).name.lower() in names:
            return "This item already has a file with that name"
        return atf.document_problem(path) or True
    path = questionary.path("  File (drag it here):", validate=check).ask()
    if path is None:
        return None
    desc = questionary.text("  Short description (e.g. PLANS FOR THIS BUILD):", validate=lambda v: bool(v.strip()) or "Required").ask()
    return None if desc is None else {"path": _clean_path(path), "description": desc.strip().upper()}


def _docs_line(docs):
    """Descriptions, not file names: this shows on screens people share."""
    return ", ".join(d["description"] for d in docs)


def _edit_row_documents(r):
    """Edit a queued item > its documents: add or remove this serial's own supporting documents."""
    try:
        docs = atf.row_documents(r)
    except ValueError:
        con.print("  [yellow]The saved documents can't be read; choose them again.[/]")
        docs = []
    if docs:
        con.print("  Uploaded with this one: " + escape(_docs_line(docs)))
    else:
        con.print("  [dim]No documents: nothing is uploaded with this one" + (" but its markings photo" if r.get("photo") else "") + ".[/]")
    what = questionary.select(f"Documents for {r['serial_number']}:", choices=[questionary.Choice("Add a document", "add")] + [
        questionary.Choice(f"Remove {d['description']} ({Path(d['path']).name})", n) for n, d in enumerate(docs)] + [
        questionary.Choice("Back", "back")]).ask()
    if what in (None, "back"):
        return
    if what == "add":
        doc = _ask_row_document(docs, r.get("photo") or "")
        if doc is None:
            return
        docs.append(doc)
    else:
        docs.pop(what)
    text = atf.documents_text(docs)
    probs = atf.nfa_row_problems(dict(r, documents=text)) if what == "add" else []  # removing is always allowed
    if probs:
        con.print("  [bold red]✖ " + escape("; ".join(probs)) + "[/]")
        return pause()
    atf.edit_queued(r["serial_number"], {"documents": text}, r.get("version"))
    con.print(f"  [green]✔[/] Updated {escape(r['serial_number'])}: " + (escape(_docs_line(docs)) if docs else "no documents"))
    pause()


def _edit_many_queued(rows, queued):
    """Tick several queued rows, then type the new caliber (or overall length) once, or remove them all; one confirmation."""
    picked = _checkbox("Which ones? (space to tick, a = all, Enter to continue, Esc to go back):", choices=[
        questionary.Choice(f"{rows[i]['serial_number']}  (caliber {rows[i]['caliber']}, {rows[i]['overall_length'] or '?'}\")", i)
        for i in queued]).ask()
    if not picked:
        return
    sel = [rows[i] for i in picked]
    what = questionary.select(f"What to do with these {len(sel)}?", choices=[
        questionary.Choice("Change the caliber", "caliber"), questionary.Choice("Change the overall length", "overall_length"),
        questionary.Choice("Remove them from the queue", "remove"), questionary.Choice("Back", "back")]).ask()
    if what in (None, "back"):
        return
    if what == "remove":
        return _remove_many_queued(sel)
    nfa = any(atf.is_nfa_row(r) for r in sel)
    same = {r[what] for r in sel}
    check = _inches if what == "overall_length" else (_one_caliber if nfa else (lambda v: bool(v.strip()) or "Enter a caliber"))
    label = "Overall length (inches):" if what == "overall_length" else ("Caliber (one only):" if nfa else "Caliber:")
    v = questionary.text(label, default=same.pop() if len(same) == 1 else "", validate=check).ask()
    if v is None:
        return
    v = v.strip()
    probs = [f"{r['serial_number']}: {'; '.join(p)}" for r in sel if atf.is_nfa_row(r)
             for p in [atf.nfa_row_problems(dict(r, **{what: v}))] if p]
    if probs:
        con.print("  [bold red]✖ " + escape(" | ".join(probs)) + "[/]")
        return pause()
    t = Table(box=box.ROUNDED, header_style="bold", border_style="blue")
    for col in ("Serial", "Now", "Becomes"):
        t.add_column(col)
    for r in sel:
        t.add_row(escape(r["serial_number"]), escape(r[what] or "?"), escape(v))
    con.print(t)
    if not questionary.confirm(f"Change {'the ' + what.replace('_', ' ')} of these {len(sel)}?", default=True).ask():
        return
    serials = [r["serial_number"] for r in sel]
    failed = atf.edit_queued_many(serials, {what: v}, {r["serial_number"]: r.get("version") for r in sel})
    done = [s for s in serials if s not in failed]
    if done:
        con.print(f"  [green]✔[/] Updated {len(done)}: {escape(_names(rows, [i for i in picked if rows[i]['serial_number'] in done]))}")
    for s, why in failed.items():
        con.print(f"  [red]✖ {escape(s)} not changed: {escape(why)}[/]")
    pause()


def _remove_many_queued(sel):
    """Remove the ticked queued rows after one confirmation that names every serial."""
    serials = [r["serial_number"] for r in sel]
    con.print(f"  To remove: {escape(', '.join(serials))}")
    if not questionary.confirm(f"Remove these {len(sel)} from the queue? This can't be undone here.", default=False,
                               auto_enter=False).ask():
        return
    failed = atf.remove_queued_many(serials, {r["serial_number"]: r.get("version") for r in sel})
    if len(failed) < len(serials):
        con.print(f"  [green]✔[/] Removed {len(serials) - len(failed)}")
    for s, why in failed.items():
        con.print(f"  [red]✖ {escape(s)} not removed: {escape(why)}[/]")
    pause()


def _ask_design(default="", serial=""):
    """What it is (e.g. "PCC Short"), typed each time. Returns the text, or None if cancelled."""
    v = questionary.text(f"Design of {serial} (what it is, e.g. PCC Short):" if serial else "Design (what it is, e.g. PCC Short):",
                         default=default).ask()
    return None if v is None else v.strip()


def builds_flow():
    """Record which approved suppressors are built and what each one is. Only approved rows can be marked built."""
    rows = atf.load_rows()
    todo = [r for r in rows if r["status"] == "approved" and not atf.is_built(r)]
    built = [r for r in rows if atf.is_built(r)]
    choices = ([questionary.Choice(f"Record builds ({len(todo)} approved, not built yet)", "new")] if todo else []) + (
        [questionary.Choice("Change or clear a build record", "change")] if built else []) + [questionary.Choice("Back", "back")]
    what = questionary.select("Builds:", choices=choices).ask()
    if what == "new":
        _record_builds(todo)
    elif what == "change":
        _change_build(built)


def build_serial_flow():
    """Which serial to use for a build: the caliber (from the inventory) and the build's length -> the first approved, not
    built suppressor of that caliber approved at that length or longer. Then, optionally, record it as built."""
    rows = atf.load_rows()
    cals = {}
    for r in sorted(rows, key=lambda r: atf.serial_key(r["serial_number"])):
        if r["caliber"]:
            cals.setdefault(atf.caliber_key(r["caliber"]), r["caliber"])
    if not cals:
        con.print("  [yellow]No suppressors in the inventory yet.[/]")
        return pause()
    choices = []
    for key, label in sorted(cals.items(), key=lambda kv: atf.serial_key(kv[0])):
        free = atf.available_for_build(rows, label, 0)
        longest = max((atf._num(r["overall_length"]) for r in free), default=None)
        choices.append(questionary.Choice(f"{label}  ({len(free)} approved, not built; up to {longest:g}\")" if free else label, label,
                                          disabled=None if free else "none approved and not built"))
    cal = questionary.select("Caliber of the build:", choices=choices + [questionary.Choice("Back", "back")]).ask()
    if cal in (None, "back"):
        return
    length = questionary.text("Overall length of the build (inches):", validate=_inches).ask()
    if length is None:
        return
    fits = atf.available_for_build(rows, cal, float(length))
    unknown = [r["serial_number"] for r in rows if r["status"] == "approved" and not atf.is_built(r) and not r["overall_length"]
               and atf.caliber_key(r["caliber"]) == atf.caliber_key(cal)]
    if unknown:
        con.print(f"  [yellow]Left out, no recorded length: {escape(', '.join(unknown))}[/] [dim](set it in data/suppressors.csv)[/]")
    if not fits:
        con.print(f"  [yellow]No approved, not built caliber {escape(cal)} suppressor is {escape(length.strip())}\" or longer.[/]")
        return pause()
    desc = lambda r: (f"{r['serial_number']}  ({r['overall_length']}\", approved {r['approved_date']}"  # noqa: E731
                      + (", ⚠ conditions" if r["conditions"] else "") + ")")
    con.print(f"  [green]✔[/] Next serial for a caliber {escape(cal)}, {escape(length.strip())}\" build: [bold]{escape(fits[0]['serial_number'])}[/]"
              f" [dim]({escape(fits[0]['overall_length'])}\" approved {escape(fits[0]['approved_date'])})[/]")
    if fits[0]["conditions"]:
        con.print(f"  [yellow]⚠ approved with conditions: {escape(fits[0]['conditions'])}[/]")
    if len(fits) > 1:
        con.print(f"  [dim]{len(fits) - 1} more fit: {escape(', '.join(r['serial_number'] for r in fits[1:6]))}"
                  f"{' …' if len(fits) > 6 else ''}[/]")
    what = questionary.select("Record it as built now?", choices=[
        questionary.Choice(f"Record {fits[0]['serial_number']} as built", fits[0]["serial_number"])]
        + ([questionary.Choice("Record a different one of these…", "other")] if len(fits) > 1 else [])
        + [questionary.Choice("Not now", "back")]).ask()
    if what == "other":
        what = questionary.select("Which one?", choices=[questionary.Choice(desc(r), r["serial_number"]) for r in fits]
                                  + [questionary.Choice("Back", "back")]).ask()
    if what in (None, "back"):
        return
    design = _ask_design(serial=what)
    if design is None or not questionary.confirm(f"Record {what} as built{' (' + design + ')' if design else ''}?", default=True).ask():
        return
    atf.record_builds({what: design})
    con.print(f"  [green]✔[/] Recorded {escape(what)} as built")
    pause()


def _record_builds(todo):
    todo = sorted(todo, key=lambda r: atf.serial_key(r["serial_number"]))
    spec = questionary.text("Which serials? A range and/or list (e.g. A101-A110, A115), or empty to pick from a list:",
                            validate=lambda v: not v.strip() or not atf.serials_in(v, todo)[1]
                            or "; ".join(atf.serials_in(v, todo)[1]) + " (approved, not built yet)").ask()
    if spec is None:
        return
    if spec.strip():
        serials = atf.serials_in(spec, todo)[0]
    else:
        serials = _checkbox("Built (space to tick, Enter to continue, Esc to go back):", choices=[
            questionary.Choice(f"{r['serial_number']}  (caliber {r['caliber']}, {r['overall_length'] or '?'}\", approved {r['approved_date']})",
                               r["serial_number"]) for r in todo]).ask()
    if not serials:
        return
    designs = {}
    for s in serials:  # each one can be a different design; nothing is saved until the confirmation below
        design = _ask_design(serial=s)
        if design is None:
            return
        designs[s] = design
    t = Table(box=box.ROUNDED, header_style="bold", border_style="blue")
    for col in ("Serial", "Design"):
        t.add_column(col)
    for s, design in designs.items():
        t.add_row(escape(s), escape(design) or "[dim](none)[/]")
    con.print(t)
    if not questionary.confirm(f"Record {'these ' + str(len(serials)) if len(serials) > 1 else serials[0]} as built?", default=True).ask():
        return
    atf.record_builds(designs)
    con.print(f"  [green]✔[/] Recorded {len(serials)} as built: {escape(', '.join(serials))}")
    pause()


def _change_build(built):
    built = sorted(built, key=lambda r: atf.serial_key(r["serial_number"]))
    r = questionary.select("Which one?", choices=[questionary.Choice(
        f"{r['serial_number']}  ({r['design'] or 'built'})", r) for r in built]
        + [questionary.Choice("Back", "back")]).ask()
    if r in (None, "back"):
        return
    what = questionary.select(f"{r['serial_number']}:", choices=[questionary.Choice("Change the design", "edit"),
                              questionary.Choice("Clear it (not built)", "clear"), questionary.Choice("Back", "back")]).ask()
    if what == "clear":
        if questionary.confirm(f"Clear the build record of {r['serial_number']}?", default=False).ask():
            atf.clear_build(r["serial_number"])
            con.print(f"  [green]✔[/] {escape(r['serial_number'])} is no longer marked built")
            pause()
    elif what == "edit":
        design = _ask_design(r["design"])
        if design is not None:
            atf.record_build([r["serial_number"]], design)
            con.print(f"  [green]✔[/] Updated {escape(r['serial_number'])}")
            pause()


def open_approved_flow():
    rows = sorted([r for r in atf.load_rows() if r["status"] == "approved"] + [{**r, "_sbr": True} for r in atf.load_sbrs()],
                  key=lambda r: atf.serial_key(r["serial_number"]))
    choices = [questionary.Choice(f"{r['serial_number']}  ({atf.nfa_short(r['type']) + ', ' if r.get('_sbr') else ''}approved {r['approved_date']})", n)
               for n, r in enumerate(rows)]
    n = questionary.select("Open which approved Form 1?", choices=choices + [questionary.Choice("Back", "back")]).ask()
    if n in (None, "back"):
        return
    path = atf.approved_pdf_for(rows[n])
    if path is None:
        con.print(f"  [yellow]No saved PDF for {escape(rows[n]['serial_number'])} yet: run Check approvals on eForms.[/]")
        return pause()
    open_file(path)


def export_flow():
    path = atf.export_inventory()
    con.print(f"  [green]✔[/] Wrote {escape(str(path))}")
    if questionary.confirm("Open it now?", default=True).ask():
        open_file(path)


def pause():
    con.input("\n[dim]Press Enter to go back to the menu…[/] ")


def _row_choice(rows, i, extra=""):
    r = rows[i]
    kind = f"{atf.nfa_short(r['type'].upper())}, " if atf.is_nfa_row(r) else ""
    return questionary.Choice(f"{r['serial_number']}  ({kind}caliber {r['caliber']}){extra}", value=i)


def next_serial(serial):
    """Suggest the next serial: add 1 to the LAST group of digits, keeping everything around it and the zero padding
    (A009 -> A010, ABC-0099 -> ABC-0100, 2026-001A -> 2026-002A). No digits -> no suggestion."""
    m = re.match(r"^(.*?)(\d+)(\D*)$", serial or "")
    return f"{m.group(1)}{int(m.group(2)) + 1:0{len(m.group(2))}d}{m.group(3)}" if m else ""


def serial_run(first, count):
    """[first, next, ...] count serials, counting up the last group of digits (A055 -> A055..A064). [] if it can't count."""
    run = [first]
    while len(run) < count:
        nxt = next_serial(run[-1])
        if not nxt:
            return []
        run.append(nxt)
    return run


def add_flow():
    """Add one suppressor, or a run of N with consecutive serials sharing a caliber and length. Or an SBR etc."""
    kind = questionary.select("What are you adding?", choices=[
        questionary.Choice("Suppressors", "silencer"),
        questionary.Choice("An SBR, SBS or AOW made from an existing receiver/firearm", "nfa"),
        questionary.Choice("Back", "back")]).ask()
    if kind in (None, "back"):
        return
    if kind == "nfa":
        return add_nfa_flow()
    rows = atf.load_rows()
    while True:
        last = rows[-1] if rows else {"serial_number": "", "caliber": ""}
        taken = {r["serial_number"].upper() for r in rows}
        count = questionary.text("How many suppressors to add?", default="1",
                                 validate=lambda v: (v.strip().isdigit() and 1 <= int(v) <= 100) or "A number from 1 to 100").ask()
        if count is None:
            return
        n = int(count)

        def valid(v):
            if not v.strip():
                return "Enter a serial number"
            if v.strip().upper() in taken:
                return "That serial is already in the list"
            return n == 1 or bool(next_serial(v.strip())) or "To add several, the serial needs a number to count up from"
        serial = questionary.text("Serial number:" if n == 1 else f"First of the {n} serial numbers:",
                                  default=next_serial(last["serial_number"]), validate=valid).ask()
        if serial is None:
            return
        cal = questionary.text("Caliber:", default=last["caliber"], validate=lambda v: bool(v.strip()) or "Enter a caliber").ask()
        if cal is None:
            return
        default_len = last.get("overall_length") or str((_settings().get("firearm") or {}).get("overall_length") or "12")
        length = questionary.text("Overall length (inches):", default=default_len, validate=_inches).ask()
        if length is None:
            return
        serials = serial_run(serial.strip(), n)
        clash = [x for x in serials if x.upper() in taken]
        if clash:
            con.print(f"  [bold red]✖ Already in your list: {escape(', '.join(clash))}. Nothing added.[/]")
            continue
        what = f"{escape(serials[0])}" if n == 1 else f"{escape(serials[0])} – {escape(serials[-1])} ({n} suppressors)"
        if n > 1 and not questionary.confirm(f"Add {serials[0]} – {serials[-1]} ({n} suppressors), caliber {cal.strip()}, "
                                             f"{length.strip()}\"?", default=True).ask():
            continue
        new = [{"caliber": cal.strip(), "serial_number": x, "overall_length": length.strip(), "status": ""} for x in serials]
        atf.add_queued(new)
        rows += new
        con.print(f"  [green]✔[/] Added {what}, caliber {escape(cal.strip())}, {escape(length.strip())}\"")
        if not questionary.confirm("Add more?", default=False).ask():
            return


NFA_KINDS = ["SHORT BARRELED RIFLE", "SHORT BARRELED SHOTGUN", "ANY OTHER WEAPON"]


def _one_caliber(v):
    if not v.strip():
        return "Required"
    if re.search(r"\bMULTI\b", v, re.I):
        return "One caliber: the one you'll build in. Put MULTI in the description"
    return True


def add_nfa_flow():
    """Queue one SBR / SBS / AOW made from a receiver that already has a serial. Everything comes from the receiver's
    markings (ATF: model and serial must match the engraving) and ATF's licensee list (the manufacturer's code)."""
    why = atf.nfa_server_problem()
    if why:
        con.print(f"  [yellow]Can't add an SBR or other NFA item: {escape(why)}.[/]")
        return pause()
    taken = {r["serial_number"].upper() for r in atf.load_rows()}
    con.print(Panel(
        "Have the receiver in front of you (or a clear photo of its markings). Everything comes from its markings:\n"
        "• the manufacturer's name, city and state (the law requires them on the receiver)\n"
        "• model and serial exactly as engraved; ONE caliber (a receiver marked MULTI: the caliber you'll build in)\n"
        "• barrel length, and overall length with the stock EXTENDED\n"
        "When you file, the script finds the manufacturer in eForms' list by name; if it isn't sure which one,\n"
        "it shows you eForms' list in this window to pick from.",
        title="Adding an SBR or other NFA item", border_style="cyan", expand=False))

    def need(v):
        return bool(v.strip()) or "Required"

    def new_serial(v):
        if not v.strip():
            return "Required"
        return v.strip().upper() not in taken or "That serial is already in the list"
    kind = questionary.select("Type:", choices=[questionary.Choice(k.title(), k) for k in NFA_KINDS]).ask()
    unit = "GAUGE" if kind == "SHORT BARRELED SHOTGUN" else "CALIBER"
    asks = [("serial_number", "Serial number (exactly as engraved on the receiver):", "", new_serial),
            ("mfr_name", "Manufacturer's name as marked on the receiver (e.g. AERO PRECISION):", "", need),
            ("mfr_address", "Manufacturer's city and state as marked (e.g. TACOMA, WA):", "", need),
            ("mfr_country", "Manufacturer's country:", "UNITED STATES", need),
            ("model", "Model as engraved on the receiver (e.g. M4E1; none marked: the maker's model name, or N/A):", "", need),
            ("caliber", f"{unit.title()} (one only, e.g. 5.56 or 12):", "", _one_caliber),
            ("barrel_length", "Barrel length in inches (bolt closed: rod down the muzzle to the bolt face, mark at the muzzle; "
                              "a pinned-and-welded muzzle device counts, a screw-on one does not):", "", _inches),
            ("overall_length", "Overall length in inches (stock fully extended; muzzle end to the back of the stock, "
                               "parallel to the bore):", "", _inches),
            ("description", f"Description (optional, {atf.DESCRIPTION_MAX} characters max). Receiver marked MULTI: type RECEIVER "
                            "MARKED MULTI. Marked with one caliber: leave blank (Enter):", "", _nfa_description)]
    row = {"type": kind, "unit": unit, "status": ""}
    for key, prompt, default, check in ([] if kind is None else asks):
        val = questionary.text(prompt, default=default, validate=check).ask()
        if val is None:
            return
        row[key] = val.strip() if key in ("serial_number", "caliber", "barrel_length", "overall_length") else val.strip().upper()
    if kind is None:
        return
    photo = questionary.text("Photo of the receiver's markings (optional, JPG/PDF up to 3 MB; drag it here, or Enter to skip):").ask()
    if photo is None:
        return
    row["photo"] = _clean_path(photo) if photo.strip() else ""
    docs, more = [], "Attach other documents to this one? (optional, e.g. plans; your suppressor documents aren't sent with it)"
    while True:
        add = questionary.confirm(more, default=False).ask()
        doc = _ask_row_document(docs, row["photo"]) if add else None
        if add is None or (add and doc is None):
            return
        if not add:
            break
        docs.append(doc)
        more = "Attach another document?"
    row["documents"] = atf.documents_text(docs)
    probs = atf.nfa_row_problems(row)
    if probs:
        con.print("  [bold red]✖ " + escape("; ".join(probs)) + "[/]")
        return pause()
    con.print(Panel("\n".join(f"{k}: {escape(v)}" for k, v in (
        ("Type", kind), ("Serial", row["serial_number"]),
        ("Manufacturer", f"{row['mfr_name']}, {row['mfr_address']} ({row['mfr_country']})"),
        ("Model", row["model"]), (unit.title(), row["caliber"]), ("Barrel", row["barrel_length"] + '"'),
        ("Overall", row["overall_length"] + '" (stock extended)'), ("Description", row["description"] or "-"),
        ("Markings photo", Path(row["photo"]).name if row["photo"] else "none (optional)"),
        ("Documents", _docs_line(docs) or "none (optional)")))
        + "\n\nWhen you file, each 5320.23 gets this type, manufacturer and model in items 4a-4c.",
        title="Check it against the receiver", border_style="cyan", expand=False))
    if not questionary.confirm("Add it to the queue?", default=True).ask():
        return
    atf.add_queued([row])
    con.print(f"  [green]✔[/] Added {escape(row['serial_number'])} ({escape(atf.nfa_short(kind))})")
    pause()


def _inches(s):
    return s.strip().replace(".", "", 1).isdigit() or "A number of inches, e.g. 12 or 6.5"


def _settings():
    try:
        return atf.load_trust() or {}
    except Exception:
        return {}


def resolve_flow():
    rows = atf.load_rows()
    pend = [i for i, r in enumerate(rows) if r["status"] == "pending"]
    con.print(Panel("Pending means Sign & Submit was clicked but the confirmation was never seen.\n"
                    "Check the eForms dashboard for this serial before choosing.", border_style="yellow", expand=False))
    i = pend[0] if len(pend) == 1 else questionary.select("Which row?", choices=[_row_choice(rows, i) for i in pend]).ask()
    if i is None:
        return
    what = questionary.select(f"{rows[i]['serial_number']} on the dashboard:", choices=[
        questionary.Choice("It was filed: enter the application number", "filed"),
        questionary.Choice("It was NOT filed: put it back in the queue", "queued"),
        questionary.Choice("Cancel", "cancel")]).ask()
    if what == "filed":
        num = questionary.text("Application number:", validate=lambda s: s.strip().isdigit() or "Digits only").ask()
        if num is None:
            return
        atf.resolve_pending(rows[i]["serial_number"], num.strip())
        con.print(f"  [green]✔[/] {escape(rows[i]['serial_number'])} marked filed (#{escape(short(num.strip()))})")
    elif what == "queued":
        atf.resolve_pending(rows[i]["serial_number"])
        con.print(f"  [green]✔[/] {escape(rows[i]['serial_number'])} is back in the queue")


def _checkbox(message, choices, **kw):
    """questionary.checkbox where Esc goes back (the answer is None, as after Ctrl-C). Issue #9: a tick list has no
    room for a Back line, and Esc did nothing."""
    q = questionary.checkbox(message, choices=choices, **kw)
    keys = getattr(getattr(q, "application", None), "key_bindings", None)
    if hasattr(keys, "add"):  # (the tests' scripted prompts have no application)
        keys.add("escape", eager=True)(lambda event: event.app.exit(result=None))
    return q


def _names(rows, indices):
    """The first few serials, as the home menu lists them."""
    s = [rows[i]["serial_number"] for i in indices]
    return ", ".join(s[:4]) + (", …" if len(s) > 4 else "")


def file_flow(indices=None, force=False):
    probs = atf.settings_problems()
    if probs:
        con.print(Panel("\n".join(f"• {escape(x)}" for x in probs), title="Fix these in Settings first", border_style="red", expand=False))
        return pause()
    rows = atf.load_rows()
    if indices is None:
        queued = [i for i, r in enumerate(rows) if r["status"] not in atf.SKIP]
        choices = [_row_choice(rows, i) for i in queued]
        for c in choices:
            c.checked = True
        if not queued:
            return
        n = len(queued)
        how = questionary.select("File which?", choices=[
            questionary.Choice(f"All {n} queued item{'s' if n > 1 else ''} ({_names(rows, queued)})", "all")]
            + ([questionary.Choice("Let me choose which ones…", "choose")] if n > 1 else [])
            + [questionary.Choice("Back", "back")]).ask()
        if how in (None, "back"):
            return
        if how == "all":
            indices = queued
        else:
            indices = _checkbox("File these (space to untick, Enter to continue, Esc to go back):", choices=choices,
                                validate=lambda a: bool(a) or "Pick at least one").ask()
        if not indices:
            return
    nfa_probs = [p for i in indices for p in atf.nfa_row_problems(rows[i])]
    if nfa_probs:
        con.print(Panel("\n".join(f"• {escape(x)}" for x in nfa_probs), title="Not ready to file", border_style="red", expand=False))
        return pause()
    settings = _settings()
    others = atf.other_rps(settings)
    whose = "your SSN" if not others else "the SSNs (yours and each other responsible person's)"
    ssn = questionary.confirm(f"Type {whose} on each form? (optional; leaving it blank may delay processing)",
                              default=False).ask()
    if ssn is None:
        return
    today = date.today().strftime("%m/%d/%Y")
    individual = atf.applicant_type(settings) == "individual"
    for i in ([] if individual else indices):  # individuals file without a 5320.23
        for n, (dest, missing) in enumerate(atf.stamp_all(rows[i], today), 1):
            probs = missing + atf._check_5320(dest, rows[i], today)
            if probs:
                who = f" (responsible person {n})" if n > 1 else ""
                con.print(f"  [bold red]✖ 5320.23{who} for {escape(rows[i]['serial_number'])}: {escape(', '.join(probs))}[/]")
                return pause()
    if not individual:
        con.print(f"  [green]✔[/] 5320.23s generated, dated {today}" + (f" ({1 + len(others)} per form)" if others else ""))
    cleo_made = _stamp_cleo(rows, [] if individual else indices, today)
    deflen = str((settings.get("firearm") or {}).get("overall_length") or "12")
    def line(r):
        if atf.is_nfa_row(r):  # an SBR etc.: what the read-back will check, from the receiver's markings
            return (f"  • {escape(r['serial_number'])}  {escape(atf.nfa_short(r['type'].upper()))}, {escape(r['mfr_name'])} "
                    f"{escape(r['model'])}, {escape(r['caliber'])}, {escape(r['barrel_length'])}\" barrel, "
                    f"{escape(r['overall_length'])}\" overall" + (", markings photo attached" if r.get("photo") else "")
                    + f", documents: {escape(_docs_line(atf.row_documents(r)) or 'none')}")
        return (f"  • {escape(r['serial_number'])}  caliber {escape(r['caliber'])}, "
                f"{escape(r['overall_length'] or deflen)}\" overall")
    lines = "\n".join(line(rows[i]) for i in indices)
    shared = "" if all(atf.is_nfa_row(rows[i]) for i in indices) else (
        f"Documents with each suppressor: {escape(_docs_line(settings.get('docs') or []) or 'none')}\n")
    con.print(Panel(
        f"[bold]File {len(indices)} Form 1{'s' if len(indices) > 1 else ''}:[/]\n{lines}\n\n"
        f"Filing as: {'an individual (you)' if individual else 'your trust'}\n"
        + (f"Responsible persons: you + {len(others)} other{'s' if len(others) > 1 else ''} "
           f"({escape(', '.join(p.get('title', '') for p in others))}), each with their 5320.23 dated today\n" if others else "") +
        shared + f"SSN: {'you type it on each form' if ssn else 'left blank'}\n"
        + _cleo_line(individual, cleo_made)
        + (_answers_line(settings) if individual else "") + "\n"
        "By confirming, you affirm that each is a legitimate Form 1 application (the portal's \"I affirm\"),\n"
        + ("that your answers to questions 11.A-11.M above are true today,\n" if individual else "") +
        "and you authorize the script to tick the certification and click Sign & Submit for each one,\n"
        "only after every read-back check and the portal's validation pass. You still enter the code and PIN.",
        title="Confirm", border_style="cyan", expand=False))
    if not questionary.confirm("Confirm and open the browser?", default=False, auto_enter=False).ask():
        return
    opts = SimpleNamespace(dry=False, submit=True, auto_affirm=True, skip_ssn=not ssn, capture=False, force=force, cleo=True)
    before = {rows[i]["serial_number"]: rows[i]["status"] for i in indices}
    try:
        atf.file_rows(rows, indices, opts)
    finally:
        P.finish()
        after = atf.load_rows()
        con.print()
        con.print(queue_table(after, only=indices, title="[bold]Result[/]"))
        filed = [r["serial_number"] for r in after if r["serial_number"] in before and r["status"] == "filed"
                 and before[r["serial_number"]] != "filed"]
        if filed and atf.cleo_packet_after_batch():
            _show_packets(filed)
        elif filed:
            waiting = len(atf.cleo_unpacked(after))
            con.print(f"  [green]✔[/] CLEO copies saved for later. {waiting} filed form{'s' if waiting != 1 else ''} "
                      f"{'are' if waiting != 1 else 'is'} in no CLEO packet yet: Advanced > Make CLEO packets makes one for all of them.")
    pause()


def _stamp_cleo(rows, indices, when):
    """Stamp the CLEO copies for these rows (everyone who has a CLEO-copy template). Optional: a problem is shown,
    never blocks filing. Returns how many people's CLEO copies are made per form (0 = none)."""
    made = 0
    for i in indices:
        res = atf.stamp_cleo_all(rows[i], when)
        made = max(made, sum(1 for _, dest, probs in res if dest and not probs))
        for n, _, probs in res:
            if probs:
                who = f" (responsible person {n})" if n > 1 else ""
                con.print(f"  [yellow]⚠ CLEO copy{who} for {escape(rows[i]['serial_number'])}: {escape('; '.join(probs))}[/]")
    if made:
        con.print(f"  [green]✔[/] 5320.23 CLEO copies generated" + (f" ({made} per form)" if made > 1 else ""))
    return made


def _cleo_line(individual, made):
    if not atf.cleo_packet_after_batch():
        return ("CLEO packet: later, for several batches at once (Advanced > Make CLEO packets); "
                "the CLEO copies are still saved now\n")
    if individual:
        return "CLEO packet: made after filing (the Form 1 CLEO copies)\n"
    if not made:
        return "CLEO packet: the Form 1 CLEO copies only (no 5320.23 CLEO copy is set: Settings > CLEO copies)\n"
    return (f"CLEO packet: made after filing (Form 1 and 5320.23 CLEO copies"
            + (f"; {made - 1} other responsible person{'s' if made > 2 else ''} get their own" if made > 1 else "") + ")\n")


def _show_packets(serials):
    """After filing (or from Advanced): build the CLEO packets and say what's in them. No names, no paths."""
    try:
        packets = atf.cleo_packets(serials)
    except Exception as e:
        con.print(f"  [yellow]⚠ The CLEO packet couldn't be made ({escape(str(e).splitlines()[0])}): Advanced > Make CLEO packets.[/]")
        return
    for n, path, apps, missing in packets:
        whose = "your CLEO" if n == 1 else f"responsible person {n}'s CLEO (they mail it)"
        if path:
            con.print(f"  [green]✔[/] CLEO packet for {whose}: {apps} application{'s' if apps != 1 else ''}, cover page first; "
                      "print it and mail it")
        if missing:
            con.print(f"  [yellow]⚠ Not in the packet for {whose}: {escape(', '.join(missing))}[/]\n"
                      "    [dim]Advanced > Make CLEO packets gets Form 1 copies while the forms are still in process.[/]")
    made = [path for _, path, _, _ in packets if path]
    if made and questionary.confirm("Open the CLEO packet" + ("s" if len(made) > 1 else "") + "?", default=True).ask():
        for path in made:
            open_file(path)


def _answers_line(settings):
    ans = atf.answers_11(settings)
    if all(a == "No" for a in ans.values()):
        return "Questions 11.A-11.M.1: all No; 11.M.2: N/A (from Settings)\n"
    return "Questions 11.A-11.M.1: " + ", ".join(f"{q} {a or '?'}" for q, a in ans.items()) + "\n"


def preview_flow():
    rows = atf.load_rows()
    i = questionary.select("Preview the steps for which row?", choices=[_row_choice(rows, i) for i in range(len(rows))][::-1]).ask()
    if i is None:
        return
    if atf.applicant_type(_settings()) == "trust" and not any(atf.OUT.glob(f"5320.23*_{rows[i]['serial_number']}.pdf")):
        atf.stamp_all(rows[i], date.today().strftime("%m/%d/%Y"))
    P.verbose = True
    try:
        atf.file_rows(rows, [i], SimpleNamespace(dry=True, submit=False, auto_affirm=True, skip_ssn=False, capture=False))
    finally:
        P.finish()
        P.verbose = False
    pause()


def practice_flow():
    """Fill one queued row in eForms and stop before signing: nothing is submitted (submit=False)."""
    probs = atf.settings_problems()
    if probs:
        con.print(Panel("\n".join(f"• {escape(x)}" for x in probs), title="Fix these in Settings first", border_style="red", expand=False))
        return pause()
    rows = atf.load_rows()
    queued = [i for i, r in enumerate(rows) if r["status"] not in atf.SKIP]
    if not queued:
        con.print("  Nothing queued: add a suppressor first (a test serial is fine; it is never submitted).")
        return pause()
    i = questionary.select("Practice with which row?", choices=[_row_choice(rows, i) for i in queued]).ask()
    if i is None:
        return
    con.print(Panel("Fills this Form 1 in eForms the same way as filing, including the read-back check, then STOPS:\n"
                    "it never ticks the certification or clicks Sign & Submit. The row stays queued; the draft stays in\n"
                    "your eForms dashboard (delete it there, or it's deleted after 90 days). It clicks \"I affirm\" for you.",
                    title="Practice run (nothing is submitted)", border_style="green", expand=False))
    if not questionary.confirm("Open the browser?", default=True, auto_enter=False).ask():
        return
    if atf.applicant_type(_settings()) == "trust":
        atf.stamp_all(rows[i], date.today().strftime("%m/%d/%Y"))
    try:
        atf.file_rows(rows, [i], SimpleNamespace(dry=False, submit=False, auto_affirm=True, skip_ssn=True, capture=False))
    finally:
        P.finish()
    pause()


def redate_flow():
    rows = atf.load_rows()
    i = questionary.select("Regenerate the 5320.23 for which row?", choices=[_row_choice(rows, i) for i in range(len(rows))][::-1]).ask()
    if i is None:
        return

    def valid(s):
        try:
            datetime.strptime(s.strip(), "%m/%d/%Y")
            return True
        except ValueError:
            return "Use MM/DD/YYYY"
    when = questionary.text("Signature date (MM/DD/YYYY):", default=date.today().strftime("%m/%d/%Y"), validate=valid).ask()
    if when is None:
        return
    for dest, missing in atf.stamp_all(rows[i], when.strip()):
        con.print(f"  [red]✖ not found after stamping: {', '.join(missing)}[/]" if missing else f"  [green]✔[/] wrote {escape(str(dest))}")
    for _, dest, probs in atf.stamp_cleo_all(rows[i], when.strip()):
        con.print(f"  [yellow]⚠ CLEO copy: {escape('; '.join(probs))}[/]" if probs else f"  [green]✔[/] wrote {escape(str(dest))}")
    pause()


def refile_flow():
    rows = atf.load_rows()
    rejected = [i for i, r in enumerate(rows) if r["status"] == "disapproved"]
    filed = [i for i, r in enumerate(rows) if r["status"] == "filed"][::-1]
    if not rejected and not filed:
        con.print("  Nothing is marked filed or disapproved.")
        return pause()
    choices = [_row_choice(rows, i, "  disapproved") for i in rejected] + \
              [_row_choice(rows, i, f"  #{short(rows[i]['application_number'])}") for i in filed]
    i = questionary.select("Re-file which row?", choices=choices).ask()
    if i is None:
        return
    serial = escape(rows[i]["serial_number"])
    if rows[i]["status"] == "disapproved":
        con.print(Panel(f"ATF disapproved or returned {serial}'s Form 1. Filing again makes a new application.\n"
                        "First fix what it was disapproved for (eForms has ATF's letter), or it will be again: e.g. a\n"
                        "new 5320.23 template (Settings) if an address was wrong. The form uses your settings as they are now.",
                        border_style="yellow", expand=False))
        if questionary.confirm("File it again?", default=False, auto_enter=False).ask():
            file_flow([i], force=True)
        return
    con.print(Panel(f"{serial} is already filed (#{escape(short(rows[i]['application_number']))}).\n"
                    "Filing again creates a SECOND application for the same serial.", border_style="red", expand=False))
    if questionary.confirm("Re-file it anyway?", default=False, auto_enter=False).ask():
        file_flow([i], force=True)


# ---------- Settings (first-run wizard, and Settings in the menu) ----------
GENERATOR_URL = "https://jakepro716.github.io/atf-5320-generator/"
DISCLAIMER = ("This is an unofficial helper, provided as-is with no warranty, and not affiliated with or endorsed by ATF. "
              "You are solely responsible for every application it files for you: each submission is YOUR certification "
              "under penalty of perjury. Review what it fills, check ATF's eForms terms of use, and stop if anything looks wrong.\n\n"
              "It never asks for, stores or types your password, SSN, emailed code or PIN.")  # no hard wraps: the panel wraps it
STATES = ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware", "District of Columbia",
          "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine",
          "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
          "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
          "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia",
          "Washington", "West Virginia", "Wisconsin", "Wyoming"]
# 99 characters: the Form 1 PDF eForms makes prints only the first 100 (atf.DESCRIPTION_MAX; the old default
# was 102 and came out "...UNTIL A FORM 1 IS APPROV", issue #7)
DEFAULT_DESCRIPTION = "I POSSESS NO PARTS OR PLANS AND WILL NOT PURCHASE OR MANUFACTURE ANY PARTS UNTIL FORM 1 IS APPROVED"


def _race(current):
    """Race/ethnicity as eForms lists it: tick one or more. Returns a string for one (as settings always were), a list
    for several."""
    have = atf.races({"race": current})
    picked = _a(questionary.checkbox("Race/ethnicity, as eForms lists it (space to tick one or more, Enter to continue):",
                                     choices=[questionary.Choice(r, r, checked=r in have) for r in atf.RACES],
                                     validate=lambda a: bool(a) or "Tick at least one"))
    return picked[0] if len(picked) == 1 else picked


class Cancelled(Exception):
    pass


def _a(q):
    """Ask a questionary prompt; Ctrl-C/Esc cancels the whole wizard (nothing is saved)."""
    v = q.ask()
    if v is None:
        raise Cancelled
    return v


def _need(s):
    return bool(str(s).strip()) or "Required"


def _date(s):
    try:
        datetime.strptime(s.strip(), "%m/%d/%Y")
        return True
    except ValueError:
        return "Use MM/DD/YYYY"


def _clean_path(s):
    """Paths dragged into a terminal arrive quoted (both OSes) or with escaped spaces (macOS/Linux)."""
    s = s.strip().strip("'\"")
    if os.name != "nt":  # on Windows a backslash is a path separator, never an escape
        s = s.replace("\\ ", " ")
    return str(Path(s).expanduser()) if s else ""


def _file(must_exist=True, suffixes=()):
    def check(s):
        p = Path(_clean_path(s))
        if not s.strip():
            return not must_exist or "Required (drag the file into this window)"
        if not p.is_file():
            return "File not found"
        return not suffixes or p.suffix.lower() in suffixes or f"Expected a {' or '.join(suffixes)} file"
    return check


def _upload_file(s):
    """A file for eForms' document upload box: it must exist and be a type eForms takes (issue #16)."""
    ok = _file()(s)
    return (atf.upload_type_problem(_clean_path(s)) or True) if ok is True else ok


def _state(msg, cur):
    upper = {x.upper(): x for x in STATES}
    v = _a(questionary.autocomplete(msg, choices=STATES, default=upper.get(str(cur or "").upper(), str(cur or "")),
                                    validate=lambda s: s.strip().upper() in upper or "Pick a state from the list"))
    return cur if str(cur or "").upper() == v.strip().upper() else upper[v.strip().upper()]  # unchanged: keep as saved


def _birthplace(saved, country, state):
    """Place of birth: the country (the US, or another for someone born abroad, e.g. on a military base), then the
    state only for the US (eForms leaves Birth State empty otherwise; issue #6). `country`/`state` = current values."""
    us = _a(questionary.confirm("Born in the United States?", default=atf.born_in_us({"place_of_birth": {"country": country}})))
    if us:
        return {**(saved or {}), "country": "United States of America", "state": _state("State of birth:", state)}
    cur = "" if atf.born_in_us({"place_of_birth": {"country": country}}) else str(country or "").upper()
    def ok(s):
        s = s.strip().upper()
        if not s:
            return "Type the country"
        return ("That's the United States: answer Yes to the question before" if atf.born_in_us({"place_of_birth": {"country": s}})
                else True)
    c = _a(questionary.text("Country of birth, as eForms spells it (e.g. GERMANY, KOREA, SOUTH, PHILIPPINES):",
                            default=cur, validate=ok)).strip().upper()
    return {**(saved or {}), "country": c, "state": ""}


def _description(cur):
    def ok(s):
        n = len(s.strip())
        return (True if 0 < n <= atf.DESCRIPTION_MAX else "Type a description" if not n else
                f"{n} characters: the Form 1 PDF eForms makes prints only the first {atf.DESCRIPTION_MAX}")
    return _a(questionary.text(f"Firearm description (the description box on the firearm page, up to {atf.DESCRIPTION_MAX} "
                               "characters; edit if you like):", default=cur, validate=ok)).strip()


def _check_template(others=()):
    """Test-stamp forms/5320.23.pdf (and each other responsible person's template) with a dummy serial; returns a list
    of problems (empty = OK)."""
    return [(f"responsible person {n}'s 5320.23: " if person else "") + p
            for n, person in enumerate([None] + list(others), 1) for p in atf.template_problems(person)]


def _questions_11(saved):
    """Ask questions 11.A-11.M.1 in ATF's words. Returns {id: 'No'|'Yes'}."""
    con.rule("Questions 11.A-11.M (asked on every Form 1 you file as an individual)")
    con.print("  ATF's wording. Your answers are saved, filled in on each form, checked on the verify page, and shown\n"
              "  for you to confirm before every batch. Definitions: ATF's Form 1 instructions (eForms shows them too).\n"
              "  [dim]11.M.2 (exceptions for nonimmigrant visas) is answered N/A.[/]")
    out = {}
    for q, text in atf.QUESTIONS_11:
        out[q] = _a(questionary.select(f"{q}. {text}", choices=["No", "Yes"],
                                       default=saved.get(q) if saved.get(q) in ("No", "Yes") else None))
    if any(a == "Yes" for a in out.values()):
        con.print(Panel("You answered Yes to at least one question. This helper only files when every answer is No:\n"
                        "file this application yourself in eForms. (Your answers are saved; filing stays blocked.)",
                        border_style="red", expand=False))
    return out


def _rp_label(p):
    return f"{p.get('first_name', '')} {p.get('last_name', '')} ({p.get('title', '')})".strip()


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "person"


def _other_rp(p, others):
    """Ask for (or change) another responsible person in the trust. Returns (entry, new template path or None);
    a new template is only copied into forms/ when the settings are saved."""
    p = dict(p)
    con.print(f"  They make and sign their OWN 5320.23 at [cyan]{GENERATOR_URL}[/]: Form 1, their details, the CLEO\n"
              "  where THEY live, serial [bold]TEMPLATE[/], caliber [bold]00[/]. Like yours, each suppressor's serial and caliber\n"
              "  and the filing date are stamped on it: make sure they agree to that. Their CLEO line is left as they made it.")
    cur = atf.FORMS / p["template"] if p.get("template") else None
    new_tpl = None
    if not (cur and cur.is_file()) or not _a(questionary.confirm("Keep their current 5320.23 template?", default=True)):
        new_tpl = Path(_clean_path(_a(questionary.path("Their signed 5320.23 PDF (drag it here):", validate=_file(suffixes=(".pdf",))))))
    try:
        pre = atf.read_person(new_tpl or cur)
    except Exception:
        pre = {}
    if pre:
        con.print(f"  [green]✔[/] Read {len(pre)} answers from it (never the SSN). Press Enter to accept each, or type a correction.")
    if new_tpl:  # as for yours: a newly chosen template wins over what was saved
        get = lambda k, d="": pre.get(k) or atf._get(p, k) or d  # noqa: E731
    else:
        get = lambda k, d="": atf._get(p, k) or pre.get(k) or d  # noqa: E731
    p["title"] = _a(questionary.text("Their title in the trust:", default=get("title", "Trustee"), validate=_need))
    p["first_name"] = _a(questionary.text("First name:", default=get("first_name"), validate=_need)).strip()
    p["middle_name"] = _a(questionary.text("Middle name or initial (empty if none):", default=get("middle_name"))).strip()
    p["last_name"] = _a(questionary.text("Last name:", default=get("last_name"), validate=_need)).strip()
    suffix = _a(questionary.select("Suffix:", choices=["(none)"] + atf.NAME_SUFFIXES,
                                   default=get("suffix") if get("suffix") in atf.NAME_SUFFIXES else "(none)"))
    p["suffix"] = "" if suffix == "(none)" else suffix
    p["email"] = _a(questionary.text("Email (optional):", default=get("email"))).strip()
    p["dob"] = _a(questionary.text("Date of birth (MM/DD/YYYY):", default=get("dob"), validate=_date))
    p["sex"] = _a(questionary.select("Sex (as the eForms dropdown lists it):", choices=["Male", "Female"],
                                     default=str(get("sex", "Male")).title()))
    p["race"] = _race(get("race"))
    p["place_of_birth"] = _birthplace(p.get("place_of_birth"), get("place_of_birth.country"), get("place_of_birth.state"))
    addr = dict(p.get("home_address") or {})
    addr["street"] = _a(questionary.text("Home street address:", default=get("home_address.street"), validate=_need))
    z = _a(questionary.text("Home ZIP:", default=str(get("home_address.zip")), validate=_need))
    addr["zip"] = addr.get("zip") if str(addr.get("zip")) == z else z
    addr["city"] = _a(questionary.text("Home city:", default=get("home_address.city"), validate=_need))
    addr["state"] = _state("Home state (state of residence):", get("home_address.state"))
    p["home_address"] = addr
    p["eft"] = _clean_path(_a(questionary.path("Their fingerprint file (.eft):", default=get("eft"), validate=_file(suffixes=(".eft",)))))
    p["photo"] = _clean_path(_a(questionary.path("Their photo (eForms requires it):", default=get("photo"),
                                                 validate=_file(suffixes=(".jpg", ".jpeg", ".png")))))
    if not p.get("template"):  # forms/5320.23_<name>.pdf, unique among the trust's responsible persons
        taken, tag = {o.get("template") for o in others}, _slug(f"{p['first_name']} {p['last_name']}")
        n, name = 1, f"5320.23_{tag}.pdf"
        while name in taken:
            n += 1
            name = f"5320.23_{tag}-{n}.pdf"
        p["template"] = name
    return p, new_tpl


def _other_rps(others):
    """The trust's other responsible persons: add, change or remove. Returns (entries, {template name: new file})."""
    others, copies = [dict(o) for o in others], {}
    con.rule("Other responsible persons in the trust")
    con.print("  [dim]Everyone else the trust names as a responsible person (e.g. a co-trustee) goes on each Form 1 too,\n"
              "  with their own 5320.23, photo and fingerprints. You are responsible person 1.[/]")
    while True:
        done = "Done (just you)" if not others else f"Done (you + {len(others)})"
        what = _a(questionary.select("Other responsible persons:", choices=[
            questionary.Choice(done, "done"), questionary.Choice("Add a responsible person", "add")]
            + [questionary.Choice(f"Change {_rp_label(o)}", f"edit {i}") for i, o in enumerate(others)]
            + [questionary.Choice(f"Remove {_rp_label(o)}", f"remove {i}") for i, o in enumerate(others)]))
        if what == "done":
            return others, copies
        if what == "add":
            con.rule(f"Responsible person {len(others) + 2}")
            p, new_tpl = _other_rp({}, others)
            others.append(p)
        else:
            act, i = what.split()
            i = int(i)
            if act == "remove":
                if _a(questionary.confirm(f"Remove {_rp_label(others[i])}?", default=False)):
                    copies.pop(others.pop(i)["template"], None)
                continue
            con.rule(f"Responsible person {i + 2}")
            p, new_tpl = _other_rp(others[i], others[:i] + others[i + 1:])
            others[i] = p
        if new_tpl:
            copies[p["template"]] = new_tpl


def _rare_breed_check():
    """First-run setup only (the author's rule, 2026-11-29): Yes = SHAME and setup stops; nothing is saved or deleted,
    so the next start asks again. Needs Enter (auto_enter=False), so a stray y keypress doesn't answer it."""
    answer = questionary.confirm("Do you own a RareBreed product?", default=False, auto_enter=False).ask()
    if answer is None:
        sys.exit("Setup not completed.")
    if answer:
        con.print(Panel("[bold red]SHAME[/]", border_style="red", expand=False))
        sys.exit(0)


def settings_flow(first=False):
    path = atf.DATA / "trust.yaml"
    t = yaml.safe_load(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    if first:
        con.print(Panel("[bold]Welcome.[/] This sets up your details once; you can change them later in Settings.\n\n"
                        + escape(DISCLAIMER), title="eForms Form 1 helper", border_style="cyan", expand=False))
        if not questionary.confirm("I understand and accept", default=False).ask():
            sys.exit("Setup not completed.")
        _rare_breed_check()
    try:
        kind = _a(questionary.select("Who files the Form 1s?", default=atf.applicant_type(t), choices=[
            questionary.Choice("A trust (you are a responsible person; a 5320.23 goes with each form)", "trust"),
            questionary.Choice("Me, as an individual (no 5320.23; you answer questions 11.A-11.M once here)", "individual")]))
        trust_filing = kind == "trust"
        tpl, new_tpl, pre = atf.FORMS / "5320.23.pdf", None, {}
        if trust_filing:
            con.rule("Your 5320.23 template")
        if trust_filing and (not tpl.exists() or not _a(questionary.confirm("Keep your current 5320.23 template?", default=True))):
            con.print(f"  Make it once at [cyan]{GENERATOR_URL}[/]: Form 1, your details, your CLEO, sign it,\n"
                      "  and use serial [bold]TEMPLATE[/] and caliber [bold]00[/] (they get replaced for each suppressor).\n"
                      "  Download the ATF copy. Step by step: README.md, \"Making your 5320.23 template\".")
            new_tpl = Path(_clean_path(_a(questionary.path("5320.23 PDF (drag it here):", validate=_file(suffixes=(".pdf",))))))
        if trust_filing:
            try:
                pre = atf.read_template(new_tpl or tpl)
            except Exception:
                pre = {}
            if pre:
                con.print(f"  [green]✔[/] Read {len(pre)} answers from it (never the SSN). Press Enter to accept each, or type a correction.")
            else:
                con.print("  [yellow]⚠ Couldn't read answers from it (was it made with the generator?); you'll type them in.[/]")
        # A newly chosen template wins over saved settings (e.g. a new chief); a kept one only fills gaps.
        if new_tpl:
            get = lambda p, d="": pre.get(p) or atf._get(t, p) or d  # noqa: E731
        else:
            get = lambda p, d="": atf._get(t, p) or pre.get(p) or d  # noqa: E731
        trust = dict(t.get("trust") or {})
        rp = dict((t.get("responsible_persons") or [{}])[0])
        if trust_filing:
            con.rule("Trust")
            trust["name"] = _a(questionary.text("Trust name (exactly as on the trust document):", default=get("trust.name"), validate=_need))
            con.rule("Responsible person (you)")
            rp["title"] = _a(questionary.text("Your title in the trust:", default=get("responsible_persons.0.title", "Settlor"), validate=_need))
        else:
            con.rule("You (the applicant)")
            con.print("  [dim]Your name, address, phone and email come from your eForms account.[/]")
        rp["dob"] = _a(questionary.text("Date of birth (MM/DD/YYYY):", default=get("responsible_persons.0.dob"), validate=_date))
        rp["sex"] = _a(questionary.select("Sex (as the eForms dropdown lists it):", choices=["Male", "Female"],
                                          default=get("responsible_persons.0.sex", "Male").title()))
        rp["race"] = _race(get("responsible_persons.0.race"))
        rp["place_of_birth"] = _birthplace(rp.get("place_of_birth"), get("responsible_persons.0.place_of_birth.country"),
                                           get("responsible_persons.0.place_of_birth.state"))
        rp["home_address"] = {**(rp.get("home_address") or {}),
                              "state": _state("State you live in:", get("responsible_persons.0.home_address.state"))}
        ind = dict(t.get("individual") or {})
        if not trust_filing:
            ind["answers"], ind["upin"] = _questions_11(atf.answers_11(t)), _a(questionary.text(
                "Unique Personal Identification Number (UPIN), if ATF issued you one (else leave empty):",
                default=atf.upin(t))).strip()
            ind["upin"] = atf.upin({"individual": ind})  # "N/A" etc. = none
        con.rule("CLEO (chief law enforcement officer you notify)")
        cl = dict(t.get("cleo") or {})
        cl["department"] = _a(questionary.text("Agency / department:", default=get("cleo.department"), validate=_need))
        cl["official"] = _a(questionary.text("Official's name:", default=get("cleo.official"), validate=_need))
        cl["title"] = _a(questionary.text("Official's title:", default=get("cleo.title", "CHIEF OF POLICE"), validate=_need))
        addr = dict(cl.get("address") or {})
        addr["street"] = _a(questionary.text("Agency street address:", default=get("cleo.address.street"), validate=_need))
        z = _a(questionary.text("Agency ZIP:", default=str(get("cleo.address.zip")), validate=_need))
        addr["zip"] = addr.get("zip") if str(addr.get("zip")) == z else z
        addr["city"] = _a(questionary.text("Agency city:", default=get("cleo.address.city"), validate=_need))
        addr["county"] = _a(questionary.text("Agency county (without 'County'):", default=get("cleo.address.county"), validate=_need))
        addr["state"] = _state("Agency state:", get("cleo.address.state"))
        cl["address"] = addr
        con.rule("Firearm (same for every suppressor)")
        fa = dict(t.get("firearm") or {})
        fa["model"] = _a(questionary.text("Model:", default=str(get("firearm.model", "N/A")), validate=_need))
        fa["overall_length"] = _a(questionary.text("Default overall length for new suppressors (inches):", default=str(get("firearm.overall_length", "12")),
                                                   validate=lambda s: s.strip().replace(".", "", 1).isdigit() or "A number"))
        fa.pop("manufacturer_code", None)  # no longer a setting: always FMI for a Form 1 (config/mapping.yaml)
        fa["description"] = _description(get("firearm.description", DEFAULT_DESCRIPTION))
        con.rule("Files")
        files = dict(t.get("files") or {})
        files["eft"] = _clean_path(_a(questionary.path("Fingerprint file (.eft):", default=get("files.eft"), validate=_file(suffixes=(".eft",)))))
        files["photo"] = _clean_path(_a(questionary.path("Photo of you (eForms requires it):",
                                                         default=get("files.photo"), validate=_file(suffixes=(".jpg", ".jpeg", ".png")))))
        if trust_filing:
            files["trust_document"] = _clean_path(_a(questionary.path("Trust document (PDF):", default=get("files.trust_document"),
                                                                      validate=_file(suffixes=(".pdf",)))))
            files["trust_document_desc"] = get("files.trust_document_desc", "TRUST")
        docs = list(t.get("docs") or [])
        if docs:
            con.print("  Supporting documents: " + escape(", ".join(f"{Path(d['path']).name} ({d['description']})" for d in docs)))
            for d in docs:  # issue #16: a type eForms refuses blocks filing until it's replaced
                if atf.upload_type_problem(d["path"]):
                    con.print(f"  [yellow]{escape(Path(d['path']).name)}: {escape(atf.upload_type_problem(d['path']))}[/]")
            if not _a(questionary.confirm("Keep these supporting documents?", default=True)):
                docs = []
        if not docs:
            con.print("  [dim]Supporting documents are uploaded with each suppressor (e.g. photos of the tools/materials you'll use).\n"
                      "  An SBR, SBS or AOW gets its own instead, chosen when you add it.[/]")
        while _a(questionary.confirm("Add a supporting document?", default=not docs)):
            dp = _clean_path(_a(questionary.path("  File (drag it here):", validate=_upload_file)))
            docs.append({"path": dp, "description": _a(questionary.text("  Short description (e.g. 3D PRINTER):", validate=_need)).upper()})
        others, copies = list((t.get("responsible_persons") or [])[1:]), {}
        if trust_filing:
            others, copies = _other_rps(others)
    except Cancelled:
        con.print("  [yellow]Cancelled; nothing saved.[/]")
        return pause() if not first else sys.exit("Setup not completed.")
    if kind == "individual" or "applicant_type" in t:  # older trust settings stay as they were
        t["applicant_type"] = kind
    t.update({"trust": trust, "responsible_persons": [rp] + others,
              "cleo": cl, "firearm": fa, "files": files, "docs": docs})
    if not trust_filing:
        t["individual"] = ind
    if not t.get("trust"):  # an individual who never had a trust
        t.pop("trust", None)
    if first:
        t["accepted_disclaimer"] = date.today().isoformat()
    atf.DATA.mkdir(exist_ok=True)
    if new_tpl:  # only now, so cancelling never replaces the old template
        atf.FORMS.mkdir(exist_ok=True)
        tpl.write_bytes(new_tpl.read_bytes())
    _save_settings(t, copies)
    if not atf.SUPP.exists():
        atf.save_rows([])
    _report_saved(t, trust_filing, others)


def _save_settings(t, copies=None):
    """Write data/trust.yaml, after copying in other responsible persons' new templates ({name in forms/: source})."""
    for name, src in (copies or {}).items():  # only on save, so cancelling never replaces a template
        atf.FORMS.mkdir(exist_ok=True)
        (atf.FORMS / name).write_bytes(src.read_bytes())
    atf.DATA.mkdir(exist_ok=True)
    (atf.DATA / "trust.yaml").write_text("# Your settings (personal; data/ is never shared). Edit via ./atf > Settings.\n"
                                         + yaml.safe_dump(t, sort_keys=False, allow_unicode=True, width=200), encoding="utf-8")


def _report_saved(t, trust_filing, others):
    probs = atf.settings_problems(t) + (_check_template(others) if trust_filing else [])
    if probs:
        con.print(Panel("\n".join(f"• {escape(x)}" for x in probs), title="Saved, but fix these before filing",
                        border_style="red", expand=False))
    elif trust_filing:
        con.print("  [green]✔ Settings saved, and your 5320.23 template stamps correctly.[/]" if not others else
                  f"  [green]✔ Settings saved, and all {1 + len(others)} 5320.23 templates stamp correctly.[/]")
    else:
        con.print("  [green]✔ Settings saved.[/]")
    pause()


def settings_menu():
    """Settings from the menu. A trust gets a choice, so its other responsible persons are one step away
    (not at the end of the whole wizard)."""
    t = _settings()
    trust_filing = atf.applicant_type(t) == "trust"
    what = questionary.select("Settings:", choices=[
        questionary.Choice("All settings (you, your 5320.23 template, CLEO, firearm, files)" if trust_filing else
                           "All settings (you, your answers, CLEO, firearm, files)", settings_flow)]
        + ([questionary.Choice(f"Other responsible persons in the trust ({len(atf.other_rps(t))})", rps_flow),
            questionary.Choice(f"CLEO copies of the 5320.23 ({_cleo_count(t)})", cleo_flow)] if trust_filing else [])
        + [questionary.Choice(f"CLEO packet after each batch ({'on' if atf.cleo_packet_after_batch(t) else 'off: you make it later'})",
                              cleo_packet_flow),
           questionary.Choice(f"Internal control number on eForms ({'the serial' if atf.icn_is_serial(t) else 'left empty'})",
                              icn_flow),
           questionary.Choice(f"Where your inventory lives ({'your server' if atf.server_settings() else 'this computer'})", server_flow),
           questionary.Choice(f"Backups ({'to ' + _folder_name(atf.backup_folder(t)) if atf.backup_folder(t) else 'only on this computer'})",
                              backup_flow),
           questionary.Choice(f"New versions ({'tell me when one is out' if update.enabled(t) else 'off'})", update_setting_flow),
           questionary.Choice("Check my setup (files, templates, browser; no eForms)", check_setup_flow),
           questionary.Choice("Back", "back")]).ask()
    if callable(what):
        what()


def server_flow():
    """Settings > Where your inventory lives: this computer (the default) or your own inventory server (server/LXC.md).
    Connecting pairs this computer with the server; it doesn't change or move this computer's inventory."""
    s = atf.server_settings()
    if not s:
        con.print(Panel("Your inventory can live on your own inventory server (a small server at home: server/LXC.md in the\n"
                        "helper's folder) instead of this computer. Connecting doesn't change or move this computer's\n"
                        "inventory. While connected, the menu shows the server's inventory, read-only in this version;\n"
                        "you can switch back here any time.", title="Where your inventory lives", border_style="cyan", expand=False))
        what = questionary.select("Your inventory:", choices=[
            questionary.Choice("Keep it on this computer", "back"), questionary.Choice("Connect to my server", "connect")]).ask()
        if what == "connect":
            _connect_server()
        return
    con.print(f"  Your inventory: [bold]on your server[/] ({escape(', '.join(s['addresses']))})")
    with con.status("Asking your server…"):
        try:
            on_server = atf._server(s).rows()
        except remote.ServerError as e:
            on_server = None
            con.print(f"  [yellow]{escape(str(e))}[/]")
    here = atf.local_for_move()
    server_empty = on_server is not None and not (on_server[0] or on_server[1])
    what = questionary.select("Server:", choices=(
        [questionary.Choice("Move this computer's inventory to the server", "move")] if server_empty and (here[0] or here[1]) else []) + [
        questionary.Choice("Test the connection", "test"),
        questionary.Choice("Save a backup of the server on this computer", "backup"),
        questionary.Choice("Use this computer's inventory again", "local"),
        questionary.Choice("Back", "back")]).ask()
    if what == "move":
        return move_flow()
    if what == "test":
        with con.status("Asking your server…"):
            try:
                server = atf._server(s)
                sup, sbrs = server.rows()
                con.print(f"  [green]✔[/] Your server answers at {escape(server.address)}: {len(sup)} suppressors, {escape(atf.nfa_counts(sbrs))}.")
            except remote.ServerError as e:
                con.print(f"  [red]✖ {escape(str(e))}[/]")
        pause()
    elif what == "backup":
        with con.status("Fetching everything from your server…"):
            try:
                dest = atf.save_server_backup()
                con.print(f"  [green]✔[/] Saved {escape(dest.name)} in out/server-backups ({dest.stat().st_size // (1024 * 1024) or 1} MB): "
                          "the database and every approval PDF.\n  [dim]To put it back, on the server: atf-server restore <that file>. "
                          "The newest 5 are kept.[/]")
            except remote.ServerError as e:
                con.print(f"  [red]✖ {escape(str(e))}[/]")
        pause()
    elif what == "local":
        server_has = bool(on_server and (on_server[0] or on_server[1]))
        how = questionary.select("Use this computer's inventory again:", choices=(
            [questionary.Choice("Copy the server's inventory to this computer first", "copy")] if server_has else []) + [
            questionary.Choice("Keep this computer's inventory as it is" + (
                " (it's empty: your inventory is on the server)" if server_has and not here[0] else ""), "keep"),
            questionary.Choice("Back", "back")]).ask()
        if how in (None, "back"):
            return
        if how == "copy":
            try:
                with con.status("Copying your server's inventory to this computer…"):
                    rep = atf.copy_from_server()
            except remote.ServerError as e:
                con.print(f"  [red]✖ Nothing was copied: {escape(str(e))}[/]")
                return pause()
            if rep["problems"]:
                con.print("  [red]✖ The copy on this computer doesn't match the server, so you're still connected:[/]")
                for line in rep["problems"][:10]:
                    con.print(f"    {escape(line)}")
                return pause()
            con.print(f"  [green]✔[/] Copied: {rep['suppressors']} suppressors, {escape(rep['nfa'])}, {rep['pdfs']} approval PDFs "
                      "fetched; checked field by field." + (f" Kept the earlier files as {escape(', '.join(rep['renamed']))}."
                                                            if rep["renamed"] else ""))
        try:
            atf._server(s).post(f"/api/devices/{s['device_id']}/revoke", {})
            removed = True
        except remote.ServerError:
            removed = False
        atf.forget_server()
        con.print("  [green]✔[/] This computer's inventory is used again."
                  + (" This computer was removed from the server's Devices." if removed else
                     " [yellow]Remove this computer under Devices on the server's page (it couldn't be reached).[/]"))
        pause()


def move_flow():
    """Move this computer's inventory to the (empty) server: try it first, or move it. See atf.move_to_server."""
    sup, sbrs, pdfs = atf.local_for_move()
    built = sum(1 for r in sup if atf.is_built(r))
    con.print(Panel(f"This moves your inventory to your server: [bold]{len(sup)} suppressors[/] ({built} built), "
                    f"[bold]{escape(atf.nfa_counts(sbrs))}[/], [bold]{len(pdfs)} approval PDFs[/].\n"
                    "Every field of every row and every PDF is checked on the server before anything changes here.\n"
                    "Only then are this computer's inventory files renamed (…moved-to-server-<date>.csv: kept, not\n"
                    "deleted) and the server used from then on. Any difference: the server is emptied again and\n"
                    "nothing here changes. Settings > Where your inventory lives can copy it back any time.",
                    title="Move your inventory to your server", border_style="cyan", expand=False))
    how = questionary.select("Move it:", choices=[
        questionary.Choice("Try it first (moves it, checks it, takes it back: nothing changes)", "try"),
        questionary.Choice("Move it now", "move"), questionary.Choice("Back", "back")]).ask()
    if how in (None, "back"):
        return
    if how == "move" and not questionary.confirm(f"Move {len(sup)} suppressors and {atf.nfa_counts(sbrs)} to your server now?",
                                                 default=False, auto_enter=False).ask():
        return
    try:
        with con.status("Sending your inventory…") as status:
            rep = atf.move_to_server(try_only=how == "try", progress=status.update)
    except remote.ServerError as e:  # (outside the status: its spinner would sit over the Enter prompt)
        con.print(f"  [red]✖ Nothing was moved: {escape(str(e))}[/]")
        return pause()
    what = f"{rep['suppressors']} suppressors ({rep['built']} built), {escape(rep['nfa'])}, {rep['pdfs']} approval PDFs"
    if rep["problems"]:
        con.print(f"  [red]✖ The server's copy didn't match ({len(rep['problems'])} difference(s)), so nothing was moved "
                  "and nothing here changed:[/]")
        for line in rep["problems"][:10]:
            con.print(f"    {escape(line)}")
    elif not rep["moved"]:
        con.print(f"  [green]✔ Everything matched:[/] {what}. The server was emptied again; nothing changed here.\n"
                  "  Choose Move it now when you're ready.")
    else:
        con.print(f"  [green]✔ Moved and checked:[/] {what}. Your inventory is on your server now.\n"
                  f"  [dim]This computer's files were renamed (kept): {escape(', '.join(rep['renamed']))}[/]")
    pause()


def _connect_server():
    address = questionary.text("Your server's address on your home network (like 192.168.1.50):").ask()
    if not address:
        return
    try:
        with con.status("Looking for your server…"):
            found = remote.probe(address)
    except remote.ServerError as e:  # (outside the status: its spinner would sit over the Enter prompt)
        con.print(f"  [red]✖ {escape(str(e))}[/]")
        return pause()
    if found["api"] != remote.API:
        newer = "the helper" if (found["api"] or 0) > remote.API else "the server"
        con.print(f"  [red]✖ That server speaks version {escape(str(found['api']))} and this helper speaks {remote.API}: "
                  f"update {newer} first.[/]")
        return pause()
    con.print(f"  Found [bold]{escape(found['name'] or 'an inventory server')}[/] (server {escape(found['version'] or '?')}) at "
              f"{escape(found['address'])}.\n  Its {'certificate authority' if found.get('ca') else 'certificate'} fingerprint:\n"
              f"  [bold]{escape(found['fingerprint'])}[/]\n"
              "  [dim]On the server's page (your phone): Devices shows the one it really has (or the server's log).[/]")
    if not questionary.confirm("Do they match?", default=False, auto_enter=False).ask():
        con.print("  Not connected. [dim](If they differ, something else answered at that address.)[/]")
        return pause()
    other = questionary.text("Its tailnet name, if it has one (optional; Enter to skip):").ask()
    if other is None:
        return
    try:
        others = [remote.normalize(other)] if other.strip() else []
    except remote.ServerError as e:
        con.print(f"  [red]✖ {escape(str(e))}[/]")
        return pause()
    name = questionary.text("A name for this computer (shown under Devices):", default="PC").ask()
    code = name and questionary.text("Pairing code (on the server's page: Devices > Add a device):",
                                     validate=lambda v: bool(re.fullmatch(r"\s*\d{6}\s*", v)) or "Enter the 6 digits").ask()
    if not code:
        return
    try:
        paired = remote.pair(found, code, name.strip() or "PC")
    except remote.ServerError as e:
        con.print(f"  [red]✖ Not connected: {escape(str(e))}[/]")
        return pause()
    atf.save_server_settings({"server_id": found["server_id"], "name": found["name"], "addresses": [found["address"]] + others,
                              "fingerprint": found["fingerprint"], "ca": found.get("ca"), "key": paired["key"],
                              "device_id": paired["device_id"],
                              "this_computer": name.strip() or "PC", "paired": date.today().strftime("%m/%d/%Y")})
    try:
        rows, sbrs = atf.load_rows(), atf.load_sbrs()
        con.print(f"  [green]✔ Connected:[/] the menu now shows your server's inventory ({len(rows)} suppressors, {escape(atf.nfa_counts(sbrs))}).\n"
                  "  [dim]This computer's inventory is unchanged. Settings > Where your inventory lives switches back.[/]")
    except remote.ServerError as e:
        con.print(f"  [yellow]Paired, but reading the inventory failed: {escape(str(e))}[/]")
        return pause()
    here = atf.local_for_move()
    if not rows and not sbrs and (here[0] or here[1]):
        con.print("  Your server is empty.")
        if questionary.confirm("Move this computer's inventory to it now (you can try it first)?", default=True).ask():
            return move_flow()
    pause()


def check_setup_flow():
    """Everything a filing needs, checked without eForms. No paths or names on screen (screenshots get shared)."""
    with con.status("Checking your settings, files, templates and the browser…"):
        res = atf.check_setup()
    t = Table(box=box.ROUNDED, header_style="bold", title="[bold]Check my setup[/]", title_justify="left", border_style="blue")
    for col in ("", "Check", "Result"):
        t.add_column(col)
    marks = {"ok": "[green]✔[/]", "warn": "[yellow]⚠[/]", "fail": "[red]✖[/]"}
    for level, label, detail, _ in res:
        t.add_row(marks[level], escape(label), escape(detail) if level == "ok" else f"[{'yellow' if level == 'warn' else 'red'}]{escape(detail)}[/]")
    con.print(t)
    fails, warns = (sum(1 for r in res if r[0] == k) for k in ("fail", "warn"))
    cli = ".\\atf.cmd" if os.name == "nt" else "./atf"
    if fails or warns:
        con.print(f"  {f'[red]{fails} to fix[/]' if fails else ''}{' · ' if fails and warns else ''}"
                  f"{f'[yellow]{warns} to look at[/]' if warns else ''}  [dim]({escape(cli)} check-setup shows the file paths)[/]")
    else:
        con.print("  [green]✔ Everything a filing needs is in place.[/] [dim]Logging in to eForms isn't checked.[/]"
                  + ("\n  [dim]Filing uses this computer's inventory: Settings > Where your inventory lives switches back.[/]"
                     if atf.server_settings() else ""))
    pause()


def cleo_packet_flow():
    """Settings > CLEO packet after each batch: on (the default) or off (one packet later for several batches)."""
    t = _settings()
    con.print("  [dim]Either way the Form 1 CLEO copies are saved right after each batch (eForms only has them while the\n"
              "  forms are in process). Off: make one packet for several batches with Advanced > Make CLEO packets;\n"
              "  it offers every filed form that isn't in a packet yet.[/]")
    on = questionary.select("Make the CLEO packet:", default="on" if atf.cleo_packet_after_batch(t) else "off", choices=[
        questionary.Choice("Right after each batch", "on"),
        questionary.Choice("Later, when I ask (for several batches at once)", "off")]).ask()
    if on is None:
        return
    t["cleo_packet_after_batch"] = on == "on"
    _save_settings(t)
    con.print("  [green]✔ Saved.[/]")
    pause()


def _cleo_count(t):
    people = [None] + atf.other_rps(t)
    have = sum(1 for p in people if atf.cleo_template(p).is_file())
    return "not set" if not have else f"{have} of {len(people)} set" if len(people) > 1 else "set"


def cleo_flow():
    """Settings > CLEO copies: the CLEO copy of each responsible person's 5320.23 template (optional). Copied into
    forms/ right away (it's the only thing this screen changes); test-stamped."""
    t = _settings()
    people = [None] + atf.other_rps(t)
    con.print(Panel(
        "The CLEO gets copies of each application: the Form 1 (eForms makes its CLEO copy; the helper saves it after\n"
        "filing) and each responsible person's 5320.23. The generator makes a CLEO copy along with the ATF copy: download\n"
        "both. Like the ATF copy, it gets each suppressor's caliber and the filing date (it has no serial: ATF leaves it\n"
        "off the CLEO's copy). After each batch you get one PDF to mail to your CLEO, cover page first; each other\n"
        "responsible person gets one for the CLEO where THEY live. Optional: filing works without it.",
        title="CLEO copies", border_style="cyan", expand=False))
    while True:
        choices = [questionary.Choice("Done", "done")]
        for n, p in enumerate(people, 1):
            who = "your 5320.23" if p is None else f"responsible person {n}'s 5320.23 ({p.get('title', '')})"
            state = "set" if atf.cleo_template(p).is_file() else "not set"
            choices.append(questionary.Choice(f"CLEO copy of {who}: {state}", n - 1))
        i = questionary.select("CLEO copies:", choices=choices).ask()
        if i in (None, "done"):
            return
        person, dest = people[i], atf.cleo_template(people[i])
        if dest.is_file():
            what = questionary.select("This CLEO copy:", choices=[questionary.Choice("Replace it", "replace"),
                                      questionary.Choice("Remove it (no CLEO copy is made)", "remove"), questionary.Choice("Back", "back")]).ask()
            if what == "remove":
                dest.unlink()
                con.print("  [green]✔[/] Removed.")
            if what != "replace":
                continue
        src = questionary.path("The CLEO copy of the same signed 5320.23 (drag it here):", validate=_file(suffixes=(".pdf",))).ask()
        if not src:
            continue
        src = Path(_clean_path(src))
        try:
            kind = atf.copy_kind(src)
        except Exception:
            kind = None
        if kind != "CLEO":
            con.print("  [red]✖ That's the ATF copy: choose the CLEO copy (its footer says \"CLEO Copy\").[/]" if kind == "ATF" else
                      "  [red]✖ That doesn't look like a 5320.23 CLEO copy from the generator.[/]")
            continue
        old = dest.read_bytes() if dest.is_file() else None
        atf.FORMS.mkdir(exist_ok=True)
        dest.write_bytes(src.read_bytes())
        probs = atf.template_problems(person, cleo=True)
        if probs:  # keep what worked before
            dest.write_bytes(old) if old is not None else dest.unlink()
            con.print(f"  [red]✖ It doesn't stamp: {escape('; '.join(probs))}. Not saved.[/]")
            continue
        warn = _cleo_differs(person, dest)
        con.print("  [green]✔ Saved; it stamps correctly.[/]" + (f"\n  [yellow]⚠ {escape(warn)}[/]" if warn else ""))


def _cleo_differs(person, cleo):
    """Does the CLEO copy carry the same answers as the ATF template it goes with? A warning, or ''."""
    tpl = atf.FORMS / (person["template"] if person else "5320.23.pdf")
    try:
        a, c = atf.read_template(tpl), atf.read_template(cleo)
    except Exception:
        return ""
    keys = ("trust.name", "responsible_persons.0.dob", "cleo.department", "cleo.official")
    differ = [k.split(".")[-1].replace("_", " ") for k in keys if a.get(k, "").upper() != c.get(k, "").upper()]
    return f"It differs from the ATF copy ({', '.join(differ)}): were both made from the same answers?" if differ else ""


def cleo_packets_flow():
    """Advanced > Make CLEO packets: for filed rows (e.g. when the Form 1 copies couldn't be saved after filing).
    5320.23 CLEO copies are re-stamped with each row's filed date; Form 1 copies need eForms (forms still in process)."""
    rows = atf.load_rows()
    filed = [i for i, r in enumerate(rows) if r["status"] in ("filed", "pending")]
    if not filed:
        con.print("  Nothing is filed and waiting at ATF. (An approved form's PDF no longer has the CLEO copy.)")
        return pause()
    waiting = {r["serial_number"] for r in atf.cleo_unpacked(rows)}
    last = max((rows[i]["filed_date"] for i in filed if rows[i]["filed_date"]), default="",
               key=lambda d: datetime.strptime(d, "%m/%d/%Y"))
    choices = [_row_choice(rows, i, f"  filed {rows[i]['filed_date'] or '?'}"
                           + ("" if rows[i]["serial_number"] in waiting else "  (in a packet)")) for i in filed]
    for c, i in zip(choices, filed):  # every form in no packet yet (all your batches), else the last batch again
        c.checked = rows[i]["serial_number"] in waiting if waiting else rows[i]["filed_date"] == last
    picked = _checkbox("Make a CLEO packet for these (space to tick, Enter to continue, Esc to go back):", choices=choices,
                       validate=lambda a: bool(a) or "Pick at least one").ask()
    if not picked:
        return
    for i in picked:
        if rows[i]["filed_date"]:
            for n, _, probs in atf.stamp_cleo_all(rows[i], rows[i]["filed_date"]):
                if probs:
                    con.print(f"  [yellow]⚠ CLEO copy ({'you' if n == 1 else f'responsible person {n}'}) for "
                              f"{escape(rows[i]['serial_number'])}: {escape('; '.join(probs))}[/]")
    need = {rows[i]["serial_number"]: rows[i]["filed_date"] for i in picked
            if not atf._form1_cleo_path(rows[i]["serial_number"]).is_file()}
    if need:
        con.print(f"  The Form 1 CLEO copy of {len(need)} isn't saved yet: it comes from eForms (read-only; the form must still be in process).")
        if questionary.confirm("Open the browser to get them?", default=True, auto_enter=False).ask():
            try:
                got, probs = atf.fetch_cleo_form1s(need)
            finally:
                P.finish()
            for p in probs:
                con.print(f"  [yellow]⚠ {escape(p)}[/]")
    _show_packets([rows[i]["serial_number"] for i in picked])
    pause()


def rps_flow():
    """Add, change or remove the trust's other responsible persons, and save just that."""
    t = _settings()
    try:
        others, copies = _other_rps((t.get("responsible_persons") or [])[1:])
    except Cancelled:
        con.print("  [yellow]Cancelled; nothing saved.[/]")
        return pause()
    t["responsible_persons"] = (t.get("responsible_persons") or [{}])[:1] + others
    _save_settings(t, copies)
    _report_saved(t, True, others)


def _approved_table(items, title, style):
    t = Table(box=box.ROUNDED, header_style="bold", title=title, title_justify="left", border_style=style)
    for col in ("Serial", "Caliber", "Length", "Approved", "Notes"):
        t.add_column(col)
    for r, notes in items:
        t.add_row(escape(r["serial"] or "?"), escape(r["caliber"]), escape(r["overall_length"]), escape(r["approval_date"]),
                  escape("; ".join(notes)) if notes else "[green]✔[/]")
    return t


def _not_approved_lines(nrep, marked):
    """Check approvals: the Form 1s eForms lists as disapproved or returned (atf.not_approved_report)."""
    if nrep["disapproved"]:
        t = Table(box=box.ROUNDED, header_style="bold", title_justify="left", border_style="red",
                  title=f"[bold]Disapproved or returned by ATF ({len(nrep['disapproved'])})[/]")
        for col in ("Serial", "Caliber", "Filed", "eForms says"):
            t.add_column(col)
        for row, rec in nrep["disapproved"]:
            t.add_row(escape(row["serial_number"]), escape(row["caliber"]), escape(row["filed_date"]), escape(rec["status"].lower()))
        con.print(t)
        con.print(f"  [bold red]✖[/] {len(marked)} marked disapproved. Find out why first (eForms has ATF's letter), fix it\n"
                  "    (e.g. a new 5320.23 template if an address was wrong), then file them again: [bold]Advanced > Re-file[/].")
    for key, what in (("correction", "returned for correction: open it in eForms to see what ATF wants (nothing changed here)"),
                      ("unsure", "not approved in eForms, but its dates don't show whether that's this filing (nothing changed here)")):
        for row, rec in nrep[key]:
            con.print(f"  [yellow]⚠ {escape(row['serial_number'])}: {what}[/]")


def _in_process_lines(irep):
    """Check approvals: suppressors submitted/in process on eForms that your records don't have as filed
    (atf.in_process_report), e.g. filed by hand; offers to record them as filed. Returns the serials recorded."""
    todo = irep["unknown"] + [rec for _row, rec in irep["queued"]]
    if todo:
        t = Table(box=box.ROUNDED, header_style="bold", title_justify="left", border_style="cyan",
                  title=f"[bold]In process on eForms, not filed in your records ({len(todo)})[/]")
        for col in ("Serial", "Caliber", "Length", "Filed", "Here"):
            t.add_column(col)
        for rec in irep["unknown"]:
            f = atf._in_process_fields(rec)
            t.add_row(escape(rec["serial"]), escape(f["caliber"]), escape(f["overall_length"]), escape(f["filed_date"]), "not in your records")
        for row, rec in irep["queued"]:
            f = atf._in_process_fields(rec)
            t.add_row(escape(rec["serial"]), escape(f["caliber"]), escape(f["overall_length"]), escape(f["filed_date"]),
                      "[bold red]queued: filing it would file it twice[/]" if row["status"] == "" else "[red]disapproved[/]")
        con.print(t)
    for row, _rec in irep["pending"]:
        con.print(f"  [yellow]⚠ {escape(row['serial_number'])}: pending here and in process on eForms, so it was submitted:\n"
                  "    Resolve a pending row > It was filed.[/]")
    if irep["other"]:
        con.print(f"  [dim]{len(irep['other'])} other NFA item(s) in process that aren't in your queue: listed once approved.[/]")
    if not todo:
        return []
    serials = [r["serial"] for r in todo]
    names = ", ".join(serials[:6]) + (", …" if len(serials) > 6 else "")
    if not questionary.confirm(f"Record the {len(todo)} item(s) already submitted on eForms ({names}) as filed?",
                               default=True).ask():
        if irep["queued"]:
            con.print("  [yellow]⚠ Not recorded. The queued ones are still queued: remove them (Edit or remove a queued\n"
                      "    item) or File would submit them again.[/]")
        return []
    try:
        return atf.record_in_process(todo)
    except Exception as e:
        con.print(f"  [red]✖ Couldn't record them: {escape(str(e).splitlines()[0])}[/]")
        return []


def approvals_flow():
    con.print(Panel("Reads your [bold]approved[/] Form 1s on eForms. Read-only: it only clicks Search, View Form, View PDF\n"
                    "and Go Home. Each PDF is saved to out/approved/, and suppressors are checked against your records by\n"
                    "serial (caliber, overall length). SBRs, SBSs and other types go in their own list. The first run fetches every\n"
                    "approved form (roughly 10-20 seconds each); later runs only fetch new approvals. It also looks at forms\n"
                    "still in process (so ones you filed by hand can be recorded as filed) and, while forms are waiting, for\n"
                    "disapproved and returned ones, so you can file those again.",
                    title="Check approvals", border_style="cyan", expand=False))
    if not questionary.confirm("Open the browser?", default=True, auto_enter=False).ask():
        return
    others, in_process = [], []
    try:
        found, problems = atf.fetch_approved(others, in_process)
    finally:
        P.finish()
    records, more = atf.read_approved(found)
    rejected, more_rejected = atf.read_approved(others)
    submitted, more_submitted = atf.read_approved(in_process)
    more += more_rejected + more_submitted
    rep = atf.approval_report(records, atf.load_rows(), atf.load_trust())
    sup = sum(1 for r in records if "SILENCER" in r["type"].upper())
    nfa = [{"type": " ".join(r["type"].upper().split())} for r in records if atf.is_other_nfa(r)]
    unread = sum(rep["skipped"].values())
    con.print(f"\n  [bold]{len(records)}[/] approved Form 1s: [bold]{sup}[/] suppressor(s)"
              + (f", [bold]{escape(atf.nfa_counts(nfa))}[/]" if nfa else "")
              + (f"; [yellow]{unread} with a type that couldn't be read (not recorded)[/]" if unread else "") + "\n")
    if rep["matched"]:
        con.print(_approved_table(rep["matched"], f"[bold]Approved, matches your records ({len(rep['matched'])})[/]", "green"))
    if rep["differs"]:
        con.print(_approved_table(rep["differs"], f"[bold]Approved, check these ({len(rep['differs'])})[/]", "yellow"))
    if rep["unknown"]:
        con.print(_approved_table(rep["unknown"], f"[bold]Approved, NOT in your records ({len(rep['unknown'])})[/]", "cyan"))
    updated, added = atf.apply_approvals(records)
    nrep = atf.not_approved_report(rejected, atf.load_rows())
    marked = atf.record_disapprovals([row["serial_number"] for row, _ in nrep["disapproved"]])
    _not_approved_lines(nrep, marked)
    irep = atf.in_process_report(submitted, atf.load_rows())
    recorded = _in_process_lines(irep)
    waiting = [r["serial_number"] for r in atf.approval_report(records, atf.load_rows(), atf.load_trust())["waiting"]
               if r["serial_number"] not in marked]
    con.print(f"  Filed, not approved yet: [bold]{len(waiting)}[/]" + (f"  ({escape(', '.join(waiting[:12]))}{', …' if len(waiting) > 12 else ''})" if waiting else ""))
    alerts = ([f"serial {s} is on more than one approved Form 1" for s in rep["duplicates"]]
              + [f"serial {s} is on more than one submitted/in process Form 1 (filed twice? see eForms)" for s in irep["duplicates"]]
              + problems + more)
    if alerts:
        con.print(Panel("\n".join(f"• {escape(a)}" for a in alerts), title="Look at these", border_style="red", expand=False))
    if rep["unknown"]:
        serials = [r["serial"] for r, _ in rep["unknown"]]
        names = ", ".join(serials[:6]) + (", …" if len(serials) > 6 else "")
        if questionary.confirm(f"Add the {len(serials)} approved suppressor(s) that aren't in your records ({names}) to your inventory?",
                               default=True).ask():
            more_updated, added = atf.apply_approvals(records, import_unknown=True)
            updated += more_updated
    new_nfa = atf.record_sbrs(records)
    misread = atf.drop_misread_nfa(records)
    if atf.server_settings():
        with con.status("Saving new approval PDFs on your server…"):
            sent = atf.send_approval_pdfs(records)
        if sent:
            con.print(f"  [green]✔[/] {sent} approval PDF(s) saved on your server.")
    if updated or added:
        con.print(f"  [green]✔[/] Inventory updated: {len(updated)} approval(s) recorded, {len(added)} suppressor(s) added.")
    if recorded:
        con.print(f"  [green]✔[/] {len(recorded)} item(s) in process on eForms recorded as filed: they wait for approval here.")
    if new_nfa:
        label = atf.nfa_label(atf.load_sbrs())
        con.print(f"  [green]✔[/] {label}: {new_nfa} added (Inventory > Show another view > {label}).")
    if misread:
        con.print(f"  [green]✔[/] {misread} suppressor(s) that an older version listed as other NFA items were taken off that list.")
    con.print("  [dim]PDFs: out/approved/[/]")
    pause()


def advanced_flow():
    trust_filing = atf.applicant_type(_settings()) == "trust"
    what = questionary.select("Advanced:", choices=[
        questionary.Choice("Preview the steps for a row (no browser)", preview_flow),
        questionary.Choice("Practice run: fill a form without submitting", practice_flow)] + ([
        questionary.Choice("Regenerate a 5320.23 with a different date", redate_flow)] if trust_filing else []) + [
        questionary.Choice("Make CLEO packets for filed forms", cleo_packets_flow),
        questionary.Choice("Re-file a disapproved or already filed row", refile_flow),
        questionary.Choice("Capture portal pages (when ATF changes the site)", lambda: (atf.cmd_inspect(None), pause())),
        questionary.Choice("Check for a new version now", lambda: update_flow(force=True)),
        questionary.Choice("Back", "back")]).ask()
    if callable(what):
        return what()


def icn_flow():
    """Settings > Internal control number on eForms: the serial (the default) or left empty."""
    t = _settings()
    con.print("  [dim]Each Form 1 has an Internal Control Number box for your own reference. With the serial in it,\n"
              "  the eForms home page can search by serial and its results list shows which suppressor each form is.[/]")
    on = questionary.select("Internal control number:", default="on" if atf.icn_is_serial(t) else "off", choices=[
        questionary.Choice("The suppressor's serial", "on"),
        questionary.Choice("Leave it empty", "off")]).ask()
    if on is None:
        return
    t["icn_serial"] = on == "on"
    _save_settings(t)
    con.print("  [green]✔ Saved.[/]")
    pause()


def _folder_name(folder):
    """A folder's own name (or its drive's), never the whole path: screenshots get shared."""
    p = Path(str(folder)).expanduser()
    return p.name or p.anchor or str(p)


def _backup_folder_ok(s):
    p = Path(_clean_path(s))
    if not s.strip():
        return "Required (drag the folder into this window)"
    if not p.is_dir():
        return "Folder not found"
    root = atf.ROOT.resolve()
    if p.resolve() == root or root in p.resolve().parents:
        return "That's inside the helper's folder: choose a USB drive or a cloud folder"
    return True


def backup_flow():
    """Settings > Backups: a daily copy of the records stays on this computer by itself; a backup folder (a USB drive,
    a cloud folder) gets a copy of everything, kept up to date while it's connected."""
    t = _settings()
    folder = atf.backup_folder(t)
    con.print(Panel(
        "Your records (inventory, approvals, filing log) and files (settings, fingerprints, photo, trust document,\n"
        "5320.23 templates) live only in this folder. A copy of the records is kept here by itself, once a day they\n"
        f"change (out/backups, the last {atf.BACKUP_KEEP_DAYS}). For a copy that survives this computer, choose a backup folder on a\n"
        "USB drive or in a cloud folder (iCloud Drive, OneDrive, Dropbox...): everything is copied there, then only\n"
        "what's new or changed, whenever the menu is open and the folder is there. It holds personal files: keep it private.",
        title="Backups", border_style="cyan", expand=False))
    if folder:
        there = Path(folder).expanduser().is_dir()
        con.print(f"  Backup folder: [bold]{escape(_folder_name(folder))}[/]"
                  + ("" if there else " [yellow](not there now: is the drive connected?)[/]"))
    what = questionary.select("Backups:", choices=(
        [questionary.Choice("Back up now", "now"), questionary.Choice("Choose a different backup folder", "choose"),
         questionary.Choice("Stop copying to the backup folder (what's there stays)", "stop")] if folder else
        [questionary.Choice("Choose a backup folder", "choose")]) + [questionary.Choice("Back", "back")]).ask()
    if what in (None, "back"):
        return
    if what == "stop":
        t.pop("backup_folder", None)
        _save_settings(t)
        con.print("  [green]✔ Saved.[/] Only the daily copy of your records on this computer is made now.")
        return pause()
    if what == "choose":
        path = questionary.path("Backup folder (drag it here):", only_directories=True, validate=_backup_folder_ok).ask()
        if not path:
            return
        t["backup_folder"] = _clean_path(path)
        _save_settings(t)
        atf.note_backup_folder_set()
    with con.status("Copying to your backup folder… (the first time takes a while)"):
        res = atf.run_backups(force=True)
    if res["error"]:
        con.print(f"  [red]✖ Not finished: {escape(res['error'])}. It's tried again each time the menu shows.[/]")
    elif res["folder"] == "missing":
        con.print("  [yellow]⚠ The backup folder isn't there: is the drive connected?[/]")
    else:
        n, size = res["copied"]
        con.print(f"  [green]✔[/] Backed up to {escape(_folder_name(atf.backup_folder()))}: "
                  + (f"{n} file{'s' if n != 1 else ''} copied ({max(1, round(size / 1048576))} MB)." if n else "already up to date.")
                  + "\n  [dim]In it: an \"eForms Form 1 backup\" folder, with a README on putting it back.[/]")
    pause()


def update_setting_flow():
    """Settings > New versions: ask GitHub once a day at start (the default), or never by itself."""
    t = _settings()
    on = questionary.select("New versions:", default="on" if update.enabled(t) else "off", choices=[
        questionary.Choice("Tell me when one is out (asks GitHub once a day, nothing personal is sent)", "on"),
        questionary.Choice("Don't check by itself (Advanced > Check for a new version now still works)", "off")]).ask()
    if on is None:
        return
    t["update_check"] = on == "on"
    _save_settings(t)
    con.print("  [green]✔ Saved.[/]")
    pause()


def update_flow(force=False):
    """Show what's new in the newest release and, on the user's yes, update this folder to it. Returns "quit" when
    the menu must stop (Windows: the user starts it again); on Mac/Linux the updated menu starts in its place."""
    if force:
        with con.status("Asking GitHub for the newest version…"):
            rel = update.check(force=True)
    else:
        rel = update.available()
    if not rel:
        con.print("  [yellow]⚠ Couldn't ask GitHub for the newest version (offline?). Try again later.[/]")
        return pause()
    if not update.newer(rel["version"]):
        con.print(f"  [green]✔ You have the newest version ({atf.__version__}).[/]")
        return pause()
    from rich.markdown import Markdown
    notes = "\n".join(rel.get("notes", "").strip().splitlines()[:40]) or "(no release notes)"
    con.print(Panel(Markdown(notes), title=f"What's new in {escape(rel['version'])} (you have {atf.__version__})",
                    border_style="cyan", padding=(1, 2)))
    problems = update.blockers()
    if problems:
        con.print("  [yellow]⚠ Not now: " + escape("; ".join(problems)) + ".[/]")
        return pause()
    con.print("  [dim]Your settings, inventory, templates and filing records (data, forms, out) aren't touched."
              + (" This folder was set up with Git: git moves it to the released version." if update.kind() == "git"
                 else " The new version is downloaded from GitHub; replaced files are kept in .update-backup.") + "[/]")
    if not questionary.confirm(f"Update to {rel['version']} now?", default=True, auto_enter=False).ask():
        return None
    try:
        with con.status("Updating…") as st:
            res = update.apply(rel, say=lambda text: st.update(escape(text)))
    except update.UpdateError as e:
        con.print(f"  [bold red]✖ Not updated: {escape(str(e))}[/]")
        return pause()
    con.print(f"  [bold green]✔ Updated to {escape(res['version'])}.[/]"
              + (" [dim]Python packages and Chromium were updated too.[/]" if res["packages"] else ""))
    if res["server_api"]:
        con.print("  [yellow]⚠ Your inventory server needs this update too (see server/README.md); until it has it, "
                  "this helper can't use it.[/]")
    if os.name == "nt":
        con.input("\n[dim]Press Enter to close it, then start it again with .\\atf.cmd…[/] ")
    else:
        con.input("\n[dim]Press Enter to start the new version…[/] ")
        update.restart()
    return "quit"


def menu():
    atf.emit, atf.ask = P.emit, P.ask
    if not (atf.DATA / "trust.yaml").exists():
        settings_flow(first=True)
    checking = update.check_in_background()  # GitHub, at most once a day; the home screen shows the answer once it's in
    if not atf.server_settings():
        if not atf.SUPP.exists():
            atf.save_rows([])
        atf.backfill_filed_dates()
    try:  # approved suppressors without a filed date (filed by hand before this tool): item 9 of their saved PDF
        atf.backfill_from_approval_pdfs()
    except Exception:  # e.g. the server can't be reached: tried again next time
        pass
    if checking:  # a check is due (once a day): give GitHub up to 2 s, so the first home screen can say what it found
        checking.join(2)
    while True:
        server = atf.server_settings()
        try:
            rows = atf.load_rows()
        except remote.ServerError as e:  # unreachable, and nothing seen yet to show
            con.clear()
            con.print(f"[bold]eForms Form 1[/] [dim]v{atf.__version__}[/]\n  [red]✖ Your inventory server can't be reached: "
                      f"{escape(str(e))}[/]")
            what = questionary.select("What next?", choices=[questionary.Choice("Try again", "again"),
                                      questionary.Choice("Settings", settings_menu), questionary.Choice("Quit", "quit")]).ask()
            if what in (None, "quit"):
                return
            if callable(what):
                what()
            continue
        atf.run_backups()  # only what changed since the last time; never raises
        home(rows)
        stale = atf.backup_stale_days()
        if stale:
            con.print(f"  [yellow]⚠ Your backup folder hasn't been reachable for {stale} days: is the drive connected? "
                      "(Settings > Backups)[/]")
        probs = atf.settings_problems()
        if probs:
            con.print(f"  [yellow]⚠ Settings incomplete ({len(probs)}): {escape(probs[0])}{' …' if len(probs) > 1 else ''}[/]")
        queued = [r["serial_number"] for r in rows if r["status"] not in atf.SKIP]
        pending = [r["serial_number"] for r in rows if r["status"] == "pending"]
        choices = []
        if pending:
            choices.append(questionary.Choice(f"⚠ Resolve a pending row ({', '.join(pending)})", resolve_flow))
        if queued:
            names = ", ".join(queued[:4]) + (", …" if len(queued) > 4 else "")
            choices.append(questionary.Choice(f"File {len(queued)} queued item{'s' if len(queued) > 1 else ''} ({names})", file_flow))
        choices += [questionary.Choice("Inventory", inventory_flow), questionary.Choice("Add suppressors or an SBR", add_flow)]
        if any(r["status"] == "approved" and not atf.is_built(r) for r in rows):
            choices.append(questionary.Choice("Building one? Find the serial to use", build_serial_flow))
        if any(r["status"] == "" for r in rows):
            choices.append(questionary.Choice("Edit or remove a queued item", edit_queued_flow))
        new = update.available()
        if new:
            choices.append(questionary.Choice(f"⬆ Update to version {new['version']}", update_flow))
        choices += [questionary.Choice("Check approvals on eForms", approvals_flow), questionary.Choice("Settings", settings_menu),
                    questionary.Choice("Advanced…", advanced_flow), questionary.Choice("Quit", "quit")]
        what = questionary.select("What next?", choices=choices).ask()
        if what in (None, "quit"):
            return
        try:
            if what() == "quit":  # updated, and the new version has to be started again (Windows)
                return
        except SystemExit as e:  # the engine exits with a message (or 1 after a failure it already reported)
            P.finish()
            if isinstance(e.code, str):
                con.print(f"  [bold red]✖ {escape(e.code)}[/]")
            pause()
        except KeyboardInterrupt:
            P.finish()
            con.print("\n  [yellow]Stopped.[/]")
            pause()
        except (atf.ServerReadOnly, remote.ServerError) as e:
            P.finish()
            con.print(f"  [yellow]{escape(str(e))}[/]")
            pause()
        except Exception as e:  # anything unexpected: a short message, the details in a file, and back to the menu
            P.finish()
            log = atf.OUT / "last_error.txt"
            try:
                atf.OUT.mkdir(parents=True, exist_ok=True)
                log.write_text(f"{datetime.now():%Y-%m-%d %H:%M:%S}\n{traceback.format_exc()}", encoding="utf-8")
                where = f" Details: {log} (it can contain your serials; share it only with someone helping you)."
            except Exception:
                where = ""
            con.print(f"  [bold red]✖ Something went wrong: {escape(str(e).splitlines()[0] if str(e) else type(e).__name__)}[/]")
            con.print(f"  [dim]Any browser it opened has been closed; the lines above say whether it logged out.{escape(where)}[/]")
            pause()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.argv[0] = "atf"
        atf.main()
    else:
        try:
            menu()
        except KeyboardInterrupt:
            pass
