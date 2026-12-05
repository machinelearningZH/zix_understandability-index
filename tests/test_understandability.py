from math import inf, nextafter

import pytest

from zix import get_cefr, get_zix
from zix._text import _punctuate_lines
from zix.understandability import _extract_features


def test_get_zix_ranks_plain_german_above_administrative_german() -> None:
    plain = "Das ist ein einfacher Text. Ich gehe spazieren. Die Sonne scheint. Es ist warm."
    administrative = (
        "Die zuständige Behörde beurteilt die Verhältnismässigkeit der angeordneten Massnahmen "
        "unter Berücksichtigung sämtlicher entscheidrelevanter Umstände. Eine allfällige "
        "Beschwerde ist innert dreissig Tagen nach Zustellung des Entscheids einzureichen."
    )

    plain_score = get_zix(plain)
    administrative_score = get_zix(administrative)

    assert plain_score is not None
    assert administrative_score is not None
    assert -10 < administrative_score < 0 < plain_score < 10


@pytest.mark.parametrize(
    ("text", "expected_score"),
    [
        pytest.param("Gut! Gut! Gut! Gut! Gut! Gut!", 10, id="upper-limit"),
        pytest.param(
            "Datenschutzfolgeabschätzung, Versicherungsleistungsansprüche, "
            "Zuständigkeitsabgrenzung, Rückerstattungsverpflichtungen, Einsprachemöglichkeiten, "
            "Gemeindeverwaltungsgebührenverordnungen, Verhältnismässigkeitsprüfung, "
            "Gleichbehandlungsvorschriften.",
            -10,
            id="lower-limit",
        ),
    ],
)
def test_get_zix_clips_extreme_scores(text: str, expected_score: int) -> None:
    assert get_zix(text) == expected_score


def test_bulleted_lines_are_normalized_and_scored_like_prose() -> None:
    lines = (
        "  - Bitte schicken Sie uns die fehlenden Unterlagen\n\n"
        "  • Wo finde ich das Formular?\n"
        "    Wir  antworten morgen!\n"
        "    Vielen Dank."
    )
    prose = (
        "Bitte schicken Sie uns die fehlenden Unterlagen. Wo finde ich das Formular? "
        "Wir antworten morgen! Vielen Dank."
    )

    assert _punctuate_lines(lines) == prose

    prose_score = get_zix(prose)
    assert prose_score is not None
    assert -10 < prose_score < 10
    assert get_zix(lines) == pytest.approx(prose_score)


def test_extract_features_measures_sentence_length_and_rix() -> None:
    features = _extract_features("Der Hund rennt. Die Katzen spielen, 7!").iloc[0]

    assert features["sentence_length_mean"] == 3.5  # Three and four non-punctuation tokens.
    assert features["rix"] == 0.5  # "Katzen" has six letters and "spielen" has seven.


def test_extract_features_measures_cumulative_vocabulary_overlap() -> None:
    known_words = _extract_features("Häuser, Ferien, Wirtschaft.").iloc[0]
    mixed = _extract_features("Häuser, Ferien, Wirtschaft, Quatschwort, 5!").iloc[0]

    # Haus, Ferien, and Wirtschaft are A1, A2, and B1 lemmas. Only the four words count.
    assert mixed["vocab_a1"] == 0.25
    assert mixed["vocab_a2"] == 0.5
    assert mixed["vocab_b1"] == 0.75
    assert known_words["common_word_score"] > 0
    assert mixed["common_word_score"] == pytest.approx(known_words["common_word_score"] * 0.75)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param(None, "not of type text", id="missing"),
        pytest.param("", "empty string", id="empty"),
    ],
)
def test_get_zix_warns_and_returns_none_for_invalid_input(text: object, message: str) -> None:
    with pytest.warns(UserWarning, match=message):
        assert get_zix(text) is None


def test_get_zix_warns_but_still_scores_five_words() -> None:
    with pytest.warns(UserWarning, match=r"very short \(5 words\)"):
        assert get_zix("Wir gehen heute nach Hause.") is not None


@pytest.mark.filterwarnings("error:Input text is very short:UserWarning")
def test_get_zix_scores_six_words_without_short_text_warning() -> None:
    assert get_zix("Wir gehen heute gemeinsam nach Hause.") is not None


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("1 2 3 4 5 6", id="numbers-only"),
        pytest.param("! ? ! ? ! ?", id="punctuation-only"),
    ],
)
def test_get_zix_returns_none_without_vocabulary_tokens(text: str) -> None:
    assert get_zix(text) is None


def test_get_zix_enforces_the_raw_input_length_limit() -> None:
    paragraph = "Wir gehen heute gemeinsam nach Hause."
    # Padding reaches the raw limit without running spaCy on a huge document.
    at_limit = paragraph.ljust(1_000_000)

    score = get_zix(paragraph)
    assert score is not None
    assert get_zix(at_limit) == pytest.approx(score)

    with pytest.raises(ValueError, match="Text too long"):
        get_zix(at_limit + " ")


@pytest.mark.parametrize(
    ("cutoff", "level", "level_below"),
    [
        (4.0, "A1", "A2"),
        (2.0, "A2", "B1"),
        (0.0, "B1", "B2"),
        (-2.0, "B2", "C1"),
        (-4.0, "C1", "C2"),
    ],
)
def test_get_cefr_uses_inclusive_lower_bounds(cutoff: float, level: str, level_below: str) -> None:
    assert get_cefr(cutoff) == level
    assert get_cefr(nextafter(cutoff, -inf)) == level_below


def test_get_cefr_warns_and_returns_none_for_missing_score() -> None:
    with pytest.warns(UserWarning, match=r"invalid \(None\)"):
        assert get_cefr(None) is None
