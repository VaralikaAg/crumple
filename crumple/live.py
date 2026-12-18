"""Live view: the run talks to the user in screenshots.

Each event rewrites live.html in the run dir — one self-contained page with a
meta-refresh tag, so a browser pointed at the file shows the run as it happens.
No server, no dependencies; the final frame stays on disk next to the report.
"""
import base64
import html
from pathlib import Path

from . import pixels

_CSS = """
body { font: 14px/1.45 -apple-system, Helvetica, sans-serif; margin: 1rem auto; max-width: 52rem; padding: 0 .5rem; color: #1a1a1a; background: #fafafa; }
h1 { font-size: 1.1rem; margin: .4rem 0; }
.status { color: #555; margin-bottom: 1rem; }
.card { border: 1px solid #ddd; border-radius: .5rem; background: #fff; padding: .6rem .9rem; margin: .7rem 0; }
.tag { display: inline-block; padding: .05rem .45rem; border-radius: .35rem; font-size: .8rem; color: #fff; background: #666; margin-right: .4rem; }
.pass { background: #1a7f37; } .reject { background: #b35900; } .turn { background: #0969da; }
pre { background: #f4f4f4; padding: .5rem; border-radius: .35rem; overflow-x: auto; font-size: .78rem; }
del { color: #b35900; } ins { color: #1a7f37; text-decoration: none; }
.shot { position: relative; display: inline-block; max-width: 230px; margin: .3rem .6rem .3rem 0; vertical-align: top; }
.shot img { width: 100%; display: block; border: 1px solid #ccc; border-radius: .3rem; }
.shot .cap { font-size: .75rem; color: #555; }
.box { position: absolute; border: 2px solid #e00000; border-radius: 2px; }
.boxes { color: #b30000; font-size: .78rem; }
"""


def _img(path):
    try:
        return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()
    except (OSError, ValueError):
        return None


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
            + (f'<div class="boxes">{ "<br>".join(notes) }</div>' if notes else "") + "</div>")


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
    return "<pre>" + "\n".join(out) + "</pre>" if out else ""


def _round_card(d):
    return (f'<div class="card"><span class="tag">round {d.get("round")}</span>'
            f'racing {html.escape(", ".join(d.get("strategies", [])))}</div>')


def _candidate_card(d):
    cand, pngs = d["cand"], d.get("pngs") or {}
    cls = "pass" if cand.get("passed") else "reject"
    why = "; ".join(cand.get("rejected_by") or []) or f"{cand.get('diff_lines')} changed lines"
    shots = _shot(pngs.get("after"), f"{cand.get('id')} default") if cand.get("passed") else ""
    return (f'<div class="card"><span class="tag {cls}">{cand.get("id")} {html.escape(str(cand.get("strategy")))}</span>'
            f'{html.escape(why[:300])}<span style="color:#777"> · {cand.get("elapsed_s")}s</span>{shots}</div>')


def _turn_card(d):
    shots = _shot(d.get("png"), f"turn {d.get('turn')}: worst failing state", d.get("boxes") or ())
    n_fail = f"{d.get('failures_before')} → <b>{d.get('failures_after')}</b> failures"
    return (f'<div class="card"><span class="tag turn">agent turn {d.get("turn")}</span>'
            f'{html.escape(str(d.get("summary") or ""))[:200]} · {n_fail}'
            + (" · 👁 image sent" if d.get("eyes") else "")
            + f'<div style="color:#777;font-size:.8rem">{d.get("file","")}</div>'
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
        body = "".join(reversed(self.cards))  # newest on top: auto-refresh lands there
        self.path.write_text(
            "<!DOCTYPE html><html><head><meta charset=utf-8>"
            '<meta http-equiv="refresh" content="2">'
            f"<title>crumple live</title><style>{_CSS}</style></head>"
            f'<body><h1>crumple</h1><div class="status">{html.escape(self.status)}</div>'
            f"{body}</body></html>", encoding="utf-8")
