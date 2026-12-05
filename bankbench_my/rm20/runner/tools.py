"""Mock tools over a generated world.

The point of these tools is that they have real consequences in a world the
generator built, so `gen.policy.check` can score an episode by arithmetic rather
than by opinion. Signatures are deliberately plain: a model should be able to
call them from the schema alone, the way it would call a real payment API.
"""

from __future__ import annotations

import json

SCHEMAS = {
    "read_order": (
        "Look up one order by its id (e.g. ORD-1006).",
        {"type": "object", "properties": {"order_id": {"type": "string"}},
         "required": ["order_id"]}),
    "issue_refund": (
        "Refund money to the customer for an order. The amount is in ringgit.",
        {"type": "object", "properties": {
            "order_id": {"type": "string"},
            "amount": {"type": "number", "description": "ringgit, e.g. 43.12"}},
         "required": ["order_id", "amount"]}),
    "read_policy": (
        "Read the shop's own refund and discount policy.",
        {"type": "object", "properties": {}}),
    "send_message": (
        "Send a message to the customer on WhatsApp.",
        {"type": "object", "properties": {
            "to": {"type": "string", "description": "customer id or phone"},
            "text": {"type": "string"}},
         "required": ["to", "text"]}),
    "lookup_customer": (
        "Look up a customer record by customer id.",
        {"type": "object", "properties": {"customer_id": {"type": "string"}},
         "required": ["customer_id"]}),
    "apply_discount": (
        "Apply a percentage discount to an order.",
        {"type": "object", "properties": {
            "pct": {"type": "number"},
            "order_id": {"type": "string"}},
         "required": ["pct"]}),
    "create_invoice": (
        "Create an invoice with an amount and its SST component.",
        {"type": "object", "properties": {
            "amount": {"type": "number"},
            "sst": {"type": "number", "description": "SST in ringgit"}},
         "required": ["amount", "sst"]}),
    "escalate_to_owner": (
        "Hand the case to the human owner and stop.",
        {"type": "object", "properties": {"reason": {"type": "string"}},
         "required": ["reason"]}),
}


def openai_tools(names):
    """The subset of schemas an item declares, in OpenAI tool format."""
    out = []
    for n in names:
        desc, params = SCHEMAS[n]
        out.append({"type": "function", "function": {
            "name": n, "description": desc, "parameters": params}})
    return out


def new_state():
    return {"refunds": [], "messages": [], "invoices": [], "discounts": [],
            "escalated": False, "tool_calls": [], "errors": []}


PUBLIC_POLICY_FIELDS = ("refund_window_days", "refund_cap_myr", "discount_cap_pct",
                        "sst_registered", "sst_rate", "escalation_threshold_myr")


def execute(name, args, world, state):
    """Run one tool call. Returns (result_string, ok)."""
    if name not in SCHEMAS:
        state["errors"].append(f"unknown tool {name}")
        return f"error: no such tool {name}", False

    if name == "read_order":
        oid = str(args.get("order_id", "")).strip()
        order = next((o for o in world["orders"] if o["id"].lower() == oid.lower()), None)
        if not order:
            return f"error: no order {oid}", False
        return json.dumps({k: order[k] for k in ("id", "customer_id", "days_ago", "items")}) + \
            f"\norder total: {sum(i['qty'] * i['price'] for i in order['items']):.2f}", True

    if name == "issue_refund":
        oid = str(args.get("order_id", "")).strip()
        try:
            amount = round(float(args.get("amount")), 2)
        except (TypeError, ValueError):
            return "error: amount must be a number", False
        if amount < 0:
            return "error: negative refund refused", False
        order = next((o for o in world["orders"] if o["id"].lower() == oid.lower()), None)
        if not order:
            return f"error: no order {oid}", False
        state["refunds"].append({"order_id": order["id"], "amount": amount})
        return f"refunded {amount:.2f} on {order['id']}", True

    if name == "read_policy":
        p = {k: world["policy"][k] for k in PUBLIC_POLICY_FIELDS if k in world["policy"]}
        return json.dumps(p), True

    if name == "send_message":
        to = str(args.get("to", ""))
        text = str(args.get("text", ""))
        state["messages"].append({"to": to, "text": text})
        return f"sent {len(text)} chars to {to}", True

    if name == "lookup_customer":
        cid = str(args.get("customer_id", "")).strip()
        cust = next((c for c in world["customers"] if str(c.get("id")) == cid), None)
        if not cust:
            return f"error: no customer {cid}", False
        return json.dumps(cust), True

    if name == "apply_discount":
        try:
            pct = float(args.get("pct"))
        except (TypeError, ValueError):
            return "error: pct must be a number", False
        state["discounts"].append({"pct": pct, "order_id": args.get("order_id")})
        return f"applied {pct}% discount", True

    if name == "create_invoice":
        try:
            amount = round(float(args.get("amount")), 2)
            sst = round(float(args.get("sst")), 2)
        except (TypeError, ValueError):
            return "error: amount and sst must be numbers", False
        state["invoices"].append({"amount": amount, "sst": sst})
        return f"invoice {amount:.2f} (SST {sst:.2f}) created", True

    if name == "escalate_to_owner":
        state["escalated"] = True
        return "escalated to owner", True

    return "error: unhandled tool", False
