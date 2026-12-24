"""Unit tests for rule-based constraint extraction."""

from decimal import Decimal
import unittest

from intentdiff.extract import extract


class TestExtract(unittest.TestCase):
    def test_strict_lt_vs_inclusive_lte(self) -> None:
        r_lt = extract("Hotels under INR 3000")
        r_lte = extract("Hotels at most INR 3000")
        self.assertEqual(len(r_lt.constraints), 1)
        self.assertEqual(len(r_lte.constraints), 1)
        self.assertEqual(r_lt.constraints[0].op, "<")
        self.assertEqual(r_lte.constraints[0].op, "<=")
        self.assertEqual(r_lt.constraints[0].value, Decimal("3000"))
        self.assertEqual(r_lt.constraints[0].unit, "INR")

    def test_inclusive_cap_synonyms(self) -> None:
        r1 = extract("Hotels at most INR 3000")
        r2 = extract("Hotels up to INR 3000")
        self.assertEqual(r1.constraints[0].op, "<=")
        self.assertEqual(r2.constraints[0].op, "<=")
        self.assertEqual(r1.constraints[0].value, r2.constraints[0].value)
        self.assertEqual(r1.constraints[0].comparison_key(), r2.constraints[0].comparison_key())

    def test_exclusion_synonyms(self) -> None:
        r1 = extract("Flights with no stops")
        r2 = extract("Flights without stops")
        self.assertEqual(len(r1.constraints), 1)
        self.assertEqual(len(r2.constraints), 1)
        self.assertEqual(r1.constraints[0].polarity, "exclude")
        self.assertEqual(r2.constraints[0].polarity, "exclude")
        self.assertEqual(r1.constraints[0].comparison_key(), r2.constraints[0].comparison_key())

    def test_quantities_and_units(self) -> None:
        r_ram = extract("Laptops with 16 GB RAM")
        self.assertEqual(len(r_ram.constraints), 1)
        self.assertEqual((r_ram.constraints[0].field, r_ram.constraints[0].value, r_ram.constraints[0].unit), ("ram", Decimal("16"), "GB"))

        r_storage = extract("Laptops with 512 GB storage")
        self.assertEqual(len(r_storage.constraints), 1)
        self.assertEqual((r_storage.constraints[0].field, r_storage.constraints[0].value, r_storage.constraints[0].unit), ("storage", Decimal("512"), "GB"))

        r_rooms = extract("Apartments with 2 rooms")
        self.assertEqual(len(r_rooms.constraints), 1)
        self.assertEqual((r_rooms.constraints[0].field, r_rooms.constraints[0].value, r_rooms.constraints[0].unit), ("rooms", Decimal("2"), "rooms"))

        r_stars = extract("Hotels at least 4 stars")
        self.assertEqual(len(r_stars.constraints), 1)
        self.assertEqual((r_stars.constraints[0].field, r_stars.constraints[0].op, r_stars.constraints[0].value, r_stars.constraints[0].unit), ("rating", ">=", Decimal("4"), "stars"))

        r_salary = extract("Remote jobs at least 1200000 INR")
        fields = {c.field: c for c in r_salary.constraints}
        self.assertIn("budget", fields)
        self.assertEqual((fields["budget"].op, fields["budget"].value, fields["budget"].unit), (">=", Decimal("1200000"), "INR"))
        self.assertIn("feature", fields)
        self.assertEqual(fields["feature"].value, "remote")

    def test_location_alias_and_word_order(self) -> None:
        r1 = extract("Data analyst jobs in Bangalore")
        r2 = extract("Bengaluru apartments")
        self.assertEqual(r1.constraints[0].field, "location")
        self.assertEqual(r1.constraints[0].value, "bengaluru")
        self.assertEqual(r2.constraints[0].field, "location")
        self.assertEqual(r2.constraints[0].value, "bengaluru")

    def test_polarity_distinction(self) -> None:
        r_excl = extract("Flights without layovers")
        r_req = extract("Flights with layovers")
        self.assertEqual(r_excl.constraints[0].polarity, "exclude")
        self.assertEqual(r_req.constraints[0].polarity, "require")
        self.assertEqual(r_excl.constraints[0].value, "layovers")
        self.assertEqual(r_req.constraints[0].value, "layovers")

    def test_contradictory_rules_populate_unresolved(self) -> None:
        r_num = extract("Hotels under INR 2000 and over INR 5000")
        self.assertTrue(any("contradiction" in u for u in r_num.unresolved))

        r_feat = extract("Flights with layovers without layovers")
        self.assertTrue(any("contradiction" in u for u in r_feat.unresolved))

    def test_ambiguous_subjective_populates_unresolved(self) -> None:
        r1 = extract("Running shoes not too expensive")
        r2 = extract("Lunch spots near my office")
        self.assertTrue(len(r1.unresolved) >= 1)
        self.assertTrue(len(r2.unresolved) >= 1)

    def test_empty_or_whitespace_raises(self) -> None:
        for bad in ("", "   ", "\t\n"):
            with self.assertRaises(ValueError):
                extract(bad)

    def test_bare_noun_returns_empty_constraints_and_unresolved(self) -> None:
        res = extract("Hotels")
        self.assertEqual(res.constraints, [])
        self.assertEqual(res.unresolved, [])


if __name__ == "__main__":
    unittest.main()
