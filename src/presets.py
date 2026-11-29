"""Submission presets: the models of a suppressor design (lengths, calibers, model names), so a batch of Form 1s can
be queued by picking models and counts instead of typing each one.

Shared presets are tracked in presets/*.yaml (no personal data); your own go in data/presets/*.yaml (an own preset
with the same id replaces the shared one). Pure functions: nothing here writes the inventory. The caller adds the
planned rows with atf.add_queued(), after showing them. Python 3.9-compatible like the rest of the project.
"""
import re
from pathlib import Path

import yaml

import atf

MODEL_MODES = ("keep", "na")  # keep = the preset's model name on the Form 1 and 5320.23; na = "N/A"
MAX_PER_PICK = 100


def _dirs():
    """Looked up at call time (tests redirect atf.DATA)."""
    return [atf.ROOT / "presets", atf.DATA / "presets"]


def _inches_ok(v):
    return bool(re.fullmatch(r"\d+(\.\d+)?", str(v).strip())) and float(v) > 0


def validate(p, where="preset"):
    """Problems with one preset dict; [] = usable."""
    probs = []
    if not isinstance(p, dict):
        return [f"{where}: not a preset"]
    for k in ("id", "name"):
        if not str(p.get(k) or "").strip():
            probs.append(f"{where}: {k} is missing")
    variants = p.get("variants") or []
    if not variants:
        probs.append(f"{where}: no variants")
    seen = set()
    for n, v in enumerate(variants, 1):
        vw = f"{where} variant {n}"
        if not isinstance(v, dict):
            probs.append(f"{vw}: not a variant")
            continue
        vid = str(v.get("id") or "").strip()
        if not vid:
            probs.append(f"{vw}: id is missing")
        elif vid in seen:
            probs.append(f"{vw}: id {vid} is used twice")
        seen.add(vid)
        if not str(v.get("model") or "").strip():
            probs.append(f"{vw}: model is missing")
        if not _inches_ok(v.get("overall_length", "")):
            probs.append(f"{vw}: overall_length must be inches, e.g. 6.62")
        cals = v.get("calibers") or []
        if not cals or not all(isinstance(c, dict) and str(c.get("value") or "").strip() for c in cals):
            probs.append(f"{vw}: calibers need at least one {{value, label}}")
        elif any(re.search(r"\bMULTI\b", str(c["value"]), re.I) for c in cals):
            probs.append(f"{vw}: a caliber must be ONE caliber (not MULTI)")
    return probs


def load_presets():
    """{id: preset} from presets/ then data/presets/ (later wins), plus a list of problems with files that were
    skipped. Each preset gets `origin` ("shared" | "yours") and its variants a `label` (the model if none)."""
    out, problems = {}, []
    for d, origin in zip(_dirs(), ("shared", "yours")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.yaml")):
            try:
                p = yaml.safe_load(f.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError) as e:
                problems.append(f"{f.name}: {str(e).splitlines()[0]}")
                continue
            bad = validate(p, f.name)
            if bad:
                problems += bad
                continue
            p = dict(p, origin=origin, variants=[dict(v, id=str(v["id"]), label=str(v.get("label") or v["model"]),
                                                      overall_length=str(v["overall_length"]).strip(),
                                                      model=str(v["model"]).strip().upper())
                                                 for v in p["variants"]])
            out[str(p["id"])] = p
    return out, problems


def plan(preset, picks, first_serial, model_mode, rows, serial_run):
    """The queued rows a preset submission would add, and the problems (rows are only valid when problems == []).
    picks: [{"variant": id, "count": n, "caliber": value (optional: the variant's first)}], in the order to number
    them. Serials count up from first_serial across all picks (serial_run(first, n) -> list, [] if it can't).
    model_mode: "keep" (the preset's model name) or "na" (N/A, the same as the settings default)."""
    problems = []
    if model_mode not in MODEL_MODES:
        problems.append("Model: keep the preset's name or use N/A")
    by = {v["id"]: v for v in preset["variants"]}
    wanted = []
    for pk in picks or []:
        v = by.get(str(pk.get("variant")))
        if v is None:
            problems.append(f"Unknown model {pk.get('variant')!r}")
            continue
        try:
            n = int(pk.get("count") or 0)
        except (TypeError, ValueError):
            n = 0
        if n == 0:
            continue
        if not 1 <= n <= MAX_PER_PICK:
            problems.append(f"{v['label']}: how many must be 1 to {MAX_PER_PICK}")
            continue
        cals = [str(c["value"]).strip() for c in v["calibers"]]
        cal = str(pk.get("caliber") or cals[0]).strip()
        if cal not in cals:
            problems.append(f"{v['label']}: caliber {cal} isn't one this model is rated for ({', '.join(cals)})")
            continue
        wanted.append((v, cal, n))
    total = sum(n for _, _, n in wanted)
    if not total:
        problems.append("Pick at least one model and how many")
    first = str(first_serial or "").strip()
    serials = []
    if not first:
        problems.append("Enter the first serial number")
    elif total:
        serials = serial_run(first, total)
        if not serials:
            problems.append("To add several, the serial needs a number to count up from")
    taken = {r["serial_number"].upper() for r in rows}
    clash = [s for s in serials if s.upper() in taken]
    if clash:
        problems.append("Already in your list: " + ", ".join(clash))
    out, it = [], iter(serials)
    for v, cal, n in wanted:
        for _ in range(n):
            s = next(it, None)
            if s is None:
                break
            out.append({"serial_number": s, "caliber": cal, "overall_length": v["overall_length"], "status": "",
                        "model": v["model"] if model_mode == "keep" else "N/A", "_variant": v["id"]})
    return out, problems
