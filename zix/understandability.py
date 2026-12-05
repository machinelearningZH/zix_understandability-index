import warnings
from importlib.resources import files
from pickle import load
from statistics import mean

import pandas as pd
import spacy
from spacy.language import Language

from ._text import _add_vocabulary_scores, _punctuate_lines, _vocabulary_token_count

FEATURES = (
    "sentence_length_mean",
    "rix",
    "vocab_a1",
    "vocab_a2",
    "vocab_b1",
    "common_word_score",
)

# Load the fitted scaler and Ridge regressor model.
data_dir = files("zix").joinpath("data")
with data_dir.joinpath("standard_scaler.pkl").open("rb") as f:
    scaler = load(f)
with data_dir.joinpath("ridge_regressor.pkl").open("rb") as f:
    clf = load(f)


@Language.component("additional_metrics")
def _additional_metrics(doc):
    """Add all necessary linguistic metrics to doc.user_data.

    Args:
        doc (Doc): A spaCy Doc object.

    Returns:
        Doc: The spaCy Doc object with additional metrics in doc.user_data.

    """

    doc_len = _vocabulary_token_count(doc)
    if doc_len == 0:
        doc.user_data.update(dict.fromkeys(FEATURES))
        return doc

    _add_vocabulary_scores(doc, doc_len)

    # Calculate sentence length mean.
    sentence_lengths = [sum(1 for token in sent if not token.is_punct) for sent in doc.sents]
    doc.user_data["sentence_length_mean"] = mean(sentence_lengths)

    # Calculate RIX readability index.
    # Reference: https://github.com/HLasse/TextDescriptives/blob/main/src/textdescriptives/components/readability.py#L146
    # Note: This is a slightly simplified RIX implementation; we don't filter long_words for punctuation or contractions.
    long_words = sum(1 for token in doc if len(token) > 6)
    doc.user_data["rix"] = long_words / len(sentence_lengths)

    return doc


# Loading only the necessary components into the pipeline
# speeds up the process substantially.
nlp_pipeline = spacy.load(
    "de_core_news_sm", exclude=["ner", "attribute_ruler", "morphologizer", "tagger"]
)
nlp_pipeline.add_pipe("additional_metrics")


def _extract_features(text):
    """Extract syntactical and semantic features from text.

    Args:
        text (str): The text to be analyzed.

    Returns:
        pd.DataFrame: A DataFrame containing the linguistic features of the text.

    """
    doc = nlp_pipeline(text)
    row_features = {feature: doc.user_data[feature] for feature in FEATURES}
    return pd.DataFrame.from_dict(row_features, orient="index").T


def _calculate_score(data):
    """Calculate the understandability of a text based on its features."""
    # Scale data and predict understandability.
    X = scaler.transform(data)
    understandability = 1 - clf.predict(X)[0]

    # Spread the score and shift it to a range from -10 to 10.
    score = understandability * 2.0 + 5.5

    # Clip to range -10 to 10.
    if score > 10:
        score = 10
    elif score < -10:
        score = -10
    return score


def get_zix(text):
    """Get an understandability score from a text.

    Args:
        text (str): The text to be analyzed.

    Returns:
        float: The understandability score of the text.
    """

    # If text is not a string, raise an error.
    if not isinstance(text, str):
        warnings.warn("The given value is not of type text. Returning None.", stacklevel=1)
        return None

    # If text is an empty string return None.
    if text == "":
        warnings.warn("Input is an empty string.", stacklevel=1)
        return None

    # If text is very short, warn the user that the estimation may not be reliable.
    word_count = len(text.split())
    if word_count <= 5:
        warnings.warn(
            f"Input text is very short ({word_count} words). "
            "The ZIX is designed for paragraphs of text, not single words or short phrases. "
            "The understandability estimation will not be reliable.",
            stacklevel=1,
        )

    # Spacys max_length is set to a default of 1,000,000 characters
    # which roughly corresponds to 10 GB RAM.
    if len(text) > 1_000_000:
        raise ValueError(
            f"Text too long ({len(text)} characters). Maximum is 1,000,000 characters."
        )

    text = _punctuate_lines(text)
    features = _extract_features(text)
    if features.isnull().values.any():
        return None
    return _calculate_score(features)


def get_cefr(zix_score):
    """Get the CEFR level from a ZIX score.

    Args:
        zix_score (int, float): The ZIX score of the text.

    Returns:
        str: The CEFR level of the text.

    """
    if zix_score is None:
        warnings.warn("The given ZIX score to the function is invalid (None).", stacklevel=1)
        return None
    if zix_score >= 4.0:
        return "A1"
    elif zix_score >= 2.0:
        return "A2"
    elif zix_score >= 0:
        return "B1"
    elif zix_score >= -2.0:
        return "B2"
    elif zix_score >= -4:
        return "C1"
    else:
        return "C2"
