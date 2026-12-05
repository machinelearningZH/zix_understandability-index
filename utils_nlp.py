# These utilities are only used in the notebooks.
# The functions for the pip installable package are in the respective package folder ("zix").

from collections.abc import Iterable, Iterator

import spacy
import textdescriptives as td
from spacy.language import Language
from spacy.tokens import Doc

from zix._text import _add_vocabulary_scores, _vocabulary_token_count
from zix._text import _punctuate_lines as punctuate_lines

__all__ = ["iter_text_features", "punctuate_lines"]


@Language.component("zix_training_metrics")
def additional_metrics(doc: Doc) -> Doc:
    """Add vocabulary metrics to doc.user_data."""
    _add_vocabulary_scores(doc, _vocabulary_token_count(doc))
    return doc


nlp_pipeline = spacy.load("de_core_news_sm")
nlp_pipeline.add_pipe("textdescriptives/descriptive_stats")
nlp_pipeline.add_pipe("textdescriptives/readability")
nlp_pipeline.add_pipe("zix_training_metrics")


def iter_text_features(texts: Iterable[str]) -> Iterator[dict[str, float]]:
    """Yield one row of training features per text, in input order."""
    for doc in nlp_pipeline.pipe(texts):
        (row_metrics,) = td.extractors.extract_dict(
            doc,
            metrics=["descriptive_stats", "readability"],
            include_text=False,
        )
        for metric in ("vocab_a1", "vocab_a2", "vocab_b1", "common_word_score"):
            row_metrics[metric] = doc.user_data[metric]
        yield row_metrics
