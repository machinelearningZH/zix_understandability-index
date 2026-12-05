import re
from importlib.resources import files

import pandas as pd
from spacy.tokens import Doc

data_dir = files("zix").joinpath("data")
cefr_vocab = pd.read_parquet(data_dir.joinpath("cefr_vocab.parq"))

# Use the Swiss Standard German spellings from the vocabulary lists.
vocab_a1 = cefr_vocab[cefr_vocab["level"] == "A1"]["lemma_ch"].values
vocab_a2 = cefr_vocab[cefr_vocab["level"] == "A2"]["lemma_ch"].values
vocab_b1 = cefr_vocab[cefr_vocab["level"] == "B1"]["lemma_ch"].values

word_scores = (
    pd.read_parquet(data_dir.joinpath("word_scores_final_0728.parq"))
    .set_index("lemma")["score"]
    .to_dict()
)


def _vocabulary_token_count(doc: Doc) -> int:
    return sum(1 for token in doc if not token.is_punct and not token.like_num)


def _add_vocabulary_scores(doc: Doc, doc_len: int) -> None:
    """Record cumulative CEFR overlap and the normalized common-word score."""
    a1_count = a2_count = b1_count = 0
    doc_word_scores = 0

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
