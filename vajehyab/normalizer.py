""" Persian text normalisation utilities for the Vajehyab project.

The normaliser is deliberately dependency-free and works on a single Unicode
code point at a time.  It implements the rules required by the project:

* Arabic Yeh/Kaf are unified with their Persian counterparts.
* Diacritics (harakat), tatweel and other combining marks are removed.
* Zero-width characters, especially the Persian half-space (ZWNJ), are removed
  so that words such as ``می‌سازد`` and ``میسازد`` share one trie key.
* A few common Arabic/Persian letter variants are folded to a canonical form.
* Punctuation and whitespace are not part of a dictionary word.

The module also contains a small tokeniser.  It does not use regular
expressions or any ready-made container; a character buffer (a plain list used
as an array) is enough.
"""

from __future__ import annotations

import unicodedata
from typing import Iterator, List

# Unicode code points that are ignored inside a word.
ZWNJ = "\u200c"          # Persian half-space
ZWJ = "\u200d"           # zero-width joiner
TATWEEL = "\u0640"       # Arabic tatweel / kashida

_ZERO_WIDTH = (
    "\u200b",  # zero-width space
    "\u200c",  # ZWNJ
    "\u200d",  # ZWJ
    "\u200e",  # LRM
    "\u200f",  # RLM
    "\u202a",  # LRE
    "\u202b",  # RLE
    "\u202c",  # PDF
    "\u202d",  # LRO
    "\u202e",  # RLO
    "\u2060",  # word joiner
    "\u2066",  # LRI
    "\u2067",  # RLI
    "\u2068",  # FSI
    "\u2069",  # PDI
    "\ufeff",  # BOM / zero-width no-break space
    "\u00ad",  # soft hyphen
)

# Character-level folding.  Keeping this as a tuple (instead of a dictionary)
# makes the implementation independent of hash tables.
_CHAR_FOLDING = (
    ("\u064a", "\u06cc"),  # ي -> ی
    ("\u0649", "\u06cc"),  # ى -> ی
    ("\u06d2", "\u06cc"),  # ے -> ی
    ("\u0643", "\u06a9"),  # ك -> ک
    ("\u06aa", "\u06a9"),  # ڪ -> ک
    ("\u0623", "\u0627"),  # أ -> ا
    ("\u0625", "\u0627"),  # إ -> ا
    ("\u0622", "\u0627"),  # آ -> ا
    ("\u0671", "\u0627"),  # ٱ -> ا
    ("\u0629", "\u0647"),  # ة -> ه
    ("\u06c0", "\u0647"),  # ۀ -> ه
    ("\u0624", "\u0648"),  # ؤ -> و
    ("\u0626", "\u06cc"),  # ئ -> ی
)


def _fold_char(ch: str) -> str:
    """Return the canonical form of a single character."""
    for source, target in _CHAR_FOLDING:
        if ch == source:
            return target
    return ch


def _is_mark(ch: str) -> bool:
    """True for combining marks and Arabic diacritics."""
    if unicodedata.combining(ch):
        return True
    category = unicodedata.category(ch)
    return category[0] == "M"


def _is_ignored(ch: str) -> bool:
    """True for zero-width and invisible formatting characters."""
    return ch in _ZERO_WIDTH or ch == TATWEEL


def normalize_word(word: str) -> str:
    """Normalise one word.

    The returned string contains only letters and digits.  It is suitable as a
    trie key.  An empty string is returned for input that contains no usable
    character.

    >>> normalize_word("كِتَاب")
    'کتاب'
    >>> normalize_word("مي‌سازد")
    'میسازد'
    """
    if not word:
        return ""

    # NFKC turns Arabic presentation forms into their base letters.  This is
    # useful when text is copied from PDFs or old web pages.
    text = unicodedata.normalize("NFKC", word)
    result: List[str] = []
    for ch in text:
        if _is_ignored(ch):
            continue
        ch = _fold_char(ch)
        if _is_mark(ch):
            continue
        if ch.isspace():
            continue
        if not ch.isalnum():
            continue
        result.append(ch.lower())
    return "".join(result)


def normalize_text(text: str) -> str:
    """Normalise a whole text while keeping spaces and punctuation.

    This is useful for displaying text and for tokenisation.  It applies the
    same letter folding and diacritic removal as :func:`normalize_word`, but it
    does not discard spaces or punctuation.
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    result: List[str] = []
    for ch in text:
        if _is_ignored(ch):
            continue
        ch = _fold_char(ch)
        if _is_mark(ch):
            continue
        result.append(ch)
    return "".join(result)


def _is_token_char(ch: str) -> bool:
    """Characters that may belong to a token before normalisation."""
    if ch in (ZWNJ, ZWJ, "'", "’"):
        return True
    return unicodedata.category(ch)[0] in ("L", "M", "N")


def iter_tokens(text: str) -> Iterator[str]:
    """Yield normalised words from *text*.

    The iterator is streaming: the corpus does not need to be split into a
    giant list first.  ZWNJ and combining marks are kept inside the current
    token and removed by :func:`normalize_word`.
    """
    if not text:
        return
    buffer: List[str] = []
    for ch in text:
        if _is_token_char(ch):
            buffer.append(ch)
        else:
            if buffer:
                token = normalize_word("".join(buffer))
                if token:
                    yield token
                buffer.clear()
    if buffer:
        token = normalize_word("".join(buffer))
        if token:
            yield token


def tokenize(text: str) -> List[str]:
    """Return a list of normalised words from *text*."""
    return list(iter_tokens(text))


def normalize_query(word: str) -> str:
    """Alias used by the command-line layer for user input."""
    return normalize_word(word)
