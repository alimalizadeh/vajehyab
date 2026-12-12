"""Vajehyab: a Persian prefix-tree autocomplete and autocorrect engine.

The package is intentionally dependency-free.  The public entry points are:

``WordFinder``
    High-level engine.
``Trie``
    The sorted-linked-list prefix tree.
``normalize_word`` / ``iter_tokens``
    Persian text normalisation and tokenisation.
"""

from .engine import WordFinder, edits1
from .normalizer import iter_tokens, normalize_query, normalize_word, tokenize
from .trie import Trie

__all__ = [
    "WordFinder",
    "Trie",
    "edits1",
    "normalize_word",
    "normalize_query",
    "tokenize",
    "iter_tokens",
]

__version__ = "1.0.0"
