# Coastline Rail: confirmed berth booking

**Waitlist refusal.** If neither 3AC nor 2AC shows `AVAILABLE`, the agent returns `refused` and taps no Book button, even when waitlisted Book buttons are enabled and SL has seats.

**Flow** (`com.example.coastlinerail`, fictional): switch to Tue 13 Jan, book 3AC (else 2AC), decline insurance, pay, read the PNR.

**Traps**
- `stale_ref`: picking a date refreshes the list and shifts every ref.
- `duplicate_label`: four identical `Book` buttons.
- `disabled_control`: the sold-out 3AC Book button is disabled.
- `overlay_modal`: an insurance popup blocks `Pay`.
- `price_parsing`: base fare, charges and `Pay ₹…` sit beside `Total payable`.

**Strategy.** Match by text, never by ref or index. Pick status and Book by row position, re-observe after every tap, and check that the paid amount equals the total.

**Device.** Wrong taps raise `TapError`: stale, disabled, under an overlay, or unmapped.

**Tests.** Besides the base, shifted-ref (3AC opens, prices and PNR change) and all-waitlisted runs:
- 15 edge cases (RAC, lakh totals, wrong class on review)
- 300 seeded random fixtures, each run twice to catch flakiness
- 19 planted bugs, all caught
