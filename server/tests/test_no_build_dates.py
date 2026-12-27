"""Nothing with a date says what was built (the user's rule: no record of WHEN): not the history, not the kept answers,
not a backup. The current builds are in one undated builds.csv, which restore puts back."""
import io
import json
import shutil
import sqlite3
import zipfile

import pytest

from atf_server import db, status
from atf_server.__main__ import main

SECRET = "Zebra Nine"  # a design that appears nowhere else


def op(conn, name, **body):
    return db.operate(conn, name, body, "PC")


def build(conn, serial="A110", design=SECRET):
    return op(conn, "set_built", request_id="b1", items=[{"serial": serial, "design": design}])


def built(conn):
    return {r["serial_number"]: r["design"] for r in db.rows(conn) if r["built"]}


def test_history_and_kept_answers_leave_builds_out(filled):
    build(filled)
    first = op(filled, "record_approvals", request_id="r1", updates=[{"serial": "A110", "fields": {"conditions": "Mark it"}}])
    assert first["rows"][0]["design"] == SECRET                                        # the live answer has it
    kept = str([tuple(r) for t in ("history", "requests") for r in filled.execute(f"SELECT * FROM {t}")])
    assert SECRET not in kept and "built" not in kept and "design" not in kept and '"version"' not in kept
    assert op(filled, "record_approvals", request_id="r1", updates=[]) == first        # a repeat: the same rows, not applied again
    assert db.history(filled, "A110")[-1]["after"]["conditions"] == "Mark it"           # everything else is still there


def test_a_backup_is_the_same_whether_or_not_something_was_built(filled, data_dir):
    def dump(path):
        c = sqlite3.connect(str(path))
        try:
            return list(c.iterdump())
        finally:
            c.close()
    a = db.backup(filled, data_dir / "backups", label="a")
    build(filled)
    op(filled, "clear_built", serial="A101")
    b = db.backup(filled, data_dir / "backups", label="b")
    assert dump(a) == dump(b) and SECRET.encode() not in b.read_bytes()                 # not in free pages either
    assert sorted(p.name for p in (data_dir / "backups").iterdir()) == ["builds.csv", "inventory-a.db", "inventory-b.db"]
    c = sqlite3.connect(str(b))
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):                     # its rules are all still there
        c.execute("DELETE FROM history")
    c.close()
    assert built(filled)["A110"] == SECRET and "A101" not in built(filled)              # the live one is untouched


def test_builds_file_has_no_time(filled, data_dir):
    path = data_dir / "backups" / "builds.csv"
    db.backup(filled, path.parent)
    before = path.stat().st_mtime
    build(filled)
    db.backup(filled, path.parent)
    assert f"A110,{SECRET}\n" in path.read_text(encoding="utf-8") and path.stat().st_mtime == before


def test_the_one_file_backup_has_no_builds(filled, data_dir):
    build(filled)
    dest = data_dir / "all.zip"
    status.write_backup(filled, data_dir / "approved", dest, "1")
    with zipfile.ZipFile(dest) as z:
        assert SECRET.encode() not in z.read("inventory.db") and "builds.csv" in z.read("README.txt").decode()


def test_the_pages_download_brings_its_build_list_to_a_new_server(filled, client, auth, data_dir, tmp_path, capsys):
    """The page's download is one file with nothing beside it, so it has the current builds; the app's has not (it
    keeps several, with one undated builds.csv)."""
    build(filled)
    app, page = (zipfile.ZipFile(io.BytesIO(client.get(url, headers=auth).content)) for url in ("/api/backup", "/api/backup?builds=1"))
    assert "builds.csv" not in app.namelist() and f"A110,{SECRET}\n" in page.read("builds.csv").decode()
    assert SECRET.encode() not in page.read("inventory.db") and "keep only the newest" in page.read("README.txt").decode()
    kept = tmp_path / "usb" / "b.zip"
    kept.parent.mkdir()
    kept.write_bytes(client.get("/api/backup?builds=1", headers=auth).content)
    want = built(filled)
    assert main(["--data", str(tmp_path / "new-server"), "restore", str(kept)]) == 0
    assert f"({len(want)} built)" in capsys.readouterr().out
    c = db.connect(tmp_path / "new-server" / "inventory.db")
    assert built(c) == want
    c.close()
    op(filled, "clear_built", serial="A110")                                            # this server still has its data:
    status.restore_backup(filled, kept, data_dir)                                       # its builds stay as they are now
    assert "A110" not in built(filled) and len(built(filled)) == len(want) - 1


def test_restore_keeps_the_builds_as_they_are_now(filled, data_dir):
    old = db.backup(filled, data_dir / "backups", label="old")
    build(filled)
    op(filled, "clear_built", serial="A101")
    now, seen, changes = built(filled), db.row(filled, "A110")["version"], db.last_change(filled)
    db.restore(filled, old, data_dir / "backups")
    assert built(filled) == now and db.row(filled, "A110")["version"] > seen and db.last_change(filled) > changes
    with pytest.raises(db.Conflict):                                                    # a screen from before the restore
        op(filled, "set_built", items=[{"serial": "A110", "design": "x", "version": seen}])


def test_a_new_server_takes_builds_csv_beside_the_backup(filled, data_dir, tmp_path, capsys):
    build(filled)
    copies = tmp_path / "usb"
    copies.mkdir()
    status.write_backup(filled, data_dir / "approved", copies / "b.zip", "1")
    db.backup(filled, data_dir / "backups")
    want = built(filled)
    new = tmp_path / "new-server"
    assert main(["--data", str(new), "restore", str(copies / "b.zip")]) == 0
    assert "(0 built)" in capsys.readouterr().out
    shutil.copy(data_dir / "backups" / "builds.csv", copies / "builds.csv")
    assert main(["--data", str(new), "restore", str(copies / "b.zip")]) == 0
    assert f"({len(want)} built)" in capsys.readouterr().out
    c = db.connect(new / "inventory.db")
    assert built(c) == want
    c.close()


def test_schema_7_cleans_what_is_there(data_dir):
    """A schema 6 server kept built, design and version in history rows and whole rows in its answers."""
    data_dir.mkdir()
    c = db.connect(data_dir / "inventory.db")
    for v in range(1, 7):
        c.execute("BEGIN")
        for statement in db._statements(db.MIGRATIONS[v]):
            c.execute(statement)
        c.execute(f"PRAGMA user_version = {v}")
        c.execute("COMMIT")
    c.execute("INSERT INTO suppressors (serial, caliber, status, built, design, updated_at, updated_by) VALUES ('A101', '9', 'approved', 1, ?, 'x', 'PC')", (SECRET,))
    old = json.dumps({"serial_number": "A101", "caliber": "9", "built": "yes", "design": SECRET, "version": 3})
    c.execute("INSERT INTO history (at, device, operation, serial, before, after) VALUES ('2026-12-01T10:00:00Z', 'PC', 'record_approvals', 'A101', NULL, ?)", (old,))
    c.execute("INSERT INTO requests VALUES ('r1', 'record_approvals', ?, '2026-12-01T10:00:00Z')", (json.dumps({"ok": True, "rows": [json.loads(old)]}),))
    c.execute("INSERT INTO requests VALUES ('r2', 'remove_queued', ?, '2026-12-01T10:00:00Z')", (json.dumps({"ok": True, "rows": []}),))
    db.migrate(c, data_dir / "backups")
    h = db.history(c, "A101")
    assert h[0]["before"] is None and h[0]["after"] == {"serial_number": "A101", "caliber": "9"} and h[0]["at"] == "2026-12-01T10:00:00Z"
    assert op(c, "record_approvals", request_id="r1")["rows"][0]["design"] == SECRET    # a repeat still gets its answer
    assert op(c, "remove_queued", request_id="r2")["rows"] == []
    assert built(c) == {"A101": SECRET}                                                 # the current state stays
    c.execute("UPDATE suppressors SET design = 'other'")
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    c.close()
    assert SECRET.encode() not in (data_dir / "inventory.db").read_bytes()              # nor left in free pages
    before = next((data_dir / "backups").glob("*schema-7*.db"))
    assert SECRET.encode() not in before.read_bytes()                                   # the copy made first has a date too
