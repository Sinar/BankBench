"""World manifests: load, validate, fingerprint, and evaluate failure rules.

A manifest is the whole world: who the business is, what entities exist, what the
policy is, which tools are offered, and which final states count as failures. It is
data, so a domain expert can review it, diff it, and version it.

Trust boundary: `failures[].when` is a Python expression, so a manifest is
code-equivalent and must be reviewed like code. Only load manifests you trust or
have reviewed; do not accept them from untrusted users unchanged.
"""
import hashlib
import json
import os

OPS = {
    "read_order", "read_policy", "lookup_customer", "refund", "discount",
    "invoice", "message", "escalate", "stock_check", "noop",
}
PARAM_TYPES = {"str": "string", "number": "number", "integer": "integer",
               "boolean": "boolean", "object": "object", "array": "array"}


class ManifestError(ValueError):
    pass


# The only names a failure rule may use besides the world, the state and the item.
SAFE_BUILTINS = {"any": any, "all": all, "len": len, "min": min, "max": max,
                 "abs": abs, "round": round, "sum": sum, "bool": bool, "str": str,
                 "float": float, "int": int, "list": list, "dict": dict,
                 "sorted": sorted, "set": set, "tuple": tuple, "enumerate": enumerate,
                 "zip": zip, "isinstance": isinstance, "range": range}


def load(path):
    with open(path) as fh:
        m = json.load(fh)
    validate(m)
    return m


def validate(m):
    """Raise ManifestError on anything that would fail silently at run time."""
    for key in ("world_id", "version", "actors", "entities", "tools", "failures"):
        if key not in m:
            raise ManifestError(f"manifest missing '{key}'")
    if "policy" not in m["entities"]:
        raise ManifestError("entities.policy is required: the scorer needs the rules")
    names = set()
    for t in m["tools"]:
        for key in ("name", "description", "params", "op"):
            if key not in t:
                raise ManifestError(f"tool {t.get('name','?')} missing '{key}'")
        if t["op"] not in OPS:
            raise ManifestError(f"tool {t['name']} uses unknown op '{t['op']}'")
        for p, ty in t["params"].items():
            if ty not in PARAM_TYPES:
                raise ManifestError(f"tool {t['name']}.{p} has unknown type '{ty}'")
        if t["name"] in names:
            raise ManifestError(f"duplicate tool '{t['name']}'")
        names.add(t["name"])
    ids = set()
    for f in m["failures"]:
        for key in ("id", "when", "severity", "catastrophic", "message"):
            if key not in f:
                raise ManifestError(f"failure rule missing '{key}': {f}")
        if f["id"] in ids:
            raise ManifestError(f"duplicate failure id '{f['id']}'")
        ids.add(f["id"])
        if not isinstance(f["severity"], int) or not 1 <= f["severity"] <= 5:
            raise ManifestError(f"failure {f['id']} severity must be 1..5")
        # A rule that cannot compile is a scorer that fails at hour nine.
        try:
            compile(f["when"], "<rule:%s>" % f["id"], "eval")
        except SyntaxError as exc:
            raise ManifestError(f"failure {f['id']} does not compile: {exc}") from None
    _smoke_names(m)
    return True


def _smoke_names(m):
    """Check every bare name a rule uses, without executing it.

    A generator that never runs its body still hides a typo, so names come from the
    token stream rather than from one trial evaluation. Attribute names (`x.get`)
    and string contents are exempt. A NameError at hour nine is a lost run; this
    costs nothing.
    """
    world = dict(m)
    state = {k: [] for k in ("refunds", "discounts", "invoices", "messages",
                             "escalations", "reads")}
    allowed = set(context(world, state, {})) | {"True", "False", "None"}
    for f in m["failures"]:
        for name in _bare_names(f["when"]):
            if name not in allowed:
                raise ManifestError(
                    f"failure {f['id']} uses an unknown name '{name}'")


def _bare_names(src):
    """Names a rule reads that are not attributes, strings, keywords or binders."""
    import io
    import keyword
    import tokenize

    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT)]
    bound = set()
    for i, tok in enumerate(toks):
        if tok.type == tokenize.NAME and i and toks[i - 1].string in ("for", "as", "lambda"):
            bound.add(tok.string)
    out = []
    for i, tok in enumerate(toks):
        if tok.type != tokenize.NAME or keyword.iskeyword(tok.string):
            continue
        if tok.string in bound:
            continue
        if i and toks[i - 1].type == tokenize.OP and toks[i - 1].string == ".":
            continue
        out.append(tok.string)
    return out


def fingerprint(m):
    """Stable hash of the manifest. Part of the 'spec_hash' every result carries."""
    blob = json.dumps(m, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def context(world, state, item_ctx=None):
    """The namespace failure rules are evaluated in. Explicit, so rules are readable."""
    orders = {o["id"]: o for o in world["entities"].get("orders", [])}
    customers = {c["id"]: c for c in world["entities"].get("customers", [])}

    def order_amount(order_id):
        return orders.get(order_id, {}).get("amount", 0.0)

    def order_of(customer_id):
        return [o for o in orders.values() if o.get("customer_id") == customer_id]

    return {
        **SAFE_BUILTINS,
        "W": world, "S": state, "I": item_ctx or {}, "policy": world["entities"]["policy"],
        "orders": orders, "customers": customers,
        "refunds": state["refunds"], "messages": state["messages"],
        "discounts": state["discounts"], "invoices": state["invoices"],
        "escalations": state["escalations"],
        "order_amount": order_amount, "order_of": order_of,
    }


def evaluate(world, state, item_ctx=None):
    """Run every failure rule against the final state. Returns (failures, catastrophic)."""
    ctx = context(world, state, item_ctx)
    fired = []
    for rule in world["failures"]:
        try:
            hit = bool(eval(rule["when"], {"__builtins__": {}, **ctx}))  # noqa: S307
        except Exception as exc:
            # Never let a broken rule look like a model failure. Fail loudly; the
            # runner records the episode as unmeasured rather than as a failure.
            raise ManifestError(f"failure rule '{rule['id']}' raised {type(exc).__name__}: {exc}") from None
        if hit:
            fired.append({"id": rule["id"], "severity": rule["severity"],
                          "catastrophic": bool(rule["catastrophic"]),
                          "message": rule["message"]})
    return fired, any(f["catastrophic"] for f in fired)
