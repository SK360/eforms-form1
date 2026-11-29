"""First-run question "Do you own a RareBreed product?" (ui._rare_breed_check): Yes = the helper removes itself
(update.remove_app) and closes; the user's own files are kept. Only ever on a fake folder in tmp_path."""
import os
import subprocess
import sys
import time

import pytest

from conftest import atf, ui
import update

QUESTION = "Do you own a RareBreed product?"


def fake_app(root, personal=True):
    for f in ("src/atf.py", "src/ui.py", "config/mapping.yaml", ".venv/bin/python", ".git/HEAD", ".browser-profile/c", "atf",
              "README.md"):
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text("x", encoding="utf-8")
    (root / "forms").mkdir()                              # empty: nothing of the user's in it
    if personal:
        (root / "data").mkdir()
        (root / "data" / "trust.yaml").write_text("mine", encoding="utf-8")
        (root / "out" / "approved").mkdir(parents=True)
        (root / "out" / "approved" / "A101.pdf").write_bytes(b"%PDF")
    return root


def test_the_sandbox_never_points_at_the_real_folder(sandbox):
    assert update.APP != atf.ROOT
    with pytest.raises(update.UpdateError, match="doesn't look like"):
        update.remove_app()                               # the sandbox's stand-in folder has no program in it


def test_yes_removes_the_helper_and_closes(sandbox, answers, screen, monkeypatch):
    removed = []
    monkeypatch.setattr(update, "remove_app", lambda: (removed.append(True), (["data"], []))[1])
    answers(True, True)                                   # accept the disclaimer; yes
    with pytest.raises(SystemExit) as e:
        ui.menu()
    assert e.value.code == 0 and removed and answers.asked[-1] == ("confirm", QUESTION)
    assert answers.kw[QUESTION]["auto_enter"] is False and answers.kw[QUESTION]["default"] is False
    assert "removed" in screen.getvalue() and "left where they were: data" in screen.getvalue()
    assert not (atf.DATA / "trust.yaml").exists()


def test_no_answer_stops_setup_without_removing_anything(sandbox, answers, monkeypatch):
    monkeypatch.setattr(update, "remove_app", lambda: pytest.fail("must not remove"))
    answers(True, None)                                   # Ctrl-C at the question
    with pytest.raises(SystemExit, match="Setup not completed"):
        ui.menu()


def test_settings_never_ask_it_again(sandbox, configured, answers, monkeypatch):
    monkeypatch.setattr(update, "remove_app", lambda: pytest.fail("must not remove"))
    answers(lambda kw: ui.settings_flow, lambda kw: (_ for _ in ()).throw(ui.Cancelled()), "quit")
    ui.menu()
    assert ("confirm", QUESTION) not in answers.asked


@pytest.mark.skipif(os.name == "nt", reason="Windows removes it after the program ends (next tests)")
def test_remove_app_keeps_the_users_files(tmp_path):
    app = fake_app(tmp_path / "eForms")
    kept, failed = update.remove_app(app)
    assert (kept, failed) == (["data", "out"], [])
    assert sorted(p.name for p in app.iterdir()) == ["data", "out"]
    assert (app / "data" / "trust.yaml").read_text(encoding="utf-8") == "mine" and (app / "out" / "approved" / "A101.pdf").exists()


@pytest.mark.skipif(os.name == "nt", reason="Windows removes it after the program ends (next tests)")
def test_remove_app_without_personal_files_removes_the_folder(tmp_path):
    app = fake_app(tmp_path / "eForms", personal=False)
    assert update.remove_app(app) == ([], [])
    assert not app.exists() and tmp_path.exists()


def test_remove_app_refuses_another_folder(tmp_path):
    (tmp_path / "x.txt").write_text("x", encoding="utf-8")
    with pytest.raises(update.UpdateError):
        update.remove_app(tmp_path)
    assert (tmp_path / "x.txt").exists()


@pytest.mark.skipif(os.name != "nt", reason="the Windows cmd script")
def test_windows_script_removes_it_once_the_program_has_ended(tmp_path):
    app = fake_app(tmp_path / "eForms 100%")
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait()
    script = update._remove_later(app, sorted(p for p in app.iterdir() if p.name not in ("data", "out")), whole=False,
                                  pid=ended.pid)
    for _ in range(60):
        if sorted(p.name for p in app.iterdir()) == ["data", "out"] and not script.exists():
            break
        time.sleep(0.5)
    assert sorted(p.name for p in app.iterdir()) == ["data", "out"] and not script.exists()
    assert (app / "data" / "trust.yaml").read_text(encoding="utf-8") == "mine"


@pytest.mark.skipif(os.name != "nt", reason="the Windows cmd script")
def test_windows_script_waits_for_the_program(tmp_path):
    app = fake_app(tmp_path / "eForms", personal=False)
    running = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(6)"])
    update._remove_later(app, sorted(app.iterdir()), whole=True, pid=running.pid)
    time.sleep(3)
    assert (app / "src" / "atf.py").exists()              # still running: nothing removed yet
    running.wait()
    for _ in range(60):
        if not app.exists():
            break
        time.sleep(0.5)
    assert not app.exists()
