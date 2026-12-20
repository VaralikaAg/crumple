# ViewGuard — implementation checklist

Live status of what's built. Mirrors `Plans/PLAN.md` phases. Tick only what is done and verified.
No personal names, emails or local paths belong in this repo (see Rules compliance below).

## Gate 0 — render engine runs
- [x] simless cloned (commit `72e3979`) and built, linked as `simless`
- [x] `simless doctor` passes (Xcode 27.2, macOS 27.3, arm64)
- [x] Demo Xcode project (`demo/CheckoutDemo`) builds via `simless up`
- [x] Checkout screen renders with `simless render` (tree + PNG)
- [x] One `model="auto"` Nexus API call succeeds; note the served model — 2026-12-18,
      `tools/live_check.py`: served `deepseek-v4p1-flash-1214-ultrafast`, 1158 ms,
      85/23 tokens in/out
- [x] Public GitHub repo created (`github.com/VaralikaAg/viewguard`, public, Pages live)

## Phase 1 — thin slice (Thu night – Fri noon)
- [x] Checkout screen with the seeded German truncation bug (`demo/CheckoutDemo/CheckoutView.swift`)
- [x] `check` with handwritten states (`Checkout`, `Checkout.german` fixtures) — `viewguard/cli.py`
- [x] Fixed state grid: text size × device × dark × German locale — `GRID` in `cli.py`
- [x] OCR cut-off-text rule (`ocr/main.swift`, `viewguard/ocr.py`, `viewguard/checks.py`)
- [x] Tree rules from simless issues: overlap, off-screen, small tap target, no label, crash
- [x] Plain-text result + exit codes (0 clean / 1 failures / 2 could not run)
- [x] Run record `.viewguard/runs/<id>/run.json` + PNGs (no absolute paths stored)
- [x] Baseline rule: a finding counts only if the default state passes the same rule
- [x] Unit tests for rules and CLI logic (`tests/`, 23 tests)
- [x] Bug regression tests — see Bug ledger
- [x] **Phase-1 gate passed (2026-12-17):** buggy screen → exit 1, German CTA found cut off
      (`Jetzt…` at ax5); fixed screen (CTA full-width, inline in ScrollView at accessibility
      sizes) → exit 0, 0 failures. Buggy version restored for the demo afterwards

## Phase 2 — break (Fri)
- [x] `nexus.py`: Nexus Auto client (`model="auto"`, stdlib urllib, JSON schema, ledger of
      served model / tokens / ms; `usd` filled in Phase 4). Key from `FIREWORKS_API_KEY` only
- [x] Nexus state generation from screen source, one-line human reason per state
- [x] Snippet guard: one view expression, no imports/side effects/statements (`states.safe_snippet`)
- [x] Compile filter: each state appended + `simless reload`; failing ones dropped and counted
- [x] Held-out states (⅓ of breaking states, at least 1) hidden from the fixer (`states.hold_out`)
- [x] Append states to `SimlessFixtures.swift` inside a marked block, `simless reload`
- [x] Measure: failure kinds Nexus found that the grid missed (`grid_missed_by_nexus`)
- [x] **Phase-2 self-test (2026-12-17):** mock Nexus on localhost: 2 states kept, 1 broken
      dropped, 2 failure kinds the grid missed, held-out marked, ledger recorded, no key in
      run records. `--states grid` path still passes all 41 unit tests
- [ ] Real `model="auto"` call (needs `FIREWORKS_API_KEY` — Gate 0 item)

## Phase 3 — fix and prove (Sat)
- [x] Race of 3 fix strategies (reflow / wrap / scroll) in parallel (`fix.py` `run_fix`)
- [x] Guard rules (`guard.py`): still failing incl. held-out; labels/controls intact; no new
      `minimumScaleFactor` / `lineLimit(` / `.dynamicTypeSize(...)` cap (an `@Environment`
      read is not a cap); default layout unchanged — element frames from the tree within
      12/40 pt (controls may grow for tap targets, nothing may move far or shrink) — since
      raised to 20/40 pt: `.large` controls growing for tap targets push neighbours ~16 pt;
      pixel diff recorded for the report only; only that screen's file changed — true by
      construction
- [x] Each candidate builds in its own temporary repo copy (deleted afterwards), so
      model-written Swift never touches the user's files; host stopped before deletion
- [x] Retry round with rejection reasons, then honest "not fixed" (`max_rounds=2`)
- [x] Smallest passing diff wins (`guard.pick_winner`)
- [x] Unit tests for the guard, including a fix that deletes the label
      (`test_missing_labels_detects_removed_controls`) and one that shrinks text
- [x] Agent candidate (4th racer): `tool_chat` in `nexus.py`, `check_screen(edits)` tool,
      bounded loop in `fix.py` (`run_agent_candidate`) — exits on max turns (6), tool
      calls (12), output tokens (60k), wall clock (240 s) or no-progress; held-out
      failures never reach the model. 9 unit tests in `tests/test_guard.py`
      (`TestAgentLoop`) + `test_tool_chat_returns_tool_calls_and_ledgers_the_call`;
      all 87 tests pass. **Real Nexus run of the agent (2026-12-18, run `20261218-191014`):
      the agent won the race** — 6 turns / 10 calls total, served
      `deepseek-v4p1-flash-1214-ultrafast`, 89-line fix (a custom wrapping-row `Layout`)
      accepted on all 70 states incl. 16 held-out; all three one-shot strategies rejected.
      Budgets raised to 8 turns / 16 tool calls / 300 s after it passed on turn 6 of 6
- [x] Live view (`viewguard/live.py`): `fix --live` rewrites `live.html` per event —
      screenshot cards with red boxes on failing elements, code cards with only the
      changed hunks, agent turns (failures before → after, eyes), candidate verdicts;
      meta-refresh, self-contained, no server; final frame stays on disk
- [x] Agent eyes: worst failing render sent as context after each failed check;
      text-only fallback if the route rejects images (`eyes_fallback`). **Real run
      `20261218-204418`: images accepted on both turns (62 → 10 → 3 failures)**
- [x] Early stop: a passing sibling stops the agent between turns
      (`race: another candidate already passed`); `--strategies` subset flag (validated
      at parse time). **Real run `20261218-204418`: agent stopped at 128 s, 4.3k/3.9k
      tokens vs 16.9k/18.1k for a full run; `scroll` won (38 lines, 79.5 s)**
- [x] 96 unit tests pass (live view, eyes fallback, early stop, transcript, hunks, boxes,
      strategies validation)
- [x] HTML report (`report.py`) built only from the run record + PNGs, self-contained
- [x] Short Claude Code skill (`skill/SKILL.md`)
- [x] Writes a patch; edits the user's file only with `--apply`
- [x] **Phase-3 gate passed (2026-12-17):** `fix Checkout` three times in a row, same verdict
      every time: the cheating fix rejected (minimumScaleFactor), the naive fix rejected (still
      failing), the conservative fix accepted (45 lines, proven on all 28 states incl. 6
      held-out). Patch written; user's file untouched without `--apply`. Mock-Nexus self-test;
      real `model="auto"` call still pending (`FIREWORKS_API_KEY`)

## Phase 4 — evidence (Sat night – Sun 16:00)
- [x] 12 seeded screens + 5 good ones in `demo/CheckoutDemo`; bug list written before
      running (`demo/SEEDED.md`) — grid run 2026-12-18: 11/12 buggy screens caught (9 as
      failures, 2 as body-text warnings only), 5/5 good screens clean (0 findings),
      baseline control clean (0 state-caused, 11 pre-existing, exit 0)
- [x] Grid-only baseline: same run, `--states grid`, no model calls (see `demo/SEEDED.md`)
- [x] Grid + Nexus comparison and one-shot "make this robust" baseline (real API,
      2026-12-18): `check` kept 8/8 model states, 6–7 failure kinds the grid missed;
      `fix` run `20261218-112704` — 4 calls, 3,717 in / 24,162 out tokens, 68.5 s race,
      `scroll` 37 lines accepted on all 70 states incl. 18 held-out; one-shot baseline
      `20261218-122259` — 1 call, 974 / 7,603 tokens, **rejected** (still failing,
      default moved 282 pt). `python3 tools/bench.py` prints the table
- [x] Real iOS Simulator check (`../Evidence/simulator/`): iPhone 17 / iOS 27.2 shows
      the same truncation at ax5 as the headless render; OCR reads the same strings on
      the device screenshot; manual loop cost 11 s boot, 9 s build, 12 s relaunch+shot
- [x] Timing: race-of-3 vs one-at-a-time (`elapsed_s` per candidate, `fix_wall_s` in
      run.json, `time` column in the report) — Checkout mock race 2026-12-18 (28 states,
      run `20261218-010803`): candidates 36.1 / 42.2 / 36.7 s, race wall **42.2 s** vs
      **115.0 s** summed one-at-a-time (2.7× faster). Build + render dominate; the mock's
      model latency is ~4 ms, so the real-API race adds the slowest model call only
- [ ] Per-run cost: `usd` in the ledger — needs real API calls (or dashboard figures)
- [x] One open-source SwiftUI app tried: Apple `sample-food-truck` (cloned, `simless init --kit`,
      kit files added to the pbxproj by hand, deployment target 16.4 → 17.0 for the kit).
      `viewguard check FoodTruck --states grid`: 7 states, **88 state-caused off-screen failures**
      at large text (33 at large-text, 33 dark+large-text, 22 small+large-text) + 23
      pre-existing. Record: `../Evidence/foodtruck/run.json` (+ `report.html`).
      Limits seen: classic pbxproj needs manual kit wiring; apps on iOS < 17 need a target bump

## Phase 5 — submit (Sun 16:00 – Mon 01:30)
- [x] README with overview (who it's for, problem, approach), evidence and limits section
- [x] Credit simless; disclose AI help (plan, spike, product code made with coding agents)
- [x] Demo video shot list (`demo/VIDEO_SCRIPT.md`, includes the required favorite-feature line)
- [ ] Submission form, recorded video and private dashboard screenshots (reports are
      published under `docs/runs/`; only real-Nexus runs)

## Bug ledger

Every bug found during the build, with the regression test that covers it.

| Bug | Where | Test |
|---|---|---|
| OCR helper guarded on 6 pipe fields when items have 5 (`label\|x\|y\|w\|h`), so it printed nothing | `ocr/main.swift` | `tests/test_ocr.py::test_one_result_per_item` |
| Below-the-fold scroll content was OCR'd against the viewport PNG, read as empty, and flagged as cut-off text — reachable buttons became failures | `viewguard/checks.py` `ocr_targets` | `tests/test_checks.py::test_skips_elements_outside_the_viewport` |
| Subject kept simless's role prefix (`button "Cancel"`) in tap-target/off-screen strings but not in overlap strings, so baseline keys were inconsistent | `viewguard/checks.py` `tree_findings` | `tests/test_checks.py::test_maps_each_rule` |
| `.simless.json` without `testTarget` crashed `simless up` (DecodingError) | demo config (simless 0.8.0) | worked around with `"testTarget": ""`. shortcut: remove once simless defaults it; simless's own bug, not ours |
| Nexus fixtures block was inserted before `#endif` — after the function's closing brace — so `r.add` lines were top level and failed to compile | `viewguard/states.py` `write_states` | `tests/test_states.py::test_block_is_written_inside_the_fixtures_function` |
| A failed `simless reload` left the host with no fixtures at all, turning every later render into a false crash | `viewguard/states.py` `install_and_filter` | `tests/test_states.py::test_resyncs_after_a_failed_reload` |
| Guard let statements through (`let x = 1` has no newline or semicolon) | `viewguard/states.py` `_UNSAFE` | `tests/test_states.py::test_dangerous_tokens_are_rejected` |
| `json_chat` returns a parsed dict, but `evaluate_candidate` ran `json.loads` on it again, so every real fix candidate was rejected as "did not return JSON" | `viewguard/fix.py` | `tests/test_guard.py::test_accepts_a_parsed_dict_reply` |
| `@Environment(\.dynamicTypeSize)` was counted as a text-size cap, rejecting every responsive fix | `viewguard/guard.py` `shrink_violations` | `tests/test_guard.py::test_env_read_of_dynamic_type_is_not_a_cap` |
| A failed model call inside one strategy crashed the whole race instead of rejecting that candidate | `viewguard/fix.py` | `tests/test_guard.py::test_model_call_failure_rejects_only_that_candidate` |
| A `--apply` reload failure was ignored (file written, stale host) | `viewguard/cli.py` | `record["applied"]` now reports the reload outcome; manual check |
| **The default screen's pixel diff is bimodal across host states: the same screen re-rendered differs by ~2.9% of pixels, drowning any usable threshold — the same candidate fix flipped pass/reject between runs.** The guard now compares default-state element frames from the tree (deterministic) instead of pixels | `viewguard/guard.py` `default_looks_same` | `tests/test_guard.py::test_default_looks_same_accepts_growth_for_tap_targets`, `test_default_looks_same_rejects_restyle` |
| Real Auto replies wrapped the JSON in ```json fences with prose, and replies that hit the 4096-token cap came back as `None` — every fix candidate in the first real race was rejected as "did not return JSON" | `viewguard/nexus.py` `json_chat` | `tests/test_states.py::test_json_chat_strips_markdown_fences_and_prose`, `test_json_chat_names_the_token_cap_when_truncated` |
| The fix prompt listed all 101 findings one per state (same failure in many states), wasting tokens and pushing replies past the cap; now one line per (rule, subject) with "(+N more states)" | `viewguard/fix.py` `build_fix_messages` | `tests/test_guard.py::test_findings_are_deduped_per_rule_and_subject` |
| Vision OCR returned garbled/empty text for fully visible Arabic and Japanese CTA labels from real Nexus states, so correct fixes were rejected as "still failing"; non-Latin labels are now skipped by the cut-off rule | `viewguard/checks.py` `ocr_targets` | `tests/test_checks.py::test_skips_non_latin_labels` |
| Fix prompt named no strategy and no guard thresholds; real model replies wrapped the whole screen in a ScrollView (default moved 282 pt) or used ViewThatFits that still truncated | `viewguard/fix.py` `STRATEGY_HINTS`, `GUARD_RULES` | `tests/test_guard.py::test_strategy_prompt_carries_hint_and_guard_rules` |

## Rules compliance (Fireworks Ultra-fast Buildathon)

Check before submitting; see `Plans/PLAN.md` §10 for the source checklist.

- [x] **Nexus at runtime** (required): every `fix` calls Nexus `model="auto"`; report shows the
      served model per call. Real runs 2026-12-18: served `deepseek-v4p1-flash-1214-ultrafast`
      and `glm-5p3`; passing run `20261218-112704`.
- [ ] **Open + closed weights** model option selected in the submission form
- [ ] **Indie track** selected
- [x] **Public GitHub repo** with overview: user, problem, approach
- [ ] **Video** with a human voice, says "My favorite feature about Fireworks Nexus is…"
- [ ] **Every builder, track, coding agent and model option** listed in the submission
- [ ] **Private:** redacted Nexus dashboard screenshot per builder (models, usage, estimated
      savings) plus a note linking it to the project
- [x] **Credit simless** (Apache-2.0, abacusai/simless) in README and report
- [x] **Disclose AI help**: plan, spike and product code written with coding agents
- [x] **Limits section** in README (text renders 2–4% wider than a real iPhone; findings near
      the limit need a Simulator check; body-text truncation is a warning only)
- [ ] **Work done through Nexus counts**: run the remaining product work through the Nexus
      harness (`nexus claude`) where possible
- [x] **No personal identity in files**: no names, emails or local paths in repo files or run
      records; grep the repo for your name and local home path before publishing
