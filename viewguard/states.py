"""Nexus-written hostile states: ask for Swift fixtures, keep only the ones that compile.

Model-written Swift runs on this machine, so every snippet is kept to one view
expression by a guard, and the compiler + network-blocked simless render host
are the real boundary. Nothing here reaches the app's files: only the fixtures
file is written, and only inside the viewguard:nexus-states block.
"""
import json
import random
import re

BLOCK_BEGIN = "    // viewguard:nexus-states begin"
BLOCK_END = "    // viewguard:nexus-states end"

STATE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["states"],
    "properties": {
        "states": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "reason", "swift"],
                "properties": {
                    "id": {"type": "string"},
                    "reason": {"type": "string"},
                    "swift": {"type": "string"},
                },
            },
        }
    },
}

# One view expression only: no imports, side effects, filesystem, network or process access.
_UNSAFE = re.compile(
    r"\b(import|let|var|func|if|for|while|switch|return|guard|struct|class|enum|"
    r"Process|ProcessInfo|FileManager|NSFileManager|Bundle|UserDefaults|CommandLine|"
    r"URLSession|NSURL|URL|UIApplication|NSClassFromString|Mirror|pthread|print|"
    r"String|Data|Unsafe|unsafeBitCast|withUnsafe|dlopen|system|popen|"
    r"exit|try|catch|await|Task|DispatchQueue|Timer|NotificationCenter)\b"
    r"|[;`#@\n\r]|//|/\*|\\\("
)


def safe_snippet(swift):
    return (isinstance(swift, str) and 0 < len(swift) < 500 and not _UNSAFE.search(swift))


def screen_source(root, screen):
    """Source text and path of `struct <Screen>View`, searched in sourceDirs."""
    cfg = json.loads((root / ".simless.json").read_text())
    needle = f"struct {screen}View"
    for d in cfg.get("sourceDirs", []):
        base = root / d
        if not base.exists():
            continue
        for f in sorted(base.rglob("*.swift")):
            text = f.read_text(errors="replace")
            if needle in text:
                return text, f
    return None, None


def build_messages(screen, source, limit=8):
    return [
        {"role": "system", "content": (
            "You write SwiftUI preview fixtures that expose real-world layout bugs. "
            "Reply with JSON only. Each state's `swift` is ONE Swift view expression that uses "
            "the screen's existing initialiser (no imports, no side effects, no newlines). "
            "States a real user hits: long names, long translations, empty data, huge numbers, "
            "missing images, many items."
        )},
        {"role": "user", "content": (
            f"Screen `{screen}View` source:\n```swift\n{source}\n```\n"
            f"Invent up to {limit} hostile states. For each: id (short kebab-case), reason "
            f"(one line: why a real user hits it), swift (e.g. `{screen}View(name: \"…\")`)."
        )},
    ]


def parse_states(content, screen, limit=8):
    """Valid, guarded states from the model's JSON reply."""
    out = []
    for s in content.get("states", []):
        if not isinstance(s, dict):
            continue
        swift, reason, sid = s.get("swift"), s.get("reason"), s.get("id")
        if not (isinstance(sid, str) and sid and isinstance(reason, str) and reason):
            continue
        if not safe_snippet(swift):
            continue
        out.append({"id": re.sub(r"[^a-z0-9-]", "", sid.lower()) or "s", "reason": reason.strip(), "swift": swift.strip()})
        if len(out) >= limit:
            break
    return out


def write_states(fixtures_file, entries):
    """Replace the nexus-states block with `entries` [(fixture_name, swift_expr)]."""
    text = fixtures_file.read_text()
    block_re = re.compile(r"\n?[ \t]*" + re.escape(BLOCK_BEGIN.strip()) + r".*?" + re.escape(BLOCK_END.strip()) + r"\n?", re.S)
    text = block_re.sub("\n", text)
    if entries:
        lines = [BLOCK_BEGIN] + [f'    r.add("{name}") {{ {expr} }}' for name, expr in entries] + [BLOCK_END]
        # Inside simlessFixtures: before the last `}` of the file (the function's close),
        # not before #endif — top-level r.add lines do not compile.
        i = text.rfind("}")
        if i < 0:
            raise ValueError(f"{fixtures_file}: no closing brace to insert the nexus-states block before")
        text = text[:i] + "\n".join(lines) + "\n" + text[i:]
    fixtures_file.write_text(text)


def install_and_filter(fixtures_file, screen, generated, reload_fn):
    """Append each state and reload; drop the ones that do not compile. Returns (kept, dropped)."""
    kept, dropped, failed_last = [], [], False
    for i, g in enumerate(generated):
        trial = kept + [(i, g)]
        write_states(fixtures_file, [(f"{screen}.n{j}", s["swift"]) for j, s in trial])
        if reload_fn():
            kept, failed_last = trial, False
        else:
            dropped.append(g)
            failed_last = True
    write_states(fixtures_file, [(f"{screen}.n{j}", s["swift"]) for j, s in kept])
    if failed_last:
        # A failed patch can leave the host with no fixtures at all; reload the
        # good state once so later renders are not false crashes.
        reload_fn()
    return [{"name": f"{screen}.n{j}", **s} for j, s in kept], dropped


def hold_out(breaking_ids, seed=0):
    """A third of the breaking states (at least one), deterministic for a given set."""
    breaking = sorted(breaking_ids)
    if not breaking:
        return set()
    n = max(1, len(breaking) // 3)
    return set(random.Random(seed).sample(breaking, n))
