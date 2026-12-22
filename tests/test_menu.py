"""The ./atf menu (src/ui.py) with scripted answers: adding, filing, resolving, and screenshot-safe output."""
import csv
import os
import sys

import pytest
import questionary

from conftest import add_other_rp, atf, make_individual, pick, queue, ui

QUIT = lambda kw: "quit"  # noqa: E731


def test_add_then_file_two(configured, portal, answers, screen):
    queue(("T101", "22", "filed", "900000101"), ("T102", "9", "filed", "900000102"))
    portal([("T103", "9"), ("T104", "22")])
    checks = {}

    def serial(kw):
        checks["dup"], checks["blank"] = kw["validate"]("t102"), kw["validate"]("  ")
        return kw["default"]
    answers(pick("Add suppressors"), pick("Suppressors"), "1", serial, lambda kw: kw["default"], "6.5", True, "1", lambda kw: kw["default"], "22",
            lambda kw: (checks.setdefault("len_default", kw["default"]), kw["default"])[1], False,
            pick("File 2 queued"), "all", False, True, QUIT)
    ui.menu()
    out, rows = screen.getvalue(), atf.load_rows()
    assert [(r["serial_number"], r["caliber"], r["status"]) for r in rows[2:]] == [("T103", "9", "filed"), ("T104", "22", "filed")]
    assert checks == {"dup": "That serial is already in the list", "blank": "Enter a serial number", "len_default": "6.5"}
    assert [r["overall_length"] for r in rows[2:]] == ["6.5", "6.5"]                       # per suppressor, recorded
    for shown in ("✔ Applicant type", "✔ Responsible person", "Serial number", "Your turn in the browser",
                  "Filed: application #…0001", "Filed: application #…0002", "Result"):
        assert shown in out, shown
    assert "DOE FAMILY TRUST" not in out.upper() and "900000102" not in out and "(hidden)" in out  # screenshot-safe
    assert (atf.OUT / "5320.23_T103.pdf").exists()


def test_file_as_individual_from_the_menu(configured, portal, answers, screen):
    queue(("S1", "9"))
    make_individual()
    portal([("S1", "9")])
    answers(pick("File 1 queued"), "all", False, True, QUIT)
    ui.menu()
    out = screen.getvalue()
    assert "Filing as: an individual (you)" in out and "Questions 11.A-11.M.1: all No; 11.M.2: N/A" in out
    assert "answers to questions 11.A-11.M above are true today" in out and "5320.23s generated" not in out
    assert atf.load_rows()[0]["status"] == "filed" and "Answer 11.A" in out


def test_file_with_another_responsible_person(configured, portal, answers, screen):
    """The fake portal's mini mapping has no popup steps (the real ones are tested in test_portal.py): here, the menu
    stamps everyone's 5320.23, asks about everyone's SSN and says who goes on the form, without naming anyone."""
    queue(("S1", "9"))
    add_other_rp()
    portal([("S1", "9")])
    answers(pick("File 1 queued"), "all", lambda kw: (answers.kw.setdefault("ssn", kw), False)[1], True, QUIT)
    ui.menu()
    out = screen.getvalue()
    assert "Responsible persons: you + 1 other (Co-Trustee), each with their 5320.23 dated today" in out
    assert "5320.23s generated" in out and "(2 per form)" in out
    assert "Jane" not in out and "Roe" not in out                              # screenshot-safe: titles, no names
    assert [m for k, m in answers.asked if k == "confirm"][0].startswith("Type the SSNs (yours and each other")
    assert (atf.OUT / "5320.23_S1.jane-roe.pdf").exists() and atf.load_rows()[0]["status"] == "filed"


def test_practice_run_never_submits(configured, portal, answers, screen):
    queue(("S1", "9"))
    state = portal([("S1", "9")])
    answers(pick("Advanced"), pick("Practice run"), lambda kw: kw["choices"][0].value, True, QUIT)
    ui.menu()
    out = screen.getvalue()
    assert atf.load_rows()[0]["status"] == "" and state["logged_out"]           # still queued: nothing signed
    assert "Your turn in the browser" not in out and "Practice run (nothing is submitted)" in out
    assert "Serial number" in out                                                # the read-back check still runs


def test_declining_confirmation_opens_no_browser(configured, answers, screen, monkeypatch):
    queue(("S1", "9"))
    monkeypatch.setattr(atf, "_browser", lambda: (_ for _ in ()).throw(AssertionError("browser opened")))
    answers(pick("File 1 queued"), "all", False, False, QUIT)
    ui.menu()
    assert atf.load_rows()[0]["status"] == ""
    assert answers.kw["Confirm and open the browser?"]["auto_enter"] is False   # 'y' alone doesn't start it: Enter does


@pytest.mark.skipif(os.name == "nt", reason="uses a POSIX pseudo-terminal")
def test_keys_typed_ahead_cannot_answer_the_login_prompt(monkeypatch):
    """An Enter pressed after 'y' on "Open the browser?" must not answer "Log in ... then press Enter"."""
    import pty
    import select
    master, slave = pty.openpty()
    tty = os.fdopen(slave, "r")
    os.write(master, b"\n")                                        # the stray Enter, typed before the prompt
    assert select.select([tty], [], [], 1)[0]                       # it's waiting in the terminal
    monkeypatch.setattr(sys, "stdin", tty)
    ui._drop_typeahead()
    assert not select.select([tty], [], [], 0.2)[0]                 # gone
    tty.close()
    os.close(master)


def test_incomplete_settings_block_filing(configured, answers, screen):
    queue(("S1", "9"))
    (atf.FORMS / "5320.23.pdf").unlink()
    answers(pick("File 1 queued"), QUIT)
    ui.menu()
    assert "Fix these in Settings first" in screen.getvalue() and atf.load_rows()[0]["status"] == ""


def test_resolve_pending(configured, answers, screen):
    queue(("S1", "9", "pending"), ("S2", "9", "pending"))
    checks = {}

    def number(kw):
        checks["bad"] = kw["validate"]("20-27")
        return "900000201"
    answers(pick("⚠ Resolve"), lambda kw: kw["choices"][0].value, "filed", number, pick("⚠ Resolve"), "queued", QUIT)
    ui.menu()
    rows = atf.load_rows()
    assert (rows[0]["status"], rows[0]["application_number"], rows[1]["status"]) == ("filed", "900000201", "")
    assert checks["bad"] == "Digits only"
    with open(atf.OUT / "submissions.csv", newline="", encoding="utf-8") as f:
        assert list(csv.reader(f))[-1][1:] == ["S1", "9", "900000201"]


def test_home_shows_last_five_filed_and_short_numbers(configured, answers, screen):
    queue(*[(f"T{n:03d}", "9", "filed", f"9000000{n:02d}") for n in range(1, 11)], ("T011", "9"))
    answers(QUIT)
    ui.menu()
    out = screen.getvalue()
    assert "… 5 earlier" in out and "T005" not in out and "T006" in out and "T011" in out
    assert "…0010" in out and "900000010" not in out


@pytest.mark.parametrize("last, suggested", [
    ("A046", "A047"), ("A099", "A100"), ("ABC-0099", "ABC-0100"), ("0012", "0013"), ("SN99", "SN100"),
    ("MS-2026-01", "MS-2026-02"), ("2026-001A", "2026-002A"), ("abc12x", "abc13x"), ("AB 12", "AB 13"),
    ("XYZ", ""), ("", "")])
def test_next_serial(last, suggested):
    assert ui.next_serial(last) == suggested


def test_short_application_number():
    assert (ui.short("900000102"), ui.short(""), ui.short("UNKNOWN"), ui.short("123")) == ("…0102", "", "UNKNOWN", "123")


def test_serial_key_is_natural():
    assert sorted(["S10", "S9", "s100", "S10A", "A1"], key=atf.serial_key) == ["A1", "S9", "S10", "S10A", "s100"]


def test_filed_dates_backfilled_from_the_log(configured):
    queue(("T1", "9", "filed", "900000001"), ("T2", "9"))
    (atf.OUT / "submissions.csv").write_text("timestamp,serial_number,caliber,application_number\n2026-10-08T21:57:48,T1,9,900000001\n",
                                             encoding="utf-8")
    rows = atf.backfill_filed_dates()
    assert rows[0]["filed_date"] == "10/08/2026" and rows[1]["filed_date"] == ""
    assert atf.load_rows()[0]["filed_date"] == "10/08/2026"


def test_approved_rows_are_never_refiled(configured):
    queue(("T1", "9", "approved"), ("T2", "9"))
    assert atf.pick_row(atf.load_rows(), None) == 1
    with pytest.raises(SystemExit, match="approved"):
        atf.pick_row(atf.load_rows(), 1)


def test_inventory_screen(configured, answers, screen):
    atf.save_rows([
        {"serial_number": "T10", "caliber": "22", "status": "approved", "approved_date": "08/15/2026", "eform_id": "1000010", "conditions": ""},
        {"serial_number": "T9", "caliber": "22", "status": "approved", "approved_date": "02/14/2026", "eform_id": "1000009",
         "conditions": "MARKING"},
        {"serial_number": "T11", "caliber": "9", "status": "filed", "filed_date": "10/01/2026", "application_number": "900000011"},
        {"serial_number": "T12", "caliber": "9", "status": ""}])
    answers(pick("Inventory"), "show", "approved", "back", QUIT)
    ui.menu()
    out = screen.getvalue()
    full = out.split("Inventory · All (4)")[1].split("Inventory · Approved")[0]
    assert full.index("T9") < full.index("T10") < full.index("T11") < full.index("T12")        # serial order
    assert "so far" in full and "…0011" in full and "900000011" not in full and "⚠ conditions" in full
    assert "4 suppressors · 2 approved · 1 in progress · 1 queued" in out
    approved = out.split("Inventory · Approved (2)")[1].split("eForms Form 1")[0]                # just that view, not the home screen after
    assert "T9" in approved and "T11" not in approved and "T12" not in approved


def _inventory_rows():
    atf.save_rows([
        {"serial_number": "T2", "caliber": "22", "overall_length": "12", "status": "approved", "approved_date": "08/15/2026",
         "eform_id": "1000002", "control_number": "20260000002"},
        {"serial_number": "T10", "caliber": "9", "overall_length": "12", "status": "filed", "filed_date": "10/08/2026",
         "application_number": "900000010"},
        {"serial_number": "T11", "caliber": "9", "overall_length": "12", "status": ""},
        {"serial_number": "T12", "caliber": "9", "overall_length": "6.5", "status": ""}])


def test_edit_and_remove_queued(configured, answers, screen):
    _inventory_rows()
    offered = {}

    def which(kw):
        offered["rows"] = [c.title for c in kw["choices"]]
        return kw["choices"][1].value                                  # T11 ([0] = Several at once)
    dup = {}

    def new_serial(kw):
        dup["msg"] = kw["validate"]("t12")
        return "T13"
    answers(pick("Edit or remove"), which, "serial_number", new_serial,
            pick("Edit or remove"), lambda kw: kw["choices"][2].value, "overall_length", "7.25",   # T13 is 2nd row now
            pick("Edit or remove"), lambda kw: kw["choices"][1].value, "remove", True,              # remove T12
            QUIT)
    ui.menu()
    rows = {r["serial_number"]: r for r in atf.load_rows()}
    assert offered["rows"][0].startswith("Several at once") and offered["rows"][1].startswith("T11")
    assert len(offered["rows"]) == 4 and not any("T2 " in t or "T10" in t for t in offered["rows"])
    assert dup["msg"] == "That serial is already in the list"
    assert set(rows) == {"T2", "T10", "T13"} and rows["T13"]["overall_length"] == "7.25"
    assert rows["T2"]["status"] == "approved" and rows["T10"]["status"] == "filed"              # locked rows untouched


def test_edit_caliber_of_several_queued_at_once(configured, answers, screen):
    _inventory_rows()
    atf.save_rows(atf.load_rows() + [{"serial_number": s, "caliber": "9mm", "overall_length": "7", "status": ""}
                                     for s in ("T13", "T14", "T15")])
    offered = {}

    def tick(kw):
        offered["rows"] = [c.title for c in kw["choices"]]
        return [c.value for c in kw["choices"] if c.title.startswith(("T12", "T13", "T15"))]

    def caliber(kw):
        offered["default"], offered["blank"] = kw["default"], kw["validate"]("  ")
        return " 9 "
    answers(pick("Edit or remove"), pick("Several at once"), tick, "caliber", caliber, True, QUIT)
    ui.menu()
    rows = {r["serial_number"]: r for r in atf.load_rows()}
    assert [t.split()[0] for t in offered["rows"]] == ["T11", "T12", "T13", "T14", "T15"]     # queued only
    assert offered["default"] == "" and offered["blank"] == "Enter a caliber"                  # 9 and 9mm differ: no default
    assert {s: rows[s]["caliber"] for s in rows} == {"T2": "22", "T10": "9", "T11": "9", "T12": "9", "T13": "9",
                                                     "T14": "9mm", "T15": "9"}
    assert "Updated 3" in screen.getvalue()


def test_edit_several_cancelled_or_not_queued_saves_nothing(configured, answers, screen):
    _inventory_rows()
    answers(pick("Edit or remove"), pick("Several at once"), lambda kw: [kw["choices"][0].value, kw["choices"][1].value],
            "overall_length", "5", False, QUIT)                                                  # said No at the confirmation
    ui.menu()
    assert [r["overall_length"] for r in atf.load_rows()] == ["12", "12", "12", "6.5"]
    with pytest.raises(ValueError, match="not queued: T10"):
        atf.edit_queued_many(["T11", "T10"], {"caliber": "45"})                                 # T10 is filed: locked
    assert [r["caliber"] for r in atf.load_rows()] == ["22", "9", "9", "9"]


@pytest.mark.parametrize("sure", [True, False])
def test_remove_several_queued_at_once(configured, answers, screen, sure):
    _inventory_rows()
    answers(pick("Edit or remove"), pick("Several at once"), lambda kw: [c.value for c in kw["choices"]],
            pick("Remove them"), sure, QUIT)
    before = [r["serial_number"] for r in atf.load_rows()]
    queued = [r["serial_number"] for r in atf.load_rows() if r["status"] == ""]
    ui.menu()
    left = [r["serial_number"] for r in atf.load_rows()]
    assert len(queued) > 1 and left == ([s for s in before if s not in queued] if sure else before)
    assert all(s in screen.getvalue() for s in queued)


def test_remove_many_is_all_or_nothing(configured):
    _inventory_rows()
    before = atf.load_rows()
    with pytest.raises(ValueError, match="not queued: T10"):
        atf.remove_queued_many(["T11", "T10"])                                                  # T10 is filed: locked
    assert atf.load_rows() == before


def test_open_approved_pdf(configured, answers, screen, monkeypatch):
    _inventory_rows()
    folder = atf.OUT / "approved"
    folder.mkdir()
    (folder / "T2.pdf").write_bytes(b"%PDF")
    (folder / "index.csv").write_text("eform_id,file\n1000002,T2.pdf\n", encoding="utf-8")
    opened = []
    monkeypatch.setattr(ui, "open_file", lambda p: opened.append(p))
    answers(pick("Inventory"), pick("Open an approved PDF"), lambda kw: kw["choices"][0].value, "back", QUIT)
    ui.menu()
    assert opened == [folder / "T2.pdf"]


def test_export_inventory(configured):
    from openpyxl import load_workbook
    _inventory_rows()
    path = atf.export_inventory(atf.OUT / "inv.xlsx")
    ws = load_workbook(path).active
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][:4] == ("Serial", "Caliber", "Length (in)", "Status")
    assert [r[0] for r in rows[1:]] == ["T2", "T10", "T11", "T12"]                             # serial order
    assert rows[4][2] == 6.5 and rows[3][3] == "queued" and ws.freeze_panes == "A2"
    assert rows[1][10] == "20260000002"                                                        # full numbers in the file


def test_add_a_run_of_serials(configured, answers, screen):
    queue(("T054", "9", "filed", "900000054"))
    seen = {}

    def first(kw):
        seen["default"], seen["letters"] = kw["default"], kw["validate"]("ABC")
        return kw["default"]
    answers(pick("Add suppressors"), pick("Suppressors"), "10", first, "9", "12", True, False, QUIT)
    ui.menu()
    rows = atf.load_rows()
    assert seen == {"default": "T055", "letters": "To add several, the serial needs a number to count up from"}
    assert [r["serial_number"] for r in rows[1:]] == [f"T0{n}" for n in range(55, 65)]
    assert {(r["caliber"], r["overall_length"], r["status"]) for r in rows[1:]} == {("9", "12", "")}
    assert "Added T055 – T064 (10 suppressors)" in screen.getvalue()


def test_a_run_that_would_clash_adds_nothing(configured, answers, screen):
    queue(("T054", "9", "filed"), ("T057", "9"))
    answers(pick("Add suppressors"), pick("Suppressors"), "5", "T055", "9", "12",          # T055..T059 would include T057
            "3", "T058", "9", "12", True, False, QUIT)                  # then a custom count that fits: T058..T060
    ui.menu()
    serials = [r["serial_number"] for r in atf.load_rows()]
    assert "Already in your list: T057. Nothing added." in screen.getvalue()
    assert serials == ["T054", "T057", "T058", "T059", "T060"]


def test_serial_run():
    assert ui.serial_run("A-0098", 3) == ["A-0098", "A-0099", "A-0100"]
    assert ui.serial_run("2026-009A", 2) == ["2026-009A", "2026-010A"]
    assert ui.serial_run("XYZ", 2) == [] and ui.serial_run("XYZ", 1) == ["XYZ"]



def _sbrs():
    atf.save_sbrs([{"serial_number": "R2", "caliber": "5.56", "model": "X15", "barrel_length": "10.5", "overall_length": "26",
                    "approved_date": "09/13/2026", "eform_id": "1000020", "control_number": "", "conditions": ""},
                   {"serial_number": "R10", "caliber": "300", "model": "Y9", "barrel_length": "8", "overall_length": "24",
                    "approved_date": "09/14/2026", "eform_id": "1000021", "control_number": "", "conditions": "MARK IT"}])


def test_sbr_inventory_view_and_summary(configured, answers, screen):
    _inventory_rows()
    _sbrs()
    answers(pick("Inventory"), "show", "sbrs", "back", QUIT)
    ui.menu()
    out = screen.getvalue()
    view = out.split("Inventory · SBRs (2)")[1].split("eForms Form 1")[0]
    assert view.index("R2") < view.index("R10") and "10.5" in view and "X15" in view and "eForm …0021" in view
    assert "T11" not in view                                                                    # suppressors not in this view
    assert view.count("✔ approved") == 2 and "2 SBRs · 2 approved" in view                     # same look as suppressors
    assert "suppressors ·" not in view                                                          # its own summary line
    assert "⚠ approved with conditions: R10" in view and "data/sbrs.csv" in view
    assert "· 2 SBRs" in out


def test_open_sbr_pdf_and_export_sheet(configured, answers, screen, monkeypatch):
    from openpyxl import load_workbook
    _inventory_rows()
    _sbrs()
    folder = atf.OUT / "approved"
    folder.mkdir()
    (folder / "R2.pdf").write_bytes(b"%PDF")
    (folder / "index.csv").write_text("eform_id,file\n1000020,R2.pdf\n", encoding="utf-8")
    opened = []
    monkeypatch.setattr(ui, "open_file", lambda p: opened.append(p))
    answers(pick("Inventory"), pick("Open an approved PDF"), lambda kw: next(c.value for c in kw["choices"] if c.title.startswith("R2")),
            "back", QUIT)
    ui.menu()
    assert opened == [folder / "R2.pdf"]
    wb = load_workbook(atf.export_inventory(atf.OUT / "inv.xlsx"))
    rows = list(wb["SBRs"].iter_rows(values_only=True))
    assert wb.sheetnames == ["Inventory", "SBRs"] and [r[0] for r in rows[1:]] == ["R2", "R10"] and rows[1][4] == 10.5
    assert rows[0][1:3] == ("Type", "Caliber/gauge") and rows[1][1] == "SHORT BARRELED RIFLE"   # an older row, with no type: an SBR


def _mixed_nfa():
    """R2 from before types (an SBR), two shotguns (made up)."""
    _sbrs()
    atf.save_sbrs(atf.load_sbrs()[:1] + [
        {"serial_number": f"G{n}", "type": "SHORT BARRELED SHOTGUN", "caliber": "12", "model": "Y9", "barrel_length": "14", "overall_length": "26",
         "approved_date": "09/14/2026", "eform_id": f"100003{n}", "control_number": "", "conditions": ""} for n in (5, 6)])


def test_a_mix_of_types_in_the_menu_and_export(configured, answers, screen, monkeypatch):
    from openpyxl import load_workbook
    _inventory_rows()
    _mixed_nfa()
    folder = atf.OUT / "approved"
    folder.mkdir()
    (folder / "G5.pdf").write_bytes(b"%PDF")
    (folder / "index.csv").write_text("eform_id,file\n1000035,G5.pdf\n", encoding="utf-8")
    opened = []
    monkeypatch.setattr(ui, "open_file", lambda p: opened.append(p))

    def other_nfa_view(kw):
        assert "Other NFA items" in [str(c.title) for c in kw["choices"]]
        return "sbrs"
    answers(pick("Inventory"), "show", other_nfa_view, pick("Open an approved PDF"),
            lambda kw: next(c.value for c in kw["choices"] if c.title.startswith("G5 ") and "(SBS, approved" in c.title), "back", QUIT)
    ui.menu()
    out = screen.getvalue()
    assert opened == [folder / "G5.pdf"]
    view = out.split("Inventory · Other NFA items (3)")[1].split("eForms Form 1")[0]
    assert "1 SBR, 2 SBSs · 3 approved" in view and "SBS" in view and "Type" in view
    assert "· 1 SBR, 2 SBSs" in out                                                             # the home summary
    wb = load_workbook(atf.export_inventory(atf.OUT / "inv.xlsx"))
    rows = list(wb["Other NFA items"].iter_rows(values_only=True))
    assert wb.sheetnames == ["Inventory", "Other NFA items"] and [r[1] for r in rows[1:]] == ["SHORT BARRELED SHOTGUN"] * 2 + ["SHORT BARRELED RIFLE"]


def test_only_shotguns_are_called_shotguns(configured, answers, screen):
    from openpyxl import load_workbook
    _inventory_rows()
    _mixed_nfa()
    atf.save_sbrs(atf.load_sbrs()[:1])                                                          # serial order: G5
    answers(pick("Inventory"), "show", "sbrs", "back", QUIT)
    ui.menu()
    assert "Inventory · SBSs (1)" in screen.getvalue() and "1 SBS · 1 approved" in screen.getvalue()
    assert load_workbook(atf.export_inventory(atf.OUT / "inv.xlsx")).sheetnames == ["Inventory", "SBSs"]


def _approved_run():
    """T1-T5 approved, T6 filed, T7 queued (made up)."""
    atf.save_rows([{"serial_number": f"T{n}", "caliber": "22", "overall_length": "12", "approved_date": "10/15/2026",
                    "status": "approved" if n <= 5 else ("filed" if n == 6 else "")} for n in range(1, 8)])


def test_record_builds_by_range(configured, answers, screen):
    _approved_run()
    seen = {}

    def spec(kw):
        seen["bad"] = kw["validate"]("T1-T3, T6")              # T6 is only filed: can't be built yet
        return "T1-T3, T5"
    answers(pick("Inventory"), pick("Record builds"), pick("Record builds (5 approved"), spec,
            "PCC Short", "Rimfire 12in", "", "PCC Long", True, "back", QUIT)   # one design per serial (T3: none)
    ui.menu()
    rows = {r["serial_number"]: r for r in atf.load_rows()}
    assert seen["bad"] == "T6 isn't one of them (approved, not built yet)"
    assert [s for s, r in rows.items() if atf.is_built(r)] == ["T1", "T2", "T3", "T5"]
    assert {s: rows[s]["design"] for s in ("T1", "T2", "T3", "T5")} == {"T1": "PCC Short", "T2": "Rimfire 12in", "T3": "", "T5": "PCC Long"}
    assert [m for k, m in answers.asked if k == "text"][1:] == [f"Design of {s} (what it is, e.g. PCC Short):" for s in ("T1", "T2", "T3", "T5")]
    assert rows["T4"]["built"] == "" and rows["T6"]["built"] == ""
    out = screen.getvalue()
    assert "Rimfire 12in" in out and "Recorded 4 as built: T1, T2, T3, T5" in out


def test_cancelling_a_design_saves_nothing(configured, answers, screen):
    _approved_run()
    answers(pick("Inventory"), pick("Record builds"), pick("Record builds"), "T1-T3", "PCC Short", None, "back", QUIT)
    ui.menu()
    assert not any(atf.is_built(r) for r in atf.load_rows())


def test_record_build_from_the_list(configured, answers, screen):
    _approved_run()
    atf.record_build(["T1", "T2", "T3"], "PCC Short")
    answers(pick("Inventory"), pick("Record builds"), pick("Record builds"), "", lambda kw: ["T4"], "Rimfire 12in", True,
            pick("Show another"), pick("Built"), "back", QUIT)
    ui.menu()
    rows = {r["serial_number"]: r for r in atf.load_rows()}
    assert rows["T4"]["design"] == "Rimfire 12in" and rows["T1"]["design"] == "PCC Short"
    out = screen.getvalue()
    assert "Inventory · Built (4)" in out and "4 built" in out


def _mixed_lengths():
    """Made up: 22s of different lengths and states, a 9 that's only filed, a 30 that's built."""
    atf.save_rows([{"serial_number": s, "caliber": c, "overall_length": n, "status": st, "approved_date": "10/15/2026",
                    "built": b, "conditions": cond}
                   for s, c, n, st, b, cond in (("T1", "22", "12", "approved", "yes", ""), ("T2", ".22", "5", "approved", "", ""),
                                                ("T3", "22", "", "approved", "", ""), ("T10", "22", "12", "approved", "", "Mark it"),
                                                ("T11", "22", "6.5", "approved", "", ""), ("T12", "22", "12", "filed", "", ""),
                                                ("N1", "9", "12", "filed", "", ""), ("H1", "30", "12", "approved", "yes", ""))])


def test_available_for_build():
    rows = [{"serial_number": s, "caliber": c, "overall_length": n, "status": st, "built": b}
            for s, c, n, st, b in (("T10", "22", "12", "approved", ""), ("T2", ".22", "5", "approved", ""), ("T3", "22", "", "approved", ""),
                                   ("T4", "22", "12", "approved", "yes"), ("T5", "22", "12", "filed", ""), ("T6", "9", "12", "approved", ""))]
    serials = lambda cal, n: [r["serial_number"] for r in atf.available_for_build(rows, cal, n)]  # noqa: E731
    assert serials("22", 5) == ["T2", "T10"]          # serial order; ".22" = "22"; no length, built, filed: left out
    assert serials(".22", 5.5) == ["T10"] and serials("22", 12) == ["T10"] and serials("22", 12.5) == []
    assert serials("9", 3) == ["T6"] and serials("45", 3) == []


def test_find_the_serial_for_a_build(configured, answers, screen):
    _mixed_lengths()
    seen = {}

    def caliber(kw):
        seen["cals"] = [(str(c.title), c.disabled) for c in kw["choices"]]
        return "22"
    answers(pick("Building one?"), caliber, "6", pick("Record T10"), "PCC Short", True, QUIT)
    ui.menu()
    out, rows = screen.getvalue(), {r["serial_number"]: r for r in atf.load_rows()}
    assert seen["cals"] == [("9", "none approved and not built"), ('22  (3 approved, not built; up to 12")', None),
                            ("30", "none approved and not built"), ("Back", None)]          # natural order
    assert 'Next serial for a caliber 22, 6" build: T10' in out and "⚠ approved with conditions: Mark it" in out
    assert "1 more fit: T11" in out and "Left out, no recorded length: T3" in out
    assert (rows["T10"]["built"], rows["T10"]["design"]) == ("yes", "PCC Short") and not atf.is_built(rows["T11"])


def test_build_serial_pick_another_or_none(configured, answers, screen):
    _mixed_lengths()
    answers(pick("Building one?"), "22", "4", pick("Record a different"), pick("T11"), "", True,
            pick("Building one?"), "22", "13",
            pick("Building one?"), "22", "4", pick("Not now"), QUIT)
    ui.menu()
    out, rows = screen.getvalue(), {r["serial_number"]: r for r in atf.load_rows()}
    assert 'Next serial for a caliber 22, 4" build: T2' in out and "2 more fit: T10, T11" in out
    assert [s for s, r in rows.items() if atf.is_built(r)] == ["T1", "T11", "H1"]
    assert 'No approved, not built caliber 22 suppressor is 13" or longer.' in out


def test_no_build_item_when_nothing_to_build(configured, answers):
    queue(("S1", "9"))
    seen = {}
    answers(lambda kw: (seen.setdefault("menu", [str(c.title) for c in kw["choices"]]), "quit")[1])
    ui.menu()
    assert not any(t.startswith("Building one?") for t in seen["menu"])


def test_change_and_clear_build(configured, answers, screen):
    _approved_run()
    atf.record_build(["T1", "T2"], "A")
    answers(pick("Inventory"), pick("Record builds"), pick("Change or clear"), pick("T1"), "edit", "PCC Short",
            pick("Record builds"), pick("Change or clear"), pick("T2"), "clear", True, "back", QUIT)
    ui.menu()
    rows = {r["serial_number"]: r for r in atf.load_rows()}
    assert (rows["T1"]["built"], rows["T1"]["design"]) == ("yes", "PCC Short")
    assert not atf.is_built(rows["T2"]) and rows["T2"]["design"] == ""


def test_only_approved_can_be_built(configured):
    _approved_run()
    with pytest.raises(ValueError, match="not approved .*: T6, T7, T99"):
        atf.record_build(["T1", "T6", "T7", "T99"], "A")
    assert not any(atf.is_built(r) for r in atf.load_rows())                    # nothing saved


def test_export_has_build_columns(configured):
    from openpyxl import load_workbook
    _approved_run()
    atf.record_build(["T3"], "PCC Short")
    ws = load_workbook(atf.export_inventory(atf.OUT / "inv.xlsx")).active
    rows = list(ws.iter_rows(values_only=True))
    i = rows[0].index("Built")
    assert rows[0][i:i + 2] == ("Built", "Design") and rows[3][i:i + 2] == ("yes", "PCC Short")
    assert rows[4][i:i + 2] == (None, None)


def test_version_on_home_and_cli(configured, answers, screen, capsys, monkeypatch):
    queue(("S1", "9"))
    answers(QUIT)
    ui.menu()
    assert f"eForms Form 1 v{atf.__version__} · Helped you out? Follow @sk360.3d2a on Instagram\n" in screen.getvalue()
    assert f"## {atf.__version__} " in (atf.ROOT / "CHANGELOG.md").read_text(encoding="utf-8")   # released with notes
    monkeypatch.setattr(sys, "argv", ["atf", "--version"])
    with pytest.raises(SystemExit):
        atf.main()
    assert capsys.readouterr().out.strip() == f"eForms Form 1 helper {atf.__version__}"


# ---------- issue #9: a way back from File ----------
def test_file_offers_all_choose_and_back(configured, answers, screen, monkeypatch):
    queue(("S1", "9"), ("S2", "9"))
    monkeypatch.setattr(atf, "file_rows", lambda *a: pytest.fail("Back must not file"))
    answers(pick("File 2 queued"), lambda kw: (answers.kw.setdefault("menu", [str(c.title) for c in kw["choices"]]), "back")[1], QUIT)
    ui.menu()
    assert answers.kw["menu"] == ["All 2 queued items (S1, S2)", "Let me choose which ones…", "Back"]
    assert [r["status"] for r in atf.load_rows()] == ["", ""]


def test_one_queued_item_has_no_choose_line(configured, answers, monkeypatch):
    queue(("S1", "9"))
    monkeypatch.setattr(atf, "file_rows", lambda *a: pytest.fail("Back must not file"))
    answers(pick("File 1 queued"), lambda kw: (answers.kw.setdefault("menu", [str(c.title) for c in kw["choices"]]), "back")[1], QUIT)
    ui.menu()
    assert answers.kw["menu"] == ["All 1 queued item (S1)", "Back"]


def test_choose_files_only_the_ticked_ones(configured, answers, monkeypatch):
    queue(("S1", "9"), ("S2", "9"), ("S3", "9"))
    filed = []
    monkeypatch.setattr(atf, "file_rows", lambda rows, todo, opts: filed.append([rows[i]["serial_number"] for i in todo]))
    answers(pick("File 3 queued"), "choose", lambda kw: [c.value for c in kw["choices"] if str(c.title).startswith("S2")],
            False, True, QUIT)                                         # tick only S2; no SSN pause; confirm
    ui.menu()
    assert filed == [["S2"]]


def test_esc_in_the_choose_list_goes_back(configured, answers, monkeypatch):
    queue(("S1", "9"), ("S2", "9"))
    monkeypatch.setattr(atf, "file_rows", lambda *a: pytest.fail("Esc must not file"))
    answers(pick("File 2 queued"), "choose", None, QUIT)                # None = what Esc (or Ctrl-C) answers
    ui.menu()
    assert [r["status"] for r in atf.load_rows()] == ["", ""]


def test_esc_answers_a_real_tick_list_with_nothing():
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    for keys, want in (("\x1b", None), ("\x1b[B \r", ["a", "b"])):  # Esc = back; arrow keys (they start with Esc) still work
        with create_pipe_input() as inp:
            inp.send_text(keys)
            q = ui._checkbox("Pick:", choices=[questionary.Choice("a", "a", checked=True), questionary.Choice("b", "b")],
                             input=inp, output=DummyOutput())
            assert q.ask() == want
