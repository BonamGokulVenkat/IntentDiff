"""V2 development probes. No evaluation records."""
import unittest
from intentdiff.compare import compare
from release_gate import assess


class ShoppingV2(unittest.TestCase):
    def check(self, label, pairs):
        for a,b in pairs:
            for left,right in [(a,b),(b,a)]:
                with self.subTest(left=left,right=right):
                    d = compare(left,right)
                    self.assertEqual(d.decision.value,label,d.to_dict())
                    for text,items in [(left,d.source_constraints),(right,d.rewrite_constraints)]:
                        for c in items:
                            self.assertIn(c.evidence,text)

    def test_product(self):
        self.check("BLOCK",[("Mug under INR 300","Torch under INR 300"),
                            ("Black laptop","Black phone"),("cotton shirt","cotton jacket")])

    def test_color(self):
        self.check("BLOCK",[("Blue mug under INR 300","Red mug under INR 300"),
                            ("red backpack","backpack"),("no blue shirt","blue shirt")])

    def test_material(self):
        self.check("BLOCK",[("jug","ceramic jug"),("pure cotton towel","cotton towel"),
                            ("100% cotton shirt","cotton shirt"),("wool hat","silk hat")])

    def test_packages(self):
        self.check("BLOCK",[("six cups","six pieces"),("4-pack mugs","6-pack mugs"),
                            ("set of 5 bowls","5 bowls"),("box of 6 cups","6 cups")])

    def test_equivalent(self):
        self.check("PASS",[("ceramic mixing jug","ceramic mixing jug"),
                           ("beanie made from wool","wool material beanie"),
                           ("torch below INR 120","flashlight under INR 120"),
                           ("Set of 10 binder clips","10-pack binder clips"),
                           ("Fleece without a collar","collarless fleece"),
                           ("blue ceramic mug","ceramic mug in blue"),
                           ("bottle at least 1L","1000ml+ bottle")])

    def test_exact_input_needs_evidence(self):
        for text in ("glorpus","mug without","mug under","red or green mug",
                     "mug with lid without lid","mug under 3kg and over 4kg",
                     "wired wireless mouse","mug around 2L","mug under INR 500 ?!? xylotex"):
            self.check("REVIEW",[(text,text)])

    def test_unknown(self):
        self.check("REVIEW",[("xylotex mug under INR 300","mug under INR 300"),
                             ("mug without sugar","mug with no added sugar")])

    def test_confirmed_overrides_uncertain(self):
        self.check("BLOCK",[("xylotex blue mug","xylotex red mug"),
                            ("shirt under INR 900","shirt up to INR 900"),
                            ("jacket without collar","jacket with collar")])

    def test_gate(self):
        for candidate,approved in [("blue mug",True),("red mug",False),("blue mug florp",False)]:
            self.assertEqual(assess(dict(original="blue mug",baseline="blue mug",
                                         candidate=candidate))["approved"],approved)
