"""Fresh development probes for missed constraints and release behavior."""

from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch

from intentdiff.cli import main
from intentdiff.compare import compare
from intentdiff.schema import DecisionLabel, ReasonCode


class ReleaseReview(unittest.TestCase):
    def test_unsupported_second_filter(self):
        for extra in ("under EUR 40", "under 50 USD", "below £12", "made of titanium", "genuine leather",
                      "must be waterproof", "titanium only", "under 4kg except on weekends", "between 8 and 12 inches", "under 7 oz"):
            with self.subTest(extra=extra):
                base = "Bag with zipper"
                result = compare(base + ", " + extra, base)
                self.assertEqual(result.decision, DecisionLabel.REVIEW)
                self.assertTrue(result.uncertainties)
                self.assertIn(extra, result.reasons[0].message)

    def test_reordered_range_explanations(self):
        d = compare("at least 4kg and under 9kg", "under 8kg and at least 5kg")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertEqual({(r.code, r.evidence_before, r.evidence_after) for r in d.reasons}, {
            (ReasonCode.VALUE_CHANGED, "under 9kg", "under 8kg"),
            (ReasonCode.VALUE_CHANGED, "at least 4kg", "at least 5kg"),
        })
        d = compare("at least 4kg and under 9kg", "under 8kg")
        self.assertEqual({(r.code, r.evidence_before) for r in d.reasons}, {
            (ReasonCode.VALUE_CHANGED, "under 9kg"), (ReasonCode.DROPPED, "at least 4kg"),
        })

    def test_invalid_partial_numbers(self):
        for expr, other in [("1/2 L", "2L"), ("2 x 500ml", "500ml"),
                            (".5 L", "5 L"), ("2–4 kg", "4 kg"),
                            ("1 kg to 3 kg", "3 kg"), ("1.5–2.5 kg", "2.5 kg")]:
            with self.subTest(expr=expr):
                d = compare("With lid, " + expr, "With lid, " + other)
                self.assertEqual(d.decision, DecisionLabel.REVIEW)

    def test_negation_scope(self):
        for text in ("no strap, buckle or clasp", "no strap and buckle", "no strap, buckle",
                     "no strap except on weekends", "not without a strap"):
            with self.subTest(text=text):
                self.assertEqual(compare(text, "no strap").decision, DecisionLabel.REVIEW)

    def test_nested_and_negated_features(self):
        d = compare("Jobs with benefits, not remote", "Jobs with benefits")
        self.assertEqual(d.decision, DecisionLabel.REVIEW)
        self.assertFalse(any(c.value == "remote" for c in d.source_constraints))
        self.assertEqual(compare("Bag with a wool-free cover", "Wool-free bag").decision,
                         DecisionLabel.REVIEW)
        self.assertEqual(compare("Bottle no cap, under 1L", "Bottle under 1000ml without cap").decision,
                         DecisionLabel.PASS)

    def test_requirement_evidence(self):
        d = compare("Case with feet, must include a latch", "Case with feet")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertEqual(d.reasons[0].code, ReasonCode.DROPPED)
        self.assertEqual(d.reasons[0].evidence_before, "must include a latch")

    def test_repetition_is_idempotent(self):
        for a, b in [("no wheels, no wheels", "no wheels"),
                     ("at least 5kg and at least 5000g", "at least 5kg")]:
            self.assertEqual(compare(a, b).decision, DecisionLabel.PASS)

    def test_conflicts_only_quarantine_the_affected_key(self):
        for a, b in [("no wheels with wheels", "with wheels"),
                     ("under 4kg and over 6kg", "under 4kg")]:
            with self.subTest(a=a):
                self.assertEqual(compare(a, b).decision, DecisionLabel.REVIEW)
                d = compare(a + ", under INR 90", b + ", under INR 80")
                self.assertEqual(d.decision, DecisionLabel.BLOCK)
                self.assertEqual([r.field for r in d.reasons], ["budget"])
                self.assertTrue(d.uncertainties)

    def test_independent_polarity_flip_and_unsupported_currency(self):
        d = compare("Boots without laces, under €90", "Boots with laces")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertTrue(d.uncertainties)
        self.assertEqual(d.reasons[0].evidence_before, "without laces")
        self.assertEqual(d.reasons[0].evidence_after, "with laces")

    def test_comparison_cli_exit_status(self):
        for original, rewrite, label, status in [
            ("no zipper", "without zipper", "PASS", 0),
            ("no zipper", "with zipper", "BLOCK", 1),
            ("boots", "boots", "REVIEW", 3),
        ]:
            with self.subTest(label=label), redirect_stdout(StringIO()) as out, patch(
                "sys.argv", ["intentdiff", "--original", original, "--rewrite", rewrite]
            ):
                self.assertEqual(main(), status)
                self.assertEqual(json.loads(out.getvalue())["decision"], label)
