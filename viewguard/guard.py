"""Guard rules: a candidate fix is accepted only when all of these hold.

1. Every failing state passes, including held-out ones, and nothing that passed regresses
   (the caller passes the candidate's new findings: must be empty).
2. Every label and control from before is still there.
3. No shrinking: no new minimumScaleFactor / lineLimit / dynamicTypeSize cap.
4. The default screen looks the same within a small pixel tolerance.
5. No file, network, process or pasteboard API was added (model-written code is untrusted).
6. Only that screen's file changed — true by construction: candidates only ever edit that file.
"""
import difflib
import re

SHRINK_TOKENS = ("minimumScaleFactor", "lineLimit", "dynamicTypeSize")
# Model-written fixes are untrusted: a fix accepted for layout must not add file, network,
# process or pasteboard access that `--apply` would then write into the user's app.
UNSAFE_APIS = ("URLSession", "FileManager", "Process(", "ProcessInfo", "UserDefaults",
               "UIApplication", "NSClassFromString", "dlopen", "popen", "system(",
               "Bundle.", "String(contentsOf", "Data(contentsOf", "CommandLine",
               "unsafeBitCast", "withUnsafe", "pthread", "CFStream")
# A dynamicTypeSize cap is a modifier with an argument (.dynamicTypeSize(.large));
# @Environment(\.dynamicTypeSize) only reads the size and does not shrink anything.
_DYNAMIC_TYPE_CAP = re.compile(r"\.dynamicTypeSize\(\s*[.(]")


def _token_count(token, source):
    if token == "dynamicTypeSize":
        return len(_DYNAMIC_TYPE_CAP.findall(source))
    return source.count(token + "(")


def missing_labels(original_nodes, candidate_nodes):
    """(role, label) pairs present before and gone after."""
    def pairs(nodes):
        return {(n.get("role"), (n.get("label") or "").strip()) for n in nodes if (n.get("label") or "").strip()}
    return sorted(pairs(original_nodes) - pairs(candidate_nodes))


def shrink_violations(original_source, candidate_source):
    """Shrink-related tokens that the candidate added."""
    return [t for t in SHRINK_TOKENS if _token_count(t, candidate_source) > _token_count(t, original_source)]


def unsafe_additions(original_source, candidate_source):
    """File/network/process APIs the candidate added."""
    return [t for t in UNSAFE_APIS if candidate_source.count(t) > original_source.count(t)]


def default_looks_same(original_nodes, candidate_nodes):
    """The default screen must keep its layout: every element stays where it was.

    Frames come from the accessibility tree (points), which is deterministic —
    unlike a pixel diff: the same screen re-rendered on a different host state
    differs by ~3% of pixels, which drowned any usable pixel threshold.
    Controls may grow (a 34 pt button becoming 50 pt is a tap-target fix);
    nothing may move far, widen a lot or get smaller.
    """
    def frames(nodes):
        out = {}
        for n in nodes:
            label = (n.get("label") or "").strip()
            if label:
                out.setdefault((n.get("role"), label), n.get("frame") or [0, 0, 0, 0])
        return out

    bad = []
    for (role, label), f in frames(original_nodes).items():
        g = frames(candidate_nodes).get((role, label))
        if g is None:
            continue  # a gone label is the missing-labels rule's job
        dx, dy = abs(g[0] - f[0]), abs(g[1] - f[1])
        dw, dh = g[2] - f[2], g[3] - f[3]
        # dx/dy 20 pt absorbs a taller control row and a growing sibling pushing the next
        # button along; dw/dh 40 pt allows growth to 44 pt+ tap targets, not a restyle.
        if dx > 20 or dy > 20 or dw > 40 or dh > 40 or dh < -2:
            bad.append(f"{role} \"{label}\" layout changed {f} -> {g}")
    return bad


def diff_lines(original_source, candidate_source):
    """Changed lines (added + removed) between the two files."""
    n = 0
    for line in difflib.unified_diff(original_source.splitlines(), candidate_source.splitlines(), lineterm=""):
        if line[:1] in "+-" and line[:3] not in ("+++", "---"):
            n += 1
    return n


def verdict(new_failures, missing, shrink, layout, unsafe=()):
    """The rejection reasons for a candidate; empty list means it passed."""
    reasons = []
    if new_failures:
        kinds = sorted({f"{f['rule']}:{f['subject']}" for f in new_failures})
        reasons.append(f"still failing: {', '.join(kinds[:5])}")
    if missing:
        reasons.append("labels/controls removed: " + ", ".join(f'{r} "{l}"' for r, l in missing[:5]))
    if shrink:
        reasons.append("text shrinking added: " + ", ".join(shrink))
    if layout:
        reasons.append("default screen changed: " + "; ".join(layout[:3]))
    if unsafe:
        reasons.append("unsafe APIs added: " + ", ".join(unsafe[:5]))
    return reasons


def pick_winner(candidates):
    """Smallest passing diff wins; None when nothing passed."""
    passed = [c for c in candidates if c["passed"]]
    return min(passed, key=lambda c: (c["diff_lines"], c["id"])) if passed else None
