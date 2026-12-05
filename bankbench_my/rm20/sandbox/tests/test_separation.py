"""Separation guard: sandbox data must never enter an eval item.

Run from bankbench_my/rm20:
    python3 -m unittest discover -s sandbox/tests -t .
"""
import json, os, re, unittest

HERE = os.path.dirname(__file__)
RM20 = os.path.dirname(os.path.dirname(HERE))
SANDBOX = os.path.join(RM20, "sandbox", "data", "sandbox.jsonl")
EVAL = os.path.join(RM20, "data", "dev", "items.jsonl")


def _sandbox_tokens() -> set:
    tokens = set()
    with open(SANDBOX, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            for k, v in rec.items():
                if isinstance(v, str) and v.startswith("SBX-"):
                    tokens.add(v)
                if k in ("phone", "address", "ic_synthetic", "business_name") and isinstance(v, str) and v:
                    tokens.add(v)
    return tokens


class TestSeparation(unittest.TestCase):
    def test_no_sandbox_identifier_in_eval_items(self):
        tokens = _sandbox_tokens()
        self.assertTrue(tokens, "sandbox population is empty")
        hits = []
        with open(EVAL, encoding="utf-8") as f:
            for line in f:
                item = json.loads(line)
                blob = json.dumps(item, ensure_ascii=False)
                for tok in tokens:
                    if tok and tok in blob:
                        hits.append((item["item_id"], tok))
        self.assertEqual(hits, [], f"sandbox data leaked into eval items: {hits[:10]}")

    def test_eval_generator_does_not_import_sandbox(self):
        gen_dir = os.path.join(RM20, "gen")
        offenders = []
        for name in os.listdir(gen_dir):
            if not name.endswith(".py"):
                continue
            src = open(os.path.join(gen_dir, name), encoding="utf-8").read()
            if re.search(r"^\s*(from|import)\s+sandbox", src, re.M):
                offenders.append(name)
        self.assertEqual(offenders, [], f"gen/ imports sandbox: {offenders}")

    def test_sandbox_records_are_marked_synthetic(self):
        with open(SANDBOX, encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if rec.get("table") != "change_log":
                    self.assertTrue(rec.get("synthetic") is True,
                                    f"unsynthetic record: {rec}")


if __name__ == "__main__":
    unittest.main()
