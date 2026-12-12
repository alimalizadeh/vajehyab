"""The high-level Word Finder engine.

This module ties together the trie, normalisation, corpus loading, spelling
suggestions, learning and persistence.  The CLI is intentionally thin; all
project logic lives here so that it can be unit-tested without a terminal.
"""

from __future__ import annotations

from typing import Iterator, List, Tuple

from .corpus import (
    BIGRAM_SEPARATOR,
    load_corpus_file,
    load_corpus_text,
    split_bigram_key,
)
from .normalizer import normalize_word
from .persistence import (
    load_bigrams,
    load_frequencies,
    save_bigrams,
    save_frequencies,
)
from .trie import Trie

Suggestion = Tuple[str, int]
DistanceSuggestion = Tuple[str, int, int]


def edits1(word: str, alphabet: List[str]) -> Iterator[str]:
    """Yield every string at Damerau-Levenshtein distance one.

    The four operations required by the project are deletion, insertion,
    replacement and transposition of two adjacent characters.  Duplicate
    candidates are possible (for example when two adjacent letters are equal),
    so callers should de-duplicate the results.
    """
    length = len(word)

    # Deletions.
    for index in range(length):
        yield word[:index] + word[index + 1 :]

    # Transpositions of two adjacent characters.
    for index in range(length - 1):
        if word[index] != word[index + 1]:
            yield (
                word[:index]
                + word[index + 1]
                + word[index]
                + word[index + 2 :]
            )

    # Replacements.
    for index in range(length):
        original = word[index]
        for char in alphabet:
            if char != original:
                yield word[:index] + char + word[index + 1 :]

    # Insertions.
    for index in range(length + 1):
        for char in alphabet:
            yield word[:index] + char + word[index:]


class WordFinder:
    """Persian autocomplete and autocorrect engine."""

    def __init__(self, build_bigrams: bool = False) -> None:
        self.trie = Trie()
        self.bigram_trie: Trie | None = Trie() if build_bigrams else None

    # ------------------------------------------------------------------
    # Corpus and persistence
    # ------------------------------------------------------------------
    def _configure_bigrams(self, build_bigrams: bool | None) -> None:
        if build_bigrams is None:
            return
        if build_bigrams:
            if self.bigram_trie is None:
                self.bigram_trie = Trie()
        else:
            self.bigram_trie = None

    def load_text(self, text: str, build_bigrams: bool | None = None) -> int:
        """Load a corpus text and return the number of tokens."""
        self._configure_bigrams(build_bigrams)
        return load_corpus_text(text, self.trie, self.bigram_trie)

    def load_corpus(self, path: str, build_bigrams: bool | None = None) -> int:
        """Load a UTF-8 corpus file and return the number of tokens."""
        self._configure_bigrams(build_bigrams)
        return load_corpus_file(path, self.trie, self.bigram_trie)

    def load_frequencies(self, path: str) -> int:
        """Replace the main trie with the words/frequencies stored in *path*."""
        rows = load_frequencies(path)
        new_trie = Trie()
        for word, frequency in rows:
            new_trie.insert(word, frequency)
        self.trie = new_trie
        # A frequency file does not contain bigram data.
        self.bigram_trie = None
        return len(rows)

    def save_frequencies(self, path: str) -> int:
        """Save the current word/frequency table and return the row count."""
        return save_frequencies(self.trie, path)

    def save_bigrams(self, path: str) -> int:
        if self.bigram_trie is None:
            raise ValueError("درخت جفت‌واژه‌ها فعال نیست")
        return save_bigrams(self.bigram_trie, path)

    def load_bigrams(self, path: str) -> int:
        rows = load_bigrams(path)
        new_trie = Trie()
        for first, second, frequency in rows:
            new_trie.insert(first + BIGRAM_SEPARATOR + second, frequency)
        self.bigram_trie = new_trie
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
        """Increase the frequency of *word* (add it if it is new)."""
        normalized = normalize_word(word)
        if not normalized or delta <= 0:
            return False
        if self.trie.increment(normalized, delta):
            return True
        self.trie.insert(normalized, delta)
        return True

    def clear(self) -> None:
        self.trie.clear()
        if self.bigram_trie is not None:
            self.bigram_trie.clear()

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
        """Return distance-one corrections for an unknown *word*.

        If the word is already in the dictionary an empty list is returned;
        the CLI reports that fact separately.
        """
        normalized = normalize_word(word)
        if not normalized or self.trie.contains(normalized):
            return []
        alphabet = self.trie.alphabet
        if not alphabet:
            return []

        seen: List[str] = []
        results: List[Suggestion] = []
        for candidate in edits1(normalized, alphabet):
            # ``seen`` is a plain array.  Candidate sets are small (at most a
            # few hundred strings), so a linear membership test is fine and it
            # avoids relying on a ready-made hash set.
            if candidate in seen:
                continue
            seen.append(candidate)
            frequency = self.trie.frequency(candidate)
            if frequency > 0:
                results.append((candidate, frequency))
        results.sort(key=lambda item: (-item[1], item[0]))
        return results[:k]

    def suggest_distance2(
        self, word: str, k: int = 10, max_distance: int = 2
    ) -> List[DistanceSuggestion]:
        """Return corrections within Levenshtein distance *max_distance*.

        The optional bonus feature uses a dynamic-programming row that is
        evaluated while traversing the trie.
        """
        normalized = normalize_word(word)
        if not normalized or self.trie.contains(normalized):
            return []
        results = self.trie.fuzzy_search(normalized, max_distance)
        results.sort(key=lambda item: (item[2], -item[1], item[0]))
        return results[:k]

    def next_words(self, word: str, k: int = 10) -> List[Suggestion]:
        """Return likely next words based on bigram counts."""
        normalized = normalize_word(word)
        if not normalized or self.bigram_trie is None:
            return []
        prefix = normalized + BIGRAM_SEPARATOR
        pairs = self.bigram_trie.collect(prefix)
        results: List[Suggestion] = []
        for key, frequency in pairs:
            _first, second = split_bigram_key(key)
            if second:
                results.append((second, frequency))
        results.sort(key=lambda item: (-item[1], item[0]))
        return results[:k]

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    def stats(self) -> dict:
        result = self.trie.stats()
        if self.bigram_trie is not None:
            bigram_stats = self.bigram_trie.stats()
            result["bigram_pairs"] = bigram_stats["words"]
            result["bigram_nodes"] = bigram_stats["nodes"]
            result["bigram_total"] = bigram_stats["total_frequency"]
        else:
            result["bigram_pairs"] = 0
            result["bigram_nodes"] = 0
            result["bigram_total"] = 0
        return result

    def validate(self) -> List[str]:
        errors = self.trie.validate()
        if self.bigram_trie is not None:
            errors.extend(
                "bigram trie: " + error for error in self.bigram_trie.validate()
            )
        return errors

    def __len__(self) -> int:
        return self.trie.word_count
