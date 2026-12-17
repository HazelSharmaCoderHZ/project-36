"""Lightweight VADER sentiment service; importing this module never starts Spark."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
import threading
from typing import Any, Sequence

ENGINE_NAME = "VADER"
MAX_TEXT_CHARACTERS = 5_000
MAX_BATCH_ITEMS = 1_000
POSITIVE_THRESHOLD = 0.05
NEGATIVE_THRESHOLD = -0.05


class SentimentInputError(ValueError):
    """Input validation failed without echoing submitted text."""


def _validate_text(text: Any) -> str:
    if not isinstance(text, str):
        raise SentimentInputError("Text must be a string.")
    if not text.strip():
        raise SentimentInputError("Text must not be empty or whitespace-only.")
    if len(text) > MAX_TEXT_CHARACTERS:
        raise SentimentInputError(f"Text exceeds the {MAX_TEXT_CHARACTERS}-character limit.")
    return text


def _label_from_compound(compound: float) -> str:
    if compound >= POSITIVE_THRESHOLD:
        return "positive"
    if compound <= NEGATIVE_THRESHOLD:
        return "negative"
    return "neutral"


class SentimentService:
    """Stateless, local three-class analysis backed by the VADER lexicon/rules.

    Scores are sentiment scores, not calibrated probabilities or confidence.
    Input text is passed through without lowercasing, punctuation removal,
    negation removal, or emoji stripping. No input is logged.
    """

    def __init__(self) -> None:
        self._analyzer = None
        self._analyzer_lock = threading.Lock()
        try:
            self._version = version("vaderSentiment")
        except PackageNotFoundError:
            self._version = "unavailable"

    @property
    def _vader(self):
        if self._analyzer is None:
            with self._analyzer_lock:
                if self._analyzer is None:
                    try:
                        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
                    except ImportError as error:
                        raise RuntimeError(
                            "VADER is not installed in this Python environment; install the pinned requirements."
                        ) from error
                    self._analyzer = SentimentIntensityAnalyzer()
        return self._analyzer

    @property
    def engine_info(self) -> dict[str, str]:
        return {
            "engine": ENGINE_NAME,
            "engine_version": self._version,
            "engine_type": "lexicon_and_rule_based_not_trained_classifier",
            "attribution": "Hutto & Gilbert (2014), VADER; C.J. Hutto's vaderSentiment Python package and bundled lexicons (MIT).",
        }

    def analyze(self, text: str) -> dict[str, Any]:
        """Analyze one string. Invalid input raises SentimentInputError."""
        text = _validate_text(text)
        scores = self._vader.polarity_scores(text)
        compound = float(scores["compound"])
        components = {
            "positive": float(scores["pos"]),
            "neutral": float(scores["neu"]),
            "negative": float(scores["neg"]),
        }
        if not -1.0 <= compound <= 1.0 or any(not 0.0 <= value <= 1.0 for value in components.values()):
            raise RuntimeError("VADER returned a score outside its documented range.")
        return {
            "label": _label_from_compound(compound),
            "compound": compound,
            "scores": components,
            **self.engine_info,
        }

    def analyze_batch(self, texts: Sequence[str]) -> list[dict[str, Any]]:
        """Analyze an ordered batch; validation is all-or-nothing and text is not logged."""
        if isinstance(texts, (str, bytes)) or not isinstance(texts, Sequence):
            raise SentimentInputError("Batch input must be a sequence of text strings.")
        if len(texts) > MAX_BATCH_ITEMS:
            raise SentimentInputError(f"Batch exceeds the {MAX_BATCH_ITEMS}-item limit.")
        validated = [_validate_text(text) for text in texts]
        return [self.analyze(text) for text in validated]


_default_service: SentimentService | None = None
_default_service_lock = threading.Lock()


def _get_default_service() -> SentimentService:
    global _default_service
    if _default_service is None:
        with _default_service_lock:
            if _default_service is None:
                _default_service = SentimentService()
    return _default_service


def analyze_text(text: str) -> dict[str, Any]:
    """Convenience interface for later FastAPI/BeforePost/CommentPilot use."""
    return _get_default_service().analyze(text)


def analyze_batch(texts: Sequence[str]) -> list[dict[str, Any]]:
    return _get_default_service().analyze_batch(texts)
