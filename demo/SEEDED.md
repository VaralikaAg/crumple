# Seeded screens — bug list written before running

Registered before any ViewGuard run, so the Phase-4 evidence is honest: the expected
bug per screen is claimed here first, then `viewguard check` is run and compared.

Every buggy screen is clean in its default state; the bug only appears in one of the
fixed grid states (large text, small phone, German fixture, dark + large text).
The 5 good screens are expected to pass every state with no findings at all.

## Buggy screens (12)

| # | Screen | Seeded bug | Expected rule | Expected state |
|---|--------|-----------|---------------|----------------|
| 1 | Checkout | CTA + name `lineLimit(1)` | cut_off_text (failure, button) | `.german` fixture at large text |
| 2 | Profile | Save button `lineLimit(1)` | cut_off_text (failure, button) | `.german` at large text |
| 3 | TicketDetail | QR button `lineLimit(1)` | cut_off_text (failure, button) | `.german` at large text |
| 4 | CartSummary | promo button in fixed-height bar | cut_off_text (failure, button) | `.german` at large text |
| 5 | Welcome | greeting header `lineLimit(1)` | cut_off_text (failure, header) | `.german` at large text |
| 6 | TagRow | chip buttons `lineLimit(1)` | cut_off_text (failure, button) | `.german` at large text |
| 7 | FlightCard | airport button `lineLimit(1)` | cut_off_text (failure, button) | `.german` at large text |
| 8 | OrderBar | price + pay button row, no wrapping | off_screen and/or cut_off_text | large text |
| 9 | StatsHeader | three fixed-width columns | cut_off_text and/or overlap | large text |
| 10 | DetailFooter | two buttons + price in one row | off_screen | large text |
| 11 | RatingRow | badge offset over the review button | overlap | large text |
| 12 | LegacyButton | icon-only button, 28 pt tall, no label | small_tap_target / no_label — **expected to be pre-existing** (present in the default state, so the baseline rule must NOT blame it on any state) | default |

Screens 1–7 are the same bug class in different roles (button, header, chips) at the
German/large-text corner; screens 8–11 target geometry rules (off-screen, overlap) at
large text; screen 12 is a deliberate control: a pre-existing bug that no state caused,
to show the baseline split working.

## Good screens (5)

| # | Screen | Layout |
|---|--------|--------|
| 1 | MenuList | ScrollView + stacked rows, no lineLimit, default buttons |
| 2 | OrderHistory | ScrollView + stacked cards |
| 3 | SearchScreen | VStack + TextField + results text |
| 4 | AccountScreen | ScrollView + vertically stacked buttons |
| 5 | ReceiptScreen | ScrollView + monospaced text lines |

Expected: 0 findings in every state.

## What is not seeded on purpose

Dark-mode-only and locale-only (non-German) bugs: the grid covers them, but no SwiftUI
primitive in a 30-line screen breaks only there; seeding one would be theatre.

## Result after running (`viewguard check <Screen> --states grid`, 2026-12-18)

Run records: `../Evidence/runs/20261218-0104*` … `0106*` (summarize with
`python3 tools/summarize.py ../Evidence/runs`).

| # | Screen | Expected | Found | Match |
|---|--------|----------|-------|-------|
| 1 | Checkout | cut_off (failure) | cut_off_text failures on Cancel / CTA / name at large text, German and English; 36 failures | yes |
| 2 | Profile | cut_off (failure) | cut_off_text failure on the save button (German large text, English small+large); 8 failures | yes |
| 3 | TicketDetail | cut_off (failure) | cut_off_text failure on the QR button (same states) + warnings on the code text; 8 failures | yes |
| 4 | CartSummary | cut_off (failure) | cut_off_text failure on the promo button (German large text); 7 failures | yes |
| 5 | Welcome | cut_off (failure, header) | cut_off_text **warnings** only (10): a SwiftUI `Text` is `staticText`, i.e. body copy — the rule classifies it as a warning, as designed | severity differs |
| 6 | TagRow | cut_off (failure) | cut_off_text failures on all chips (English and German, large text); 42 failures | yes |
| 7 | FlightCard | cut_off (failure) | cut_off_text failure on the airport button (English and German, large text); 10 failures | yes |
| 8 | OrderBar | off_screen / cut_off | off_screen failures on the pay row and neighbours at large text; 22 failures | yes |
| 9 | StatsHeader | cut_off / overlap | cut_off_text **warnings** only (10, values and labels are body text); no off_screen on the small phone (the row overflows by ~3 pt, under the edge check) | partial — warnings only |
| 10 | DetailFooter | off_screen | off_screen failures on both buttons and the heading at large text; 23 failures | yes |
| 11 | RatingRow | overlap | detected as cut_off_text failures with garbled OCR (`Share` read as `Shafe2`): the ZStack frames collide at large text; the `overlap` issue string itself did not fire | detected, other rule |
| 12 | LegacyButton | pre-existing only | 11 pre-existing findings (`small_tap_target`, cut_off on the SF Symbol label `Add`), 0 state-caused, exit 0 — baseline rule held | yes |

Good screens: MenuList, OrderHistory, SearchScreen, AccountScreen, ReceiptScreen — 0
findings in all 7 grid states each, 0 pre-existing. One fix was needed to get there:
default-size buttons render 34 pt tall on the host stack (`small_tap_target`), so the
two buttons in MenuList and AccountScreen use `.controlSize(.large)`.

### Deviations worth knowing

- `overlap` and `no_label` did not fire on any seeded screen: the ZStack collision surfaced
  through OCR (garbled text) and the icon-only button got the SF Symbol's default label
  `Add`. Both rules stay unit-tested on synthetic issue strings; no seeded screen proves
  them end-to-end.
- The small-tap-target rule keys findings by (rule, label), so the same 34 pt button with a
  German label counts as a new finding when the German fixture changes the label. That
  inflates failure counts on German screens; the fix (`controlSize(.large)`) clears both.
- 11 of 12 buggy screens produced state-caused findings; 9 as failures, 2 (Welcome,
  StatsHeader) as body-text warnings only.

