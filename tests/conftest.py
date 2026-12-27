"""Shared test setup. Everything runs against FAKE data: a sandbox folder per test, the fake 5320.23 template in
tests/fixtures, and a fake eForms portal page in a headless browser. Nothing here touches eforms.atf.gov.

Run:  .venv/bin/python -m pytest -q -n auto        (Windows: .venv\\Scripts\\python -m pytest -q -n auto)
-n auto = one process per core (pip install pytest pytest-xdist); without it the tests run one after another.
"""
import builtins
import io
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import pytest
import questionary
import yaml
from rich.console import Console

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import atf  # noqa: E402
import ui  # noqa: E402
import remote  # noqa: E402
import update  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "fake_5320.pdf"
CLEO_FIXTURE = ROOT / "tests" / "fixtures" / "fake_5320_cleo.pdf"  # its CLEO copy (make_fake_5320.py --cleo)
TODAY = date.today().strftime("%m/%d/%Y")
# What read_template() must get from the fake template (it also carries a fake SSN that must never come back)
FIXTURE_ANSWERS = {
    "trust.name": "DOE FAMILY TRUST", "responsible_persons.0.home_address.state": "Ohio",
    "responsible_persons.0.dob": "01/02/1980", "firearm.model": "N/A", "cleo.department": "SPRINGFIELD POLICE DEPARTMENT",
    "cleo.official": "PAT EXAMPLE", "cleo.title": "CHIEF OF POLICE", "cleo.address.street": "200 MAIN ST",
    "cleo.address.city": "SPRINGFIELD", "cleo.address.state": "Ohio", "cleo.address.zip": "45502",
    "responsible_persons.0.place_of_birth.state": "Ohio"}
FIXTURE_SSN = "123-45-6789"


@pytest.fixture(autouse=True)
def sandbox(tmp_path):
    """Empty data/out/forms folders; atf points at them. Restores atf.emit/ask (the menu swaps them).
    autouse: EVERY test runs here, including one that forgets to ask for it (data/ is the user's only copy).
    Its own MonkeyPatch, not the test's: a test calling monkeypatch.undo() once pointed the app back at the real
    folders (2026-10-28, it read the real server.yaml); now only this fixture's teardown undoes the sandbox."""
    monkeypatch = pytest.MonkeyPatch()
    for d in ("data", "out", "forms", "files"):
        (tmp_path / d).mkdir()
    for name, sub in (("DATA", "data"), ("OUT", "out"), ("FORMS", "forms")):
        monkeypatch.setattr(atf, name, tmp_path / sub)
    monkeypatch.setattr(atf, "SUPP", tmp_path / "data" / "suppressors.csv")
    monkeypatch.setattr(atf, "_FETCHED", {})          # the inventory server's per-run state (server mode)
    monkeypatch.setattr(atf, "SERVER_STATE", {})
    monkeypatch.setattr(remote.Server, "working", {})
    # updates: never GitHub, never the real program folder (tests/test_update.py gives each its fake release)
    (tmp_path / "app").mkdir()
    monkeypatch.setattr(update, "APP", tmp_path / "app")
    monkeypatch.setattr(update, "_get", lambda *a, **k: (_ for _ in ()).throw(update.UpdateError("no network in tests")))
    real_data = ROOT / "data"
    before = {f.name: f.stat().st_mtime for f in real_data.glob("*")} if real_data.exists() else {}
    monkeypatch.setattr(atf, "emit", atf.emit)
    monkeypatch.setattr(atf, "ask", atf.ask)
    monkeypatch.setattr(builtins, "input", lambda *a: "")
    yield tmp_path
    monkeypatch.undo()
    # guard: a test must never touch the real data/ folder (personal records)
    after = {f.name: f.stat().st_mtime for f in real_data.glob("*")} if real_data.exists() else {}
    assert after == before, f"a test changed the real data/ folder: {sorted(set(after.items()) ^ set(before.items()))}"


def fake_settings(root):
    f = root / "files"
    for name in ("prints.eft", "me.jpg", "trust.pdf", "printer.jpg"):
        (f / name).write_bytes(b"x")
    return {
        "trust": {"name": "DOE FAMILY TRUST"},
        "responsible_persons": [{"title": "Trustee", "dob": "01/02/1980", "sex": "Male", "race": "Asian",
                                 "place_of_birth": {"country": "United States of America", "state": "Ohio"},
                                 "home_address": {"state": "Ohio"}}],
        "cleo": {"department": "SPRINGFIELD POLICE DEPARTMENT", "official": "PAT EXAMPLE", "title": "CHIEF OF POLICE",
                 "address": {"street": "200 MAIN ST", "zip": "45502", "city": "Springfield", "county": "Clark", "state": "Ohio"}},
        "firearm": {"model": "N/A", "overall_length": "12", "description": ui.DEFAULT_DESCRIPTION},
        "files": {"trust_document": str(f / "trust.pdf"), "trust_document_desc": "TRUST", "eft": str(f / "prints.eft"),
                  "photo": str(f / "me.jpg")},
        "docs": [{"path": str(f / "printer.jpg"), "description": "3D PRINTER"}]}


def make_individual(answer="No", upin=""):
    """Switch the sandbox settings to filing as an individual (no trust, no 5320.23 template)."""
    t = yaml.safe_load((atf.DATA / "trust.yaml").read_text(encoding="utf-8"))
    t["applicant_type"] = "individual"
    t["individual"] = {"answers": {q: "No" for q, _ in atf.QUESTIONS_11}, "upin": upin}
    t["individual"]["answers"]["11.C"] = answer
    for k in ("trust",):
        t.pop(k, None)
    t["files"].pop("trust_document", None)
    (atf.DATA / "trust.yaml").write_text(yaml.safe_dump(t, sort_keys=False), encoding="utf-8")
    (atf.FORMS / "5320.23.pdf").unlink(missing_ok=True)
    return t


OTHER_RP = {"title": "Co-Trustee", "first_name": "Jane", "middle_name": "", "last_name": "Roe", "suffix": "",
            "email": "jane@example.com", "dob": "03/04/1985", "sex": "Female", "race": "White",
            "place_of_birth": {"country": "United States of America", "state": "Ohio"},
            "home_address": {"street": "300 ELM ST", "zip": "45503", "city": "Springfield", "state": "Ohio"},
            "template": "5320.23_jane-roe.pdf"}


def add_other_rp(**over):
    """Add a second (fake) responsible person to the sandbox trust: their own template, photo and .eft."""
    t = yaml.safe_load((atf.DATA / "trust.yaml").read_text(encoding="utf-8"))
    files = atf.DATA.parent / "files"
    for name in ("jane.eft", "jane.jpg"):
        (files / name).write_bytes(b"x")
    person = {**OTHER_RP, "eft": str(files / "jane.eft"), "photo": str(files / "jane.jpg"), **over}
    shutil.copy(FIXTURE, atf.FORMS / person["template"])
    t["responsible_persons"].append(person)
    (atf.DATA / "trust.yaml").write_text(yaml.safe_dump(t, sort_keys=False), encoding="utf-8")
    return person


SERVER_PY = ROOT / "server" / ".venv" / "bin" / "python"


@pytest.fixture
def server(tmp_path):
    """The REAL inventory server (server/atf_server, from server/.venv) on 127.0.0.1 in a temp folder; skipped where
    that isn't installed. {"address", "data", "code": () -> a fresh pairing code}."""
    if not SERVER_PY.exists():
        pytest.skip("the server's environment (server/.venv) isn't installed")
    data = tmp_path / "server-data"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cli = lambda *a: subprocess.run([str(SERVER_PY), "-m", "atf_server", "--data", str(data), *a], cwd=ROOT / "server",  # noqa: E731
                                    capture_output=True, text=True, timeout=60).stdout
    proc = subprocess.Popen([str(SERVER_PY), "-m", "atf_server", "--data", str(data), "serve", "--host", "127.0.0.1",
                             "--port", str(port)], cwd=ROOT / "server", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    address = f"https://127.0.0.1:{port}"
    for _ in range(100):
        try:
            remote.probe(address, timeout=1)
            break
        except remote.ServerError:
            time.sleep(0.1)
    yield {"address": address, "data": data, "code": lambda: re.search(r"\d{6}", cli("pair-code")).group()}
    proc.terminate()
    proc.wait(10)


def connect(server):
    """Pair this (sandboxed) app with the test server and switch it to server mode."""
    found = remote.probe(server["address"])
    paired = remote.pair(found, server["code"](), "PC")
    atf.save_server_settings({"server_id": found["server_id"], "addresses": [found["address"]], "fingerprint": found["fingerprint"],
                              "ca": found["ca"], "key": paired["key"], "device_id": paired["device_id"]})


@pytest.fixture
def configured(sandbox):
    """Sandbox with complete fake settings, the fake template and an empty queue."""
    (sandbox / "data" / "trust.yaml").write_text(yaml.safe_dump(fake_settings(sandbox), sort_keys=False), encoding="utf-8")
    shutil.copy(FIXTURE, sandbox / "forms" / "5320.23.pdf")
    atf.save_rows([])
    return sandbox


def queue(*rows):
    """queue(("S1", "9"), ("S2", "22", "filed", "123456789"))"""
    atf.save_rows([{"serial_number": r[0], "caliber": r[1], "status": r[2] if len(r) > 2 else "",
                    "application_number": r[3] if len(r) > 3 else ""} for r in rows])


@pytest.fixture
def screen(monkeypatch):
    """Captures what the menu prints."""
    buf = io.StringIO()
    monkeypatch.setattr(ui, "con", Console(file=buf, width=120, color_system=None))
    return buf


class Script:
    """Scripted answers for questionary prompts. An answer may be a value or f(kwargs) -> value."""

    def __init__(self):
        self.answers, self.asked, self.seen, self.kw = [], [], {}, {}

    def __call__(self, *answers):
        self.answers[:] = list(answers)

    def prompt(self, kind, msg, kw):
        script = self

        class Q:
            def ask(self):
                script.asked.append((kind, msg))
                script.seen[msg] = kw.get("default")
                script.kw[msg] = kw
                assert script.answers, f"no scripted answer left for {kind} {msg!r}"
                a = script.answers.pop(0)
                a = a(kw) if callable(a) else a
                v = kw.get("validate")
                if v and kind in ("text", "path", "autocomplete") and a is not None:
                    r = v(a)
                    assert r is True, f"{msg!r} rejected {a!r}: {r}"
                return a
        return Q()


@pytest.fixture
def answers(monkeypatch):
    s = Script()
    for kind in ("select", "checkbox", "confirm", "text", "path", "autocomplete"):
        monkeypatch.setattr(questionary, kind, lambda msg, _k=kind, **kw: s.prompt(_k, msg, kw))
    return s


# accept the offered default (a checklist, which has none: keep what is ticked)
D = lambda kw: kw["default"] if "default" in kw or "choices" not in kw else [c.value for c in kw["choices"] if c.checked]  # noqa: E731
TICKED = lambda kw: [c.value for c in kw["choices"] if c.checked]  # noqa: E731


def pick(title):
    def f(kw):
        for c in kw["choices"]:
            if str(c.title).startswith(title):
                return c.value
        raise AssertionError(f"no menu item {title!r} in {[c.title for c in kw['choices']]}")
    return f


# ---------- fake eForms portal ----------
FORM = """<div class="modal" id="aff"><button id="closeModalBtn" onclick="this.parentNode.remove()">I affirm</button></div>
<input type="checkbox" id="Trust">
<div class="modal" id="ebts">Fingerprint status: EBTS <button onclick="this.parentNode.remove()">Ok</button></div>
<input id="serialNumberMessage" value="SERIAL"><input id="11.A" value="ANSWER11A"><input id="caliber" value="CAL"><input id="businessName" value="DOE FAMILY TRUST">
<input type="checkbox" id="binary"><button id="nextBtn" onclick="document.getElementById('cert').style.display='block';setTimeout(()=>document.getElementById('val').textContent=VALTEXT,VALDELAY)">Next</button>
<div id="cert" style="display:none"><span id="val"></span> <input type="checkbox" id="signed">
<button id="signAndSubmit" onclick="CONFIRM">Sign</button></div>
<div class="modal" id="done" style="display:none">Your form has been successfully submitted. Your application number is: APPNO
<button id="OkBtn" onclick="home()">Ok</button></div>"""

PORTAL_STEPS = [  # a miniature of config/mapping.yaml's steps, for the fake portal
    {"action": "section", "value": "Applicant type"}, {"selector": "#Trust", "action": "check"},
    {"action": "section", "value": "Responsible person"},
    {"action": "dismiss_dialog", "value": "3000", "require": "Valid EBTS Package", "about": "EBTS"},
    {"action": "section", "value": "Read-back check"},
    {"selector": "#serialNumberMessage", "action": "expect", "label": "Serial number", "value": "{serial_number}"},
    {"selector": "#caliber", "action": "expect", "label": "Caliber", "value": "{caliber}"},
    {"selector": "#businessName", "action": "expect", "label": "Trust name", "private": True, "value": "{trust_name}", "only": "trust"},
    {"selector": "[id='11.A']", "action": "expect", "label": "Answer 11.A", "value": "No", "only": "individual"}]


@pytest.fixture
def portal(monkeypatch):
    """portal(serials, ...) makes atf._browser open the fake portal headless. Returns a state dict:
    state["logged_out"] is True once the script clicked Log Out."""
    from playwright.sync_api import sync_playwright
    from playwright.sync_api._generated import Locator
    state = {}
    wait_for = Locator.wait_for
    monkeypatch.setattr(Locator, "wait_for", lambda self, timeout=None, state=None: wait_for(self, timeout=min(timeout or 5000, 5000), state=state))
    real_mapping = yaml.safe_load(atf.MAPPING.read_text(encoding="utf-8"))["portal"]
    monkeypatch.setattr(atf, "load_mapping", lambda: {"portal": {"steps": PORTAL_STEPS, "new_form_steps": real_mapping["new_form_steps"]}})
    # this fake portal has no search page; the Form 1 CLEO copy fetch is tested on the fake dashboard (test_cleo.py)
    state["cleo_fetches"] = []
    monkeypatch.setattr(atf, "_fetch_form1_cleo", lambda page, ctx, wanted: (state["cleo_fetches"].append(dict(wanted)), ({}, []))[1])
    logout = atf._logout

    def tracked_logout(page):
        state["rp_clicked"] = page.evaluate("window.rpClicked || 0")  # read before the browser closes
        logout(page)
        state["logged_out"] = page.title() == "LOGGEDOUT"
    monkeypatch.setattr(atf, "_logout", tracked_logout)

    def configure(serials, ebts="Valid EBTS Package", shown_caliber=None, confirm=True, link=True, start_home=True,
                  ebts_delay=0, rp_form=False, shown_11a="No", hidden_boxes=False, validated=True, validate_delay=0):
        """ebts=None: no fingerprint message at all; ebts_delay: ms before it shows; rp_form: the responsible-person
        form (Save & Close / Cancel) is open as a dialog too, like the real portal. hidden_boxes: each checkbox is
        hidden behind a label, like the real portal; validated=False: the Certify page never says 'validated
        successfully'; validate_delay: ms after Next before it does."""
        confirm_js = "setTimeout(()=>document.getElementById('done').style.display='block',200)" if confirm else ""
        form = (FORM.replace("CONFIRM", confirm_js).replace("ANSWER11A", shown_11a)
                .replace("VALTEXT", "'The application has validated successfully'" if validated else "'Please correct the errors'")
                .replace("VALDELAY", str(validate_delay)))
        if hidden_boxes:
            form = re.sub(r'<input type="checkbox" id="(\w+)">',
                          r'<input type="checkbox" id="\1" style="position:absolute;width:1px;height:1px;overflow:hidden;'
                          r'clip:rect(0 0 0 0);opacity:0"><label for="\1">\1</label>', form)  # PrimeNG's hidden input
        if ebts is None:
            form = re.sub(r'<div class="modal" id="ebts">.*?</div>\n', "", form)
        else:
            form = form.replace("EBTS", ebts)
        if rp_form:
            form = ('<div class="modal" id="rp">Add Responsible Person *Citizenship *First Name *Form 5320.23 '
                    '<button onclick="window.rpClicked=1">Save &amp; Close</button><button onclick="window.rpClicked=1">Cancel</button></div>\n' + form)

        def browser():
            pw = sync_playwright().start()
            br = pw.chromium.launch(headless=True, handle_sigint=False)
            ctx = br.new_context()
            ctx.set_default_timeout(3000)  # the fake portal is instant; a missing element should fail fast
            page = ctx.new_page()
            page.set_content("<a href='#' onclick=\"document.title='LOGGEDOUT'\">Log Out</a><div id=app></div>")
            page.evaluate("""([form, serials, cal, link, startHome, delay]) => {
              window.forms = 0;
              window.home = () => { document.getElementById('app').innerHTML = link ?
                  '<a id="FORM53201LinkId" href="#" onclick="newForm();return false">ATF Form 1 (5320.1)</a>' : '<p>home</p>'; };
              window.newForm = () => { const s = serials[window.forms++];
                  document.getElementById('app').innerHTML = form.replace('SERIAL', s[0]).replace('CAL', cal || s[1])
                      .replace('APPNO', '90000000' + window.forms);
                  const e = document.getElementById('ebts');
                  if (e && delay) { e.style.display = 'none'; setTimeout(() => e.style.display = 'block', delay); } };
              startHome ? home() : newForm(); }""", [form, [list(s) for s in serials], shown_caliber, link, start_home, ebts_delay])
            state["page"] = page
            return pw, ctx, page
        monkeypatch.setattr(atf, "_browser", browser)
        return state
    return configure
