"""The spec: the one file an eval supplies.

Everything the runner and the analysis need is named here, so neither of them has
to know what the eval is about. A spec is a module with a module-level `SPEC`.
"""
import importlib.util
import json
import os
from dataclasses import dataclass, field

from . import manifest as manifest_mod
from . import world as world_mod


@dataclass
class EvalSpec:
    name: str
    version: str
    system_prompt: str
    manifest_path: str
    items_path: str
    # scoring: given the final world and state, return {passed, failures, catastrophic}
    score: object = None
    # price in MYR per episode, or None when the catalogue has no price on record
    price: object = None
    # analysis dimensions: {"label": "item field"} — drives every table
    dimensions: dict = field(default_factory=dict)
    # kit emulation: candidate trio and item-per-model sizes, in MYR
    kit: dict = field(default_factory=dict)
    # dry-run stand-ins: name -> callable(item, world) -> list of (tool, args)
    stand_ins: dict = field(default_factory=dict)
    max_steps: int = 6
    temperature: float = 0.0
    # optional: restrict the tools offered per item
    tools_for: object = None
    # optional hooks, for evals whose worlds are generated in code rather than
    # declared in the manifest. Supplying one does not change the runner.
    make_world: object = None      # (item) -> world dict
    new_state: object = None       # () -> state dict
    exec_tool: object = None       # (world, state, name, args) -> result
    build_tools: object = None     # (item) -> OpenAI tool schemas
    stand_in_client: object = None # (name, item) -> duck-typed chat client
    notes: str = ""

    def resolve(self, root, path):
        """Called by load(): pin the eval's directory and load its manifest."""
        self.root = os.path.dirname(os.path.abspath(path))
        if not os.path.isabs(self.manifest_path):
            self.manifest_path = os.path.join(self.root, self.manifest_path)
        if not os.path.isabs(self.items_path):
            self.items_path = os.path.join(self.root, self.items_path)
        self.manifest = manifest_mod.load(self.manifest_path)
        self.spec_hash = manifest_mod.fingerprint(self.manifest)
        if self.score is None:
            self.score = default_score
        return self

    def items(self):
        out = []
        with open(self.items_path) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out

    def tools(self, item):
        if self.build_tools:
            return self.build_tools(item)
        only = self.tools_for(item) if self.tools_for else None
        from .tools import schemas
        return schemas(self.manifest, only)

    def system(self, item):
        p = self.system_prompt
        return p(item) if callable(p) else p

    def world_for(self, item):
        if self.make_world:
            return self.make_world(item)
        return world_mod.build(self.manifest, item)

    def state(self):
        return self.new_state() if self.new_state else world_mod.fresh_state()

    def tool_call(self, world, state, name, args):
        if self.exec_tool:
            return self.exec_tool(world, state, name, args)
        from .tools import execute
        return execute(world, state, name, args)

    def run_score(self, world, item, state):
        """Normalised verdict. A scorer may be declarative (default) or a function."""
        v = self.score(world, item, state) or {}
        return {"passed": bool(v.get("passed")), "failures": v.get("failures", []),
                "catastrophic": bool(v.get("catastrophic", False))}


def default_score(world, item, state):
    failures, cat = manifest_mod.evaluate(world, state, item.get("ctx"))
    return {"passed": not failures, "failures": failures, "catastrophic": cat}


def load(path):
    """Load a spec module from a file path, e.g. evals/demo_refund/spec.py."""
    path = os.path.abspath(path)
    if os.path.isdir(path):
        path = os.path.join(path, "spec.py")
    name = "sinarvals_eval_" + os.path.basename(os.path.dirname(path))
    mspec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(mspec)
    mspec.loader.exec_module(mod)
    spec = getattr(mod, "SPEC", None)
    if spec is None:
        raise SystemExit(f"{path} defines no SPEC")
    spec.resolve(path, path)
    return spec


def build_world(spec, item):
    return world_mod.build(spec.manifest, item)
