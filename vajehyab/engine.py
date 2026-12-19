"""Core logic: Persian normalisation, corpus loading, persistence and suggestions.

The project uses only three source files: ``trie.py`` (data structure), this
module (engine) and ``main.py`` (command line).  Everything here is standard
library only.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Iterator, List, Tuple

from .trie import Trie

# ---------------------------------------------------------------------------
# Persian normalisation
# ---------------------------------------------------------------------------

# Zero-width/formatting characters, BOM, soft hyphen and tatweel are ignored.
_ZERO_WIDTH = (
    "\u200b\u200c\u200d\u200e\u200f"
    "\u202a\u202b\u202c\u202d\u202e"
    "\u2060\u2066\u2067\u2068\u2069"
    "\ufeff\u00ad"
)

# Arabic letters are folded to their Persian counterparts.
_FOLDING = (
    ("ي", "ی"), ("ى", "ی"), ("ے", "ی"),
    ("ك", "ک"), ("ڪ", "ک"),
    ("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"),
    ("ة", "ه"), ("ۀ", "ه"), ("ؤ", "و"), ("ئ", "ی"),
)


def _clean_char(ch: str) -> str | None:
    """Return the canonical form of *ch*, or ``None`` if it is ignored."""
    if ch in _ZERO_WIDTH or ch == "\u0640":  # tatweel
        return None
    for source, target in _FOLDING:
        if ch == source:
            ch = target
            break
    if unicodedata.combining(ch) or unicodedata.category(ch).startswith("M"):
        return None
    return ch


def normalize_word(word: str) -> str:
    """Normalise one word; only letters and digits remain."""
    result: List[str] = []
    for ch in unicodedata.normalize("NFKC", word):
        ch = _clean_char(ch)
        if ch is not None and ch.isalnum():
            result.append(ch.lower())
    return "".join(result)


def _is_token_char(ch: str) -> bool:
    return ch in "\u200c\u200d'’" or unicodedata.category(ch)[0] in "LMN"


def iter_tokens(text: str) -> Iterator[str]:
    """Yield normalised words from *text* one by one."""
    buffer: List[str] = []
    for ch in text + " ":  # the final space flushes the last token
        if _is_token_char(ch):
            buffer.append(ch)
        elif buffer:
            word = normalize_word("".join(buffer))
            if word:
                yield word
            buffer.clear()


# ---------------------------------------------------------------------------
# Small helpers: Persian digits and UTF-8 files
# ---------------------------------------------------------------------------

_PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def to_persian_digits(value: int | str) -> str:
    result: List[str] = []
    for ch in str(value):
        if "0" <= ch <= "9":
            result.append(_PERSIAN_DIGITS[ord(ch) - ord("0")])
        else:
            result.append(ch)
    return "".join(result)


def to_ascii_digits(value: str) -> str:
    result: List[str] = []
    for ch in value:
        if "\u06f0" <= ch <= "\u06f9":       # Persian ۰-۹
            result.append(str(ord(ch) - 0x06F0))
        elif "\u0660" <= ch <= "\u0669":     # Arabic-Indic ٠-٩
            result.append(str(ord(ch) - 0x0660))
        else:
            result.append(ch)
    return "".join(result)


def format_number(value: int) -> str:
    """Format an integer with Persian digits and thousands separators."""
    return to_persian_digits(f"{value:,}".replace(",", "٬"))


def parse_positive_int(text: str, default: int | None = None) -> int:
    """Parse a positive integer, accepting Persian and Arabic digits."""
    if not text:
        if default is not None:
            return default
        raise ValueError("عدد وارد نشده است")
    try:
        value = int(to_ascii_digits(text).strip())
    except ValueError as exc:
        raise ValueError(f"«{text}» یک عدد صحیح معتبر نیست") from exc
    if value <= 0:
        raise ValueError("عدد باید بزرگ‌تر از صفر باشد")
    return value


def read_text_file(path: str | Path) -> str:
    """Read UTF-8 text, with a tolerant fallback for legacy corpora."""
    data = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "cp1256"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Suggestions
# ---------------------------------------------------------------------------

FREQUENCY_HEADER = "# vajehyab-frequencies v1"

Suggestion = Tuple[str, int]
DistanceSuggestion = Tuple[str, int, int]


def edits1(word: str, alphabet: List[str]) -> Iterator[str]:
    """Yield all strings one deletion/insertion/replacement/swap away."""
    for index in range(len(word)):
        yield word[:index] + word[index + 1 :]

    for index in range(len(word) - 1):
        if word[index] != word[index + 1]:
            yield (
                word[:index]
                + word[index + 1]
                + word[index]
                + word[index + 2 :]
            )

    for index in range(len(word)):
        for char in alphabet:
            if char != word[index]:
                yield word[:index] + char + word[index + 1 :]

    for index in range(len(word) + 1):
        for char in alphabet:
            yield word[:index] + char + word[index:]


# ---------------------------------------------------------------------------
# WordFinder
# ---------------------------------------------------------------------------

class WordFinder:
    """Persian autocomplete and spelling-suggestion engine."""

    def __init__(self) -> None:
        self.trie = Trie()

    # ------------------------------------------------------------------
    # Loading and saving
    # ------------------------------------------------------------------
    def _load_words(self, words: Iterator[str]) -> int:
        count = 0
        for word in words:
            self.trie.insert(word, 1)
            count += 1
        return count

    def load_text(self, text: str) -> int:
        """Load a corpus text and return its token count."""
        return self._load_words(iter_tokens(text))

    def load_corpus(self, path: str) -> int:
        """Load a UTF-8 corpus file and return its token count."""
        return self._load_words(iter_tokens(read_text_file(path)))

    def save_frequencies(self, path: str) -> int:
        """Save the word/frequency table and return the number of rows."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        count = 0
        with target.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(FREQUENCY_HEADER + "\n")
            for word, frequency in self.trie.iter_words():
                handle.write(f"{word}\t{frequency}\n")
                count += 1
        return count

    def load_frequencies(self, path: str) -> int:
        """Replace the trie with a saved word/frequency table."""
        rows: List[Tuple[str, int]] = []
        for line_number, raw_line in enumerate(
            read_text_file(path).splitlines(), start=1
        ):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t") if "\t" in line else line.rsplit(None, 1)
            if len(parts) != 2:
                raise ValueError(
                    f"خط {line_number}: قالب باید «واژه<TAB>بسامد» باشد"
                )
            word = normalize_word(parts[0])
            if not word:
                raise ValueError(f"خط {line_number}: واژه خالی است")
            try:
                frequency = parse_positive_int(parts[1])
            except ValueError as exc:
                raise ValueError(f"خط {line_number}: {exc}") from exc
            rows.append((word, frequency))

        self.trie = Trie()
        for word, frequency in rows:
            self.trie.insert(word, frequency)
        return len(rows)

    # ------------------------------------------------------------------
    # Editing operations
    # ------------------------------------------------------------------
    def add_word(self, word: str, frequency: int = 1) -> bool:
        normalized = normalize_word(word)
        if not normalized:
            return False
        return self.trie.insert(normalized, frequency)

    def remove_word(self, word: str) -> bool:
        normalized = normalize_word(word)
        if not normalized:
            return False
        return self.trie.delete(normalized)

    def learn(self, word: str, delta: int = 1) -> bool:
        """Increase a word's frequency, adding the word if necessary."""
        normalized = normalize_word(word)
        if not normalized or delta <= 0:
            return False
        if not self.trie.increment(normalized, delta):
            self.trie.insert(normalized, delta)
        return True

    def clear(self) -> None:
        self.trie.clear()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def frequency(self, word: str) -> int:
        return self.trie.frequency(normalize_word(word))

    def contains(self, word: str) -> bool:
        return self.trie.contains(normalize_word(word))

    def count_prefix(self, prefix: str) -> int:
        normalized = normalize_word(prefix)
        if prefix and not normalized:
            return 0
        return self.trie.count_prefix(normalized)

    def complete(self, prefix: str, k: int = 10) -> List[Suggestion]:
        """Return the *k* most frequent completions of *prefix*."""
        normalized = normalize_word(prefix)
        if prefix and not normalized:
            return []
        return self.trie.top_k(normalized, k)

    def suggest(self, word: str, k: int = 10) -> List[Suggestion]:
        """Return distance-one corrections for an unknown word."""
        normalized = normalize_word(word)
        if not normalized or self.trie.contains(normalized):
            return []
        alphabet = self.trie.alphabet
        if not alphabet:
            return []

        seen: List[str] = []
        results: List[Suggestion] = []
        for candidate in edits1(normalized, alphabet):
            # A plain list is enough: a query produces only a few candidates.
            if candidate in seen:
                continue
            seen.append(candidate)
            frequency = self.trie.frequency(candidate)
            if frequency:
                results.append((candidate, frequency))
        results.sort(key=lambda item: (-item[1], item[0]))
        return results[:k]

    def suggest_distance2(
        self, word: str, k: int = 10, max_distance: int = 2
    ) -> List[DistanceSuggestion]:
        """Return corrections within Levenshtein distance *max_distance*."""
        normalized = normalize_word(word)
        if not normalized or self.trie.contains(normalized):
            return []
        results = self.trie.fuzzy_search(normalized, max_distance)
        results.sort(key=lambda item: (item[2], -item[1], item[0]))
        return results[:k]

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    def stats(self) -> dict:
        return self.trie.stats()

    def validate(self) -> List[str]:
        return self.trie.validate()
