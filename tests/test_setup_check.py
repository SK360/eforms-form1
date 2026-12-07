"""Check my setup (atf.check_setup, Settings > Check my setup, CLI check-setup) on fake files; no eForms."""
import shutil

import pytest
import yaml

from conftest import CLEO_FIXTURE, FIXTURE, add_other_rp, atf, make_individual, pick, queue, ui

QUIT = lambda kw: "quit"  # noqa: E731
EFT, JPG, PDF = b"1.001:249\x1d1.002:0502", b"\xff\xd8\xff\xe0\x00\x10JFIF", b"%PDF-1.4\n"
START_PROBLEM = atf._chromium_start_problem  # the real one (the `healthy` fixture replaces it)


@pytest.fixture
def healthy(configured, monkeypatch):
    """Fake settings whose files look like the real thing, a browser that's installed, a folder outside the cloud."""
    f = configured / "files"
    for name, head in (("prints.eft", EFT), ("me.jpg", JPG), ("trust.pdf", PDF), ("printer.jpg", JPG)):
        (f / name).write_bytes(head + b"rest")
    monkeypatch.setattr(atf, "_chromium_path", lambda: str(FIXTURE))
    monkeypatch.setattr(atf, "_chromium_start_problem", lambda: None)
    monkeypatch.setattr(atf, "ROOT", configured)
    t = atf.load_trust()
    t["backup_folder"] = str(f)  # a backup folder that's there (none = a warning)
    (atf.DATA / "trust.yaml").write_text(yaml.safe_dump(t, sort_keys=False), encoding="utf-8")
    return configured


def by_label(res):
    return {label: (level, detail) for level, label, detail, _ in res}


def test_all_good(healthy):
    queue(("S1", "9"))
    shutil.copy(CLEO_FIXTURE, atf.cleo_template())
    res = by_label(atf.check_setup())
    assert list(res) == ["Python", "Browser (Chromium)", "Helper folder", "Settings", "Your fingerprint file", "Your photo",
                         "Trust document", "Supporting document 1", "Your 5320.23 template", "Your 5320.23 CLEO copy", "Backups",
                         "Inventory"]
    assert {level for level, _ in res.values()} == {"ok"}
    assert res["Settings"][1] == "complete (a trust)" and res["Your 5320.23 template"][1].startswith("stamps correctly")
    assert res["Your fingerprint file"][1] == "found, 1 KB" and res["Inventory"][1] == "1 suppressor"


def test_problems_are_found(healthy, monkeypatch):
    f = healthy / "files"
    t = yaml.safe_load((atf.DATA / "trust.yaml").read_text(encoding="utf-8"))
    del t["cleo"]["official"]
    t["docs"].append({"path": str(f / "cloud.jpg"), "description": "X"})
    (atf.DATA / "trust.yaml").write_text(yaml.safe_dump(t), encoding="utf-8")
    (f / "me.jpg").unlink()                                   # missing
    (f / "trust.pdf").write_bytes(b"")                        # empty
    (f / "prints.eft").write_bytes(b"not fingerprints")       # wrong kind
    (f / "cloud.jpg").write_bytes(JPG + b"x" * 4321)          # online-only (size marks it here)
    monkeypatch.setattr(atf, "_online_only", lambda st: st.st_size == len(JPG) + 4321)
    (atf.FORMS / "5320.23.pdf").write_bytes(PDF + b"not a real template")
    monkeypatch.setattr(atf, "_chromium_path", lambda: (_ for _ in ()).throw(RuntimeError("Executable doesn't exist")))
    monkeypatch.setattr(atf, "ROOT", healthy / "OneDrive - Home" / "eForms")
    queue(("S1", "9", "pending"))
    res = by_label(atf.check_setup())
    assert res["Settings"] == ("fail", "missing CLEO official's name (cleo.official)")
    assert res["Your photo"] == ("fail", "not found (choose it again in Settings)")
    assert res["Trust document"] == ("fail", "the file is empty")
    assert res["Your fingerprint file"] == ("warn", "doesn't look like an EBTS fingerprint file (they start with 1.001: or 1.01:)")
    assert res["Supporting document 2"] == ("warn", "online-only (OneDrive/iCloud): set it to always stay on this device")
    assert res["Your 5320.23 template"][0] == "fail"
    assert res["Browser (Chromium)"][0] == "fail" and "run the installer again" in res["Browser (Chromium)"][1]
    assert res["Helper folder"][0] == "warn" and "inside OneDrive" in res["Helper folder"][1]
    assert res["Inventory"] == ("warn", "1 pending: resolve it from the menu before filing more")


@pytest.mark.parametrize("head", [EFT, b"1.01:204\x1d1.02:0400\x1d1.03:1", b"\xef\xbb\xbf1.001:249\x1d",
                                  b"\r\n1.001:249\x1d", b'<?xml version="1.0" encoding="UTF-8"?>'])
def test_fingerprint_file_starts(healthy, head):
    """Valid EBTS starts: 2007+ field numbers, older ones (1.01:, a user's file eForms accepted), a byte-order mark or a
    blank line first, the XML encoding."""
    (healthy / "files" / "prints.eft").write_bytes(head + b"rest")
    assert atf._check_file("prints", str(healthy / "files" / "prints.eft"), "eft")[0] == "ok"


def test_linux_chromium_without_its_libraries(healthy, monkeypatch):
    """Linux: Chromium downloaded but the machine lacks its system libraries: a fail that says how to fix it."""
    class Missing:
        def __init__(self):
            self.chromium = self

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def launch(self, **kw):
            raise RuntimeError("BrowserType.launch: Host system is missing dependencies to run browsers.\n...")
    import playwright.sync_api
    with monkeypatch.context() as m:
        m.setattr(atf, "_chromium_start_problem", START_PROBLEM)
        m.setattr(atf.sys, "platform", "linux")
        m.setattr(playwright.sync_api, "sync_playwright", Missing)
        level, detail = by_label(atf.check_setup())["Browser (Chromium)"]
    assert level == "fail" and "system libraries are missing" in detail and atf.LINUX_DEPS in detail
    with monkeypatch.context() as m:
        m.setattr(atf.sys, "platform", "darwin")
        m.setattr(playwright.sync_api, "sync_playwright", Missing)
        assert START_PROBLEM() is None                                     # not checked off Linux


def test_other_responsible_persons_are_numbered(healthy):
    add_other_rp()                                            # their .eft and photo are just "x"
    res = by_label(atf.check_setup())
    assert res["Responsible person 2: fingerprint file"][0] == "warn" and res["Responsible person 2: photo"][0] == "warn"
    assert res["Responsible person 2: 5320.23 template"] == ("ok", "stamps correctly (test serial, today's date)")
    assert not any("Jane" in k or "Roe" in k for k in res)


def test_individual_has_no_template_or_trust_document(healthy):
    make_individual()
    res = by_label(atf.check_setup())
    assert res["Settings"] == ("ok", "complete (an individual)")
    assert "Trust document" not in res and "Your 5320.23 template" not in res


def test_menu_screen_shows_no_paths_or_names(healthy, answers, screen):
    add_other_rp()
    answers(pick("Settings"), pick("Check my setup"), QUIT)
    ui.menu()
    out = screen.getvalue()
    assert "Check my setup" in out and "Responsible person 2: fingerprint file" in out and "4 to look at" in out  # + 2 CLEO copies not set
    assert str(healthy) not in out and "Jane" not in out and "DOE FAMILY TRUST" not in out.upper()


def test_individual_settings_menu_offers_the_check(healthy, answers, screen):
    make_individual()
    answers(pick("Settings"), pick("Check my setup"), QUIT)
    ui.menu()
    assert "Everything a filing needs is in place" in screen.getvalue()


def test_cli_shows_paths_and_fails(healthy, capsys):
    (healthy / "files" / "me.jpg").unlink()
    with pytest.raises(SystemExit) as e:
        atf.cmd_check_setup(None)
    out = capsys.readouterr().out
    assert e.value.code == 1 and "FIX  Your photo: not found" in out and str(healthy / "files" / "me.jpg") in out
