"""Issue #16 (file types eForms' document upload refuses are caught before the browser) and issue #3 (the SSN pause
puts the cursor in the SSN box and rings the bell, without typing anything). Fake data only; no eForms."""
import pytest
import yaml

from conftest import atf, ui
from test_setup_check import JPG, by_label, healthy  # noqa: F401  (healthy is a fixture)


@pytest.mark.parametrize("name", ["a.pdf", "B.JPG", "c.jpeg", "d.gif", "e.docx", "f.xlsx", "g.pptm"])
def test_types_eforms_takes(name):
    assert atf.upload_type_problem(name) is None


@pytest.mark.parametrize("name,said", [("a.webp", ".webp files"), ("b.HEIC", ".heic files"), ("c.txt", ".txt files"),
                                       ("d.png", ".png files"), ("noext", "files without an extension")])
def test_types_eforms_refuses(name, said):
    why = atf.upload_type_problem(name)
    assert why.startswith(f"eForms doesn't take {said}") and "PDF, JPG" in why


def _set_doc(root, name):
    f = root / "files"
    (f / name).write_bytes(b"RIFF....WEBP")
    t = yaml.safe_load((atf.DATA / "trust.yaml").read_text(encoding="utf-8"))
    t["docs"] = [{"path": str(f / name), "description": "3D PRINTER"}]
    (atf.DATA / "trust.yaml").write_text(yaml.safe_dump(t, sort_keys=False), encoding="utf-8")


def test_refused_type_blocks_filing_and_shows_in_check_setup(healthy):  # noqa: F811
    _set_doc(healthy, "printer.webp")
    probs = atf.settings_problems(atf.load_trust())
    assert probs == ["supporting document 1: eForms doesn't take .webp files: use a PDF, JPG, GIF, Word, Excel or "
                     "PowerPoint file (Settings)"]
    assert "printer" not in probs[0]                                        # screens show no file names
    res = by_label(atf.check_setup())
    assert res["Settings"][0] == "ok"                                       # said once, on the file's own line
    assert res["Supporting document 1"][0] == "fail" and ".webp" in res["Supporting document 1"][1]


def test_trust_document_type_is_checked(healthy):  # noqa: F811
    t = yaml.safe_load((atf.DATA / "trust.yaml").read_text(encoding="utf-8"))
    (healthy / "files" / "trust.txt").write_text("my trust", encoding="utf-8")
    t["files"]["trust_document"] = str(healthy / "files" / "trust.txt")
    (atf.DATA / "trust.yaml").write_text(yaml.safe_dump(t, sort_keys=False), encoding="utf-8")
    assert any(p.startswith("trust document: eForms doesn't take .txt") for p in atf.settings_problems(atf.load_trust()))


def test_markings_photo_type_is_checked(tmp_path):
    png = tmp_path / "marks.png"
    png.write_bytes(b"\x89PNG")
    row = {"serial_number": "R1", "type": "SHORT BARRELED RIFLE", "mfr_name": "ACME", "mfr_address": "TOWN, TX",
           "model": "M1", "caliber": "5.56", "barrel_length": "10.5", "overall_length": "30", "photo": str(png)}
    assert atf.nfa_row_problems(row) == ["R1: markings photo: eForms doesn't take .png files: use a PDF, JPG, GIF, "
                                         "Word, Excel or PowerPoint file"]
    jpg = tmp_path / "marks.jpg"
    jpg.write_bytes(JPG)
    assert atf.nfa_row_problems({**row, "photo": str(jpg)}) == []


def test_wizard_refuses_a_type_eforms_wont_take(tmp_path):
    (tmp_path / "printer.webp").write_bytes(b"x")
    (tmp_path / "printer.jpg").write_bytes(JPG)
    assert ui._upload_file(str(tmp_path / "printer.webp")).startswith("eForms doesn't take .webp")
    assert ui._upload_file(str(tmp_path / "printer.jpg")) is True
    assert ui._upload_file(str(tmp_path / "gone.jpg")) == "File not found"


def test_ssn_pause_puts_the_cursor_in_the_box(monkeypatch, capsys):
    """The pause scrolls the SSN box into view and focuses it before asking, rings the bell, and types nothing."""
    from playwright.sync_api import sync_playwright
    seen = {}
    monkeypatch.setattr(atf, "emit", lambda *a, **k: None)
    step = [{"action": "pause", "tag": "ssn", "focus": "#socialNumber", "note": "Type your SSN"}]
    with sync_playwright() as pw:
        page = pw.chromium.launch().new_page(viewport={"width": 800, "height": 400})
        page.set_content("""<div id="box" style="height:300px; overflow:auto">
            <div style="height:2000px"></div><input id="socialNumber"><div style="height:2000px"></div></div>
            <input id="socialNumber" style="display:none">""")
        page.evaluate("document.getElementById('box').scrollTop = 4000")   # scrolled past it, like after the EBTS popup

        def ask(prompt):
            seen.update(prompt=prompt, active=page.evaluate("document.activeElement.id"),
                        shown=page.locator("#socialNumber").first.evaluate(
                            "e => { const r = e.getBoundingClientRect(), b = e.parentElement.getBoundingClientRect();"
                            " return r.top >= b.top && r.bottom <= b.bottom; }"))
            return ""
        monkeypatch.setattr(atf, "ask", ask)
        atf._run_steps(page, step, {}, False, [])
        assert seen["active"] == "socialNumber" and seen["shown"] and "Type your SSN" in seen["prompt"]
        assert page.locator("#socialNumber").first.input_value() == ""          # nothing typed
        assert "\a" in capsys.readouterr().out

        asked = []
        monkeypatch.setattr(atf, "ask", asked.append)
        page.set_content("<p>no SSN box on this page</p>")                      # missing box: asked anyway, no failure
        atf._run_steps(page, step, {}, False, [])
        atf._run_steps(page, step, {}, False, [], skip_tags={"ssn"})            # --skip-ssn: no pause at all
        assert len(asked) == 1
