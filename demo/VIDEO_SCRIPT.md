# Demo video — shot list (about 2:30, one human voice)

Rules: a human speaker must explain the project (AI voiceover = ineligible; any
language is fine). Show the project running on screen with a real input and a specific
Nexus use. Say this line once: **"My favorite feature about Fireworks Nexus is…"**

## Before you hit record

- Open two browser tabs:
  1. `https://varalikaag.github.io/viewguard/runs/20261218-204418-live.html` — the
     recorded live view (screenshot cards, red boxes, code hunks, agent turns).
  2. `https://varalikaag.github.io/viewguard/runs/20261218-191014.html` — the run where
     the agent won (all three one-shots rejected).
- One terminal in `ViewGuard/demo/CheckoutDemo`, with the env loaded
  (`set -a && source ../../.env && set +a`, `PYTHONPATH=../..`).
- Optional third window: `../Evidence/simulator/` screenshots (headless vs device).

## Shots

1. **0:00–0:20 — The wound.** Show the before screenshot (live view turn card or
   report). The German order button reads `Jetzt…` at large text.
   Say: "This screen passed review. In Germany, this button can put the order at risk —
   the label is cut off. One in three users runs larger text; nobody checks all the
   states by hand."
2. **0:20–0:40 — The loop.** Terminal: `python3 -m viewguard.cli fix Checkout --live`
   (show it starting; the check phase renders 70 states, then the race).
   Say: "ViewGuard finds the states that break a screen, races fixes, and accepts one
   only when the re-rendered screen proves it — no Simulator, no model judging."
3. **0:40–1:15 — Watch it work.** Cut to the live tab refreshing:
   - the red-boxed failure card on the real render (want vs saw),
   - the code card: only the changed hunks, live,
   - agent turns: 62 → 10 → 3 failures, "👁 image sent".
   Say the required line here: **"My favorite feature about Fireworks Nexus is that one
   `model="auto"` call turns a screen's source into the hostile states a real user will
   hit — and the agent can see its own renders while the rules stay the judge."**
4. **1:15–1:50 — Proof, not vibes.** Back to the terminal / report: `scroll` passed on
   all 70 states including 18 held out; the agent stopped itself the moment a sibling
   passed (`race: another candidate already passed` — a quarter of the tokens). Then
   open the 191014 report: all three one-shots rejected, the agent's 89-line wrapping
   `Layout` accepted, proven on 16 held-out states.
   Say: "When every one-shot prompt failed the guard, the agent that could see its own
   renders found a fix none of them had thought of."
5. **1:50–2:10 — Why it's real.** Show the one-shot baseline rejected (layout moved
   282 pt) and Apple's `sample-food-truck` report (88 failures in code we didn't
   write). Show the ledger: which model served every call.
6. **2:10–2:30 — You on camera.** Headless vs Simulator comparison: same truncation.
   Say: "AI proposes; rendering decides. The fix changes your file only with `--apply`."
   Close on the repo + docs URL.

## Editing notes

- The full `fix` run takes 2–5 minutes; record the whole thing, cut to the moments
  above. Keep the live tab visible during the agent turns — that is the money shot.
- Do not read a script on camera word-for-word; these are prompts, not a teleprompter.
- Label any pre-recorded page on screen as a recorded run.
