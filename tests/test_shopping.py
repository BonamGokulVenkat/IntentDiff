"""Offline shopping constraint regressions, independent of the model runtime."""

from decimal import Decimal
import unittest

from intentdiff.compare import compare
from intentdiff.extract import extract
from intentdiff.schema import DecisionLabel, ReasonCode


class ShoppingConstraints(unittest.TestCase):
    def assertEquivalent(self, source, rewrite):
        for a, b in ((source, rewrite), (rewrite, source)):
            with self.subTest(source=a, rewrite=b):
                result = compare(a, b)
                self.assertEqual(result.decision, DecisionLabel.PASS, result.to_dict())
                for c in result.source_constraints:
                    self.assertIn(c.evidence, a)

    def test_exclusions(self):
        for original, rewrite in [
            ("Jacket that doesn’t have a hood", "Hoodless jacket"),
            ("Raincoat that does not have a hood", "Raincoat with no hood"),
            ("Clock without a second hand", "Clock excluding second hand"),
            ("Bottle that has no straw", "Strawless bottle"),
            ("Skip leather shoes", "Leather-free shoes"),
            ("Leave out nonstick coatings", "Non-stick free pan"),
            ("Cereal must not contain sugar", "Sugar-free cereal"),
            ("Showers without the glass doors", "Showers no glass doors"),
        ]:
            self.assertEquivalent(original, rewrite)

    def test_complete_noun_and_verbatim_evidence(self):
        c, = extract("Clock WITHOUT  a second hand.").constraints
        self.assertEqual((c.value, c.evidence), ("second hand", "WITHOUT  a second hand"))
        self.assertEqual(compare("Without glass doors", "Without glass shelves").decision,
                         DecisionLabel.BLOCK)

    def test_reversal_addition_and_drop(self):
        a = "Coat under INR 2000 that doesn't have a hood"
        for before, after, code in [
            (a, "Coat under INR 2000 with a hood", ReasonCode.POLARITY_FLIPPED),
            (a, "Coat under INR 2000", ReasonCode.DROPPED),
            ("Coat under INR 2000", a, ReasonCode.ADDED),
        ]:
            decision = compare(before, after)
            self.assertEqual(decision.decision, DecisionLabel.BLOCK)
            self.assertEqual(decision.reasons[0].code, code)

    def test_units_and_boundaries(self):
        for source, rewrite in [
            ("At least 20,000 mAh", "20 Ah+"),
            ("Under 3000g", "< 3 kg"),
            ("With a weight of 3 kg", "3000 g"),
            ("At least 750 ml and has no straw", "≥0.75L, strawless"),
            ("No wider than 90 cm", "width <= 900 mm"),
            ("Width 0.9 m", "90cm wide"),
            ("Up to 120cm tall", "height ≤120cm"),
            ("₹4,500 or less", "<= INR 4500"),
            ("No less than INR 3200", "≥₹3,200"),
            ("At least 16 GB RAM", ">=16 GB RAM"),
            ("At least 4 stars", "≥4 stars"),
        ]:
            self.assertEquivalent(source, rewrite)

    def test_normalized_fields(self):
        r = extract("Width 50mm, 2Ah, 250g, 0.5L")
        self.assertEqual({c.field: (c.value, c.unit) for c in r.constraints}, {
            "width": (Decimal("5"), "cm"), "weight": (Decimal("0.25"), "kg"),
            "volume": (Decimal("500"), "ml"), "battery_capacity": (Decimal("2000"), "mAh"),
        })

    def test_changed_limits(self):
        for a, b in [("width ≤90cm", "width <90 cm"), ("under 3kg", "3000g or less"),
                     ("20Ah+", "20Ah"), ("750ml+", ">0.75L")]:
            with self.subTest(a=a):
                d = compare(a, b)
                self.assertEqual(d.decision, DecisionLabel.BLOCK)
                self.assertEqual(d.reasons[0].code, ReasonCode.OP_CHANGED)
                self.assertIn(d.reasons[0].evidence_before, a)
                self.assertIn(d.reasons[0].evidence_after, b)

    def test_ambiguous_measurements(self):
        for phrase, field in [("about 3kg", "weight"), ("2-3 kg", "weight"),
                              ("around 500ml", "volume"), ("under 20Ah+", "battery_capacity"),
                              ("roughly 50cm wide", "width"), ("under 3 lbs", "weight"),
                              ("never less than 3kg", "weight")]:
            with self.subTest(phrase=phrase):
                a = phrase + " with wheels"
                self.assertIn(field, extract(a).unresolved_fields)
                self.assertEqual(compare(a, "with wheels").decision, DecisionLabel.REVIEW)
                self.assertEqual(compare(a, "without wheels").decision, DecisionLabel.BLOCK)

    def test_ambiguous_exclusions(self):
        for a, b in [("No added sugar", "Sugar-free"), ("Not without a hood", "No hood"),
                     ("No straw or lid", "No straw"), ("Without sugar-free", "Without sugar")]:
            with self.subTest(a=a):
                self.assertEqual(compare(a, b).decision, DecisionLabel.REVIEW)
        self.assertEqual(compare("No added sugar under INR 500", "Sugar-free under INR 600").decision,
                         DecisionLabel.BLOCK)

    def test_only_known_suffixes(self):
        self.assertFalse(extract("Wireless headphones").constraints)
        self.assertEqual(compare("With wheels, unknown-free", "With wheels").decision,
                         DecisionLabel.REVIEW)
