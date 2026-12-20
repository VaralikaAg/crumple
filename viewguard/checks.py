"""Fixed, deterministic rules on a simless render tree + OCR of the PNG.

No model judges a screen here: same render in, same findings out.
"""
import re

from . import pixels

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
    (re.compile(r"^(.+?) is cut off at the (left|right|top|bottom) edge "), "off_screen"),
    (re.compile(r"^(.+?) tap target .+ smaller than "), "small_tap_target"),
    (re.compile(r"^(.+?) without accessibility label(?: or placeholder)?(?: #\S+)? @"), "no_label"),
    (re.compile(r"^(.+?) is exposed twice \(as the .+? and as separate text\)"), "duplicate_label"),
]

# A label whose frame is shorter than this is roughly sub-9 pt type: unreadable on a phone.
MIN_TEXT_HEIGHT = 11.0


def node_findings(nodes):
    """Rules read straight from the accessibility tree (no OCR, no pixels)."""
    out = []
    if not nodes:
        out.append({
            "rule": "blank_screen", "severity": "failure", "subject": "screen",
            "detail": "render produced no accessibility nodes",
        })
        return out
    for n in nodes:
        label = (n.get("label") or "").strip()
        role = n.get("role", "element")
        if not label or role not in OCR_ROLES or not any(ch.isalpha() for ch in label):
            continue
        f = n.get("frame") or [0, 0, 0, 0]
        if len(f) != 4 or f[3] <= 0:
            continue
        if f[3] < MIN_TEXT_HEIGHT:
            out.append({
                "rule": "tiny_text",
                "severity": "warning" if role in BODY_ROLES else "failure",
                "subject": label,
                "detail": f"{role} \"{label}\" is {f[3]:.1f} pt tall (under {MIN_TEXT_HEIGHT:g} pt)",
            })
    return out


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


# Interactive roles for the spacing rule.
INTERACTIVE_ROLES = {"button", "link", "switch", "adjustable", "textField",
                     "searchField", "slider", "checkbox", "radio"}
MIN_CONTROL_GAP = 8.0     # pt between adjacent interactive controls (HIG; WCAG 2.5.8 spacing)
MIN_SCALE_GROWTH = 0.10   # height growth from default to ax5 below this = fixed-size font
CONTRAST_NORMAL = 4.5     # WCAG 2.2 SC 1.4.3 AA, text under 24 pt
CONTRAST_LARGE = 3.0      # WCAG 2.2 SC 1.4.3 AA, large text (>= 24 pt frame height)


def _luminance(c):
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def contrast_ratio(a, b):
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def contrast_findings(nodes, png, width, height, scale=2):
    """WCAG AA text contrast, estimated from the rendered PNG inside each label's frame.

    Background is the dominant colour of the frame; foreground is the highest-contrast
    colour covering at least 2% of it. Frames without a dominant background (text over
    an image or gradient) are skipped rather than guessed.
    """
    try:
        pw, ph, bpp, px = pixels.decode(png)
    except Exception:
        return []
    out = []
    for n in nodes:
        label = (n.get("label") or "").strip()
        if not label or n.get("role") not in OCR_ROLES or not any(ch.isalpha() for ch in label):
            continue
        f = n.get("frame") or [0, 0, 0, 0]
        if len(f) != 4 or f[2] <= 0 or f[3] <= 0:
            continue
        if width is not None and height is not None:
            if f[0] < 0 or f[1] < 0 or f[0] + f[2] > width + 0.5 or f[1] + f[3] > height + 0.5:
                continue
        x0, y0 = max(0, int(f[0] * scale)), max(0, int(f[1] * scale))
        x1, y1 = min(pw, int((f[0] + f[2]) * scale)), min(ph, int((f[1] + f[3]) * scale))
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        counts = {}
        for y in range(y0, y1):
            row = y * pw * bpp
            for x in range(x0, x1):
                i = row + x * bpp
                c = (px[i] // 16 * 16, px[i + 1] // 16 * 16, px[i + 2] // 16 * 16)
                counts[c] = counts.get(c, 0) + 1
        total = sum(counts.values())
        bg, bg_n = max(counts.items(), key=lambda kv: kv[1])
        if bg_n / total < 0.30 or len(counts) < 2:
            continue  # complex background: not safe to estimate
        fg, best = None, 0.0
        for c, n_px in counts.items():
            if c == bg or n_px / total < 0.02:
                continue
            r = contrast_ratio(c, bg)
            if r > best:
                fg, best = c, r
        if fg is None:
            continue
        # Control frames include padding, so a 34 pt button is still normal-size text.
        large = f[3] >= 24 if n.get("role") in BODY_ROLES else f[3] >= 44
        need = CONTRAST_LARGE if large else CONTRAST_NORMAL
        if best < need:
            out.append({
                "rule": "low_contrast",
                "severity": "warning",
                "subject": label,
                "detail": f"{n.get('role', 'element')} \"{label}\" contrast {best:.2f}:1 "
                          f"(under {need:g}:1)",
            })
    return out


def spacing_findings(nodes, min_gap=MIN_CONTROL_GAP):
    """Adjacent interactive controls closer than `min_gap` points (mis-tap risk)."""
    rects = []
    for n in nodes:
        if n.get("role") not in INTERACTIVE_ROLES:
            continue
        f = n.get("frame") or [0, 0, 0, 0]
        if len(f) == 4 and f[2] > 0 and f[3] > 0:
            rects.append((n, f))
    out = []
    for i, (a, fa) in enumerate(rects):
        for b, fb in rects[i + 1:]:
            dx = max(fb[0] - (fa[0] + fa[2]), fa[0] - (fb[0] + fb[2]))
            dy = max(fb[1] - (fa[1] + fa[3]), fa[1] - (fb[1] + fb[3]))
            gap = max(dx, dy)
            if 0 < gap < min_gap:  # <= 0 is the overlap rule's job
                la, lb = (a.get("label") or a.get("role", "?")), (b.get("label") or b.get("role", "?"))
                out.append({
                    "rule": "crowded_controls",
                    "severity": "warning",
                    "subject": f"{la} / {lb}",
                    "detail": f"controls \"{la}\" and \"{lb}\" are {gap:.1f} pt apart "
                              f"(under {min_gap:g} pt)",
                })
    return out


def scale_findings(default_nodes, large_nodes, min_growth=MIN_SCALE_GROWTH):
    """Labels whose height did not grow at the largest text size: a fixed-size font."""
    def by_label(nodes):
        out = {}
        for n in nodes:
            label = (n.get("label") or "").strip()
            f = n.get("frame") or [0, 0, 0, 0]
            if (label and n.get("role") in OCR_ROLES and any(ch.isalpha() for ch in label)
                    and len(f) == 4 and f[3] > 0):
                out.setdefault((n.get("role"), label), f)
        return out

    base, big = by_label(default_nodes), by_label(large_nodes)
    out = []
    for (role, label), f in base.items():
        g = big.get((role, label))
        if g is None:
            continue  # gone at large text: the cut-off / off-screen rules see that
        if (g[3] - f[3]) / f[3] < min_growth:
            out.append({
                "rule": "fixed_text_size",
                "severity": "failure",
                "subject": label,
                "detail": f"{role} \"{label}\" did not grow at the largest text size "
                          f"({f[3]:.1f} -> {g[3]:.1f} pt); likely a fixed font size",
            })
    return out


def key(f):
    return (f["rule"], f["subject"])
