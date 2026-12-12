"""Unit tests for the high-level WordFinder engine."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from vajehyab.engine import WordFinder, edits1


class Edits1Tests(unittest.TestCase):
    def test_all_four_edit_types_are_generated(self) -> None:
        word = "کتاب"
        alphabet = ["ا", "ب", "ت", "ک", "ن"]
        candidates = set(edits1(word, alphabet))
        # deletion (remove ا)
        self.assertIn("کتب", candidates)
        # insertion (insert ن at the end)
        self.assertIn("کتابن", candidates)
        # replacement (replace ب with ن)
        self.assertIn("کتان", candidates)
        # transposition (swap ا and ت)
        self.assertIn("کاتب", candidates)

    def test_duplicate_transposition_is_skipped(self) -> None:
        candidates = list(edits1("سس", ["س"]))
        self.assertNotIn("سس", candidates)


class WordFinderTests(unittest.TestCase):
    def make_finder(self) -> WordFinder:
        finder = WordFinder()
        finder.load_text(
            "ساختار ساختار ساختار ساختن ساختمان "
            "کتاب کتاب کتاب کتاب کتاب"
        )
        return finder

    def test_load_text_and_stats(self) -> None:
        finder = self.make_finder()
        stats = finder.stats()
        self.assertEqual(stats["words"], 4)
        self.assertEqual(stats["total_frequency"], 10)
        self.assertEqual(finder.validate(), [])

    def test_complete(self) -> None:
        finder = self.make_finder()
        self.assertEqual(
            finder.complete("ساخت", 3),
            [("ساختار", 3), ("ساختمان", 1), ("ساختن", 1)],
        )
        self.assertEqual(finder.complete("ساخت", 1), [("ساختار", 3)])
        self.assertEqual(finder.complete("", 1), [("کتاب", 5)])
        self.assertEqual(finder.complete("ناموجود", 5), [])
        self.assertEqual(finder.complete("!!!", 5), [])

    def test_count_prefix(self) -> None:
        finder = self.make_finder()
        self.assertEqual(finder.count_prefix("ساخت"), 3)
        self.assertEqual(finder.count_prefix("ک"), 1)
        self.assertEqual(finder.count_prefix("!!!"), 0)

    def test_known_word_and_frequency(self) -> None:
        finder = self.make_finder()
        self.assertTrue(finder.contains("کتاب"))
        self.assertEqual(finder.frequency("كتاب"), 5)
        self.assertEqual(finder.frequency("ناموجود"), 0)

    def test_suggest_unknown_word(self) -> None:
        finder = WordFinder()
        finder.load_text("کتاب کتاب کتاب کتب")
        results = finder.suggest("کتاتب", 5)
        self.assertEqual(results[0][0], "کتاب")
        self.assertEqual(results[0][1], 3)

    def test_suggest_known_word_returns_empty(self) -> None:
        finder = WordFinder()
        finder.load_text("کتاب")
        self.assertEqual(finder.suggest("کتاب"), [])

    def test_suggest_all_four_operations(self) -> None:
        finder = WordFinder()
        finder.load_text("کتاب")
        # deletion in the query -> insertion of ا
        self.assertTrue(any(word == "کتاب" for word, _ in finder.suggest("کتب")))
        # insertion in the query -> deletion of ت
        self.assertTrue(any(word == "کتاب" for word, _ in finder.suggest("کتاتب")))
        # replacement in the query
        self.assertTrue(any(word == "کتاب" for word, _ in finder.suggest("کتاف")))
        # transposition in the query
        self.assertTrue(any(word == "کتاب" for word, _ in finder.suggest("کاتب")))

    def test_suggest_distance_two(self) -> None:
        finder = WordFinder()
        finder.load_text("کتاب")
        results = finder.suggest_distance2("کنتاب", 5)
        self.assertEqual(results[0][0], "کتاب")
        self.assertEqual(results[0][2], 1)

    def test_learning_reorders_completions(self) -> None:
        finder = WordFinder()
        finder.load_text("ساختار " * 5 + "ساختمان " * 2)
        self.assertEqual(finder.complete("ساخت", 2)[0], ("ساختار", 5))
        self.assertTrue(finder.learn("ساختمان", 10))
        self.assertEqual(finder.complete("ساخت", 2)[0], ("ساختمان", 12))

    def test_learning_new_word(self) -> None:
        finder = WordFinder()
        finder.load_text("سلام")
        self.assertTrue(finder.learn("دنیا", 3))
        self.assertTrue(finder.contains("دنیا"))
        self.assertEqual(finder.frequency("دنیا"), 3)

    def test_add_remove_word(self) -> None:
        finder = WordFinder()
        self.assertTrue(finder.add_word("كتاب", 2))
        self.assertEqual(finder.frequency("کتاب"), 2)
        self.assertFalse(finder.add_word("", 1))
        self.assertTrue(finder.remove_word("کتاب"))
        self.assertFalse(finder.contains("کتاب"))
        self.assertFalse(finder.remove_word("کتاب"))

    def test_bigrams(self) -> None:
        finder = WordFinder()
        finder.load_text(
            "سلام دنیا. سلام دنیا. سلام کشور.",
            build_bigrams=True,
        )
        self.assertEqual(
            finder.next_words("سلام", 5),
            [("دنیا", 2), ("کشور", 1)],
        )
        self.assertEqual(finder.next_words("ناموجود", 5), [])
        self.assertEqual(finder.validate(), [])

    def test_bigrams_are_optional(self) -> None:
        finder = WordFinder()
        finder.load_text("سلام دنیا")
        self.assertEqual(finder.next_words("سلام"), [])

    def test_clear(self) -> None:
        finder = self.make_finder()
        finder.clear()
        self.assertEqual(finder.stats()["words"], 0)
        self.assertEqual(finder.complete("ساخت"), [])
        self.assertEqual(finder.validate(), [])


class PersistenceTests(unittest.TestCase):
    def test_save_and_load_roundtrip(self) -> None:
        finder = WordFinder()
        finder.load_text("ساختار ساختار ساختمان کتاب")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "freq.tsv"
            count = finder.save_frequencies(str(path))
            self.assertEqual(count, 3)
            restored = WordFinder()
            loaded = restored.load_frequencies(str(path))
            self.assertEqual(loaded, 3)
            self.assertEqual(restored.stats()["words"], finder.stats()["words"])
            self.assertEqual(
                restored.stats()["total_frequency"],
                finder.stats()["total_frequency"],
            )
            self.assertEqual(restored.complete("ساخت", 3), finder.complete("ساخت", 3))
            self.assertEqual(restored.validate(), [])

    def test_load_frequencies_normalises_words(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "freq.tsv"
            path.write_text("# test\nكتاب\t3\nمي‌سازد\t2\n", encoding="utf-8")
            finder = WordFinder()
            self.assertEqual(finder.load_frequencies(str(path)), 2)
            self.assertEqual(finder.frequency("کتاب"), 3)
            self.assertEqual(finder.frequency("میسازد"), 2)

    def test_load_frequencies_rejects_bad_rows(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.tsv"
            path.write_text("کتاب\tصفر\n", encoding="utf-8")
            finder = WordFinder()
            with self.assertRaises(ValueError):
                finder.load_frequencies(str(path))

    def test_bigram_save_and_load(self) -> None:
        finder = WordFinder()
        finder.load_text("سلام دنیا. سلام دنیا.", build_bigrams=True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bigrams.tsv"
            count = finder.save_bigrams(str(path))
            self.assertEqual(count, 2)
            restored = WordFinder()
            restored.load_bigrams(str(path))
            self.assertEqual(restored.next_words("سلام"), [("دنیا", 2)])
            self.assertEqual(restored.next_words("دنیا"), [("سلام", 1)])


if __name__ == "__main__":
    unittest.main()
