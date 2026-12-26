"""Unit tests for evaluation metrics and surface-similarity baselines."""

import unittest
from unittest.mock import Mock, patch
from contextlib import redirect_stdout
from io import StringIO

from intentdiff.baseline import MiniLMBaseline, TfidfCosineBaseline, compare_jaccard, jaccard_similarity
from intentdiff.evaluate import compute_metrics, evaluate_dataset, main
from intentdiff.schema import DecisionLabel


class TestEvaluate(unittest.TestCase):
    def test_minilm_cosine_threshold_and_case(self):
        encoder = Mock()
        encoder.encode.return_value = [[3, 0], [3, 4]]
        model = MiniLMBaseline(encoder)
        self.assertAlmostEqual(model.similarity("a", "b"), 0.6)
        self.assertEqual(model.compare("a", "b", 0.6).decision, DecisionLabel.PASS)
        blocked = model.compare("a", "b", 0.61, case_id="example")
        self.assertEqual(blocked.decision, DecisionLabel.BLOCK)
        self.assertEqual(blocked.case_id, "example")
        self.assertEqual(blocked.reasons[0].after, "0.6000")
        with self.assertRaises(ValueError):
            model.similarity(" ", "b")

    def test_minilm_lazy_cpu_load_and_reuse(self):
        with patch.dict("sys.modules", {"sentence_transformers": Mock()}) as modules:
            factory = modules["sentence_transformers"].SentenceTransformer
            factory.return_value.encode.return_value = [[0, 2], [1, 0]]
            model = MiniLMBaseline()
            factory.assert_not_called()
            self.assertEqual(model.similarity("a", "b"), 0.0)
            model.compare("a", "b")
            factory.assert_called_once_with("sentence-transformers/all-MiniLM-L6-v2", device="cpu")

    def test_missing_optional_package(self):
        with patch.dict("sys.modules", {"sentence_transformers": None}):
            with self.assertRaisesRegex(RuntimeError, "requirements-minilm"):
                MiniLMBaseline().load()

    def test_tfidf_fits_only_supplied_reference_text(self):
        reference = [{"original": "red bag", "rewrite": "blue bag"}]
        scoring = [{"id": "test", "category": "numeric", "gold": "BLOCK",
                    "original": "unseen red", "rewrite": "unseen blue"}]
        with self.assertRaisesRegex(ValueError, "fit_rows"):
            evaluate_dataset(scoring, "tfidf_cosine")
        model = TfidfCosineBaseline()
        with patch("intentdiff.evaluate.TfidfCosineBaseline", return_value=model):
            report = evaluate_dataset(scoring, "tfidf_cosine", fit_rows=reference)
        self.assertEqual(set(model._vectorizer.vocabulary_), {"red", "blue", "bag"})
        self.assertEqual([p["id"] for p in report["predictions"]], ["test"])

    def test_separate_scoring_requires_development_path(self):
        for extra in ([], ["--fit-data", "score.jsonl"]):
            with (
                patch("sys.argv", ["evaluate", "--data", "score.jsonl", *extra]),
                patch("intentdiff.evaluate.load_dataset") as load,
                patch("sys.stderr", StringIO()),
                self.assertRaises(SystemExit) as error,
            ):
                main()
            self.assertEqual(error.exception.code, 2)
            load.assert_not_called()

    def test_four_method_cli_with_fake_encoder(self):
        dev = [{"original": "blue bag", "rewrite": "black bag"}]
        scored = [{"id": "x", "category": "numeric", "gold": "BLOCK",
                   "original": "under INR 10", "rewrite": "under INR 20"}]
        encoder = Mock()
        encoder.encode.return_value = [[1, 0], [0, 1]]
        output = StringIO()
        with (
            patch("sys.argv", ["evaluate", "--data", "score.jsonl", "--fit-data", "dev.jsonl", "--minilm"]),
            patch("intentdiff.evaluate.load_dataset", side_effect=[scored, dev]),
            patch("intentdiff.evaluate.MiniLMBaseline", return_value=MiniLMBaseline(encoder)),
            patch.object(TfidfCosineBaseline, "fit", autospec=True, side_effect=TfidfCosineBaseline.fit) as fit,
            redirect_stdout(output),
        ):
            main()
        self.assertEqual(fit.call_count, 1)
        self.assertNotIn("sweep", output.getvalue().lower())
        self.assertEqual(fit.call_args.args[1], ["blue bag", "black bag"])
        encoder.encode.assert_called_once_with(["under INR 10", "under INR 20"], show_progress_bar=False)
        self.assertIn("rules jaccard tfidf_cosine minilm", " ".join(output.getvalue().split()))

    def test_compute_metrics_toy_confusion_matrix_with_review(self) -> None:
        # 6 cases:
        # 0: BLOCK -> BLOCK (TP)
        # 1: BLOCK -> PASS  (FN)
        # 2: BLOCK -> REVIEW (review_gold_block)
        # 3: PASS  -> PASS  (TN)
        # 4: PASS  -> BLOCK (FP)
        # 5: PASS  -> REVIEW (review_gold_pass)
        y_true = ["BLOCK", "BLOCK", "BLOCK", "PASS", "PASS", "PASS"]
        y_pred = ["BLOCK", "PASS", "REVIEW", "PASS", "BLOCK", "REVIEW"]

        m = compute_metrics(y_true, y_pred)
        self.assertEqual(m["N"], 6)
        self.assertEqual(m["TP"], 1)
        self.assertEqual(m["TN"], 1)
        self.assertEqual(m["FP"], 1)
        self.assertEqual(m["FN"], 1)
        self.assertEqual(m["review_gold_block"], 1)
        self.assertEqual(m["review_gold_pass"], 1)
        self.assertEqual(m["review_total"], 2)
        self.assertAlmostEqual(m["accuracy_all"], 2 / 6)
        self.assertAlmostEqual(m["precision_block"], 1 / 2)
        self.assertAlmostEqual(m["recall_block_all"], 1 / 3)
        self.assertAlmostEqual(m["coverage"], 4 / 6)
        self.assertAlmostEqual(m["unsafe_pass_rate"], 1 / 3)
        self.assertAlmostEqual(m["gate_capture"], 2 / 3)

    def test_compute_metrics_zero_denominators_return_none(self) -> None:
        m_empty = compute_metrics([], [])
        self.assertEqual(m_empty["N"], 0)
        self.assertIsNone(m_empty["accuracy_all"])
        self.assertIsNone(m_empty["precision_block"])
        self.assertIsNone(m_empty["recall_block_all"])
        self.assertIsNone(m_empty["coverage"])
        self.assertIsNone(m_empty["unsafe_pass_rate"])
        self.assertIsNone(m_empty["gate_capture"])

        # All PASS, predicted PASS -> gold_block=0 and TP+FP=0
        m_all_pass = compute_metrics(["PASS", "PASS"], ["PASS", "PASS"])
        self.assertEqual(m_all_pass["accuracy_all"], 1.0)
        self.assertIsNone(m_all_pass["precision_block"])
        self.assertIsNone(m_all_pass["recall_block_all"])
        self.assertIsNone(m_all_pass["unsafe_pass_rate"])
        self.assertIsNone(m_all_pass["gate_capture"])

    def test_jaccard_baseline_behavior(self) -> None:
        # "Hotels under INR 3000" vs "Hotels under INR 5000" -> 3/5 = 0.60 < 0.70 -> BLOCK
        score = jaccard_similarity("Hotels under INR 3000", "Hotels under INR 5000")
        self.assertAlmostEqual(score, 0.6)
        d_block = compare_jaccard("Hotels under INR 3000", "Hotels under INR 5000", threshold=0.70)
        self.assertEqual(d_block.decision, DecisionLabel.BLOCK)
        self.assertEqual(d_block.method, "jaccard_t0.70")

        # "Flights with no stops" vs "Flights without stops":
        # {flights, with, no, stops} & {flights, without, stops} = {flights, stops} (2/5 = 0.40) -> BLOCK
        # Identical query -> 1.0 >= 0.70 -> PASS
        d_pass = compare_jaccard("Hotels under INR 3000", "Hotels under INR 3000", threshold=0.70)
        self.assertEqual(d_pass.decision, DecisionLabel.PASS)

        with self.assertRaises(ValueError):
            jaccard_similarity("", "Hotels")

    def test_tfidf_cosine_baseline_behavior(self) -> None:
        unfitted = TfidfCosineBaseline()
        with self.assertRaises(ValueError):
            unfitted.similarity("Hotels under INR 3000", "Hotels under INR 3000")

        corpus = [
            "Hotels in Bengaluru under INR 3000 with parking",
            "Hotels in Bengaluru under INR 5000 with parking",
            "Wireless mouse under INR 1500",
        ]
        model = TfidfCosineBaseline().fit(corpus)

        # Identical query returns ~1.0
        self.assertAlmostEqual(
            model.similarity("Hotels in Bengaluru under INR 3000 with parking", "Hotels in Bengaluru under INR 3000 with parking"),
            1.0,
            places=5,
        )

        # Blank input raises ValueError
        with self.assertRaises(ValueError):
            model.similarity("   ", "Hotels in Bengaluru under INR 3000 with parking")
        with self.assertRaises(ValueError):
            model.similarity("Hotels in Bengaluru under INR 3000 with parking", "")

        # Numeric-only change on a longer query still yields high cosine similarity -> unsafe PASS at t=0.70
        orig = "Hotels in Bengaluru under INR 3000 with parking"
        rewr = "Hotels in Bengaluru under INR 5000 with parking"
        score = model.similarity(orig, rewr)
        self.assertGreaterEqual(score, 0.70)
        decision = model.compare(orig, rewr, threshold=0.70, case_id="T_NUM")
        self.assertEqual(decision.decision, DecisionLabel.PASS)
        self.assertEqual(decision.method, "tfidf_cosine_t0.70")
        self.assertEqual(decision.case_id, "T_NUM")


if __name__ == "__main__":
    unittest.main()
