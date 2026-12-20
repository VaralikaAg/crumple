"""Fireworks Nexus Auto client: model="auto", JSON-schema replies, one ledger entry per call.

Stdlib only (urllib): one POST to an OpenAI-compatible endpoint does not need an SDK.
The API key is read from FIREWORKS_API_KEY and never written to disk or logs.
"""
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "https://api.fireworks.ai/inference/v1"


class NexusError(Exception):
    pass


class Nexus:
    def __init__(self, api_key=None, base_url=None, model="auto"):
        self.api_key = api_key or os.environ.get("FIREWORKS_API_KEY", "")
        if not self.api_key:
            raise NexusError("FIREWORKS_API_KEY is not set")
        self.base_url = (base_url or os.environ.get("FIREWORKS_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.model = model
        self.calls = []

    def _request(self, body, step, timeout):
        """One POST to /chat/completions. Returns (resp, ledger entry)."""
        body = {"model": self.model, **body}
        req = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                resp = json.load(r)
        except urllib.error.HTTPError as e:
            raise NexusError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise NexusError(f"request failed: {e}") from e
        usage = resp.get("usage") or {}
        entry = {
            "step": step,
            "served_model": resp.get("model"),
            "ms": int((time.time() - t) * 1000),
            "tokens_in": usage.get("prompt_tokens", 0),
            "tokens_out": usage.get("completion_tokens", 0),
            "usd": None,  # shortcut: priced from list prices in Phase 4, when the ledger is reported
        }
        self.calls.append(entry)
        return resp, entry

    def chat(self, messages, schema=None, step="", max_tokens=4096, timeout=180):
        body = {"messages": messages, "max_tokens": max_tokens}
        if schema is not None:
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "reply", "schema": schema, "strict": True}}
        resp, entry = self._request(body, step, timeout)
        try:
            content = resp["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise NexusError(f"unexpected response shape: {json.dumps(resp)[:300]}") from e
        return content, entry

    def tool_chat(self, messages, tools, step="", max_tokens=16384, timeout=180):
        """One tool-enabled turn. Returns (message dict, ledger entry); the message may
        carry `tool_calls` instead of content."""
        body = {"messages": messages, "max_tokens": max_tokens,
                "tools": tools, "tool_choice": "auto"}
        resp, entry = self._request(body, step, timeout)
        try:
            msg = resp["choices"][0]["message"]
            if not isinstance(msg, dict):
                raise TypeError
        except (KeyError, IndexError, TypeError) as e:
            raise NexusError(f"unexpected response shape: {json.dumps(resp)[:300]}") from e
        return msg, entry

    def json_chat(self, messages, schema, step="", max_tokens=4096):
        content, entry = self.chat(messages, schema=schema, step=step, max_tokens=max_tokens)
        if isinstance(content, str):
            # Models sometimes wrap the JSON in a markdown fence or add prose.
            i, j = content.find("{"), content.rfind("}")
            if i >= 0 and j > i:
                try:
                    return json.loads(content[i:j + 1]), entry
                except json.JSONDecodeError:
                    pass
        try:
            return json.loads(content), entry
        except (json.JSONDecodeError, TypeError) as e:
            if entry["tokens_out"] >= max_tokens:
                raise NexusError(
                    f"reply hit the {max_tokens}-token cap (sent {entry['tokens_out']}); "
                    "raise max_tokens or shrink the prompt") from e
            raise NexusError(f"model did not return JSON: {str(content)[:200]}") from e
