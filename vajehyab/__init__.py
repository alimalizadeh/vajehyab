"""Vajehyab: a Persian prefix-tree autocomplete and autocorrect engine.

The public entry points are ``WordFinder`` (engine), ``Trie`` (data structure)
and the normalisation helpers.
"""

from .engine import WordFinder, edits1, iter_tokens, normalize_word
from .trie import Trie

__all__ = [
    "WordFinder",
    "Trie",
    "edits1",
    "normalize_word",
    "iter_tokens",
]

__version__ = "1.0.0"
