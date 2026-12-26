"""Independent similarity baselines for IntentDiff."""

import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from intentdiff.schema import Decision, DecisionLabel, Reason, ReasonCode

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> set[str]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Input query must be a non-empty string.")
    return set(_TOKEN_RE.findall(text.lower()))


def jaccard_similarity(original: str, rewrite: str) -> float:
    """Compute token-level Jaccard similarity preserving negation and qualifier words."""
    tokens_a = _tokenize(original)
    tokens_b = _tokenize(rewrite)
    union = tokens_a | tokens_b
    if not union:
        return 0.0
    return len(tokens_a & tokens_b) / len(union)


def compare_jaccard(
    original: str,
    rewrite: str,
    threshold: float = 0.70,
    case_id: str | None = None,
) -> Decision:
    """Classify rewrite using Jaccard similarity threshold."""
    score = jaccard_similarity(original, rewrite)
    method = f"jaccard_t{threshold:.2f}"
    if score >= threshold:
        return Decision(
            decision=DecisionLabel.PASS,
            reasons=[],
            source_constraints=[],
            rewrite_constraints=[],
            uncertainties=[],
            method=method,
            case_id=case_id,
        )
    return Decision(
        decision=DecisionLabel.BLOCK,
        reasons=[
            Reason(
                code=ReasonCode.VALUE_CHANGED,
                field="jaccard_similarity",
                message=f"Jaccard similarity {score:.4f} is below threshold {threshold:.2f}",
                before=f"{threshold:.2f}",
                after=f"{score:.4f}",
            )
        ],
        source_constraints=[],
        rewrite_constraints=[],
        uncertainties=[],
        method=method,
        case_id=case_id,
    )


class _CosineBaseline:
    name: str

    def similarity(self, original: str, rewrite: str) -> float:
        raise NotImplementedError

    def compare(
        self,
        original: str,
        rewrite: str,
        threshold: float = 0.70,
        case_id: str | None = None,
    ) -> Decision:
        """Classify rewrite using cosine similarity threshold."""
        return self.classify(self.similarity(original, rewrite), threshold, case_id)

    def classify(self, score: float, threshold: float, case_id: str | None) -> Decision:
        method = f"{self.name}_t{threshold:.2f}"
        if score >= threshold:
            return Decision(
                decision=DecisionLabel.PASS,
                reasons=[],
                source_constraints=[],
                rewrite_constraints=[],
                uncertainties=[],
                method=method,
                case_id=case_id,
            )
        return Decision(
            decision=DecisionLabel.BLOCK,
            reasons=[
                Reason(
                    code=ReasonCode.VALUE_CHANGED,
                    field=f"{self.name}_similarity",
                    message=f"{self.name} similarity {score:.4f} is below threshold {threshold:.2f}",
                    before=f"{threshold:.2f}",
                    after=f"{score:.4f}",
                )
            ],
            source_constraints=[],
            rewrite_constraints=[],
            uncertainties=[],
            method=method,
            case_id=case_id,
        )


class MiniLMBaseline(_CosineBaseline):
    """Load one CPU encoder on demand, or accept an injected test encoder."""

    name = "minilm"
    model_id = "sentence-transformers/all-MiniLM-L6-v2"

    def __init__(self, encoder=None) -> None:
        self.encoder = encoder

    def load(self) -> None:
        if self.encoder is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError("Install requirements-minilm.txt to use MiniLM.") from exc
            self.encoder = SentenceTransformer(self.model_id, device="cpu")

    def similarity(self, original: str, rewrite: str) -> float:
        if any(not isinstance(q, str) or not q.strip() for q in (original, rewrite)):
            raise ValueError("Input query must be a non-empty string.")
        self.load()
        vectors = self.encoder.encode([original, rewrite], show_progress_bar=False)
        return float(cosine_similarity(vectors[:1], vectors[1:])[0, 0])


class TfidfCosineBaseline(_CosineBaseline):
    """TF-IDF cosine similarity baseline preserving negation words and single-digit numbers."""

    name = "tfidf_cosine"

    def __init__(self) -> None:
        self._vectorizer = TfidfVectorizer(
            lowercase=True,
            token_pattern=r"(?u)\b[a-z0-9]+\b",
            stop_words=None,
        )
        self._is_fitted = False

    def fit(self, texts: list[str]) -> "TfidfCosineBaseline":
        """Fit TF-IDF vocabulary and IDF weights on the reference corpus."""
        if not texts or not any(isinstance(t, str) and t.strip() for t in texts):
            raise ValueError("Reference corpus must contain at least one non-empty string.")
        self._vectorizer.fit(texts)
        self._is_fitted = True
        return self

    def similarity(self, original: str, rewrite: str) -> float:
        """Compute TF-IDF cosine similarity between original and rewrite queries."""
        if not self._is_fitted:
            raise ValueError("TfidfCosineBaseline must be fitted before calling similarity.")
        if (
            not isinstance(original, str)
            or not original.strip()
            or not isinstance(rewrite, str)
            or not rewrite.strip()
        ):
            raise ValueError("Input query must be a non-empty string.")
        vecs = self._vectorizer.transform([original, rewrite])
        return float(cosine_similarity(vecs[0], vecs[1])[0, 0])
