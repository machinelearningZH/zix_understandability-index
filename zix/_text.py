import re
from functools import cache
from importlib.resources import files

import pandas as pd
from spacy.tokens import Doc


@cache
def _load_vocab_tables() -> tuple[frozenset[str], frozenset[str], frozenset[str], dict[str, float]]:
    """Load bundled Swiss Standard German CEFR word lists and common-word scores."""
    data_dir = files("zix").joinpath("data")
    cefr_vocab = pd.read_parquet(data_dir.joinpath("cefr_vocab.parq"))

    # Use the Swiss Standard German spellings from the vocabulary lists.
    vocab_a1 = frozenset(cefr_vocab[cefr_vocab["level"] == "A1"]["lemma_ch"])
    vocab_a2 = frozenset(cefr_vocab[cefr_vocab["level"] == "A2"]["lemma_ch"])
    vocab_b1 = frozenset(cefr_vocab[cefr_vocab["level"] == "B1"]["lemma_ch"])

    word_scores = (
        pd.read_parquet(data_dir.joinpath("word_scores_final_0728.parq"))
        .set_index("lemma")["score"]
        .to_dict()
    )
    return vocab_a1, vocab_a2, vocab_b1, word_scores


def _vocabulary_token_count(doc: Doc) -> int:
    return sum(1 for token in doc if not token.is_punct and not token.like_num)


def _add_vocabulary_scores(doc: Doc, doc_len: int) -> None:
    """Record cumulative CEFR overlap and the normalized common-word score."""
    vocab_a1, vocab_a2, vocab_b1, word_scores = _load_vocab_tables()
    a1_count = a2_count = b1_count = 0
    doc_word_scores = 0.0

    for token in doc:
        lemma = token.lemma_.lower()
        if lemma in vocab_a1:
            a1_count += 1
        elif lemma in vocab_a2:
            a2_count += 1
        elif lemma in vocab_b1:
            b1_count += 1

        if lemma in word_scores:
            doc_word_scores += word_scores[lemma]

    # Each CEFR level includes the vocabulary of the lower levels.
    doc.user_data["vocab_a1"] = a1_count / doc_len
    doc.user_data["vocab_a2"] = (a1_count + a2_count) / doc_len
    doc.user_data["vocab_b1"] = (a1_count + a2_count + b1_count) / doc_len
    doc.user_data["common_word_score"] = (doc_word_scores / doc_len) / 1000


def _punctuate_lines(text: str) -> str:
    """Punctuate and join nonempty lines, removing bullets and extra whitespace."""
    lines_punct = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line[-1] not in ".?!":
            line += "."
        if line[0] in "-•":
            line = line[1:].strip()
        lines_punct.append(re.sub(r"\s+", " ", line))

    return " ".join(lines_punct)
