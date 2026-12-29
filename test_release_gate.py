import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from release_gate import assess


class ReleaseTests(unittest.TestCase):
    def run_case(self, path, status):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, "-B", "release_gate.py", str(path), "--out", tmp],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, status, r.stderr)
            result = json.loads((Path(tmp)/"gate.json").read_text(encoding="utf8"))
            self.assertEqual(result["approved"],status == 0)
            self.assertEqual((Path(tmp)/"gate.txt").read_text(encoding="utf8").strip(),r.stdout.strip())
            return result

    def test_approved(self):
        d = self.run_case("fixtures/faithful.json",0)
        self.assertEqual(d["candidate"]["decision"],"PASS")

    def test_blocked(self):
        d = self.run_case("fixtures/regressed.json",1)
        self.assertEqual(d["baseline"]["decision"],"PASS")
        self.assertEqual({r["code"] for r in d["candidate"]["reasons"]},{"DROPPED","POLARITY_FLIPPED"})

    def test_review(self):
        d = self.run_case("fixtures/ambiguous.json",1)
        self.assertEqual(d["candidate"]["decision"],"REVIEW")

    def test_malformed(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"bad.json"
            for text in ("{", '{"candidate":"A","candidate":"B"}', "[]"):
                file.write_text(text)
                self.assertIn("error",self.run_case(file,1))

    def test_invalid_fields(self):
        for value in (" ",None,[],5,"x"*2001):
            self.assertFalse(assess(dict(original="no lid",baseline="no lid",candidate=value))["approved"])

    def test_engine_error(self):
        with patch("release_gate.compare",side_effect=RuntimeError("boom")):
            self.assertFalse(assess(dict(original="no lid",baseline="no lid",candidate="no lid"))["approved"])

    def test_inconsistent_pass(self):
        with patch("release_gate.compare") as fake:
            fake.return_value.to_dict.return_value = dict(decision="PASS",uncertainties=["unsupported"])
            self.assertFalse(assess(dict(original="no lid",baseline="no lid",candidate="no lid"))["approved"])

    def test_candidate_fixes_baseline(self):
        d = assess(dict(original="no lid",baseline="with lid",candidate="without lid"))
        self.assertEqual(d["baseline"]["decision"],"BLOCK")
        self.assertTrue(d["approved"])
