# Demo video — simple shot list (about 2:00, one human voice)

Rules: a human speaker must explain the project (AI voiceover = ineligible; any
language is fine). Show it running with a real input and a specific Nexus use. Say this
line once: **"My favorite feature about Fireworks Nexus is…"**

Record in short clips and join them later — you do not have to talk over the whole
live run. Each shot below is one clip; speak only during the parts marked **Say**.

## Before you hit record

Open these tabs, in this order:

1. `https://varalikaag.github.io/viewguard/runs/20261218-204418-live.html` — the
   recorded live view (red-boxed screenshots, code hunks, agent turns).
2. `https://varalikaag.github.io/viewguard/runs/20261218-191014.html` — the run where
   the agent won and all three one-shots were rejected.
3. `https://varalikaag.github.io/viewguard/runs/20261218-122259.html` — the rejected
   one-shot baseline.

One terminal in `ViewGuard/demo/CheckoutDemo` with the env loaded:

```sh
set -a && source ../../.env && set +a
PYTHONPATH=../..
```

## Shots

### 1. The problem (0:00–0:20)
Show the first failure card in tab 1 — the German button reads `Jetzt…` at large text.

**Say:** "This screen passed review. In Germany, at large text, this button's label is
cut off. One in three users runs larger text, and nobody checks all the states by hand."

### 2. Run it (0:20–0:50)
In the terminal, start it and let it scroll on screen:

```sh
python3 -m viewguard.cli fix Checkout --live
```

**Say:** "ViewGuard renders the screen in hostile states, finds what breaks with fixed
rules, has Fireworks Nexus race fixes, and only accepts one when the re-render proves
it. No Simulator, no model judging."

*Tip: while it runs, switch to the live tab it prints and let the page refresh on its
own. Keep the camera on it for a few seconds without talking.*

### 3. What Nexus does (0:50–1:25)
Stay on the live tab (or tab 1). Point at the agent turns: 62 → 10 → 3 failures.

**Say the required line here:** "My favorite feature about Fireworks Nexus is that one
`model="auto"` call turns a screen's source into the hostile states a real user will
hit — and the agent can see its own renders while the rules stay the judge."

### 4. Proof (1:25–1:50)
Tab 2: all three one-shots rejected, the agent's 89-line wrapping layout accepted.
Tab 3: the one-shot baseline rejected because the default layout moved 282 pt.

**Say:** "Asking the model is not a fix. The guard proved the winner on all 70 states,
including 18 the fixer never saw. It changes your file only with `--apply`."

### 5. Close (1:50–2:00)
Back to the repo page.

**Say:** "AI proposes, rendering decides. ViewGuard — headless crash tests for SwiftUI."

## Editing notes

- If the live run is still going when you reach shot 4, end that clip and use the
  recorded live tab for the rest; label it as a recorded run.
- The full `fix` run takes 2–5 minutes. Cut out the wait.
- Do not read word-for-word; the lines above are prompts.
