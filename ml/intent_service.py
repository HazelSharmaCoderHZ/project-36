"""Deterministic rule-based intent baseline; imports no Spark or ML models."""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Sequence

ENGINE_NAME = "ViblyRuleBasedIntent"
ENGINE_VERSION = "1.0.0"
MAX_TEXT_CHARACTERS = 5_000
MAX_BATCH_ITEMS = 1_000
INTENT_ORDER = ("Question", "Suggestion", "Complaint", "Appreciation", "General")
INTENT_CATEGORIES = INTENT_ORDER


class IntentInputError(ValueError):
    """Input validation failed without echoing submitted text."""


def _validate(text: Any) -> str:
    if not isinstance(text, str):
        raise IntentInputError("Comment text must be a string.")
    if not text.strip():
        raise IntentInputError("Comment text must not be empty or whitespace-only.")
    if len(text) > MAX_TEXT_CHARACTERS:
        raise IntentInputError(f"Comment text exceeds the {MAX_TEXT_CHARACTERS}-character limit.")
    if any(unicodedata.category(char) in {"Cc", "Cs"} and char not in "\n\t\r" for char in text):
        raise IntentInputError("Comment text contains unsupported control characters.")
    return text


# These cues identify communicative form and product experience. Sentiment
# polarity alone never creates a category.
_WH_QUESTION = re.compile(r"^\s*(?:what|why|how|when|where|who|which)\b", re.I)
_AUX_QUESTION = re.compile(
    r"^\s*(?:can|could|would|should|do|does|did|is|are|was|were|will|has|have|anyone|any way|not sure if|wondering if|is there|are there)\b",
    re.I,
)
_SUGGESTION_STRONG = re.compile(
    r"\b(?:please\s+(?:add|include|consider|support|provide|show|let|allow|move|keep|change|make|offer|enable)|"
    r"(?:could|would)\s+you\s+(?:add|include|support|provide|show|let|allow|move|keep|change|make|offer|enable)|"
    r"could\s+we\s+(?:get|have|add|include|support|provide|show|offer)|"
    r"consider\s+(?:adding|including|showing|letting|moving|keeping|offering|supporting)|"
    r"(?:i|we)'d\s+(?:suggest|recommend)|one\s+improvement\s*:?)\b",
    re.I,
)
_SUGGESTION_SOFT = re.compile(
    r"\b(?:maybe\s+(?:add|include|show|support|offer|move|let|allow|make)|how\s+about|"
    r"it\s+would\s+help|would\s+be\s+(?:nice|helpful)|might\s+work\s+better|"
    r"try\s+(?:adding|including|letting|moving|keeping|offering)|suggest(?:ion)?\s*:?)\b",
    re.I,
)
_COMPLAINT_STRONG = re.compile(
    r"\b(?:not\s+working|does\s+not\s+work|doesn't\s+work|won't\s+(?:load|save|open|upload)|"
    r"can't\s+(?:find|open|save|upload|use)|cannot\s+(?:find|open|save|upload|use)|"
    r"(?:keep(?:s)?|kept)\s+(?:crash\w*|freez\w*|fail\w*|disappear\w*|stopp\w*|reload\w*)|"
    r"(?:upload|search|image|comment|post|app|page|toggle|preview)\s+(?:fail\w*|crash\w*|freez\w*|disappear\w*)|"
    r"isn't\s+(?:loading|saving|working)|doesn't\s+save|doesn't\s+load|"
    r"(?:an?|the)\s+(?:bug|error|issue|problem)|takes\s+too\s+long|too\s+slow|"
    r"(?:post|image|photo|draft|search\s+results?)\s+(?:disappear\w*|vanish\w*)|"
    r"cut\s+off|became\s+blurry|turned\s+blurry|hard\s+to\s+(?:use|find|read)|difficult\s+to\s+(?:use|find|read)|"
    r"still\s+waiting|stopped\s+(?:working|loading|uploading|saving))\b",
    re.I,
)
_COMPLAINT_SOFT = re.compile(
    r"\b(?:frustrat\w*|disappoint\w*|trouble\s+(?:with|using)|missing\s+(?:my|the|a)\s+|"
    r"doesn't\s+feel\s+right|not\s+what\s+i\s+expected)\b",
    re.I,
)
_APPRECIATION_GRATITUDE = re.compile(
    r"\b(?:thank\s+you|thanks|thankful|grateful|appreciate|much\s+appreciated|kudos|cheers)\b",
    re.I,
)
_APPRECIATION_PRAISE = re.compile(
    r"\b(?:love\s+(?:this|that|how)|great\s+(?:work|update|job)|nice\s+work|well\s+done|"
    r"wonderful|excellent|brilliant|beautiful|helpful|useful|awesome|amazing|lovely|super\s+useful|"
    r"made\s+(?:posting|sharing|editing)\s+easier|looks\s+great)\b",
    re.I,
)


class IntentService:
    """A transparent linguistic-pattern baseline, not a trained intent model.

    Categories are detected independently. The primary label is the detected
    category with the strongest cue: strong suggestion/complaint/gratitude or
    WH-question cues score 3; their supporting cues score 2; broad question
    structure scores 2. Ties use the published order Question, Suggestion,
    Complaint, Appreciation. General is used only when no specific cue matches.
    """

    engine = ENGINE_NAME
    engine_version = ENGINE_VERSION
    engine_type = "deterministic_rule_based_baseline_not_trained_classifier"

    def analyze(self, text: str) -> dict[str, Any]:
        original = _validate(text)
        normalized = unicodedata.normalize("NFKC", original).casefold()
        evidence: dict[str, int] = {}

        if _WH_QUESTION.search(normalized):
            evidence["Question"] = 3
        elif _AUX_QUESTION.search(normalized):
            evidence["Question"] = 2
        if "?" in normalized:
            evidence["Question"] = max(evidence.get("Question", 0), 2)

        if _SUGGESTION_STRONG.search(normalized):
            evidence["Suggestion"] = 3
        elif _SUGGESTION_SOFT.search(normalized):
            evidence["Suggestion"] = 2

        if _COMPLAINT_STRONG.search(normalized):
            evidence["Complaint"] = 3
        elif _COMPLAINT_SOFT.search(normalized):
            evidence["Complaint"] = 2

        if _APPRECIATION_GRATITUDE.search(normalized):
            evidence["Appreciation"] = 3
        elif _APPRECIATION_PRAISE.search(normalized):
            evidence["Appreciation"] = 2

        if not evidence:
            return {
                "primary_intent": "General",
                "additional_intents": [],
                "detected_intents": ["General"],
                "engine": self.engine,
                "engine_version": self.engine_version,
                "engine_type": self.engine_type,
            }

        primary = min(
            evidence,
            key=lambda category: (-evidence[category], INTENT_ORDER.index(category)),
        )
        detected = [category for category in INTENT_ORDER[:-1] if category in evidence]
        return {
            "primary_intent": primary,
            "additional_intents": [category for category in detected if category != primary],
            "detected_intents": detected,
            "engine": self.engine,
            "engine_version": self.engine_version,
            "engine_type": self.engine_type,
        }

    def analyze_batch(self, texts: Sequence[str]) -> list[dict[str, Any]]:
        if isinstance(texts, (str, bytes)) or not isinstance(texts, Sequence):
            raise IntentInputError("Batch input must be a sequence of comment strings.")
        if len(texts) > MAX_BATCH_ITEMS:
            raise IntentInputError(f"Batch exceeds the {MAX_BATCH_ITEMS}-item limit.")
        validated = [_validate(text) for text in texts]
        return [self.analyze(text) for text in validated]


_default_service = IntentService()


def analyze_intent(text: str) -> dict[str, Any]:
    return _default_service.analyze(text)


def analyze_intent_batch(texts: Sequence[str]) -> list[dict[str, Any]]:
    return _default_service.analyze_batch(texts)
