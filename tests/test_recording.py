"""What is written down once eForms confirmed a submission, when a file can't be written (Excel has it open): never
"nothing was filed", never a lost application number. Local files and, below, the inventory server."""
import re
from types import SimpleNamespace

import pytest

from conftest import TODAY, atf, connect, pick, queue, ui
from test_portal import OPTS

NUMBER = "900000001"
LOCKED = PermissionError(13, "Permission denied")


@pytest.fixture
def seen(monkeypatch):
    """The engine's messages, and no real pauses between the tries."""
    out = []
    monkeypatch.setattr(atf, "emit", lambda kind, text, **d: out.append((kind, text)))
    monkeypatch.setattr(atf.time, "sleep", lambda s: None)
    return out


def text(seen, *kinds):
    return "\n".join(t for k, t in seen if not kinds or k in kinds)


def file_all():
    rows = atf.load_rows()
    for r in rows:
        atf.stamp_5320(r, TODAY)
    atf.file_rows(rows, [i for i, r in enumerate(rows) if r["status"] not in atf.SKIP], SimpleNamespace(**OPTS, cleo=True))


def lock(monkeypatch, name, when=lambda *a: True, times=10**6):
    """atf.<name> raises "Permission denied" the first `times` times `when(its arguments)` is true. Returns the tries."""
    real, tries = getattr(atf, name), []

    def locked(*a, **kw):
        if when(*a) and len(tries) < times:
            tries.append(a)
            raise LOCKED
        return real(*a, **kw)
    monkeypatch.setattr(atf, name, locked)
    return tries


def has_filed(rows):
    return any(r["status"] == "filed" for r in rows)


def test_inventory_locked_after_the_confirmation(configured, portal, monkeypatch, seen):
    """It said "Sign & Submit was not clicked; nothing was filed" about a form that was filed."""
    queue(("S1", "9"), ("S2", "9"))
    state = portal([("S1", "9"), ("S2", "9")])
    lock(monkeypatch, "save_rows", has_filed)
    file_all()
    said = text(seen)
    assert "nothing was filed" not in said.lower() and "S1 WAS SUBMITTED" in said and "Don't file it again" in said
    assert "out/submissions.csv" in said and "Resolve a pending row" in said
    assert [r["status"] for r in atf.load_rows()] == ["pending", ""]                      # and S2 wasn't started
    assert "=== Row 2" not in said and state["logged_out"]
    assert state["cleo_fetches"] == [{"S1": TODAY}]                                       # it was filed: its copy is still fetched
    assert NUMBER in (atf.OUT / "submissions.csv").read_text(encoding="utf-8")
    monkeypatch.undo()


def test_resolving_it_then_logs_it_once(configured, monkeypatch):
    queue(("S1", "9", "pending"))
    atf.log_submission(atf.load_rows()[0], NUMBER)
    atf.resolve_pending("S1", NUMBER)
    assert (atf.load_rows()[0]["status"], atf.load_rows()[0]["application_number"]) == ("filed", NUMBER)
    assert (atf.OUT / "submissions.csv").read_text(encoding="utf-8").count(NUMBER) == 1


def test_a_short_lock_is_waited_out(configured, portal, monkeypatch, seen):
    queue(("S1", "9"))
    portal([("S1", "9")])
    tries = lock(monkeypatch, "save_rows", has_filed, times=3)
    file_all()
    assert len(tries) == 3 and atf.load_rows()[0]["status"] == "filed" and atf.load_rows()[0]["application_number"] == NUMBER
    assert text(seen, "warn").count("can't be saved right now") == 1 and not text(seen, "error")


def test_log_locked_keeps_the_number(configured, portal, monkeypatch, seen):
    """A locked filing log stopped everything before the number was shown or saved."""
    queue(("S1", "9"), ("S2", "9"))
    portal([("S1", "9"), ("S2", "9")])
    lock(monkeypatch, "log_submission")
    file_all()
    assert [(r["status"], r["application_number"]) for r in atf.load_rows()] == [("filed", NUMBER), ("filed", "900000002")]
    assert NUMBER in text(seen, "done") and "no line for S1" in text(seen, "warn")


def test_nothing_can_be_written(configured, portal, monkeypatch, seen):
    queue(("S1", "9"))
    portal([("S1", "9")])
    lock(monkeypatch, "log_submission")
    lock(monkeypatch, "save_rows", has_filed)
    file_all()
    assert f"Write down its application number: {NUMBER}" in text(seen, "error") and atf.load_rows()[0]["status"] == "pending"


def test_the_menu_shows_the_full_number_only_when_it_is_nowhere_else(configured, portal, monkeypatch, screen):
    monkeypatch.setattr(atf, "emit", ui.Progress().emit)
    monkeypatch.setattr(atf.time, "sleep", lambda s: None)
    queue(("S1", "9"))
    portal([("S1", "9")])
    lock(monkeypatch, "save_rows", has_filed)
    file_all()
    out = " ".join(screen.getvalue().split())
    assert "S1 WAS SUBMITTED" in out and NUMBER not in out and "…0001" in out             # the screen gets shared


def test_a_failure_before_the_click_still_says_so(configured, portal, monkeypatch, seen):
    queue(("S1", "9"))
    portal([("S1", "9")])
    tick = atf._tick

    def fails(page, selector):
        if selector == "#signed":
            raise RuntimeError("could not tick it")
        return tick(page, selector)
    monkeypatch.setattr(atf, "_tick", fails)
    with pytest.raises(SystemExit):
        file_all()
    assert "Sign & Submit was not clicked; nothing was filed." in text(seen) and atf.load_rows()[0]["status"] == ""


def test_a_failure_after_the_click_says_maybe(configured, portal, monkeypatch, seen):
    queue(("S1", "9"))
    portal([("S1", "9")])
    emit = atf.emit

    def fails(kind, t, **d):
        emit(kind, t, **d)
        if kind == "banner":
            raise RuntimeError("the browser went away")
    monkeypatch.setattr(atf, "emit", fails)
    with pytest.raises(SystemExit):
        file_all()
    said = text(seen)
    assert "may have gone through" in said and "nothing was filed" not in said and atf.load_rows()[0]["status"] == "pending"


def test_retry_file_locked_goes_straight_to_the_server(server, configured, portal, monkeypatch, seen):
    connect(server)
    atf.add_queued([{"serial_number": "S1", "caliber": "9", "overall_length": "12"}])
    portal([("S1", "9")])
    lock(monkeypatch, "_outbox_add")
    file_all()
    atf._FETCHED.clear()
    row = atf.load_rows()[0]
    assert (row["status"], row["application_number"]) == ("filed", NUMBER) and not text(seen, "error")


# ---------- Dated copies don't show when something was built (the server's: server/tests/test_no_build_dates.py) ----------
def test_the_servers_history_never_mentions_a_build(server, configured, screen, answers):
    connect(server)
    s = atf._server()
    s.post("/api/ops/record_approvals", {"added": [{"serial_number": "S1", "caliber": "9", "approved_date": "12/01/2026"}]})
    atf._FETCHED.clear()
    atf.record_builds({"S1": "PCC Short"})
    s.post("/api/ops/record_approvals", {"updates": [{"serial": "S1", "fields": {"overall_length": "12"}}]})
    entries = s.get("/api/history/S1")["history"]
    assert [e["operation"] for e in entries] == ["record_approvals", "record_approvals"]
    assert not re.search(r"built|design|PCC|version", str(entries))
    atf._FETCHED.clear()
    dest = atf.save_server_backup()
    assert (dest.parent / "builds.csv").read_text(encoding="utf-8") == "serial_number,design\nS1,PCC Short\n"
