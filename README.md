# ViewGuard

*Working name. ViewGuard finds the real-world inputs that break a SwiftUI screen, has Fireworks Nexus race to fix it, and accepts a fix only when the re-rendered screen proves it. No Simulator needed.*

Progress and per-phase checkboxes: [TODO.md](TODO.md).

## What it is

- **Who it's for:** iOS developers who ship SwiftUI screens and only find out about
  long-German, huge-Dynamic-Type or small-phone breakage from App Store reviews.
- **Problem:** a screen that looks right in the Simulator default state breaks on real
  devices and settings, and "ask a model to make it responsive" produces plausible diffs
  nobody has actually rendered.
- **Approach:** render the screen headlessly (simless) across a fixed grid of states plus
  hostile states a Fireworks Nexus `model="auto"` call invents from the source; judge the
  renders with fixed rules (OCR + accessibility tree, no model judges); race three Nexus
  fix strategies plus a bounded tool-using agent (`check_screen(edits)`: propose → render
  → read its own failures → revise, capped by turns, tool calls, tokens, wall clock and
  no-progress detection) in parallel; accept the smallest diff that passes every guard on
  a re-render, including states the fixer never saw.

## Layout

```
viewguard/  cli.py check/fix entry · engine.py wraps simless · checks.py fixed rules · ocr.py Vision OCR
ocr/      main.swift — Apple Vision helper (is the end of a label visible in the PNG?)
demo/     CheckoutDemo — sample app: 12 buggy screens + 5 good ones (bug list: demo/SEEDED.md)
          VIDEO_SCRIPT.md — demo video shot list
tests/    unit tests for the rules and the CLI logic
skill/    Claude Code skill
tools/    summarize.py (table of all run records) · live_check.py (one real Nexus call)
```

## Run the demo

```sh
# once: build simless (pinned commit in TODO.md) and link it
git clone https://github.com/abacusai/simless && cd simless && swift build -c release
ln -s "$PWD/.build/release/simless" ~/.local/bin/simless

pip install -e .
cd demo/CheckoutDemo
viewguard check Checkout
viewguard fix Checkout --live     # live.html: screenshot cards + code hunks, self-refreshing
viewguard fix Checkout --strategies scroll,agent   # fewer tokens for a daily run
```

Exit codes: `0` no failures, `1` failures found, `2` could not run. With `--live`, open
the printed `live.html` in a browser while the run goes; the final frame stays on disk.

Run results (records, renders, reports, evidence videos) are kept outside the repo in
`../Evidence/`; the tool writes `.viewguard/runs/` inside the app repo at runtime, which
is gitignored. `python3 tools/bench.py` reads `../Evidence/runs` by default.

## How it decides

Fixed rules on the accessibility tree + Apple Vision OCR of the rendered PNG. No model ever
judges whether a screen is correct: AI proposes, rendering decides.

| Rule | Fails when |
|---|---|
| Cut-off text | The end of a button/heading label is not visible (body text is a warning) |
| Overlap | Two controls cover each other |
| Off-screen | A control is clipped at a screen edge |
| Small tap target | A control is smaller than 44×44 pt |
| No label | A control has no accessible name |
| Duplicate label | A control's text is exposed twice to accessibility |
| Tiny text | A label's frame is under 11 pt tall (body text is a warning) |
| Low contrast | Text contrast under WCAG AA (4.5:1, or 3:1 at ≥24 pt), estimated from the PNG (warning) |
| Crowded controls | Two interactive controls are closer than 8 pt apart (warning) |
| Fixed text size | A label's height did not grow at the largest text size — a fixed `.font(.system(size:))` |
| Blank screen | The render produced no accessibility nodes |
| Crash | The screen dies while rendering |

A finding counts as caused by a state only if the default state passes the same rule.

## The problem is real (other people's words)

- "[The agent] edits the Swift. The app builds. Then you open the screen and discover
  the layout is clipped… or the long name case was never considered."
  ([Give Your Coding Agent Eyes](https://www.theswift.dev/posts/give-your-coding-agent-eyes-screenshot-driven-swiftui-iteration/))
- One developer [found the same Dynamic Type bug eleven times](https://wpnews.pro/news/i-set-the-font-to-the-largest-size-and-found-the-same-bug-eleven-times),
  one manual screenshot at a time, while the tests stayed green.
- The [TED app's layout broke at German launch](https://crowdin.com/blog/best-practices-for-ui-localization) on *"Herunterladen und Offline ansehen."*
- A SwiftUI [`Text` truncation bug that appears only in German, only on device](https://developer.apple.com/forums/thread/823675) — not in the Simulator.
- Projects that [cap Dynamic Type](https://github.com/Gua-ra/gua-ios/issues/110) because layouts break above a size — hiding the bug from the users who need large text most. ViewGuard's guard rejects that "fix."
- [Truncated/overlapping text at larger sizes is a known Guideline 4.0 rejection](https://asoitis.com/app-review/guideline-4-0-design).
- Apple demoed an agent loop that finds truncation at [WWDC26](https://developer.apple.com/videos/play/wwdc2026/213/) — inside Xcode, find-only. ViewGuard runs headless in CI, invents the breaking states, fixes, and proves the fix.

## Evidence so far

Recorded runs from the real Nexus API (passing fixes, rejected baseline, honest failures,
open-source app): [`docs/`](docs/), published on GitHub Pages. All measured numbers,
including what is *not* proven, are in [`PERFORMANCE.md`](PERFORMANCE.md).

- **Live view + eyes + early stop, real run** (`20261218-204418`, `viewguard fix Checkout --live`):
  the agent's two turns received the worst failing render as context (images accepted
  by Auto, no fallback; failures 62 → 10 → 3) and it stopped the moment `scroll`
  passed — `race: another candidate already passed`, 4.3k/3.9k tokens vs 16.9k/18.1k
  for a full agent run. Winner: `scroll`, 38 lines, 79.5 s. The run as the user saw it:
  [`docs/runs/20261218-204418-live.html`](docs/runs/20261218-204418-live.html)
  (screenshot cards with red boxes, live code hunks, agent turns).
- **Agent candidate, real run** (`20261218-191014`, `viewguard fix Checkout`): the
  tool-using agent iterated 6 `check_screen` turns against its own renders and won the
  race — all three one-shot strategies were guard-rejected, the agent's 89-line fix (a
  custom wrapping-row `Layout` no fixed strategy suggested) passed every guard on all 70
  states, 16 held out from it. 10 Nexus calls, ~5.8 min, ~17k/18k tokens.

- **Real Nexus fix run** (`20261218-112704`, `viewguard fix Checkout` — one command):
  4 Nexus calls (1 states + 3 racing strategies; served `deepseek-v4p1-flash-1214-ultrafast`
  and `glm-5p3`), 3,717 tokens in / 24,162 out, 68.5 s race (~2 min total). 8/8
  model-written states compiled, 70 states rendered per candidate, 18 held out from the
  fixer, 7 failure kinds the grid missed. Winner: `scroll`, 37 changed lines, proven on
  every state including the held-out ones; the other two candidates were rejected (one
  hit the token cap, one still failed).
- **One-shot baseline** (`20261218-122259`, `fix Checkout --baseline oneshot`): 1 call,
  974 in / 7,603 out, 83.8 s — **rejected**: still failing and it moved the default screen
  282 pt. "Make it robust" without evidence is not a fix.
- **Real iOS Simulator agreement** (`../Evidence/simulator/`): the same screen in an
  iPhone 17 simulator at the largest text size shows the same truncation the headless
  render flagged (`Can…`, `Jetzt…`, `Maximi…`), and OCR reads the same strings on the
  device screenshot. Manual loop cost: cold boot 11 s, incremental build 9 s, relaunch +
  screenshot 12 s, text-size change 1 s (~12–22 s per state by hand).
- **Seeded screens** (`demo/CheckoutDemo`, bug list in `demo/SEEDED.md`): 11 of 12 buggy
  screens caught (9 as failures, 2 as body-text warnings only), 5 of 5 good screens clean,
  the pre-existing-bug control clean (0 state-caused, 11 pre-existing).
- **Open-source app** (Apple `sample-food-truck`, `../Evidence/foodtruck/`): 88
  state-caused off-screen failures at large text across 7 states, 23 pre-existing.
- **Race timing** (Checkout, 28 states, mock model): 42.2 s wall for 3 parallel candidates
  vs 115.0 s summed one-at-a-time.
- `python3 tools/bench.py` prints time, tokens, calls, rejections and winner for every
  real-API run. Per-run dollar cost comes from the Nexus dashboard (the ledger keeps
  `usd` null: Fireworks does not return it).

## Limits

- simless renders text 2–4% wider than a real iPhone; findings near the limit need a Simulator check.
- Default-size bordered buttons render 34 pt tall on the host stack (50 pt with
  `.controlSize(.large)`), so the small-tap-target rule flags every plain button; the
  baseline rule treats those as pre-existing. Screens meant to pass cleanly use
  `.controlSize(.large)` or an explicit frame.
- Body-text truncation is a warning, not a failure (Apple allows it if the full text is reachable).
- Labels shorter than 4 characters are matched whole (too short for a suffix test).
- Cut-off-text OCR covers Latin-script labels only; Arabic, CJK and other non-Latin labels
  are skipped because Apple Vision OCR misreads them even when fully visible (seen with
  real Nexus-generated states).
- Elements outside the viewport (below the fold) are not OCR-checked: the PNG shows the
  viewport only, and scroll content is reachable by scrolling.
- OCR can misread tiny or stylised text; findings near the limit are worth a look.
- The default-screen guard compares element frames from the accessibility tree, not pixels:
  the same screen re-rendered on a different host state differs by ~3% of pixels, which made
  pixel thresholds unreliable. The pixel diff is still recorded in the run record as information.
- Model-written states are limited to one view expression by a token guard, appended only
  inside the marked `viewguard:nexus-states` block of `SimlessFixtures.swift`, and rendered
  by the network-blocked render host. Candidate fixes run in temporary copies of the repo;
  your screen file changes only with `--apply`, and a candidate that adds file, network or
  process APIs is rejected.

## Credits and disclosure

- Render engine: [simless](https://github.com/abacusai/simless) (Apache-2.0, Abacus.AI), pinned
  to commit `72e3979`.
- Built for the Fireworks Ultra-fast Buildathon. The plan, feasibility spike and product code
  were written with coding agents (Claude Code).

## Bugs and tests

Every bug found while building gets a regression test — see the bug ledger in [TODO.md](TODO.md).
