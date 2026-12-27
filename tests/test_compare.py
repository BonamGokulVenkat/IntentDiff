"""Unit tests for rule-based constraint comparison."""

from dataclasses import asdict
import json
import unittest

from intentdiff.compare import compare
from intentdiff.extract import extract
from intentdiff.schema import DecisionLabel, ReasonCode


class TestCompare(unittest.TestCase):
    def test_unsupported_high_units(self):
        for phrase in ("under 1.2 m high", "at most 120 centimeters high", "under 4 ft high"):
            with self.subTest(phrase=phrase):
                query = f"Shelf {phrase} with wheels"
                self.assertEqual(compare(query, "Shelf with wheels").decision, DecisionLabel.REVIEW)
                self.assertIn("height", extract(query).unresolved_fields)
                self.assertEqual(compare(query, "Shelf without wheels").decision, DecisionLabel.BLOCK)

    def test_unrecognized_negated_prices(self):
        for phrase in ("never less than", "not any less than"):
            with self.subTest(phrase=phrase):
                query = f"Blender {phrase} INR 3200 with lid"
                other = "Blender under INR 3200 with lid"
                self.assertEqual(compare(query, other).decision, DecisionLabel.REVIEW)
                self.assertEqual(compare(other, query).decision, DecisionLabel.REVIEW)
                result = extract(query)
                self.assertIn("budget", result.unresolved_fields)
                self.assertFalse(any(c.field == "budget" for c in result.constraints))
                self.assertEqual(compare(query, "Blender without lid").decision, DecisionLabel.BLOCK)

    def test_trailing_height_maximum(self):
        for suffix in ("at the most", "at most"):
            with self.subTest(suffix=suffix):
                query = f"Shelf 120 cm tall {suffix}"
                self.assertEqual(compare(query, "Shelf up to 120cm tall").decision, DecisionLabel.PASS)
                self.assertEqual(compare(query, "Shelf 120cm tall").decision, DecisionLabel.BLOCK)
                self.assertFalse(extract(query).unresolved_fields)
                self.assertEqual(extract(query).constraints[0].evidence, query[6:])

    def test_height_change_with_independent_dimension(self):
        for extra in ("width 60 cm", "90cm width", "adjustable height", "about 60 cm"):
            with self.subTest(extra=extra):
                d = compare(f"Shelf up to 120 cm tall, {extra}", f"Shelf under 120 cm tall, {extra}")
                self.assertEqual(d.decision, DecisionLabel.BLOCK)
                self.assertEqual((d.reasons[0].field, d.reasons[0].code), ("height", ReasonCode.OP_CHANGED))

    def test_unresolved_fields_serialize(self):
        result = extract("Shelf around 120 cm tall")
        self.assertEqual(json.loads(json.dumps(asdict(result)))["unresolved_fields"], ["height"])

    def test_height_suffix_does_not_consume_price_operator(self):
        d = compare("Shelf 120 cm tall at most ₹3000", "Shelf 120 cm tall under ₹3000")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertEqual([(r.field, r.code) for r in d.reasons], [("budget", ReasonCode.OP_CHANGED)])
        self.assertFalse(d.uncertainties)

    def test_strict_price_synonyms(self) -> None:
        original = "Can you find a blender for less than ₹3,200?"
        for rewrite in ("Blender under ₹3,200", "Blender under ₹3200", "Blender below 3200 INR"):
            with self.subTest(rewrite=rewrite):
                d = compare(original, rewrite)
                self.assertEqual(d.decision, DecisionLabel.PASS)
                self.assertEqual(d.source_constraints[0].op, "<")
                self.assertEqual(d.source_constraints[0].evidence, "less than ₹3,200")

    def test_price_cap_still_distinguishes_equality(self) -> None:
        d = compare("Blender less than ₹3,200", "Blender up to INR 3200")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertEqual((d.reasons[0].before, d.reasons[0].after), ("<", "<="))

    def test_negated_less_than_is_a_minimum(self) -> None:
        for phrase in ("no less than", "not less than"):
            query = f"Blender {phrase} ₹3,200"
            self.assertEqual(compare(query, "Blender at least INR 3200").decision, DecisionLabel.PASS)
            self.assertEqual(compare(query, "Blender under INR 3200").decision, DecisionLabel.BLOCK)
            self.assertFalse(extract(query).unresolved_fields)
            self.assertEqual(extract(query).constraints[0].op, ">=")

    def test_height_boundary_changes_despite_matching_exclusions(self) -> None:
        d = compare("Find a bookcase up to 120 cm tall without glass doors.",
                    "Bookcase under 120cm tall, no glass doors")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        reason, = d.reasons
        self.assertEqual((reason.code, reason.field), (ReasonCode.OP_CHANGED, "height"))
        self.assertEqual((reason.before, reason.after), ("<=", "<"))
        self.assertEqual(reason.evidence_before, "up to 120 cm tall")
        self.assertEqual(reason.evidence_after, "under 120cm tall")

    def test_inclusive_height_equivalents(self) -> None:
        for rewrite in ("Bookcase up to 120 cm tall", "Bookcase at most 120cm tall",
                        "Bookcase height up to 120 CM"):
            with self.subTest(rewrite=rewrite):
                d = compare("Bookcase up to 120 cm tall", rewrite)
                self.assertEqual(d.decision, DecisionLabel.PASS)
                height, = d.rewrite_constraints
                self.assertEqual((height.field, height.op, height.unit), ("height", "<=", "cm"))

    def test_unresolved_height_with_another_matching_constraint(self) -> None:
        for phrase in ("around 120 cm tall", "100-120 cm tall", "no taller than 120 cm",
                       "up to 1.2 m tall", "up to 120 cm", "height about 120cm",
                       "between 100 and 120 cm tall", "120cm tall or so"):
            with self.subTest(phrase=phrase):
                original = f"Bookcase {phrase} without glass doors"
                for rewrite in (original, "Bookcase under 120cm tall without glass doors"):
                    d = compare(original, rewrite)
                    self.assertEqual(d.decision, DecisionLabel.REVIEW)
                    self.assertEqual(d.reasons[0].code, ReasonCode.UNSUPPORTED)
                    self.assertTrue(d.uncertainties)

    def test_height_does_not_absorb_width_or_another_constraint(self) -> None:
        d = compare("Shelf with wheels and up to 120cm tall", "Shelf at most 120 cm high with wheels")
        self.assertEqual(d.decision, DecisionLabel.PASS)
        self.assertEqual({c.field for c in d.source_constraints}, {"height", "feature"})
        original = "Desk 90cm in width with wheels"
        d = compare(original, "Desk 90cm wide with wheels")
        self.assertEqual(d.decision, DecisionLabel.PASS)
        self.assertFalse(extract(original).unresolved_fields)
        self.assertFalse(d.uncertainties)
        self.assertFalse(any(c.field == "height" for c in d.source_constraints))

    def test_unresolved_height_does_not_hide_a_price_change(self) -> None:
        d = compare("Shelf around 120 cm tall under INR 3000", "Shelf under INR 4000")
        self.assertEqual(d.decision, DecisionLabel.BLOCK)
        self.assertEqual([r.field for r in d.reasons], ["budget"])

    def test_height_value_and_dropped_bound(self) -> None:
        for rewrite, code in (("Shelf under 100cm tall", ReasonCode.VALUE_CHANGED),
                              ("Shelf", ReasonCode.DROPPED)):
            with self.subTest(rewrite=rewrite):
                d = compare("Shelf under 120 cm tall", rewrite)
                self.assertEqual(d.decision, DecisionLabel.BLOCK)
                self.assertEqual((d.reasons[0].field, d.reasons[0].code), ("height", code))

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
