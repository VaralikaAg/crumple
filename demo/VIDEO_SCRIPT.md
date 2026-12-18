# Demo video — shot list (about 90 seconds, one human voice)

Required line, say it once: **"My favorite feature about Fireworks Nexus is…"**

1. **The bug (15 s).** Open `report.html` from a Checkout fix run. Point at the before
   screenshot: the German order button reads `Jetzt…` at accessibility text size.
   "It looks fine in the Simulator. It breaks for a real user."

2. **Detect (15 s).** Terminal: `crumple check Checkout`. Show the findings list and that
   the fixed grid found German and large-text breakage with no model involved.

3. **Nexus breaks it harder (20 s).** Show the Nexus states in the report: the model read
   `CheckoutView.swift`, invented long-name and long-CTA states, and one that did not
   compile was dropped. Say that a third of the breaking states are held out and never
   shown to the fixer. Say the required line here: "My favorite feature about Fireworks
   Nexus is that one `model="auto"` call turns a screen's source into the hostile inputs a
   real user will hit — and the ledger shows exactly which model served each call."

4. **The race (25 s).** Show the race table in the report: three strategies ran at the
   same time; `reflow` cheated with `minimumScaleFactor` and was rejected; `wrap` still
   failed; `scroll` passed every state including the held-out ones. Show the patch diff
   and the after screenshot (toggle "show after").

5. **The numbers (15 s).** Run `python3 tools/bench.py` and point at the columns:
   Crumple — 4 Nexus calls, token totals, 68 s race, 70 states verified including 18
   held-out, rejected candidates by reason; the one-shot "make it robust" baseline —
   1 call, its token count, and whether it passed the same guards; the manual Xcode
   loop — 12–22 s per state by hand (cold boot 11 s, build 9 s, relaunch + screenshot
   12 s) for every state someone thinks to try.

6. **The proof (15 s).** Say: no model judged the screen — OCR and the accessibility tree
   did, and the fix was accepted only after re-rendering every state. Your file changes
   only with `--apply`.

7. **Real device check (20 s).** Open the app in an iOS Simulator, switch to the German
   state and set text size to the largest accessibility size
   (`xcrun simctl ui booted content_size accessibility-extra-extra-extra-large`).
   Show the same truncated CTA Crumple flagged. Say: "the headless render and the real
   device agree — what the agent saw is what a user sees." Comparison shots:
   `../Evidence/simulator/`.

Keep the screen recording on the report and the terminal; no slides needed.
