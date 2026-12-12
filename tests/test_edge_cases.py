"""Boundary and stress tests for Vajehyab."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from vajehyab.engine import WordFinder, edits1
from vajehyab.trie import Trie


class BoundaryTests(unittest.TestCase):
    def test_empty_engine(self) -> None:
        finder = WordFinder()
        self.assertEqual(finder.complete(""), [])
        self.assertEqual(finder.suggest("سلام"), [])
        self.assertEqual(finder.suggest_distance2("سلام"), [])
        self.assertEqual(finder.next_words("سلام"), [])
        self.assertEqual(finder.count_prefix("سلام"), 0)
        self.assertEqual(finder.validate(), [])

    def test_one_word(self) -> None:
        finder = WordFinder()
        finder.load_text("تنها")
        self.assertEqual(finder.complete("تن", 10), [("تنها", 1)])
        self.assertEqual(finder.complete("تنها", 10), [("تنها", 1)])
        self.assertEqual(finder.remove_word("تنها"), True)
        self.assertEqual(finder.complete("تن", 10), [])

    def test_invalid_inputs(self) -> None:
        finder = WordFinder()
        self.assertFalse(finder.add_word("", 1))
        self.assertFalse(finder.remove_word(""))
        self.assertFalse(finder.learn("", 1))
        self.assertFalse(finder.learn("سلام", 0))
        self.assertEqual(finder.complete("!!!", 5), [])
        self.assertEqual(finder.suggest("!!!"), [])
        self.assertEqual(finder.suggest_distance2("!!!"), [])
        with self.assertRaises(ValueError):
            finder.suggest_distance2("سلام", 10, max_distance=-1)

    def test_edits1_empty_word(self) -> None:
        self.assertEqual(list(edits1("", ["ا", "ب"])), ["ا", "ب"])

    def test_bigram_save_without_bigrams(self) -> None:
        finder = WordFinder()
        with self.assertRaises(ValueError):
            finder.save_bigrams("unused.tsv")

    def test_load_corpus_missing_file(self) -> None:
        finder = WordFinder()
        with self.assertRaises(FileNotFoundError):
            finder.load_corpus("does-not-exist.txt")

    def test_corpus_with_punctuation_and_diacritics(self) -> None:
        finder = WordFinder()
        finder.load_text("كِتَاب، كِتَاب! كتاب‌ها؟")
        self.assertTrue(finder.contains("کتاب"))
        self.assertTrue(finder.contains("کتابها"))
        self.assertEqual(finder.frequency("کتاب"), 2)
        self.assertEqual(finder.frequency("کتابها"), 1)


class StressTests(unittest.TestCase):
    def test_many_words_and_operations(self) -> None:
        trie = Trie()
        words = [f"کلمه{i}" for i in range(10000)]
        for index, word in enumerate(words):
            trie.insert(word, index % 7 + 1)
        self.assertEqual(trie.word_count, 10000)
        self.assertEqual(trie.validate(), [])
        for word in words[::500]:
            self.assertTrue(trie.contains(word))
        for word in words[::1000]:
            self.assertTrue(trie.delete(word))
        self.assertEqual(trie.word_count, 9990)
        self.assertEqual(trie.validate(), [])

    def test_repeated_save_load(self) -> None:
        finder = WordFinder()
        finder.load_text(" ".join(["ساختار", "ساختمان", "کتاب"] * 100))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "freq.tsv"
            finder.save_frequencies(str(path))
            for _ in range(3):
                restored = WordFinder()
                restored.load_frequencies(str(path))
                self.assertEqual(
                    restored.stats()["total_frequency"],
                    finder.stats()["total_frequency"],
                )
                self.assertEqual(restored.validate(), [])


if __name__ == "__main__":
    unittest.main()
