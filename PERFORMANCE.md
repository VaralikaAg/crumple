# ViewGuard — measured performance (proof sheet)

Every number below comes from a committed run record (`../Evidence/runs/<id>/run.json`),
a published report (`docs/runs/`), or `python3 -m unittest`. Nothing is estimated.
Run `python3 tools/bench.py` to regenerate the main table from the records.

## 1. Real Nexus API runs (all `Checkout`, 70 states each)

| run | mode | race s | total s | failures found | grid-missed kinds | calls | tokens in / out | outcome |
|---|---|--:|--:|--:|--:|--:|---|---|
| 20261218-110235 | check | – | – | 90 | 6 | 1 | 498 / 968 | 70 states, 8/8 model states compiled |
| 20261218-110427 | fix | 80.3 | – | 101 | 10 | 7 | 16,951 / 22,249 | no winner (token-cap + failing replies) |
| 20261218-110848 | fix | 247.9 | – | 87 | 6 | 7 | 6,027 / 50,711 | no winner |
| 20261218-111438 | fix | 251.3 | – | 100 | 10 | 7 | 7,478 / 46,902 | no winner |
| 20261218-112224 | fix | 193.1 | – | 94 | 7 | 7 | 7,193 / 74,391 | no winner |
| 20261218-112704 | fix | 68.5 | – | 87 | 7 | 4 | 3,717 / 24,162 | **PASS** — scroll, 37 lines, 18 held out |
| 20261218-122259 | baseline:oneshot | 83.8 | – | 87 | 8 | 2 | 974 / 7,603 | **rejected** (still failing) — the baseline |
| 20261218-191014 | fix | 279.6 | 350.7 | 92 | 6 | 10 | 20,503 / 45,263 | **PASS** — **agent**, 89 lines, 16 held out; all 3 one-shots rejected |
| 20261218-204418 | fix `--live` | 128.4 | 197.2 | 90 | 8 | 6 | 8,115 / 24,591 | **PASS** — scroll 38 lines; agent saw images (62→10→3 failures) then **early-stopped** |
| 20261218-231124 | fix `--live` | 124.1 | 191.0 | 91 | 10 | 6 | 8,860 / 38,087 | **PASS** — scroll 49 lines, 63 states; agent eyes on both turns (61→4→6) then **early-stopped** |
| 20261219-133738 | fix `--live` | 122.2 | 189.3 | 89 | 8 | 6 | 8,171 / 48,793 | **PASS** — **agent**, 34 lines, 16 held out; scroll also passed (52 lines) — smallest passing diff won |
| 20261219-134110 | fix `--live` (recorded) | 546.6 | 609.3 | 94 | 11 | 18 | 76,084 / 95,741 | **PASS** in round 2 — **agent**, 54 lines, 19 held out; round 1 all rejected (agent hit wall-clock budget at 343 s) |

Reading the table honestly:

- **6 of 10 real fix runs produced a proven patch** (112704, 191014, 204418, 231124, 133738, 134110).
  The four failures (110427–112224) are the development runs whose bugs are in the bug
  ledger (`TODO.md`); each one's fix is in the code and covered by a regression test.
- **The agent beat the one-shots when it mattered** (191014: all three rejected, agent
  passed) **and yielded when it didn't** (204418 stopped at 128 s, 231124 at 124 s once
  scroll passed — 4.3k/3.9k and 4.5k/5.3k tokens vs 16.9k/18.1k for a full agent run).
  In 231124 the agent's second proposal regressed (4 → 6 failures) before it stood down;
  the guard would have caught that had it been submitted.
- **Every pass was proven on held-out states** the fixer never saw: 16–19 per run.
- **Nexus states added value every time**: 6–10 failure kinds the fixed grid missed.
- **The one-shot baseline was rejected**: "make it robust" without evidence moved the
  default layout 282 pt and still failed.
- Served models: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`, `glm-5p3-flash`
  (Auto routing; per-call ledger in each `run.json`).

## 2. Detection quality on seeded screens (`demo/CheckoutDemo`)

Bug list written before running (`demo/SEEDED.md`), 12 seeded + 5 good screens:

- **11 of 12 buggy screens caught** — 9 as failures, 2 as body-text warnings only
  (by design: Apple allows body truncation when the full text is reachable).
- **5 of 5 good screens clean** (0 findings).
- **Control screen clean**: 0 state-caused findings, 11 pre-existing (correctly split).

## 3. Real app we did not write — Apple `sample-food-truck`

- `viewguard check FoodTruck --states grid`: **88 state-caused off-screen failures** at
  large text across 7 states (33 large-text, 33 dark+large-text, 22 small+large-text),
  + 23 pre-existing. Record: `../Evidence/foodtruck/run.json` + `report.html`.

## 4. Headless vs real iPhone Simulator (`../Evidence/simulator/REPORT.md`)

- Same screen, iPhone 17 / iOS 27.2, largest text: Simulator shows the same truncation
  the headless render flags (`Can…`, `Jetzt…`, `Maximi…`); OCR reads the same strings
  on the device screenshot. Match: **yes** on both states tested.
- Manual loop cost measured: 11 s cold boot, 9 s incremental build, 12 s relaunch +
  screenshot, 1 s text-size change (~12–22 s per state by hand).

## 5. Race timing (mock model, 28 states, run 20261218-010803)

- 3 parallel candidates: **42.2 s wall** vs **115.0 s** summed one-at-a-time — **2.7×**.

## 6. Agent loop behaviour (real API, 191014 + 204418 + 231124 + 133738 + 134110)

- 191014: 6 turns to pass (of 6 allowed → budgets raised to 8 turns / 16 tool calls /
  300 s for margin).
- 204418: images accepted by the route on both turns (no text-only fallback);
  failures 62 → 10 → 3 across two turns before yielding to scroll.
- 231124: eyes on both turns (61 → 4, then a regression to 6); stood down at 124 s when
  scroll passed at 72.7 s.
- 133738: the agent passed in 2 turns (ViewThatFits + explicit wrapping Text labels);
  both `scroll` (52 lines) and the agent (34 lines) passed — the smallest proven diff
  won, so the race picked the agent's patch over the one-shot.
- 134110 (recorded session): round 1 all rejected — reflow and scroll hit the 16,384-token
  reply cap, wrap still failed, and the agent stopped itself on the **wall-clock budget**
  at 343.3 s (5 turns, 63 → 7 → 10 → 7 → 63 → 5 failures). Round 2 the agent passed in
  203.2 s (54 lines, 19 held out) while all three one-shots failed again. The budget
  fires between turns, so a stop can overshoot by one turn's duration (~43 s here).
- Unit tests: **106 pass** (`python3 -m unittest discover -s tests`), covering the
  rules, guard (incl. a fix that deletes the label and one that shrinks text), the
  agent loop (budgets, no-progress, held-out hiding, eyes fallback, early stop),
  the live view, and the CLI.

## 7. What is NOT measured (do not claim these)

- **Dollar cost per run**: the ledger keeps tokens and served model, not USD;
  per-run cost comes from the Nexus dashboard.
- **Fix rate on screens beyond the demo app**: 12 seeded + 1 open-source app, one
  screen each; not a broad benchmark.
- **`overlap` and `no_label` rules end-to-end**: unit-tested on synthetic issue
  strings only; no seeded screen triggers them (see `demo/SEEDED.md`).
- **Non-Latin OCR**: Arabic/CJK labels are skipped by the cut-off rule (Vision
  misreads them even when fully visible).
- **Render fidelity**: simless renders text 2–4% wider than a real iPhone; findings
  near the limit need a Simulator check.
