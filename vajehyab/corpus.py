"""Corpus loading helpers.

The corpus is any UTF-8 text file.  We tokenise it, normalise every token and
insert the token into the main trie.  When a bigram trie is supplied, every
adjacent pair of words is inserted as ``word1 + SEP + word2``.  The separator
is a NUL character, which can never appear in a normalised word.
"""

from __future__ import annotations

from typing import Iterator, Tuple

from .normalizer import iter_tokens
from .trie import Trie
from .utils import read_text_file

BIGRAM_SEPARATOR = "\x00"


def bigram_key(first: str, second: str) -> str:
    return first + BIGRAM_SEPARATOR + second


def split_bigram_key(key: str) -> Tuple[str, str]:
    index = key.find(BIGRAM_SEPARATOR)
    if index < 0:
        return key, ""
    return key[:index], key[index + 1 :]


def iter_corpus_words(text: str) -> Iterator[str]:
    """Yield normalised words of a corpus text."""
    yield from iter_tokens(text)


def load_corpus_text(
    text: str,
    trie: Trie,
    bigram_trie: Trie | None = None,
) -> int:
    """Insert all words of *text* into *trie* and return the token count.

    If *bigram_trie* is not ``None``, adjacent pairs are inserted there too.
    The function streams over the corpus, so memory usage is dominated by the
    trie itself, not by a second copy of the text.
    """
    token_count = 0
    previous: str | None = None
    for word in iter_tokens(text):
        trie.insert(word, 1)
        token_count += 1
        if bigram_trie is not None:
            if previous is not None:
                bigram_trie.insert(bigram_key(previous, word), 1)
            previous = word
    return token_count


def load_corpus_file(
    path: str,
    trie: Trie,
    bigram_trie: Trie | None = None,
) -> int:
    """Read *path* and load it as a corpus."""
    return load_corpus_text(read_text_file(path), trie, bigram_trie)
