import pytest

from ml.intent_service import IntentInputError, IntentService


@pytest.fixture
def service():
    return IntentService()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Where can I update my photo?", "Question"),
        ("Not sure if this stays private", "Question"),
        ("Thanks a lot for the clear guide!", "Appreciation"),
        ("Please add a crop preview.", "Suggestion"),
        ("My upload keeps freezing.", "Complaint"),
        ("A photo from this morning.", "General"),
        ("This was not enjoyable.", "General"),
    ],
)
def test_intent_primary_categories_and_conservative_fallback(service, text, expected):
    result = service.analyze(text)
    assert result["primary_intent"] == expected
    assert result["engine"] == "ViblyRuleBasedIntent"
    assert result["engine_version"] == "1.0.0"
    assert result["engine_type"] == "deterministic_rule_based_baseline_not_trained_classifier"
    assert "author" not in str(result).casefold()


def test_independent_overlapping_cues_and_primary_precedence(service):
    suggestion = service.analyze("Could you add captions?")
    assert suggestion["primary_intent"] == "Suggestion"
    assert suggestion["additional_intents"] == ["Question"]
    assert suggestion["detected_intents"] == ["Question", "Suggestion"]

    question = service.analyze("Why does the upload keep freezing? Thanks for looking into this.")
    assert question["primary_intent"] == "Question"
    assert question["additional_intents"] == ["Complaint", "Appreciation"]
    assert question["detected_intents"] == ["Question", "Complaint", "Appreciation"]


def test_sentiment_words_alone_do_not_create_intent(service):
    assert service.analyze("I am happy.")["primary_intent"] == "General"
    assert service.analyze("This is terrible.")["primary_intent"] == "General"


def test_batch_order_and_empty_batch(service):
    results = service.analyze_batch(["Thanks!", "The image fails to load.", "Where is settings?"])
    assert [item["primary_intent"] for item in results] == ["Appreciation", "Complaint", "Question"]
    assert service.analyze_batch([]) == []


@pytest.mark.parametrize("value", [None, 10, [], b"hello", "", " \t\n", "bad\x00input", "x" * 5_001])
def test_invalid_inputs_are_rejected_without_echoing_text(service, value):
    with pytest.raises(IntentInputError) as error:
        service.analyze(value)
    assert "bad" not in str(error.value)
    assert "x" * 100 not in str(error.value)


def test_batch_validation_is_all_or_nothing_and_bounded(service):
    with pytest.raises(IntentInputError):
        service.analyze_batch(["valid", "  "])
    with pytest.raises(IntentInputError):
        service.analyze_batch(["ok"] * 1_001)
    with pytest.raises(IntentInputError):
        service.analyze_batch("not a batch")
