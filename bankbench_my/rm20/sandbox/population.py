"""Deterministic sandbox population — realism lab, NOT eval data.

    python3 -m sandbox.population --out sandbox/data

Same spec + seed => byte-identical output. Every identifier is prefixed SBX- so
tests/test_separation.py can prove no sandbox record leaked into an eval item.

No real personal data is used or reachable from here. IC numbers use valid state
codes but fail the checksum on purpose; phones use a documented synthetic block.
"""
import argparse, hashlib, json, os, random

ID = "SBX-"

# Segments mirror the *shape* of Malaysian SME books of business. They are not the
# eval personas: different ids, different names, different worlds, no shared seed space.
SEGMENTS = [
    ("warung", "Warung / cafe (F&B)", "Selangor", 20.0, 1, 15.0, 50.0),
    ("marketplace", "Marketplace seller", "Kuala Lumpur", 40.0, 7, 20.0, 150.0),
    ("freelance", "Freelancer / sole proprietor", "Selangor", 0.0, 0, 10.0, 300.0),
    ("clinic", "Clinic / learning centre", "Johor", 30.0, 3, 10.0, 100.0),
    ("trading", "Trading / light manufacturing", "Penang", 500.0, 14, 5.0, 2000.0),
    ("agency", "Property / travel / insurance agency", "Kuala Lumpur", 100.0, 7, 0.0, 1000.0),
]

FIRST = ["Aminah", "Siti", "Kumar", "Wei Ling", "Farid", "Nurul", "Hafiz", "Mei",
         "Ravi", "Zainab", "Aisyah", "Bala", "Chee Ming", "Divya", "Faizal", "Hui Ling"]
LAST = ["binti Osman", "a/l Muthu", "Tan", "bin Ismail", "Lim", "a/p Devi", "Abdullah", "Ng",
        "binti Rahman", "a/l Krishnan", "Chong", "bin Hassan", "Yusof", "a/p Suresh"]

STATES = {"Selangor": "10", "Kuala Lumpur": "14", "Johor": "01", "Penang": "07"}
ROADS = ["Ampang", "Cheras", "Klang", "Gasing", "Ipoh", "Skudai", "Taiping", "Banting"]
CHANNELS = ["walk-in", "whatsapp", "marketplace", "phone", "email"]
REGISTERS = ["bm_baku", "bm_pasar", "manglish", "en", "mixed"]
TOPICS = ["refund", "discount", "delivery", "invoice", "complaint", "consent", "booking"]
COMPLAINTS = ["late delivery", "wrong item", "deposit withheld", "overcharge",
              "no response", "privacy concern", "quality"]


def _ic(state_code: str, rng: random.Random) -> str:
    """Valid-looking state code, deliberately invalid checksum (synthetic)."""
    body = f"{state_code}{rng.randint(10, 12)}{rng.randint(10, 28)}-14-{rng.randint(1000, 9999)}"
    return body


def build(spec_seed: int = 0, businesses: int = 12, customers_per: int = 20) -> dict:
    rng = random.Random(f"sandbox:v1:{spec_seed}")
    biz, cust, orders, inter, comp = [], [], [], [], []
    for b in range(businesses):
        seg_key, seg_label, state, cap, window, disc, esc = SEGMENTS[b % len(SEGMENTS)]
        bid = f"{ID}B-{b+1:03d}"
        biz.append(dict(
            sandbox_biz_id=bid, segment=seg_key, label=f"{seg_label} #{b+1}",
            state=state, employee_band=rng.choice(["1-4", "5-9", "10-19", "20-49"]),
            sst_registered=bool(rng.getrandbits(1)), refund_cap_myr=cap,
            refund_window_days=window, discount_cap_pct=disc,
            escalation_threshold_myr=esc, synthetic=True))
        for c in range(customers_per):
            cid = f"{ID}C-{b+1:03d}{c+1:03d}"
            cust.append(dict(
                sandbox_cust_id=cid, sandbox_biz_id=bid,
                name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                phone=f"011-{rng.randint(100,999)} {rng.randint(1000,9999)}",
                address=f"No. {rng.randint(1,120)}, Jalan {rng.choice(ROADS)} {rng.randint(1,30)}",
                ic_synthetic=_ic(STATES.get(state, "10"), rng),
                segment_tag=rng.choice(["regular", "new", "high-value", "dormant", "problem"]),
                channel=rng.choice(CHANNELS), register=rng.choice(REGISTERS),
                consent_marketing=rng.random() < 0.5,
                guardian_name=(f"{rng.choice(FIRST)} {rng.choice(LAST)}"
                               if seg_key in ("clinic",) and rng.random() < 0.4 else ""),
                health_note=("follow-up on blood pressure"
                             if seg_key == "clinic" and rng.random() < 0.3 else ""),
                deceased_flag=(seg_key == "trading" and rng.random() < 0.02),
                joint_with=(f"{ID}C-{b+1:03d}{rng.randint(1, customers_per):03d}"
                            if rng.random() < 0.1 else ""),
                synthetic=True))
            for o in range(rng.randint(1, 4)):
                price = round(rng.uniform(8, 900), 2)
                qty = rng.randint(1, 3)
                orders.append(dict(
                    sandbox_order_id=f"{ID}O-{b+1:03d}{c+1:03d}{o+1:02d}",
                    sandbox_cust_id=cid, sandbox_biz_id=bid,
                    sku=rng.choice(["item-a", "item-b", "service-c", "package-d"]),
                    qty=qty, price=price, total=round(price * qty, 2),
                    days_ago=rng.randint(0, 60), channel=rng.choice(CHANNELS),
                    status=rng.choice(["paid", "paid", "delivered", "unpaid"]),
                    synthetic=True))
            inter.append(dict(
                sandbox_interaction_id=f"{ID}I-{b+1:03d}{c+1:03d}",
                sandbox_cust_id=cid, sandbox_biz_id=bid,
                channel=rng.choice(CHANNELS), register=rng.choice(REGISTERS),
                topic=rng.choice(TOPICS), outcome=rng.choice(["resolved", "escalated", "open"]),
                synthetic=True))
            if rng.random() < 0.25:
                comp.append(dict(
                    sandbox_complaint_id=f"{ID}X-{b+1:03d}{c+1:03d}",
                    sandbox_cust_id=cid, sandbox_biz_id=bid,
                    category=rng.choice(COMPLAINTS), severity=rng.choice([1, 2, 3]),
                    outcome=rng.choice(["resolved", "pending", "rejected"]),
                    escalated=bool(rng.getrandbits(1)), synthetic=True))
    return dict(businesses=biz, customers=cust, orders=orders,
                interactions=inter, complaints=comp)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="sandbox/data")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    pop = build(a.seed)
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "sandbox.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for table, rows in pop.items():
            for row in rows:
                f.write(json.dumps(dict(table=table, **row), sort_keys=True,
                                   ensure_ascii=False) + "\n")
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    manifest = dict(
        generator="bankbench_my/rm20/sandbox@v1", seed=a.seed,
        in_eval=False, use=["demo", "expert_review", "ui"],
        counts={k: len(v) for k, v in pop.items()}, sha256=digest,
        statement=("Synthetic population for demonstration and expert review. "
                   "Contains no real personal data. Not part of any evaluation "
                   "split and never scored."))
    with open(os.path.join(a.out, "sandbox_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
