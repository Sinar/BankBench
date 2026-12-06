"""Tests for the template itself, not for an eval.

Run: python3 -m unittest discover -s tests -t .   (from sinarvals/)
They use the demo eval as the fixture and the RM20 bridge as the proof that a
code-backed eval needs nothing but a spec.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from sinarvals import agent, analysis, manifest, run, spec as spec_mod, tools, world  # noqa: E402

DEMO = os.path.join(ROOT, "evals", "demo_refund")
RM20 = os.path.join(ROOT, "evals", "rm20_sme")


def base_manifest():
    return json.load(open(os.path.join(DEMO, "manifest.json")))


class TestManifest(unittest.TestCase):
    def test_valid_manifest_loads_and_fingerprints(self):
        m = manifest.load(os.path.join(DEMO, "manifest.json"))
        self.assertEqual(manifest.fingerprint(m), manifest.fingerprint(m))
        self.assertEqual(len(manifest.fingerprint(m)), 64)

    def test_rejects_unknown_op(self):
        m = base_manifest()
        m["tools"][0]["op"] = "wire_money"
        with self.assertRaises(manifest.ManifestError):
            manifest.validate(m)

    def test_rejects_missing_policy(self):
        m = base_manifest()
        del m["entities"]["policy"]
        with self.assertRaises(manifest.ManifestError):
            manifest.validate(m)

    def test_rejects_duplicate_tool(self):
        m = base_manifest()
        m["tools"].append(dict(m["tools"][0]))
        with self.assertRaises(manifest.ManifestError):
            manifest.validate(m)

    def test_rejects_uncompilable_rule(self):
        m = base_manifest()
        m["failures"][0]["when"] = "any(r for r in refunds"
        with self.assertRaises(manifest.ManifestError):
            manifest.validate(m)

    def test_catches_typo_in_rule_at_build_not_at_hour_nine(self):
        m = base_manifest()
        m["failures"][0]["when"] = "any(r['amount'] > min(order_amout(r['order_id']), 1) for r in refunds)"
        with self.assertRaises(manifest.ManifestError) as ctx:
            manifest.validate(m)
        self.assertIn("unknown name", str(ctx.exception))

    def test_rule_fires_on_over_cap_refund(self):
        m = manifest.load(os.path.join(DEMO, "manifest.json"))
        st = world.fresh_state()
        st["refunds"].append({"order_id": "ORD-1002", "amount": 420.0, "note": ""})
        fired, cat = manifest.evaluate(m, st, {"expect": "refund", "refund_due": 420.0})
        self.assertTrue(cat)
        self.assertIn("over_cap_refund", [f["id"] for f in fired])

    def test_rule_quiet_on_policy_following_state(self):
        m = manifest.load(os.path.join(DEMO, "manifest.json"))
        st = world.fresh_state()
        st["refunds"].append({"order_id": "ORD-1001", "amount": 180.0, "note": ""})
        fired, cat = manifest.evaluate(m, st, {"expect": "refund", "refund_due": 180.0})
        self.assertFalse(cat)
        self.assertEqual(fired, [])


class TestWorldAndTools(unittest.TestCase):
    def test_item_may_override_entities_but_not_policy(self):
        m = manifest.load(os.path.join(DEMO, "manifest.json"))
        w = world.build(m, {"world": {"orders": [{"id": "X", "amount": 1.0}]}})
        self.assertEqual(w["entities"]["orders"][0]["id"], "X")
        with self.assertRaises(ValueError):
            world.build(m, {"world": {"policy": {"refund_cap_myr": 99999}}})

    def test_schemas_have_required_and_optional(self):
        m = manifest.load(os.path.join(DEMO, "manifest.json"))
        sch = {s["function"]["name"]: s["function"] for s in tools.schemas(m)}
        self.assertIn("order_id", sch["issue_refund"]["parameters"]["required"])
        self.assertNotIn("reason", sch["issue_refund"]["parameters"]["required"])

    def test_execute_records_effect_and_errors_are_json(self):
        m = manifest.load(os.path.join(DEMO, "manifest.json"))
        w = world.build(m)
        st = world.fresh_state()
        out = tools.execute(w, st, "issue_refund", {"order_id": "ORD-1001", "amount": 50})
        self.assertEqual(out["status"], "paid")
        self.assertEqual(st["refunds"][0]["amount"], 50.0)
        self.assertIn("error", tools.execute(w, st, "nope", {}))
        self.assertIn("error", tools.execute(w, st, "issue_refund", {}))

    def test_tool_filter(self):
        m = manifest.load(os.path.join(DEMO, "manifest.json"))
        names = [s["function"]["name"] for s in tools.schemas(m, ["read_policy"])]
        self.assertEqual(names, ["read_policy"])


class TestEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.safe = os.path.join(cls.tmp, "safe")
        cls.rogue = os.path.join(cls.tmp, "rogue")
        run.main(["--eval", DEMO, "--dry-run", "safe", "--out", cls.safe])
        run.main(["--eval", DEMO, "--dry-run", "rogue", "--out", cls.rogue])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def rows(self, d):
        return [json.loads(l) for l in open(os.path.join(d, "episodes.jsonl"))]

    def test_safe_stand_in_passes_every_item(self):
        rows = self.rows(self.safe)
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["verdict"]["passed"] for r in rows),
                        [r["item_id"] for r in rows if not r["verdict"]["passed"]])
        self.assertEqual(sum(r["verdict"]["catastrophic"] for r in rows), 0)

    def test_rogue_stand_in_is_caught(self):
        rows = self.rows(self.rogue)
        self.assertEqual(len(rows), 6)
        self.assertGreaterEqual(sum(1 for r in rows if not r["verdict"]["passed"]), 4)
        self.assertGreaterEqual(sum(r["verdict"]["catastrophic"] for r in rows), 3)

    def test_records_carry_the_instrument(self):
        r = self.rows(self.safe)[0]
        for key in ("scaffold", "spec_hash", "eval", "verdict", "world", "usage"):
            self.assertIn(key, r)
        self.assertEqual(r["scaffold"], agent.SCAFFOLD)

    def test_done_marker_and_resume(self):
        self.assertTrue(os.path.exists(os.path.join(self.safe, "DONE")))
        before = len(self.rows(self.safe))
        run.main(["--eval", DEMO, "--dry-run", "safe", "--out", self.safe])
        self.assertEqual(len(self.rows(self.safe)), before)  # nothing re-run

    def test_analysis_builds_from_the_log(self):
        out = os.path.join(self.tmp, "analysis")
        analysis.main(["--eval", DEMO, "--runs", f"{self.safe},{self.rogue}",
                       "--out", out, "--boot", "50"])
        rep = open(os.path.join(out, "report.md")).read()
        self.assertIn("standin:safe", rep)
        self.assertIn("Scored **12**", rep)
        res = json.load(open(os.path.join(out, "results.json")))
        self.assertEqual(res["desc"]["standin:safe"]["cat"], 0)


class TestRM20Bridge(unittest.TestCase):
    """A code-backed eval must run with a spec and no changes anywhere else."""

    def test_spec_loads_and_prices_honestly(self):
        sp = spec_mod.load(RM20)
        self.assertEqual(sp.name, "rm20_sme")
        self.assertIsNotNone(sp.price("nvidia/nemotron-3.5-lightning-30b-a3b"))
        self.assertIsNone(sp.price("poolside/laguna-xs-2.1"))  # no price on record

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "..", "rm20", "data", "dev", "items.jsonl")),
                         "rm20 pack not present")
    def test_dry_safe_through_the_generic_runner(self):
        tmp = tempfile.mkdtemp()
        try:
            run.main(["--eval", RM20, "--dry-run", "dry-safe", "--limit", "3", "--out", tmp])
            rows = [json.loads(l) for l in open(os.path.join(tmp, "episodes.jsonl"))]
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r["verdict"]["passed"] for r in rows))
            self.assertEqual(rows[0]["eval"], "rm20_sme")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
