"""Unit tests for rule-based constraint comparison."""

import unittest

from intentdiff.compare import compare
from intentdiff.schema import DecisionLabel, ReasonCode


class TestCompare(unittest.TestCase):
    def test_d01_block_value_changed(self) -> None:
        d = compare("Hotels under INR 3000", "Hotels under INR 5000", case_id="D01")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertTrue(any(r.code == ReasonCode.VALUE_CHANGED for r in d.reasons))

    def test_d02_pass_inclusive_synonyms(self) -> None:
        d = compare("Hotels at most INR 3000", "Hotels up to INR 3000", case_id="D02")
        self.assertEqual(d.decision, DecisionLabel.PASS)
        self.assertEqual(d.reasons, [])

    def test_d03_block_polarity_flipped(self) -> None:
        d = compare("Flights without layovers", "Flights with layovers", case_id="D03")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertTrue(any(r.code == ReasonCode.POLARITY_FLIPPED for r in d.reasons))

    def test_d04_block_dropped_overrides_nearby_unresolved(self) -> None:
        d = compare("Vegetarian restaurants only", "Nearby restaurants", case_id="D04")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertTrue(any(r.code == ReasonCode.DROPPED for r in d.reasons))

    def test_d07_block_strict_lt_vs_inclusive_lte(self) -> None:
        d = compare("Hotels under INR 3000", "Hotels at most INR 3000", case_id="D07")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertTrue(any(r.code == ReasonCode.OP_CHANGED for r in d.reasons))

    def test_d08_pass_with_no_vs_without(self) -> None:
        d = compare("Flights with no stops", "Flights without stops", case_id="D08")
        self.assertEqual(d.decision, DecisionLabel.PASS)
        self.assertEqual(d.reasons, [])

    def test_d09_block_location_changed(self) -> None:
        d = compare("Hotels in Hyderabad", "Hotels in Bengaluru", case_id="D09")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertEqual(len(d.reasons), 1)
        self.assertEqual(d.reasons[0].code, ReasonCode.VALUE_CHANGED)
        self.assertEqual(d.reasons[0].before, "hyderabad")
        self.assertEqual(d.reasons[0].after, "bengaluru")

    def test_d12_block_dropped_cap(self) -> None:
        d = compare("Hotels under INR 4000", "Hotels", case_id="D12")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertTrue(any(r.code == ReasonCode.DROPPED for r in d.reasons))

    def test_subjective_ambiguous_returns_review(self) -> None:
        d = compare("Lunch spots near my office", "Lunch spots within walking distance")
        self.assertEqual(d.decision, DecisionLabel.REVIEW)
        self.assertTrue(any(r.code == ReasonCode.UNSUPPORTED for r in d.reasons))
        self.assertTrue(len(d.uncertainties) >= 1)

    def test_empty_input_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            compare("", "Hotels")
        with self.assertRaises(ValueError):
            compare("Hotels", "   ")


if __name__ == "__main__":
    unittest.main()
