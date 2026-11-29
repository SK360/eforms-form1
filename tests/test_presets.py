"""Submission presets (src/presets.py, presets/*.yaml) and suppressors queued with their own model."""
import csv

import pymupdf
import yaml

from conftest import TODAY, atf, queue
import presets
import ui


def ex1():
    found, problems = presets.load_presets()
    assert problems == []
    return found["ex1"]


def test_shared_ex1_preset_loads_with_measured_lengths():
    p = ex1()
    assert p["origin"] == "shared"
    lengths = {v["id"]: v["overall_length"] for v in p["variants"]}
    assert lengths["9mm-3416"] == "6.62" and lengths["9mm-ftn"] == "6.38"  # 168 mm / 162 mm, rounded up
    assert all(presets.validate(dict(v=1, id="x", name="x", variants=[v])) == [] for v in p["variants"])


def test_plan_numbers_serials_across_picks_and_keeps_or_drops_the_model(configured):
    picks = [{"variant": "9mm-3416", "count": 2}, {"variant": "57-22-ftn", "count": 1, "caliber": "5.7"}]
    rows, probs = presets.plan(ex1(), picks, "A009", "keep", [], ui.serial_run)
    assert probs == []
    assert [(r["serial_number"], r["caliber"], r["overall_length"], r["model"]) for r in rows] == [
        ("A009", "9", "6.62", "EX1 9MM"), ("A010", "9", "6.62", "EX1 9MM"), ("A011", "5.7", "6.38", "EX1 5.7 FTN")]
    rows, _ = presets.plan(ex1(), picks, "A009", "na", [], ui.serial_run)
    assert {r["model"] for r in rows} == {"N/A"}


def test_plan_refuses_unrated_caliber_clashes_and_nothing_picked(configured):
    queue(("A010", "9"))
    _, probs = presets.plan(ex1(), [{"variant": "556-3416", "count": 1, "caliber": "9"}], "A009", "keep",
                            atf.load_rows(), ui.serial_run)
    assert any("isn't one this model is rated for" in p for p in probs)
    _, probs = presets.plan(ex1(), [{"variant": "9mm-ftn", "count": 2}], "A009", "keep", atf.load_rows(), ui.serial_run)
    assert probs == ["Already in your list: A010"]
    _, probs = presets.plan(ex1(), [{"variant": "9mm-ftn", "count": 0}], "A009", "keep", [], ui.serial_run)
    assert "Pick at least one model and how many" in probs


def test_your_preset_replaces_the_shared_one_and_bad_files_are_reported(configured):
    d = atf.DATA / "presets"
    d.mkdir()
    (d / "mine.yaml").write_text(yaml.safe_dump({"id": "ex1", "name": "My EX1", "variants": [
        {"id": "a", "model": "mine", "overall_length": 7, "calibers": [{"value": "9"}]}]}), encoding="utf-8")
    (d / "broken.yaml").write_text("id: x\nname: y\nvariants:\n  - {id: a, model: m, overall_length: long}\n", encoding="utf-8")
    found, problems = presets.load_presets()
    assert found["ex1"]["name"] == "My EX1" and found["ex1"]["origin"] == "yours"
    assert found["ex1"]["variants"][0]["model"] == "MINE"
    assert any("broken.yaml" in p and "overall_length" in p for p in problems)


def test_suppressor_model_is_saved_typed_and_stamped(configured):
    atf.add_queued([{"serial_number": "A1", "caliber": "9", "overall_length": "6.62", "status": "", "model": "EX1 9MM"},
                    {"serial_number": "A2", "caliber": "9", "overall_length": "6.62", "status": ""}])
    with atf.SUPP.open(encoding="utf-8") as f:
        assert "model" in next(csv.reader(f))  # the column is kept for a suppressor-only file
    rows = {r["serial_number"]: r for r in atf.load_rows()}
    assert not atf.is_nfa_row(rows["A1"])
    dest, missing = atf.stamp_5320(rows["A1"], TODAY)
    assert missing == []
    assert "EX1 9MM" in pymupdf.open(dest)[0].get_text()
    dest, missing = atf.stamp_5320(rows["A2"], TODAY)  # no own model: item 4c is left as the template has it
    assert missing == [] and "EX1 9MM" not in pymupdf.open(dest)[0].get_text()
    trust = atf.load_trust()
    assert atf._row_context(trust, rows["A1"])["model"] == "EX1 9MM"
    assert atf._row_context(trust, rows["A2"])["model"] == str(trust["firearm"].get("model") or "N/A")
    assert atf._row_context(trust, rows["A1"])["product_type"] == "SILENCER"


def test_suppressor_only_file_without_models_keeps_its_old_header(configured):
    queue(("B1", "22"))
    with atf.SUPP.open(encoding="utf-8") as f:
        assert next(csv.reader(f)) == atf.COLS


def test_menu_preset_flow_queues_the_picked_models(configured, answers):
    from conftest import pick
    answers(pick("EX1"), lambda kw: ["9mm-3416", "57-22-ftn"], "30", "2", "5.7", "1", "keep", "A1", True)
    ui.preset_flow()
    got = [(r["serial_number"], r["caliber"], r["overall_length"], r["model"]) for r in atf.load_rows()]
    assert got == [("A1", "30", "6.62", "EX1 9MM"), ("A2", "30", "6.62", "EX1 9MM"), ("A3", "5.7", "6.38", "EX1 5.7 FTN")]
