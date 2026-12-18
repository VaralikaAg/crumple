"""One self-contained HTML report per run, built only from run.json and the run dir PNGs.

Design: a lab evidence sheet. The before/after phone screenshots are the one bold
element; findings, the race and the model ledger are quiet tables. Verdict colours
carry meaning (red fail / green pass); a single hazard-yellow rule marks the run.
"""
import base64
import html
from pathlib import Path

RUN_SCRIPT = """
document.querySelectorAll('.pair').forEach(p => {
  const b = p.querySelector('img.before'), a = p.querySelector('img.after');
  const t = p.querySelector('.swap');
  if (b && a && t) {
    let on = false;
    t.addEventListener('click', () => { on = !on; b.classList.toggle('hidden', on); a.classList.toggle('hidden', !on); t.textContent = on ? 'show before' : 'show after'; });
    a.classList.add('hidden');
  }
});
"""


def _img(path):
    if path and Path(path).exists():
        return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()
    return None


def _states_table(states):
    rows = "".join(
        f"<tr><td>{html.escape(s['id'])}</td><td>{s['source']}</td>"
        f"<td>{html.escape(s['why'] or '')}</td><td>{'held out' if s['held_out'] else ''}</td></tr>"
        for s in states)
    return (f"<table><thead><tr><th>state</th><th>source</th><th>why</th><th>held out</th></tr>"
            f"</thead><tbody>{rows}</tbody></table>")


def _findings_table(findings, pre_existing):
    def rows(fs):
        return "".join(
            f"<tr><td class=\"{f['severity']}\">{f['severity']}</td><td>{html.escape(f['rule'])}</td>"
            f"<td>{html.escape(f['state'])}</td><td>{html.escape(f['detail'])}</td></tr>" for f in fs)
    if not findings and not pre_existing:
        return "<p class=\"quiet\">No findings.</p>"
    return (f"<table><thead><tr><th></th><th>rule</th><th>state</th><th>what was seen</th></tr></thead>"
            f"<tbody>{rows(findings)}{rows(pre_existing)}</tbody></table>")


def _race_table(candidates, winner_id):
    rows = []
    for c in candidates:
        verdict = "pass" if c["passed"] else "reject"
        why = html.escape("; ".join(c["rejected_by"] or [])) or f"{c['diff_lines']} changed lines"
        secs = f"<td>{c['elapsed_s']} s</td>" if c.get("elapsed_s") is not None else "<td></td>"
        rows.append(f"<tr class=\"{verdict}\"><td>{c['id']}</td><td>{c['strategy']}</td>"
                    f"<td class=\"{verdict}\">{verdict}</td><td>{why}</td>{secs}</tr>")
    if not rows:
        return ""
    return (f"<h2>The race</h2><table><thead><tr><th>candidate</th><th>strategy</th>"
            f"<th>verdict</th><th>why</th><th>time</th></tr></thead><tbody>{''.join(rows)}</tbody></table>")


def _ledger(calls):
    if not calls:
        return ""
    rows = "".join(
        f"<tr><td>{html.escape(str(c.get('step')))}</td><td>{html.escape(str(c.get('served_model')))}</td>"
        f"<td>{c.get('ms')}</td><td>{c.get('tokens_in')}</td><td>{c.get('tokens_out')}</td></tr>"
        for c in calls)
    return (f"<h2>Model ledger</h2><table><thead><tr><th>step</th><th>served model</th>"
            f"<th>ms</th><th>tokens in</th><th>tokens out</th></tr></thead><tbody>{rows}</tbody></table>")


def _diff_html(patch):
    if not patch:
        return ""
    lines = []
    for line in patch.splitlines():
        cls = "add" if line.startswith("+") and not line.startswith("+++") else \
              "del" if line.startswith("-") and not line.startswith("---") else ""
        lines.append(f"<span class=\"{cls}\">{html.escape(line)}</span>")
    return f"<h2>Patch</h2><pre class=\"diff\">{''.join(l + chr(10) for l in lines)}</pre>"


def _before_after(record, run_dir):
    """The failing state that best tells the story, before and after the winning fix."""
    fails = [f for f in record.get("findings", []) if f["severity"] == "failure"] or \
            [f for f in record.get("findings", [])]
    winner = record.get("winner")
    if not fails or not winner:
        return ""
    state = fails[0]["state"]
    name = state.replace("/", "_").replace("@", "__").replace("+", "_") + ".png"
    before = _img(run_dir / name)
    after = _img(run_dir / f"candidate-{winner['id']}" / name)
    if not before or not after:
        return ""
    caption = html.escape(state)
    return f"""
<h2>Before and after</h2>
<p class="quiet">State {caption}. <button class="swap" type="button">show after</button></p>
<div class="pair">
  <figure class="phone fail"><figcaption>before</figcaption><img class="before" src="{before}" alt="screen before the fix"></figure>
  <figure class="phone pass"><figcaption>after</figcaption><img class="after" src="{after}" alt="screen after the fix"></figure>
</div>"""


def write_report(record, run_dir):
    """Writes run_dir/report.html; returns its path."""
    run_dir = Path(run_dir)
    failures = [f for f in record.get("findings", []) if f["severity"] == "failure"]
    fixed = record.get("winner") is not None
    if failures:
        stamp, stamp_cls = ("fixed" if fixed else "failing", "pass" if fixed else "fail")
        headline = f"{len(failures)} failure{'s' if len(failures) != 1 else ''} found" + \
                   (", proven fixed" if fixed else ", not fixed")
    else:
        stamp, stamp_cls, headline = "clean", "pass", "no failures found"
    body = f"""
<header>
  <p class="run">crumple · run {html.escape(str(record.get('run_id')))}</p>
  <h1>{html.escape(str(record.get('screen')))}</h1>
  <p class="headline">{html.escape(headline)}</p>
  <p class="stamp {stamp_cls}">{stamp}</p>
</header>
{_before_after(record, run_dir)}
<h2>Findings</h2>
{_findings_table(record.get("findings", []), record.get("pre_existing", []))}
{_race_table(record.get("candidates", []), (record.get("winner") or {}).get("id"))}
{_diff_html(record.get("patch"))}
<h2>States</h2>
{_states_table(record.get("states", []))}
{_ledger(record.get("calls", []))}
<footer>Rendered headlessly with simless; rules checked deterministically, OCR by Apple Vision.
No model judged any screen: AI proposed, rendering decided.</footer>"""
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>crumple · {html.escape(str(record.get('screen')))} · {html.escape(str(record.get('run_id')))}</title>
<style>
:root {{
  --ink: #1e2a3a; --paper: #fbfcfd; --sheet: #eef1f5; --rule: #b9c2cd;
  --fail: #c4372e; --pass: #2e7d4f; --hazard: #e5b400; --quiet: #5c6b7d;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--sheet); color: var(--ink);
  font: 15px/1.55 -apple-system, "Helvetica Neue", "Segoe UI", sans-serif; }}
main {{ max-width: 46rem; margin: 0 auto; padding: 2rem 1.25rem 4rem; }}
header {{ border-bottom: 6px solid var(--hazard); padding-bottom: 1.1rem; margin-bottom: 2rem; }}
h1 {{ margin: 0.1rem 0 0.2rem; font-size: 2.6rem; font-weight: 700; letter-spacing: -0.02em; }}
h2 {{ font-size: 1.05rem; margin: 2.2rem 0 0.6rem; font-weight: 700; }}
p {{ margin: 0.4rem 0; }}
.run {{ color: var(--quiet); font-size: 0.85rem; margin: 0; }}
.headline {{ font-size: 1.05rem; }}
.stamp {{ display: inline-block; margin-top: 0.6rem; padding: 0.15rem 0.7rem; font-weight: 700;
  font-size: 0.95rem; letter-spacing: 0.06em; border: 2px solid; }}
.stamp.fail {{ color: var(--fail); border-color: var(--fail); }}
.stamp.pass {{ color: var(--pass); border-color: var(--pass); }}
table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
th, td {{ text-align: left; padding: 0.35rem 0.5rem; border-bottom: 1px solid var(--rule);
  vertical-align: top; word-break: break-word; }}
th {{ font-weight: 700; color: var(--quiet); }}
td.fail, tr.fail td:nth-child(3) {{ color: var(--fail); }}
td.pass, tr.pass td:nth-child(3) {{ color: var(--pass); }}
.quiet {{ color: var(--quiet); }}
.pair {{ display: flex; gap: 1.5rem; flex-wrap: wrap; }}
figure {{ margin: 0; max-width: 15rem; }}
figure img {{ width: 100%; height: auto; display: block; background: var(--paper); }}
figcaption {{ text-align: center; padding: 0.4rem 0; font-size: 0.85rem; font-weight: 700; }}
figure.fail {{ border: 3px solid var(--fail); }}
figure.pass {{ border: 3px solid var(--pass); }}
.hidden {{ display: none; }}
button {{ font: inherit; background: none; border: none; color: var(--ink);
  text-decoration: underline; cursor: pointer; padding: 0; }}
pre.diff {{ background: var(--paper); border: 1px solid var(--rule); padding: 0.8rem 1rem;
  overflow-x: auto; font: 0.8rem/1.5 ui-monospace, "SF Mono", Menlo, monospace; }}
pre.diff .add {{ color: var(--pass); }}
pre.diff .del {{ color: var(--fail); }}
footer {{ margin-top: 3rem; color: var(--quiet); font-size: 0.85rem;
  border-top: 1px solid var(--rule); padding-top: 1rem; }}
@media (prefers-reduced-motion: no-preference) {{ .swap:focus {{ outline: 2px solid var(--hazard); }} }}
</style></head>
<body><main>{body}</main><script>{RUN_SCRIPT}</script></body></html>"""
    out = run_dir / "report.html"
    out.write_text(page)
    return out
