"""One self-contained HTML report per run, built only from run.json and the run dir PNGs.

Design: an inspection sheet. The failing states are a contact sheet of the real
renders (click any frame to enlarge); the verdict, the race, the agent transcript,
findings, patch and model ledger are quiet, collapsible evidence around it.
No external assets: the page opens offline from disk or GitHub Pages.
"""
import base64
import html
import subprocess
from pathlib import Path

TOKENS = """
:root {
  --paper: #f2f3ef; --surface: #ffffff; --ink: #17222d; --muted: #5d6874;
  --hair: #ccd3d4; --wash: #e9ece8;
  --fail: #b9342c; --pass: #1b6a45; --blue: #1f4e79;
  --display: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
  --body: "Avenir Next", "Segoe UI", system-ui, -apple-system, sans-serif;
  --data: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--paper); color: var(--ink);
  font: 15px/1.55 var(--body); }
main { max-width: 64rem; margin: 0 auto; padding: 0 1.25rem 4rem; }
a { color: var(--blue); }
:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
.topbar { display: flex; justify-content: space-between; align-items: baseline;
  gap: 1rem; padding: 1.1rem 0 .7rem; border-bottom: 1px solid var(--hair); }
.wordmark { font-weight: 700; letter-spacing: .01em; }
.runid { font-family: var(--data); font-size: .82rem; color: var(--muted); }
header.sheet { padding: 1.8rem 0 1.4rem; }
h1 { font-family: var(--display); font-weight: 600; font-size: 2.6rem;
  line-height: 1.08; margin: 0 0 .35rem; letter-spacing: -.01em; }
.verdict { font-size: 1.06rem; margin: 0; max-width: 46rem; }
.verdict strong { font-weight: 700; }
.chip { display: inline-block; padding: .08rem .5rem; border-radius: 3px;
  font-size: .82rem; font-weight: 700; color: #fff; vertical-align: .06em; }
.chip.pass { background: var(--pass); }
.chip.fail { background: var(--fail); }
.chip.hold { background: #5d6874; }
h2 { font-size: .95rem; font-weight: 700; margin: 2.4rem 0 .7rem;
  padding-top: .7rem; border-top: 1px solid var(--hair); }
h2 .count { font-family: var(--data); font-weight: 400; color: var(--muted); margin-left: .45rem; }
p.quiet, .quiet { color: var(--muted); }
.sheet-band { margin: 1.4rem 0 .4rem; }
.sheet-band h3 { font-size: .88rem; font-weight: 600; color: var(--muted); margin: 0 0 .45rem; }
.strip { display: flex; flex-wrap: wrap; gap: .85rem; padding: .2rem .1rem .8rem; }
.shot { flex: 0 0 auto; width: 8.6rem; margin: 0; cursor: zoom-in; }
.shot img { width: 100%; height: auto; display: block; border-radius: 5px;
  border: 1.5px solid var(--hair); background: var(--surface); }
.shot.before img { border-color: var(--fail); }
.shot.after img { border-color: var(--pass); }
.shot figcaption { font-family: var(--data); font-size: .68rem; color: var(--muted);
  padding-top: .3rem; line-height: 1.3; word-break: break-all; }
.pairing { display: grid; grid-template-columns: 1fr; gap: 1rem; }
@media (min-width: 56rem) {
  .pairing.has-after { grid-template-columns: 1fr 1fr; gap: 1.6rem; }
}
table { width: 100%; border-collapse: collapse; font-size: .88rem; background: var(--surface);
  border: 1px solid var(--hair); border-radius: 5px; overflow: hidden; }
th, td { text-align: left; padding: .42rem .6rem; border-bottom: 1px solid var(--wash);
  vertical-align: top; word-break: break-word; }
tr:last-child td { border-bottom: none; }
th { font-weight: 600; color: var(--muted); font-size: .8rem; background: #f7f8f5; }
td.num, .num { font-family: var(--data); font-size: .8rem; white-space: nowrap; }
.race { display: grid; gap: .5rem; }
.lane { display: grid; grid-template-columns: 6.2rem 5.6rem 1fr auto; gap: .7rem;
  align-items: baseline; background: var(--surface); border: 1px solid var(--hair);
  border-left: 3px solid var(--hair); border-radius: 5px; padding: .6rem .8rem; }
.lane.win { border-left-color: var(--pass); }
.lane.lose { border-left-color: var(--fail); }
.lane .strat { font-weight: 700; }
.lane .why { color: var(--muted); font-size: .86rem; }
.lane .secs { font-family: var(--data); font-size: .8rem; color: var(--muted); }
@media (max-width: 40rem) { .lane { grid-template-columns: 1fr auto; } .lane .why { grid-column: 1 / -1; } }
details { background: var(--surface); border: 1px solid var(--hair); border-radius: 5px;
  margin: .45rem 0; }
details summary { cursor: pointer; padding: .55rem .75rem; font-weight: 600;
  list-style: none; display: flex; gap: .5rem; align-items: baseline; }
details summary::-webkit-details-marker { display: none; }
details summary::before { content: "+"; font-family: var(--data); color: var(--muted); width: .8rem; }
details[open] summary::before { content: "–"; }
details summary .count { font-family: var(--data); font-weight: 400; color: var(--muted); font-size: .82rem; }
details table { border: none; border-top: 1px solid var(--wash); border-radius: 0; }
pre.diff { background: var(--surface); border: 1px solid var(--hair); border-radius: 5px;
  padding: .8rem 1rem; overflow-x: auto; font: .78rem/1.55 var(--data); }
pre.diff .add { color: var(--pass); background: #eaf4ee; display: inline-block; min-width: 100%; }
pre.diff .del { color: var(--fail); background: #fbeeec; display: inline-block; min-width: 100%; }
footer { margin-top: 3.2rem; color: var(--muted); font-size: .84rem;
  border-top: 1px solid var(--hair); padding-top: 1rem; max-width: 46rem; }
dialog.lightbox { border: none; border-radius: 10px; padding: .8rem; background: var(--surface);
  box-shadow: 0 18px 60px rgba(23, 34, 45, .3); max-width: min(92vw, 30rem); }
dialog.lightbox::backdrop { background: rgba(23, 34, 45, .55); }
dialog.lightbox img { width: 100%; height: auto; display: block; border-radius: 6px; }
dialog.lightbox .cap { font-family: var(--data); font-size: .78rem; color: var(--muted);
  padding-top: .5rem; text-align: center; }
@media (prefers-reduced-motion: no-preference) {
  dialog.lightbox[open] { animation: rise .18s ease-out; }
  @keyframes rise { from { opacity: 0; transform: translateY(6px) scale(.98); } }
}
"""

RUN_SCRIPT = """
const dlg = document.querySelector('dialog.lightbox');
const dimg = dlg && dlg.querySelector('img');
const dcap = dlg && dlg.querySelector('.cap');
document.querySelectorAll('.shot').forEach(f => {
  f.addEventListener('click', () => {
    const img = f.querySelector('img');
    if (!img || !dlg) return;
    dimg.src = img.src; dimg.alt = img.alt;
    dcap.textContent = f.querySelector('figcaption') ? f.querySelector('figcaption').textContent : '';
    dlg.showModal();
  });
});
if (dlg) dlg.addEventListener('click', () => dlg.close());
document.addEventListener('keydown', e => { if (e.key === 'Escape' && dlg && dlg.open) dlg.close(); });
"""


def _safe_name(sid):
    return sid.replace("/", "_").replace("@", "__").replace("+", "_")


def image_data(path, max_px=1000):
    """A downscaled JPEG data-URI for embedding (sips, macOS). Falls back to the
    full PNG if sips is unavailable. Keeps self-contained pages around 1 MB, not 8."""
    if not path or not Path(path).exists():
        return None
    p = Path(path)
    try:
        cache = p.parent / ".thumbs" / f"{p.stem}-{max_px}.jpg"
        if not cache.exists():
            cache.parent.mkdir(exist_ok=True)
            subprocess.run(["sips", "-Z", str(max_px), "-s", "format", "jpeg",
                            "-s", "formatOptions", "78", str(p), "--out", str(cache)],
                           capture_output=True, timeout=30, check=True)
        if cache.exists():
            return "data:image/jpeg;base64," + base64.b64encode(cache.read_bytes()).decode()
    except (OSError, subprocess.SubprocessError):
        pass
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()


def _img(path):
    return image_data(path)


def _esc(v):
    return html.escape("" if v is None else str(v))


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _contact_sheet(record, run_dir):
    """The hero: the failing states as real renders. After-frames when a fix won."""
    failures = [f for f in record.get("findings", []) if f["severity"] == "failure"] or \
               [f for f in record.get("findings", [])]
    if not failures:
        return ""
    seen, states = set(), []
    for f in failures:
        if f["state"] not in seen:
            seen.add(f["state"])
            states.append(f["state"])
    winner = record.get("winner")
    shown, missing_after = states[:8], False
    before = [(s, _img(run_dir / f"{_safe_name(s)}.png")) for s in shown]
    before = [(s, i) for s, i in before if i]
    if not before:
        return ""
    after = []
    if winner:
        for s in shown:
            i = _img(run_dir / f"candidate-{winner['id']}" / f"{_safe_name(s)}.png")
            if i:
                after.append((s, i))
            else:
                missing_after = True
    extra = len(states) - len(shown)

    def strip(items, cls, label):
        figs = "".join(
            f'<figure class="shot {cls}"><img src="{i}" alt="{_esc(s)} {cls} the fix">'
            f'<figcaption>{_esc(s)}</figcaption></figure>' for s, i in items)
        return f'<div class="sheet-band"><h3>{label}</h3><div class="strip">{figs}</div></div>'

    note = f'<p class="quiet">Showing {len(before)} of {len(states)} failing states' + \
           (f" (click a frame to enlarge). {extra} more in the findings below." if extra > 0 else
            " (click a frame to enlarge).") + "</p>"
    if winner and after:
        body = (f'<div class="pairing has-after">'
                f'{strip(before, "before", "Before: the states that break")}'
                f'{strip(after, "after", "After: the same states with the winning fix")}</div>')
    elif missing_after:
        body = strip(before, "before", "Before: the states that break")
    else:
        body = strip(before, "before", "Before: the states that break")
    return f'<section aria-label="Before and after">{body}{note}</section>'


def _race(record):
    cands = record.get("candidates", [])
    if not cands:
        return ""
    winner_id = (record.get("winner") or {}).get("id")
    lanes = []
    for c in cands:
        passed = c["passed"]
        stopped = not passed and any("race:" in r for r in (c.get("rejected_by") or []))
        cls = "win" if c["id"] == winner_id else ("lose" if not passed and not stopped else "")
        chip = f'<span class="chip pass">passed</span>' if passed else (
            f'<span class="chip hold">stood down</span>' if stopped else
            f'<span class="chip fail">rejected</span>')
        why = _esc("; ".join(c.get("rejected_by") or [])) or \
              f'{_plural(c.get("diff_lines", 0), "changed line")}'
        secs = f'{c["elapsed_s"]} s' if c.get("elapsed_s") is not None else ""
        strat = _esc(c.get("strategy"))
        if c.get("strategy") == "agent" and c.get("turns"):
            strat += f' <span class="quiet num">({len(c["turns"])} turns)</span>'
        lanes.append(f'<div class="lane {cls}"><span class="strat">{strat}</span>'
                     f'<span class="num quiet">{_esc(c.get("id"))}</span>'
                     f'<span class="why">{chip} {why}</span>'
                     f'<span class="secs">{secs}</span></div>')
    return f'<h2>The race<span class="count">{_plural(len(cands), "candidate")}</span></h2>' \
           f'<div class="race">{"".join(lanes)}</div>'


def _agent_transcript(record):
    rows = []
    for c in record.get("candidates", []):
        if c.get("strategy") != "agent" or not c.get("turns"):
            continue
        for t in c["turns"]:
            if t.get("passed"):
                outcome = '<span class="chip pass">passed the guards</span>'
            else:
                outcome = f'{t.get("failures", 0)} visible failures'
            before = t.get("failures_before")
            step = (f'{before} → {t.get("failures")}' if before is not None
                    else str(t.get("failures", "")))
            rows.append(
                f'<tr><td class="num">{t.get("turn")}</td>'
                f'<td>{_esc(t.get("summary") or "")}</td>'
                f'<td class="num">{_esc(step)}</td>'
                f'<td>{"image sent" if t.get("eyes") else ""}</td>'
                f'<td>{outcome}</td></tr>')
    if not rows:
        return ""
    return ('<h2>How the agent worked<span class="count">tool: check_screen</span></h2>'
            '<table><thead><tr><th>turn</th><th>what it proposed</th>'
            '<th>failures</th><th>eyes</th><th>outcome</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>')


def _findings(record):
    findings = record.get("findings", [])
    pre = record.get("pre_existing", [])
    parts = []
    if findings:
        by_rule = {}
        for f in findings:
            by_rule.setdefault(f["rule"], []).append(f)
        for rule, fs in sorted(by_rule.items(), key=lambda kv: -len(kv[1])):
            sev = "failure" if any(f["severity"] == "failure" for f in fs) else "warning"
            rows = "".join(
                f'<tr><td class="num">{_esc(f["state"])}</td><td>{_esc(f["detail"])}</td></tr>' for f in fs)
            parts.append(
                f'<details><summary>{_esc(rule)} <span class="count">{_plural(len(fs), "finding")}'
                f' · {sev}</span></summary><table><thead><tr><th>state</th><th>what was seen</th>'
                f'</tr></thead><tbody>{rows}</tbody></table></details>')
    else:
        parts.append('<p class="quiet">No findings.</p>')
    if pre:
        rows = "".join(f'<tr><td class="num">{_esc(f["state"])}</td><td>{_esc(f["rule"])}</td>'
                       f'<td>{_esc(f["detail"])}</td></tr>' for f in pre)
        parts.append(
            f'<details><summary>Already broken in the default state '
            f'<span class="count">{_plural(len(pre), "finding")} · listed separately</span></summary>'
            f'<table><thead><tr><th>state</th><th>rule</th><th>what was seen</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></details>')
    return f'<h2>Findings<span class="count">{_plural(len(findings), "state-caused finding")}</span></h2>' \
           + "".join(parts)


def _states(record):
    states = record.get("states", [])
    if not states:
        return ""
    held = sum(1 for s in states if s.get("held_out"))
    rows = "".join(
        f'<tr><td class="num">{_esc(s["id"])}</td><td>{_esc(s["source"])}</td>'
        f'<td>{_esc(s.get("why") or "")}</td><td>{"held out" if s.get("held_out") else ""}</td></tr>'
        for s in states)
    return (f'<h2>States</h2><details><summary>{_plural(len(states), "state")} rendered '
            f'<span class="count">{held} held out from the fixer</span></summary>'
            f'<table><thead><tr><th>state</th><th>source</th><th>why</th><th></th></tr></thead>'
            f'<tbody>{rows}</tbody></table></details>')


def _ledger(calls):
    if not calls:
        return ""
    rows = "".join(
        f'<tr><td class="num">{_esc(c.get("step"))}</td><td>{_esc(c.get("served_model"))}</td>'
        f'<td class="num">{_esc(c.get("ms"))}</td><td class="num">{_esc(c.get("tokens_in"))}</td>'
        f'<td class="num">{_esc(c.get("tokens_out"))}</td></tr>' for c in calls)
    tin = sum(c.get("tokens_in") or 0 for c in calls)
    tout = sum(c.get("tokens_out") or 0 for c in calls)
    rows += (f'<tr><td>total</td><td></td><td></td>'
             f'<td class="num">{tin}</td><td class="num">{tout}</td></tr>')
    return (f'<h2>Model ledger<span class="count">{_plural(len(calls), "call")}</span></h2>'
            '<table><thead><tr><th>step</th><th>served model</th><th>ms</th>'
            f'<th>tokens in</th><th>tokens out</th></tr></thead><tbody>{rows}</tbody></table>')


def _diff_html(patch):
    if not patch:
        return ""
    lines = []
    for line in patch.splitlines():
        cls = "add" if line.startswith("+") and not line.startswith("+++") else \
              "del" if line.startswith("-") and not line.startswith("---") else ""
        lines.append(f'<span class="{cls}">{html.escape(line)}</span>\n')
    return f'<h2>Patch</h2><pre class="diff">{"".join(lines)}</pre>'


def write_report(record, run_dir):
    """Writes run_dir/report.html; returns its path."""
    run_dir = Path(run_dir)
    failures = [f for f in record.get("findings", []) if f["severity"] == "failure"]
    fixed = record.get("winner") is not None
    winner = record.get("winner") or {}
    if failures:
        n = _plural(len(failures), "failure")
        if fixed:
            verdict = (f'{n} found, proven fixed by <strong>{_esc(winner.get("strategy"))}</strong>'
                       f' in {_esc(winner.get("elapsed_s"))} s. Every state re-rendered, '
                       f'including the held-out ones the fixer never saw.')
            chip = '<span class="chip pass">fixed</span>'
        else:
            verdict = (f'{n} found. No candidate passed the guards, so nothing was accepted. '
                       f'Every rejection reason is recorded below.')
            chip = '<span class="chip fail">not fixed</span>'
    else:
        verdict = "No failures found. The screen held up across every rendered state."
        chip = '<span class="chip pass">clean</span>'
    screen = _esc(record.get("screen"))
    body = f"""
<div class="topbar"><span class="wordmark">viewguard</span>
<span class="runid">run {_esc(record.get('run_id'))}</span></div>
<header class="sheet">
  <h1>{screen}</h1>
  <p class="verdict">{chip} {verdict}</p>
</header>
{_contact_sheet(record, run_dir)}
{_race(record)}
{_agent_transcript(record)}
{_findings(record)}
{_diff_html(record.get("patch"))}
{_states(record)}
{_ledger(record.get("calls", []))}
<footer>Rendered headlessly with simless; rules checked deterministically, OCR by Apple Vision.
No model judged any screen: AI proposed, rendering decided.</footer>
<dialog class="lightbox"><img alt=""><div class="cap"></div></dialog>"""
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>viewguard · {screen} · {_esc(record.get('run_id'))}</title>
<style>{TOKENS}</style></head>
<body><main>{body}</main><script>{RUN_SCRIPT}</script></body></html>"""
    out = run_dir / "report.html"
    out.write_text(page)
    return out
