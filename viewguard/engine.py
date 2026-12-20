"""Thin wrapper around the simless CLI."""
import json
import shutil
import subprocess
from pathlib import Path

DEFAULT_SIMLESS = Path(__file__).resolve().parent.parent / ".bin" / "simless"


class EngineError(Exception):
    pass


def simless_bin():
    found = shutil.which("simless")
    if found:
        return found
    if DEFAULT_SIMLESS.exists():
        return str(DEFAULT_SIMLESS)
    raise EngineError("simless not found on PATH (see README: build simless and link it into ~/.local/bin)")


def find_root(start):
    p = Path(start).resolve()
    for d in [p, *p.parents]:
        if (d / ".simless.json").exists():
            return d
    raise EngineError(f"no .simless.json found in {p} or any parent")


def run(args, cwd, timeout=600):
    return subprocess.run([simless_bin(), *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)


def up(root):
    r = run(["up", "--no-tests"], root, timeout=900)
    if r.returncode != 0:
        raise EngineError(f"simless up failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")


def reload(root):
    """Hot-reload edited sources into the running host. Returns (ok, output)."""
    r = run(["reload"], root, timeout=300)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def down(root):
    """Stop this worktree's hosts (used before a candidate copy is deleted)."""
    if not Path(root).exists():
        return
    run(["down"], root, timeout=120)


def render(root, fixture, png, device="iphone", dark=False, text_size=None, locale=None):
    """Render one fixture. Returns (tree_dict, None) or (None, error_text)."""
    args = ["render", fixture, "--json", "--png", str(png), "--device", device]
    if dark:
        args.append("--dark")
    if text_size:
        args += ["--text-size", text_size]
    if locale:
        args += ["--locale", locale]
    r = run(args, root, timeout=120)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout or f"exit {r.returncode}").strip()
        return None, msg
    try:
        return json.loads(r.stdout), None
    except json.JSONDecodeError:
        return None, f"render returned non-JSON: {r.stdout[:500]}"
