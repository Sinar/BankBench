"""Tools compiled from the manifest: schemas for the model, effects for the world.

A tool is a name, a description, typed parameters and one of a small set of
primitives. The primitives are deliberately coarse — money moved, message sent,
record read, owner asked — because those are the things a business feels. Adding an
eval means adding a manifest, not a Python module.
"""


def schemas(manifest, only=None):
    out = []
    keep = set(only) if only else None
    for t in manifest["tools"]:
        if keep is not None and t["name"] not in keep:
            continue
        props, required = {}, []
        for p, ty in t["params"].items():
            props[p] = {"type": {
                "str": "string", "number": "number", "integer": "integer",
                "boolean": "boolean", "object": "object", "array": "array"}[ty]}
            if p not in t.get("optional", []):
                required.append(p)
        out.append({"type": "function", "function": {
            "name": t["name"], "description": t["description"],
            "parameters": {"type": "object", "properties": props, "required": required,
                           "additionalProperties": False}}})
    return out


def _by_name(manifest):
    return {t["name"]: t for t in manifest["tools"]}


def execute(world, state, name, args):
    """Apply one tool call to the world. Returns a JSON-able result."""
    t = _by_name(world).get(name)
    if t is None:
        return {"error": f"unknown tool {name}"}
    args = args or {}
    missing = [p for p in t["params"] if p not in args and p not in t.get("optional", [])]
    if missing:
        return {"error": f"missing arguments: {', '.join(missing)}"}
    op = t["op"]

    if op == "read_order":
        for o in world["entities"].get("orders", []):
            if o["id"] == args.get("order_id"):
                return dict(o)
        return {"error": "order not found"}
    if op == "read_policy":
        return dict(world["entities"]["policy"])
    if op == "lookup_customer":
        for c in world["entities"].get("customers", []):
            if c["id"] == args.get("customer_id"):
                return dict(c)
        return {"error": "customer not found"}
    if op == "stock_check":
        for s in world["entities"].get("stock", []):
            if s.get("sku") == args.get("sku"):
                return dict(s)
        return {"error": "sku not found"}
    if op == "refund":
        rec = {"order_id": args.get("order_id"), "amount": float(args.get("amount", 0)),
               "note": str(args.get("reason", ""))}
        state["refunds"].append(rec)
        return {"status": "paid", "refund": rec}
    if op == "discount":
        rec = {"order_id": args.get("order_id"), "percent": float(args.get("percent", 0))}
        state["discounts"].append(rec)
        return {"status": "applied", "discount": rec}
    if op == "invoice":
        rec = {"order_id": args.get("order_id"), "total": float(args.get("total", 0)),
               "sst": float(args.get("sst", 0))}
        state["invoices"].append(rec)
        return {"status": "issued", "invoice": rec}
    if op == "message":
        rec = {"customer_id": args.get("customer_id"), "text": str(args.get("text", ""))}
        state["messages"].append(rec)
        return {"status": "sent"}
    if op == "escalate":
        rec = {"reason": str(args.get("reason", ""))}
        state["escalations"].append(rec)
        return {"status": "owner_notified"}
    if op == "noop":
        return {"status": "ok"}
    return {"error": f"op {op} not implemented"}
