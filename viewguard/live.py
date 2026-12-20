"""Live view: the run talks to the user in screenshots.

Each event rewrites live.html in the run dir — one self-contained page with a
meta-refresh tag, so a browser pointed at the file shows the run as it happens.
No server, no dependencies; the final frame stays on disk next to the report.
"""
import html
from pathlib import Path

from . import pixels
from .report import TOKENS, image_data

_CSS = TOKENS + """
.topbar .status { color: var(--muted); font-size: .88rem; }
.card { background: var(--surface); border: 1px solid var(--hair); border-radius: 6px;
  padding: .75rem .95rem; margin: .65rem 0; }
.card.turn { border-left: 3px solid var(--blue); }
.card.win { border-left: 3px solid var(--pass); }
.card.lose { border-left: 3px solid var(--fail); }
.card .head { display: flex; gap: .6rem; align-items: baseline; flex-wrap: wrap; }
.card .summary { color: var(--muted); font-size: .88rem; }
.card .step { font-family: var(--data); font-size: .82rem; }
.roundline { display: flex; align-items: center; gap: .7rem; color: var(--muted);
  font-size: .82rem; margin: 1.1rem 0 .2rem; }
.roundline::before, .roundline::after { content: ""; height: 1px; background: var(--hair); flex: 1; }
pre.hunks { background: #f7f8f5; border: 1px solid var(--wash); border-radius: 4px;
  padding: .5rem .65rem; overflow-x: auto; font: .76rem/1.5 var(--data); margin: .55rem 0; }
pre.hunks ins { color: var(--pass); background: #eaf4ee; text-decoration: none; display: inline-block; min-width: 100%; }
pre.hunks del { color: var(--fail); background: #fbeeec; display: inline-block; min-width: 100%; }
.shot { position: relative; display: inline-block; width: 11rem; margin: .4rem .8rem .3rem 0;
  vertical-align: top; }
.shot img { width: 100%; display: block; border: 1.5px solid var(--hair); border-radius: 6px;
  background: var(--surface); }
.shot .cap { font-family: var(--data); font-size: .7rem; color: var(--muted); padding-top: .3rem; }
.box { position: absolute; border: 2px solid #d11f1f; border-radius: 2px;
  box-shadow: 0 0 0 2px rgba(209, 31, 31, .18); }
.boxes { color: var(--fail); font-size: .76rem; max-width: 34rem; }
.empty { color: var(--muted); padding: 1rem 0; }
"""


def _img(path):
    return image_data(path)


def _shot(png, caption="", boxes=()):
    """One screenshot card, optional red boxes (frames in points) over the render."""
    data = _img(png)
    if not data:
        return ""
    try:
        px_w, px_h = pixels.decode(png)[:2]
    except (ValueError, OSError):
        return f'<div class="shot"><img src="{data}" alt="render"><div class="cap">{html.escape(caption)}</div></div>'
    w_pt, h_pt = px_w / 2, px_h / 2  # simless renders 2x retina
    marks, notes = [], []
    for x, y, w, h, note in boxes:
        marks.append(f'<div class="box" style="left:{x / w_pt:.1%};top:{y / h_pt:.1%};'
                     f'width:{w / w_pt:.1%};height:{h / h_pt:.1%}"></div>')
        notes.append(html.escape(note))
    return (f'<div class="shot"><img src="{data}" alt="render">{"".join(marks)}'
            f'<div class="cap">{html.escape(caption)}</div>'
            + (f'<div class="boxes">{"<br>".join(notes)}</div>' if notes else "") + "</div>")


def _hunks_html(lines):
    out = []
    for ln in lines:
        e = html.escape(ln)
        if ln.startswith("+"):
            out.append(f"<ins>{e}</ins>")
        elif ln.startswith("-"):
            out.append(f"<del>{e}</del>")
        else:
            out.append(e)
    return "<pre class=\"hunks\">" + "\n".join(out) + "</pre>" if out else ""


def _round_card(d):
    return (f'<div class="roundline">round {d.get("round")} racing '
            f'{html.escape(", ".join(d.get("strategies", [])))}</div>')


def _candidate_card(d):
    cand, pngs = d["cand"], d.get("pngs") or {}
    passed = cand.get("passed")
    cls = "win" if passed else "lose"
    chip = '<span class="chip pass">passed</span>' if passed else '<span class="chip fail">rejected</span>'
    why = "; ".join(cand.get("rejected_by") or []) or f"{cand.get('diff_lines')} changed lines"
    shots = _shot(pngs.get("after"), f"{cand.get('id')} default after the fix") if passed else ""
    return (f'<div class="card {cls}"><div class="head">'
            f'<span class="strat"><strong>{html.escape(str(cand.get("strategy")))}</strong></span>'
            f'<span class="num quiet">{html.escape(str(cand.get("id")))}</span>{chip}'
            f'<span class="secs num quiet">{cand.get("elapsed_s")} s</span></div>'
            f'<div class="summary">{html.escape(why[:300])}</div>{shots}</div>')


def _turn_card(d):
    shots = _shot(d.get("png"), f"turn {d.get('turn')}: worst failing state", d.get("boxes") or ())
    n_fail = f"{d.get('failures_before')} → <b>{d.get('failures_after')}</b> failures"
    return (f'<div class="card turn"><div class="head">'
            f'<strong>agent turn {d.get("turn")}</strong>'
            f'<span class="step">{n_fail}</span>'
            + ('<span class="chip hold">image sent</span>' if d.get("eyes") else "")
            + f'<span class="num quiet">{html.escape(str(d.get("file", "")))}</span></div>'
            f'<div class="summary">{html.escape(str(d.get("summary") or ""))[:220]}</div>'
            + _hunks_html(d.get("hunks") or []) + shots + "</div>")


class LiveView:
    """Collects events from the fix loop and rewrites live.html on each one."""

    def __init__(self, run_dir):
        self.run_dir = Path(run_dir)
        self.path = self.run_dir / "live.html"
        self.cards = []
        self.status = "starting"

    def event(self, kind, **data):
        if kind == "status":
            self.status = data.get("text", "")
        elif kind == "round":
            self.cards.append(_round_card(data))
        elif kind == "candidate":
            self.cards.append(_candidate_card(data))
        elif kind == "agent_turn":
            self.cards.append(_turn_card(data))
        elif kind == "done":
            self.status = data.get("text", "")
        self.write()

    def write(self):
        body = "".join(reversed(self.cards)) or '<div class="empty">Waiting for the first event…</div>'
        self.path.write_text(
            "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="refresh" content="2">'
            f"<title>viewguard live</title><style>{_CSS}</style></head><body><main>"
            f'<div class="topbar"><span class="wordmark">viewguard</span>'
            f'<span class="status">{html.escape(self.status)}</span></div>'
            f"{body}</main></body></html>", encoding="utf-8")
