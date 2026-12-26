import unittest
from decimal import Decimal

from intentdiff.catalogue import preview
from intentdiff.compare import compare
from intentdiff.extract import extract


class TestCatalogue(unittest.TestCase):
    def test_handles_flip_and_cap_drop(self):
        original = "Laptop sleeve without handles under INR 2000"
        rewrite = "Laptop sleeve with handles"
        result = preview(original, rewrite)
        self.assertEqual(result["left"], ["Slim"])
        self.assertEqual(result["entered"], ["Carry", "Pro"])
        self.assertEqual(result["original"]["unknown"], ["Sample"])
        self.assertEqual(result["rewrite"]["unknown"], ["Sample"])
        self.assertEqual({r.code.value for r in compare(original, rewrite).reasons},
                         {"DROPPED", "POLARITY_FLIPPED"})

    def test_boundary_and_evidence(self):
        for phrase, op in [("under ₹2,000", "<"), ("at most ₹ 2,000", "<="),
                           ("under₹2000", "<"), ("at least ₹2,000", ">="),
                           ("below 2000 INR", "<"), ("up to INR 2000", "<="),
                           ("₹2000", "=="), ("over ₹1,999.50", ">")]:
            with self.subTest(phrase=phrase):
                budget, = extract(phrase).constraints
                self.assertEqual((budget.op, budget.unit, budget.evidence), (op, "INR", phrase))
                self.assertEqual(budget.value, Decimal("1999.50" if op == ">" else "2000"))
        result = preview("Laptop sleeve under ₹2,000", "Laptop sleeve at most ₹2,000")
        self.assertEqual(result["entered"], ["Edge"])
        self.assertEqual(result["left"], [])

    def test_unknown_never_counts_as_a_change(self):
        products = [{"id": "a", "category": "laptop_sleeve", "handles": False},
                    {"id": "b", "category": "laptop_sleeve", "price_inr": 999},
                    {"id": "c", "category": "bag", "price_inr": 999, "handles": False}]
        result = preview("Laptop sleeves without handles under ₹2,000", "Laptop sleeves", products)
        self.assertEqual(result["original"]["unknown"], ["a", "b"])
        self.assertEqual(result["rewrite"]["excluded"], ["c"])
        self.assertEqual(result["entered"], [])

    def test_price_only_and_missing_category(self):
        products = [{"id": "x", "price_inr": 2000, "category": "laptop_sleeve"},
                    {"id": "y", "price_inr": 2000}]
        for phrase in ("₹2000", "at least ₹2000", "over ₹1,999.99"):
            with self.subTest(phrase=phrase):
                result = preview(f"Laptop sleeve {phrase}", "Laptop sleeve over ₹2000", products)
                self.assertEqual(result["original"]["matches"], ["x"])
                self.assertEqual(result["original"]["unknown"], ["y"])
                self.assertEqual(result["left"], ["x"])

    def test_unsupported_filters(self):
        for query in ("Laptop sleeve with pockets", "Laptop sleeves in Pune",
                      "Laptop sleeve under ₹2000 or with handles", "Red laptop sleeve under ₹2000",
                      "Laptop sleeve with handles without handles", "Phones under ₹2000"):
            with self.subTest(query=query):
                result = preview(query, "Laptop sleeve with handles")
                self.assertTrue(result["original"]["unsupported"])
                self.assertFalse(result["original"]["matches"])
                self.assertFalse(result["entered"])
