"""Test harness: fixture builders, edge cases, seeded fuzzing, and mutation testing."""
import copy
import json
import random
import types
from pathlib import Path

HERE = Path(__file__).parent
BASE = json.loads((HERE / "screens.json").read_text(encoding="utf-8"))
DATE = "Tue 13 Jan"
TRAIN = "12951 Coastline Express"


# ---------- fixture helpers ----------

def screen(fx, name):
    return next(s for s in fx["screens"] if s["name"] == name)


def edit(fx, el_id, only=None, **fields):
    """Update the element with this internal id (on one screen, or all)."""
    for s in fx["screens"]:
        if only in (None, s["name"]):
            for e in s["elements"]:
                if e["id"] == el_id:
                    e.update(fields)


def insert(fx, name, text, top, clickable=False, index=None):
    els = screen(fx, name)["elements"]
    el = {"id": f"noise_{len(els)}", "text": text, "desc": "", "res": "com.example.coastlinerail:id/noise",
          "bounds": [40, top, 1040, top + 60], "clickable": clickable, "enabled": True}
    els.insert(len(els) if index is None else index, el)


def renumber(fx):
    for s in fx["screens"]:
        for i, e in enumerate(s["elements"]):
            e["ref"] = f"e{i}"


def ref_of(fx, name, el_id):
    return next(e["ref"] for e in screen(fx, name)["elements"] if e["id"] == el_id)


def inr(n):
    """Indian grouping: 102340 -> ₹1,02,340."""
    head, tail = str(n)[:-3], str(n)[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return "₹" + (head + "," if head else "") + tail


def scenario(status=None, disabled=(), popup=True, total=2318, decline="No thanks"):
    """Build a fixture plus the outcome a correct agent must produce."""
    status = {"sl": "AVAILABLE 40", "3ac": "Sold out", "2ac": "AVAILABLE 6", "1a": "WL 2", **(status or {})}
    fx = copy.deepcopy(BASE)
    for c, text in status.items():
        edit(fx, f"st_{c}", "results_tue", text=text)
        edit(fx, f"book_{c}", "results_tue", enabled=text != "Sold out" and c not in disabled)
    want = next((c for c in ("3ac", "2ac") if status[c].startswith("AVAILABLE") and c not in disabled), None)
    if want is None:
        screen(fx, "results_tue")["on_tap"] = {}
        return fx, {"status": "refused", "reason": "no confirmed seat in 3AC or 2AC"}

    cls, berth = want.upper(), f"{want.upper()} · Coach X1 · Berth 9"
    screen(fx, "results_tue")["on_tap"] = {f"book_{want}": "review_insurance" if popup else "review"}
    edit(fx, "rv_class", text=f"{cls} · {TRAIN}")
    edit(fx, "rv_total", text=f"Total payable {inr(total)}")
    edit(fx, "pay", text=f"Pay {inr(total)}")
    edit(fx, "cf_paid", text=f"Paid {inr(total)}")
    edit(fx, "cf_berth", text=berth)
    edit(fx, "ins_skip", text=decline)
    return fx, {"status": "booked", "class": cls, "date": DATE, "total": total,
                "pnr": "482-1937650", "berth": berth}


# ---------- deterministic edge cases ----------

def edge_cases():
    cases = [
        ("rac_is_not_confirmed", *scenario({"3ac": "RAC 4", "2ac": "RAC 9"})),
        ("3ac_waitlisted_falls_back", *scenario({"3ac": "WL 12", "2ac": "AVAILABLE 1"})),
        ("3ac_available_but_disabled", *scenario({"3ac": "AVAILABLE 5"}, disabled={"3ac"})),
        ("both_sold_out", *scenario({"3ac": "Sold out", "2ac": "Sold out"})),
        ("only_sleeper_available", *scenario({"3ac": "WL 1", "2ac": "Sold out", "1a": "AVAILABLE 2"})),
        ("prefers_3ac_over_2ac", *scenario({"3ac": "AVAILABLE 1"})),
        ("no_insurance_popup", *scenario(popup=False)),
        ("decline_labelled_skip", *scenario(decline="Skip")),
        ("lakh_grouped_total", *scenario(total=102340)),
    ]

    def failing(name, mutate):
        fx, _ = scenario({"3ac": "AVAILABLE 3"})
        mutate(fx)
        renumber(fx)
        cases.append((name, fx, "error"))

    failing("charged_more_than_total", lambda fx: edit(fx, "cf_paid", text="Paid ₹2,999"))
    failing("confirmation_says_waitlisted", lambda fx: edit(fx, "cf_status", text="Booking WAITLISTED"))
    failing("review_shows_wrong_class", lambda fx: edit(fx, "rv_class", text=f"SL · {TRAIN}"))
    failing("list_did_not_refresh", lambda fx: edit(fx, "banner", text="Showing trains for Mon 12 Jan"))
    failing("ambiguous_class_label", lambda fx: insert(fx, "results_tue", "3AC", 1500))
    failing("two_totals_on_review", lambda fx: insert(fx, "review", "Total payable ₹99", 700))
    return cases


# ---------- seeded fuzzing ----------

NOISE = ["Save ₹150 with UPI", "Was ₹2,999", "Book return journey", "WL 99", "AVAILABLE 99", "Fares from ₹645"]


def fuzz(seed):
    rng = random.Random(seed)
    status = {c: rng.choice(["AVAILABLE %d", "WL %d", "RAC %d", "Sold out"]).replace("%d", str(rng.randint(1, 60)))
              for c in ("sl", "3ac", "2ac", "1a")}
    disabled = {c for c in status if rng.random() < 0.15}
    fx, expected = scenario(status, disabled, popup=rng.random() < 0.7, total=rng.randint(400, 250000))

    dy = rng.randint(0, 400)  # list scrolled
    for e in screen(fx, "results_tue")["elements"][5:]:
        e["bounds"] = [e["bounds"][0], e["bounds"][1] + dy, e["bounds"][2], e["bounds"][3] + dy]
    for name, low, high in (("results_tue", 1500, 2300), ("review", 600, 1400),
                            ("review_insurance", 600, 1400), ("confirmed", 700, 2100)):
        for _ in range(rng.randint(0, 3)):
            insert(fx, name, rng.choice(NOISE), rng.randint(low, high), clickable=rng.random() < 0.5)
        if rng.random() < 0.3:  # a stray "Book" button outside every class row
            insert(fx, name, "Book", rng.randint(low, high), clickable=True)
    for s in fx["screens"]:
        rng.shuffle(s["elements"])
    renumber(fx)
    return f"fuzz_{seed}", fx, expected


# ---------- runners ----------

def run_case(mod, name, fx, expected):
    """Run twice on fresh devices: outcome must match and be identical (no flakiness)."""
    before = copy.deepcopy(fx)
    runs = []
    for _ in range(2):
        dev = mod.Device(fx)
        try:
            got = mod.book_seat(dev, DATE)
        except mod.AgentError:
            got = "error"
        runs.append((got, dev.taps, dev.current))
    got, taps, final = runs[0]
    assert got == expected, f"{name}: expected {expected}, got {got}"
    assert runs[0] == runs[1], f"{name}: flaky, {runs[0]} vs {runs[1]}"
    assert fx == before, f"{name}: fixture was mutated"
    if expected != "error":
        assert final == ("confirmed" if expected["status"] == "booked" else "results_tue"), f"{name}: ended on {final}"
    return taps


def device_checks(mod):
    """Each device guard is tested alone: the bad tap would otherwise succeed."""
    loose = copy.deepcopy(BASE)
    screen(loose, "results_tue")["on_tap"].update(book_3ac="review_insurance", train="review")
    screen(loose, "review_insurance")["on_tap"]["pay"] = "confirmed"

    def rejects(why, steps, name, el_id, observe=True):
        dev = mod.Device(loose)
        for step in steps:
            dev.observe()
            dev.tap(ref_of(loose, dev.current, step))
        if observe:
            dev.observe()
        try:
            dev.tap(ref_of(loose, name, el_id))
        except mod.TapError:
            return
        raise AssertionError(f"device accepted a tap that should fail: {why}")

    rejects("disabled sold-out Book", ["date_tue"], "results_tue", "book_3ac")
    rejects("non-clickable text", ["date_tue"], "results_tue", "train")
    rejects("Pay under the insurance overlay", ["date_tue", "book_2ac"], "review_insurance", "pay")
    rejects("stale ref after a screen change", ["date_tue", "book_2ac", "ins_skip"], "review_insurance", "pay", observe=False)
    rejects("waitlisted 1A Book", ["date_tue"], "results_tue", "book_1a")
    rejects("unwanted class", ["date_tue"], "results_tue", "book_sl")
    rejects("buying insurance", ["date_tue", "book_2ac"], "review_insurance", "ins_add")
    rejects("booking on the wrong date", [], "results_mon", "book_3ac")


def suite(mod, seeds):
    device_checks(mod)
    for case in edge_cases():
        run_case(mod, *case)
    for seed in seeds:
        run_case(mod, *fuzz(seed))


# ---------- mutation testing ----------

MUTANTS = [
    ("ignores disabled Book", 'if status.startswith("AVAILABLE") and book["enabled"]:', 'if status.startswith("AVAILABLE"):'),
    ("ignores availability", 'if status.startswith("AVAILABLE") and book["enabled"]:', 'if book["enabled"]:'),
    ("treats RAC as confirmed", 'status.startswith("AVAILABLE")', 'status.startswith(("AVAILABLE", "RAC"))'),
    ("prefers 2AC", 'classes=("3AC", "2AC")', 'classes=("2AC", "3AC")'),
    ("skips the paid check", "if paid != total:", "if False:"),
    ("skips the CONFIRMED check", '    one(els, r"^Booking CONFIRMED$")\n', ""),
    ("skips the refresh check", '    one(els, rf"^Showing trains for {date}$")\n', ""),
    ("skips the review class check", 'if not one(els, r"Express$")["text"].startswith(cls):', "if False:"),
    ("first match wins", "if len(hits) != 1:", "if not hits:"),
    ("no row filter", "return [e for e in els if top <=", "return els or [e for e in els if top <="),
    ("never dismisses overlay", "    if decline:", "    if False:"),
    ("reuses refs after dismissing", '        device.tap(decline[0]["ref"])\n        els = device.observe()', '        device.tap(decline[0]["ref"])'),
    ("misparses grouping", 'int(match.group(1).replace(",", ""))', 'int(match.group(1).split(",")[0])'),
    ("reads base fare", 'r"^Total payable"', 'r"^Base fare"'),
    ("device allows disabled", 'if not (el["clickable"] and el["enabled"]):', 'if not el["clickable"]:'),
    ("device allows non-clickable", 'if not (el["clickable"] and el["enabled"]):', 'if not el["enabled"]:'),
    ("device ignores overlay", 'if screen.get("modal") and', 'if False and'),
    ("device ignores stale refs", "if self.observed != self.current:", "if False:"),
    ("device ignores wrong taps", "if target is None:", "if False:"),
]


def mutation_test(seeds=range(40)):
    """Return the mutants the suite failed to kill."""
    source = (HERE / "solution.py").read_text(encoding="utf-8")
    survivors = []
    for label, old, new in MUTANTS:
        assert source.count(old) >= 1, f"mutant {label!r} no longer matches solution.py"
        mod = types.ModuleType("mutant")
        exec(compile(source.replace(old, new, 1), f"mutant:{label}", "exec"), mod.__dict__)
        try:
            suite(mod, seeds)
            survivors.append(label)
        except Exception:
            pass  # killed
    return survivors
