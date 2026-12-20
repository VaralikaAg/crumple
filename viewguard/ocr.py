"""Wraps the Swift Vision OCR helper (ocr/main.swift)."""
import json
import subprocess
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent / "bin" / "ocr"
SRC = Path(__file__).resolve().parent.parent / "ocr" / "main.swift"


def _ensure_binary():
    if BIN.exists() and BIN.stat().st_mtime >= SRC.stat().st_mtime:
        return
    BIN.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["swiftc", "-O", str(SRC), "-o", str(BIN)], check=True,
                   capture_output=True, text=True)


def read_labels(png, canvas_w, canvas_h, items):
    """items: [(label, x, y, w, h)]. Returns [{want, saw, ms}] in the same order."""
    if not items:
        return []
    _ensure_binary()
    args = [str(BIN), str(png), str(canvas_w), str(canvas_h)]
    for label, x, y, w, h in items:
        args.append(f"{label.replace('|', ' ')}|{x}|{y}|{w}|{h}")
    out = subprocess.run(args, check=True, capture_output=True, text=True, timeout=120)
    return [json.loads(line) for line in out.stdout.splitlines() if line.strip()]
