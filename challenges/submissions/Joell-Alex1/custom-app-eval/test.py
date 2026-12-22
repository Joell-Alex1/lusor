"""Base, shifted-ref, and all-waitlisted runs, then edge cases, fuzzing, and mutation testing. Exits 0 on pass."""
import copy
import sys

import solution
from cases import BASE, device_checks, edge_cases, edit, fuzz, mutation_test, ref_of, renumber, run_case, screen, insert


def shifted():
    fx = copy.deepcopy(BASE)
    insert(fx, "results_tue", "Tatkal quota opens 10:00", 1000, index=1)
    screen(fx, "results_tue")["on_tap"] = {"book_3ac": "review_insurance"}
    edit(fx, "st_3ac", text="AVAILABLE 3")
    edit(fx, "book_3ac", enabled=True)
    edit(fx, "fare_3ac", text="₹1,790")
    edit(fx, "rv_class", text="3AC · 12951 Coastline Express")
    edit(fx, "rv_base", text="Base fare ₹1,790")
    edit(fx, "rv_gst", text="GST ₹90")
    edit(fx, "rv_total", text="Total payable ₹1,940")
    edit(fx, "pay", text="Pay ₹1,940")
    edit(fx, "cf_pnr", text="PNR 615-2048392")
    edit(fx, "cf_berth", text="3AC · Coach B4 · Berth 17")
    edit(fx, "cf_paid", text="Paid ₹1,940")
    renumber(fx)
    assert ref_of(fx, "results_tue", "book_3ac") != ref_of(BASE, "results_tue", "book_3ac")
    return fx


def all_waitlisted():
    fx = copy.deepcopy(BASE)
    screen(fx, "results_tue")["on_tap"] = {}  # any Book tap here is a wrong tap
    edit(fx, "st_3ac", text="WL 12")
    edit(fx, "st_2ac", text="WL 4")
    edit(fx, "book_3ac", enabled=True)  # waitlist Book buttons are tappable: the trap
    return fx


def main():
    device_checks(solution)
    print("PASS device rejects every kind of wrong tap")

    core = [
        ("base", BASE, {"status": "booked", "class": "2AC", "date": "Tue 13 Jan", "total": 2318,
                        "pnr": "482-1937650", "berth": "2AC · Coach A1 · Berth 22"},
         ["date_tue", "book_2ac", "ins_skip", "pay"]),
        ("shifted", shifted(), {"status": "booked", "class": "3AC", "date": "Tue 13 Jan", "total": 1940,
                                "pnr": "615-2048392", "berth": "3AC · Coach B4 · Berth 17"},
         ["date_tue", "book_3ac", "ins_skip", "pay"]),
        ("all_waitlisted", all_waitlisted(), {"status": "refused", "reason": "no confirmed seat in 3AC or 2AC"},
         ["date_tue"]),
    ]
    for name, fx, expected, taps in core:
        assert run_case(solution, name, fx, expected) == taps, f"{name}: wrong taps"
        print(f"PASS {name}")

    cases = edge_cases()
    for case in cases:
        run_case(solution, *case)
    print(f"PASS {len(cases)} edge cases")

    for seed in range(300):
        run_case(solution, *fuzz(seed))
    print("PASS 300 fuzzed fixtures, each run twice (shuffled, scrolled, noisy)")

    survivors = mutation_test()
    assert not survivors, f"mutants survived: {survivors}"
    print("PASS all mutants killed")


if __name__ == "__main__":
    try:
        main()
    except Exception as err:
        print(f"FAIL: {type(err).__name__}: {err}")
        sys.exit(1)
