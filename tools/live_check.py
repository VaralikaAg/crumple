"""Gate 0 live check: one real Nexus `model="auto"` call. Needs FIREWORKS_API_KEY in the env.

Usage (from the ViewGuard folder): python3 tools/live_check.py
Prints the served model, latency and token counts; never prints the key.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from viewguard import nexus

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["ok"],
          "properties": {"ok": {"type": "boolean"}}}

try:
    client = nexus.Nexus()
    reply, entry = client.json_chat(
        [{"role": "user", "content": "Reply with JSON: {\"ok\": true}"}], SCHEMA, step="live-smoke")
    print(f"ok: {reply.get('ok')}  served model: {entry['served_model']}  "
          f"ms: {entry['ms']}  tokens in/out: {entry['tokens_in']}/{entry['tokens_out']}")
except nexus.NexusError as e:
    print(f"failed: {e}", file=sys.stderr)
    sys.exit(1)
