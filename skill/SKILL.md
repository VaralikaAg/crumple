---
name: viewguard
description: Check a SwiftUI screen for real-world layout bugs (long text, large Dynamic Type, small phones, dark mode, German) without a Simulator, and prove a fix by re-rendering every state including held-out ones. Use when asked to check, test, harden, or fix a SwiftUI screen's layout, truncation, tap targets or accessibility.
---

# ViewGuard

ViewGuard renders a SwiftUI screen headlessly through [simless](https://github.com/abacusai/simless),
applies fixed rules (no model judges a screen), asks Fireworks Nexus for hostile states, and can
race three fixes and accept only one that passes every state and every guard.

## Before you run it

- The app must be set up for simless: `.simless.json` at the repo root and a fixture named
  `<Screen>` in `SimlessFixtures.swift` (plus optional `<Screen>.<variant>` fixtures).
- `simless` on PATH. For Nexus states and `fix`: `FIREWORKS_API_KEY` set.
- Run from anywhere inside the app repo. `--repo <path>` picks another repo.

## Commands

```sh
viewguard check Checkout              # fixed grid + Nexus states; exit 0 clean, 1 failures, 2 could not run
viewguard check Checkout --states grid   # no model calls, grid only
viewguard fix Checkout                # race 3 fixes, prove the winner; writes a patch, does NOT edit your file
viewguard fix Checkout --apply        # also write the winning patch to your file
```

Each run writes `.viewguard/runs/<id>/run.json`, the state PNGs, and a self-contained `report.html`.
Read the report's text summary instead of screenshots to save tokens:

```sh
python3 -c "import json; d=json.load(open('.viewguard/runs/<id>/run.json')); print(d['findings'])"
```

## How to read the result

- `findings` in `run.json` are failures/warnings caused by a state; `pre_existing` are already
  present in the default state.
- `held_out: true` states were never shown to the fixer; they are the final proof.
- `candidates`: each has `passed` and `rejected_by` (still failing, labels removed, text
  shrinking, default screen changed). `winner` is the smallest passing diff.
- `calls`: the model ledger (served model, ms, tokens) for every Nexus call.
- Exit 1 on `fix` means "not fixed" — report that honestly, do not claim a fix.

## Limits

- simless renders text 2–4% wider than a real iPhone; findings near the limit need a Simulator check.
- Elements below the fold are not OCR-checked (scroll content is reachable).
- Cut-off-text OCR covers Latin-script labels only; non-Latin labels (Arabic, CJK) are skipped.
- Default-size buttons render 34 pt tall on the host stack (50 pt with `.controlSize(.large)`),
  so `small_tap_target` fires on plain buttons; ones present in the default state are
  reported under `pre_existing`, not as state-caused findings.
- Model-written states are token-guarded view expressions written only inside the marked
  `viewguard:nexus-states` block of `SimlessFixtures.swift` and rendered by the
  network-blocked simless host. Candidate fixes run in a temporary copy of the repo; your
  screen file changes only with `--apply`, and a candidate that adds file, network or
  process APIs is rejected.
