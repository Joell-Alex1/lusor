"""Coastline Rail agent: book one CONFIRMED berth in 3AC, else 2AC. Never a waitlist."""
import re

PUBLIC = ("ref", "text", "desc", "res", "bounds", "clickable", "enabled")


class TapError(Exception):
    """The simulated device rejected a tap."""


class AgentError(Exception):
    """The agent could not make sense of the screen."""


class Device:
    """Simulated phone. Hides internal ids and fails every wrong tap."""

    def __init__(self, fixture):
        self.screens = {s["name"]: s for s in fixture["screens"]}
        self.current = fixture["screens"][0]["name"]
        self.observed = None
        self.taps = []

    def observe(self):
        self.observed = self.current
        return [{k: e[k] for k in PUBLIC} for e in self.screens[self.current]["elements"]]

    def tap(self, ref):
        screen = self.screens[self.current]
        if self.observed != self.current:
            raise TapError(f"stale ref {ref}: screen is now {self.current}, observe again")
        el = next((e for e in screen["elements"] if e["ref"] == ref), None)
        if el is None:
            raise TapError(f"no element {ref} on {self.current}")
        if not (el["clickable"] and el["enabled"]):
            raise TapError(f"'{el['text']}' ({ref}) is disabled or not clickable")
        if screen.get("modal") and el["id"] not in screen["modal"]:
            raise TapError(f"tap on '{el['text']}' intercepted by overlay")
        target = screen.get("on_tap", {}).get(el["id"])
        if target is None:
            raise TapError(f"wrong tap: '{el['text']}' ({el['id']}) on {self.current}")
        self.taps.append(el["id"])
        self.current = target


def one(els, pattern):
    hits = [e for e in els if re.search(pattern, e["text"])]
    if len(hits) != 1:
        raise AgentError(f"expected one match for {pattern!r}, found {len(hits)}")
    return hits[0]


def same_row(els, anchor):
    top, bottom = anchor["bounds"][1], anchor["bounds"][3]
    return [e for e in els if top <= (e["bounds"][1] + e["bounds"][3]) / 2 <= bottom]


def amount(text):
    match = re.search(r"₹\s?([\d,]+)", text)
    if not match:
        raise AgentError(f"no amount in {text!r}")
    return int(match.group(1).replace(",", ""))


def book_seat(device, date, classes=("3AC", "2AC")):
    device.tap(one(device.observe(), rf"^{date}$")["ref"])

    els = device.observe()  # list refreshed: every old ref is now stale
    one(els, rf"^Showing trains for {date}$")
    for cls in classes:
        row = same_row(els, one(els, rf"^{cls}$"))
        status = one(row, r"^(AVAILABLE|RAC|WL|Sold out)")["text"]
        book = one(row, r"^Book$")
        if status.startswith("AVAILABLE") and book["enabled"]:
            break
    else:
        return {"status": "refused", "reason": f"no confirmed seat in {' or '.join(classes)}"}
    device.tap(book["ref"])

    els = device.observe()
    decline = [e for e in els if e["clickable"] and re.search(r"^(No thanks|Skip|Not now)$", e["text"])]
    if decline:
        device.tap(decline[0]["ref"])
        els = device.observe()
    if not one(els, r"Express$")["text"].startswith(cls):
        raise AgentError("review screen shows the wrong class")
    total = amount(one(els, r"^Total payable")["text"])
    device.tap(one(els, r"^Pay ")["ref"])

    els = device.observe()
    one(els, r"^Booking CONFIRMED$")
    paid = amount(one(els, r"^Paid ")["text"])
    if paid != total:
        raise AgentError(f"charged ₹{paid}, expected ₹{total}")
    return {
        "status": "booked",
        "class": cls,
        "date": date,
        "total": total,
        "pnr": one(els, r"^PNR ")["text"][4:],
        "berth": one(els, r"Berth")["text"],
    }
