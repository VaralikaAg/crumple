"""Fixed, deterministic rules on a simless render tree + OCR of the PNG.

No model judges a screen here: same render in, same findings out.
"""
import re

# Roles whose label is body copy: truncation is a warning, not a failure.
BODY_ROLES = {"text", "staticText"}
# Roles worth OCR-checking for a cut-off label. Switches and fields are sized by the system.
OCR_ROLES = {"button", "link", "header", "heading", "adjustable", "text", "staticText"}

# Apple Vision OCR reads Latin script reliably; Arabic and CJK labels came back
# garbled or empty on fully visible text (real Nexus states hit this), so they are
# skipped rather than reported as cut off. shortcut: non-Latin cut-off detection;
# add a per-script reader if a non-Latin locale matters.
_LATIN = re.compile(r"^[\x00-\u024F\u1E00-\u1EFF\s]+$")


def norm(s):
    return "".join(ch.lower() for ch in s if ch.isalnum())


def label_visible(want, saw):
    """True when OCR saw the end of the label. Punctuation and case are ignored."""
    w, s = norm(want), norm(saw)
    if not w:
        return True
    # shortcut: labels under 4 characters are too short for a suffix test; require the whole label.
    if len(w) < 4:
        return w in s
    return s.endswith(w[-4:])


def ocr_targets(nodes, width=None, height=None):
    """Nodes to OCR, as (index, label, frame).

    Elements not fully inside the viewport are skipped: the PNG shows the
    viewport only, so OCR there reads the wrong thing (scroll content, or a
    partially clipped label whose truncation can't be judged). They stay
    reachable by scrolling — that is the "scroll" fix strategy, not a failure.
    """
    out = []
    for i, n in enumerate(nodes):
        label = (n.get("label") or "").strip()
        if not label or n.get("role") not in OCR_ROLES:
            continue
        if len(norm(label)) < 2:
            continue
        if not _LATIN.match(label):
            continue
        f = n.get("frame") or [0, 0, 0, 0]
        if len(f) != 4 or f[2] <= 0 or f[3] <= 0:
            continue
        if width is not None and height is not None:
            if f[0] < 0 or f[1] < 0 or f[0] + f[2] > width + 0.5 or f[1] + f[3] > height + 0.5:
                continue
        out.append((i, label, f))
    return out


def cut_off_findings(nodes, ocr_results, targets):
    """One finding per label whose end OCR could not read."""
    out = []
    for (i, label, _), r in zip(targets, ocr_results):
        if label_visible(label, r["saw"]):
            continue
        role = nodes[i].get("role", "element")
        out.append({
            "rule": "cut_off_text",
            "severity": "warning" if role in BODY_ROLES else "failure",
            "subject": label,
            "want": label,
            "saw": r["saw"],
            "detail": f"{role} \"{label}\" is cut off (OCR saw \"{r['saw']}\")",
        })
    return out


_ISSUE_PATTERNS = [
    (re.compile(r'^controls overlap: "(.+?)" and "(.+?)"$'), "overlap"),
    (re.compile(r"^(.+?) is cut off at the (left|right) edge "), "off_screen"),
    (re.compile(r"^(.+?) tap target .+ smaller than "), "small_tap_target"),
    (re.compile(r"^(.+?) without accessibility label(?: or placeholder)?(?: #\S+)? @"), "no_label"),
]


def tree_findings(issues):
    """Structured findings from simless's deterministic issue strings."""
    out = []
    for raw in issues:
        for pat, rule in _ISSUE_PATTERNS:
            m = pat.match(raw)
            if not m:
                continue
            if rule == "overlap":
                subject = f"{m.group(1)} / {m.group(2)}"
            else:
                # simless prefixes the role in some strings ("button \"Pay now\" is cut off…");
                # the subject is the label alone so the baseline key is stable across rules.
                subject = re.sub(r'^\w+\s+"', "", m.group(1)).rstrip('"')
            out.append({
                "rule": rule,
                "severity": "failure",
                "subject": subject,
                "detail": raw,
            })
            break
        else:
            out.append({
                "rule": "issue",
                "severity": "warning",
                "subject": raw,
                "detail": raw,
            })
    return out


def key(f):
    return (f["rule"], f["subject"])
