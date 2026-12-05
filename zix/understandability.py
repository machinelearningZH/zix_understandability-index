import warnings
from functools import cache
from importlib.resources import files
from pickle import load
from statistics import mean
from typing import TYPE_CHECKING

import pandas as pd
import spacy
from spacy.language import Language
from spacy.tokens import Doc

from ._text import _add_vocabulary_scores, _punctuate_lines, _vocabulary_token_count

if TYPE_CHECKING:
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

# Feature order must match the fitted scaler and model from 04_create_zix.ipynb.
FEATURES = (
    "sentence_length_mean",
    "rix",
    "vocab_a1",
    "vocab_a2",
    "vocab_b1",
    "common_word_score",
)

# Score calibration and CEFR cutoffs are coupled and must stay in sync.
SCORE_SCALE = 2.0
SCORE_OFFSET = 5.5
SCORE_MIN = -10.0
SCORE_MAX = 10.0
CEFR_THRESHOLDS: tuple[tuple[float, str], ...] = (
    (4.0, "A1"),
    (2.0, "A2"),
    (0.0, "B1"),
    (-2.0, "B2"),
    (-4.0, "C1"),
)
CEFR_LOWEST = "C2"

SHORT_TEXT_WORD_THRESHOLD = 5
# spaCy's default max_length (1,000,000 characters) roughly corresponds to 10 GB RAM.
MAX_TEXT_LENGTH = 1_000_000


@cache
def _load_model_artifacts() -> tuple["StandardScaler", "Ridge"]:
    """Load the bundled fitted scaler and Ridge regressor."""
    data_dir = files("zix").joinpath("data")
    with data_dir.joinpath("standard_scaler.pkl").open("rb") as f:
        scaler = load(f)  # noqa: S301 - bundled package-owned model artifact
    with data_dir.joinpath("ridge_regressor.pkl").open("rb") as f:
        clf = load(f)  # noqa: S301 - bundled package-owned model artifact
    return scaler, clf


@Language.component("additional_metrics")
def _additional_metrics(doc: Doc) -> Doc:
    """Add all necessary linguistic metrics to doc.user_data."""
    doc_len = _vocabulary_token_count(doc)
    if doc_len == 0:
        doc.user_data.update(dict.fromkeys(FEATURES))
        return doc

    sentence_lengths = [sum(1 for token in sent if not token.is_punct) for sent in doc.sents]
    if not sentence_lengths:
        doc.user_data.update(dict.fromkeys(FEATURES))
        return doc

    _add_vocabulary_scores(doc, doc_len)
    doc.user_data["sentence_length_mean"] = mean(sentence_lengths)

    # Simplified ZIX-specific RIX (tokens > 6 chars per sentence, without filtering
    # punctuation or apostrophes). Kept intentionally for score stability (Issue #6);
    # diverges from TextDescriptives used during training and Anderson (1983).
    long_words = sum(1 for token in doc if len(token) > 6)
    doc.user_data["rix"] = long_words / len(sentence_lengths)

    return doc


@cache
def _load_nlp_pipeline() -> Language:
    """Load the German spaCy pipeline with only the components needed for ZIX."""
    try:
        nlp = spacy.load(
            "de_core_news_sm",
            exclude=["ner", "attribute_ruler", "morphologizer", "tagger"],
        )
    except OSError as exc:
        msg = (
            "spaCy model 'de_core_news_sm' is not installed. "
            "Reinstall 'zix' or install 'de_core_news_sm'."
        )
        raise RuntimeError(msg) from exc
    nlp.add_pipe("additional_metrics")
    return nlp


def _extract_features(text: str) -> pd.DataFrame:
    """Extract syntactical and semantic features from text."""
    doc = _load_nlp_pipeline()(text)
    row_features = {feature: doc.user_data[feature] for feature in FEATURES}
    return pd.DataFrame.from_dict(row_features, orient="index").T


def _calculate_score(data: pd.DataFrame) -> float:
    """Calculate the understandability of a text based on its features."""
    scaler, clf = _load_model_artifacts()
    scaled = scaler.transform(data)
    understandability = 1 - clf.predict(scaled)[0]

    score = float(understandability * SCORE_SCALE + SCORE_OFFSET)
    return max(SCORE_MIN, min(SCORE_MAX, score))


def get_zix(text: str) -> float | None:
    """Get an understandability score from a German text.

    Args:
        text: The text to be analyzed.

    Returns:
        The understandability score in [-10.0, 10.0], or None if the input is
        not a string, empty, or contains no scorable vocabulary tokens.

    Raises:
        ValueError: If ``text`` exceeds ``MAX_TEXT_LENGTH`` characters.
    """
    if not isinstance(text, str):
        warnings.warn("The given value is not of type text. Returning None.", stacklevel=1)
        return None

    if text == "":
        warnings.warn("Input is an empty string.", stacklevel=1)
        return None

    word_count = len(text.split())
    if word_count <= SHORT_TEXT_WORD_THRESHOLD:
        warnings.warn(
            f"Input text is very short ({word_count} words). "
            "The ZIX is designed for paragraphs of text, not single words or short phrases. "
            "The understandability estimation will not be reliable.",
            stacklevel=1,
        )

    if len(text) > MAX_TEXT_LENGTH:
        raise ValueError(
            f"Text too long ({len(text)} characters). Maximum is {MAX_TEXT_LENGTH:,} characters."
        )

    text = _punctuate_lines(text)
    features = _extract_features(text)
    if features.isnull().values.any():
        return None
    return _calculate_score(features)


def get_cefr(zix_score: float | int | None) -> str | None:
    """Get the approximate CEFR level from a ZIX score.

    Args:
        zix_score: The ZIX score of the text.

    Returns:
        An approximate CEFR level (``"A1"`` through ``"C2"``), or None if
        ``zix_score`` is None.
    """
    if zix_score is None:
        warnings.warn("The given ZIX score to the function is invalid (None).", stacklevel=1)
        return None
    for threshold, level in CEFR_THRESHOLDS:
        if zix_score >= threshold:
            return level
    return CEFR_LOWEST
