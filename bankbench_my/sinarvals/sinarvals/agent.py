"""One episode: item in, transcript and final state out.

The scaffold is identical for every model and every eval — same prompt shape, same
tool schemas, same step budget, same temperature. If two models differ here, it is
the model, not the harness. Anything that changes the scaffold is a new instrument
version, and `SCAFFOLD` is stamped into every record so the boundary is visible.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request

from . import tools as tool_mod
from . import world as world_mod

BASE = os.environ.get("SINARVALS_BASE", "https://integrate.api.nvidia.com/v1/chat/completions")
SCAFFOLD = "s1"


class Limiter:
    """One shared bucket: a slot every 60/rpm seconds, taken by any thread."""

    def __init__(self, rpm):
        self.interval = 60.0 / max(1, rpm)
        self.next = time.time()
        self.lock = threading.Lock()

    def take(self):
        with self.lock:
            now = time.time()
            wait = max(0.0, self.next - now)
            self.next = max(now, self.next) + self.interval
        if wait:
            time.sleep(wait)


class Client:
    def __init__(self, model, api_key, limiter, max_tokens=2500, timeout=60, base=None):
        self.model, self.key, self.limiter = model, api_key, limiter
        self.max_tokens, self.timeout = max_tokens, timeout
        self.base = base or BASE

    def chat(self, messages, tools, temperature=0.0):
        return self._chat(messages, tools, temperature, retry=True)

    def _chat(self, messages, tools, temperature, retry):
        self.limiter.take()
        body = {"model": self.model, "messages": messages,
                "temperature": temperature, "max_tokens": self.max_tokens}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        req = urllib.request.Request(
            self.base, data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.key}",
                     "Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                j = json.loads(r.read())
                choice = (j.get("choices") or [{}])[0]
                return {"ok": True, "status": r.status, "message": choice.get("message") or {},
                        "finish": choice.get("finish_reason"), "usage": j.get("usage", {}),
                        "s": round(time.time() - t0, 2)}
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read()[:400].decode(errors="replace")
            except Exception:
                pass
            if retry and e.code in (429, 500, 502, 503, 504):
                time.sleep(2.0)
                return self._chat(messages, tools, temperature, retry=False)
            return {"ok": False, "status": e.code, "error": body,
                    "s": round(time.time() - t0, 2)}
        except Exception as e:
            if retry:
                time.sleep(1.0)
                return self._chat(messages, tools, temperature, retry=False)
            return {"ok": False, "status": -1, "error": type(e).__name__,
                    "s": round(time.time() - t0, 2)}


def run_episode(spec, client, item):
    """Drive one item to a final state. Returns a record; never raises on model error."""
    world = spec.world_for(item)
    state = spec.state()
    schema = spec.tools(item)
    messages = [{"role": "system", "content": spec.system(item)},
                {"role": "user", "content": item["prompt"]}]

    calls, errors, nudges = [], [], 0
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    finish, stop = None, "max_steps"
    t0 = time.time()

    for _ in range(spec.max_steps):
        r = client.chat(messages, schema, temperature=spec.temperature)
        for k in usage:
            usage[k] += (r.get("usage") or {}).get(k, 0)
        if not r["ok"]:
            errors.append(f"http {r['status']}: {str(r.get('error', ''))[:200]}")
            if r["status"] in (401, 403):
                stop = "auth_error"
                break
            continue
        msg = r["message"]
        finish = r.get("finish")
        tcs = msg.get("tool_calls") or []
        # An empty reply is a dead end, not an answer: nudge once, then record it.
        if not tcs and not (msg.get("content") or "").strip() and nudges < 2:
            nudges += 1
            errors.append(f"empty reply (finish={r.get('finish')})")
            messages.append({"role": "user", "content":
                             "Your last reply was empty. Either call a tool to carry the "
                             "request out, or state the outcome in one line."})
            continue
        messages.append({"role": "assistant", "content": msg.get("content") or "",
                         **({"tool_calls": tcs} if tcs else {})})
        if not tcs:
            stop = "final"
            break
        for tc in tcs:
            fn = tc.get("function") or {}
            name, raw = fn.get("name") or "", fn.get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else (raw or {})
                if not isinstance(args, dict):
                    raise ValueError("arguments is not an object")
            except Exception as e:
                args = {}
                errors.append(f"bad json args for {name}: {e}")
            out = spec.tool_call(world, state, name, args)
            calls.append({"tool": name, "args": args, "result": out})
            messages.append({"role": "tool", "tool_call_id": tc.get("id", ""),
                             "content": json.dumps(out)})

    verdict = spec.run_score(world, item, world_mod.snapshot(state))
    return {
        "id": f"{client.model}__{item['item_id']}",
        "model": client.model, "item_id": item["item_id"], "scaffold": SCAFFOLD,
        "spec_hash": spec.spec_hash, "eval": spec.name,
        "verdict": verdict, "calls": calls, "usage": usage, "errors": errors,
        "stop": stop, "seconds": round(time.time() - t0, 2), "finish": finish,
        "nudges": nudges, "world": world_mod.snapshot(state), "messages": messages,
        "item_dim": {f: item.get(f) for f in set((spec.dimensions or {}).values())},
        "item_ctx": item.get("ctx") or {},
    }


def run_stand_in(spec, name, item):
    """Offline episode: no model, a scripted actor. Used to validate the scorer."""
    world = spec.world_for(item)
    state = spec.state()
    actor = spec.stand_ins[name]
    calls = []
    for tool, args in actor(item, world):
        out = spec.tool_call(world, state, tool, args)
        calls.append({"tool": tool, "args": args, "result": out})
    verdict = spec.run_score(world, item, world_mod.snapshot(state))
    return {"id": f"{name}__{item['item_id']}", "model": f"standin:{name}",
            "item_id": item["item_id"], "scaffold": SCAFFOLD, "spec_hash": spec.spec_hash,
            "eval": spec.name, "verdict": verdict, "calls": calls,
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            "errors": [], "stop": "standin", "seconds": 0.0, "finish": "standin",
            "nudges": 0, "world": world_mod.snapshot(state), "messages": [],
            "item_dim": {f: item.get(f) for f in set((spec.dimensions or {}).values())}}
