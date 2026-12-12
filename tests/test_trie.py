"""Unit tests for the sorted-linked-list trie."""

from __future__ import annotations

import unittest

from vajehyab.trie import Trie


def child_chars(trie: Trie, prefix: str = "") -> list[str]:
    node = trie.find_node(prefix)
    assert node is not None
    return [link.char for link in node.iter_children()]


class TrieBasicTests(unittest.TestCase):
    def test_empty_trie(self) -> None:
        trie = Trie()
        self.assertEqual(trie.word_count, 0)
        self.assertEqual(trie.node_count, 1)
        self.assertEqual(trie.total_frequency, 0)
        self.assertFalse(trie.contains("سلام"))
        self.assertEqual(trie.frequency("سلام"), 0)
        self.assertEqual(trie.count_prefix(""), 0)
        self.assertEqual(trie.count_prefix("س"), 0)
        self.assertEqual(trie.collect(""), [])
        self.assertEqual(trie.top_k("", 10), [])
        self.assertFalse(trie.delete("سلام"))
        self.assertEqual(trie.validate(), [])

    def test_insert_and_lookup(self) -> None:
        trie = Trie()
        self.assertTrue(trie.insert("سلام", 3))
        self.assertTrue(trie.contains("سلام"))
        self.assertEqual(trie.frequency("سلام"), 3)
        self.assertEqual(trie.word_count, 1)
        self.assertEqual(trie.total_frequency, 3)
        self.assertFalse(trie.insert("سلام", 2))
        self.assertEqual(trie.frequency("سلام"), 5)
        self.assertEqual(trie.total_frequency, 5)
        self.assertEqual(trie.validate(), [])

    def test_invalid_insert(self) -> None:
        trie = Trie()
        with self.assertRaises(ValueError):
            trie.insert("", 1)
        with self.assertRaises(ValueError):
            trie.insert("سلام", 0)
        with self.assertRaises(ValueError):
            trie.insert("سلام", -1)

    def test_children_are_sorted_by_code_point(self) -> None:
        trie = Trie()
        for char in "پباسژگ":
            trie.insert(char)
        self.assertEqual(child_chars(trie), sorted("پباسژگ"))
        self.assertEqual(trie.validate(), [])

    def test_prefix_count(self) -> None:
        trie = Trie()
        for word in ["ساخت", "ساختمان", "ساختار", "ساختن", "سلام"]:
            trie.insert(word)
        self.assertEqual(trie.count_prefix(""), 5)
        self.assertEqual(trie.count_prefix("س"), 5)
        self.assertEqual(trie.count_prefix("ساخت"), 4)
        self.assertEqual(trie.count_prefix("ساختم"), 1)
        self.assertEqual(trie.count_prefix("ساختمان"), 1)
        self.assertEqual(trie.count_prefix("د"), 0)
        self.assertEqual(trie.validate(), [])

    def test_top_k_sorting_and_limit(self) -> None:
        trie = Trie()
        trie.insert("ساختمان", 15)
        trie.insert("ساختار", 78)
        trie.insert("ساختن", 21)
        trie.insert("سلام", 100)
        self.assertEqual(
            trie.top_k("ساخت", 3),
            [("ساختار", 78), ("ساختن", 21), ("ساختمان", 15)],
        )
        self.assertEqual(
            trie.top_k("ساخت", 2),
            [("ساختار", 78), ("ساختن", 21)],
        )
        self.assertEqual(trie.top_k("", 1), [("سلام", 100)])
        self.assertEqual(trie.top_k("ساخت", 0), [])
        self.assertEqual(trie.top_k("ناموجود", 10), [])

    def test_tie_break_is_lexicographic(self) -> None:
        trie = Trie()
        trie.insert("ب", 5)
        trie.insert("ا", 5)
        trie.insert("پ", 5)
        self.assertEqual(trie.top_k("", 3), [("ا", 5), ("ب", 5), ("پ", 5)])

    def test_collect_and_iter_words(self) -> None:
        trie = Trie()
        for word, frequency in [("ساختار", 2), ("ساختن", 3), ("سلام", 1)]:
            trie.insert(word, frequency)
        collected = sorted(trie.collect("ساخت"))
        self.assertEqual(collected, [("ساختار", 2), ("ساختن", 3)])
        self.assertEqual(
            list(trie.iter_words()),
            [("ساختار", 2), ("ساختن", 3), ("سلام", 1)],
        )

    def test_delete_word(self) -> None:
        trie = Trie()
        for word in ["ساخت", "ساختمان", "ساختار"]:
            trie.insert(word)
        nodes_before = trie.node_count
        self.assertTrue(trie.delete("ساخت"))
        self.assertFalse(trie.contains("ساخت"))
        self.assertTrue(trie.contains("ساختمان"))
        self.assertTrue(trie.contains("ساختار"))
        self.assertEqual(trie.count_prefix("ساخت"), 2)
        # The node for "ساخت" is still needed as an internal prefix.
        self.assertEqual(trie.node_count, nodes_before)
        self.assertEqual(trie.validate(), [])

    def test_delete_prunes_nodes(self) -> None:
        trie = Trie()
        trie.insert("ساختمان")
        trie.insert("سلام")
        before = trie.node_count
        self.assertTrue(trie.delete("ساختمان"))
        self.assertLess(trie.node_count, before)
        self.assertFalse(trie.contains("ساختمان"))
        self.assertTrue(trie.contains("سلام"))
        self.assertEqual(trie.word_count, 1)
        self.assertEqual(trie.validate(), [])

    def test_delete_missing_word(self) -> None:
        trie = Trie()
        trie.insert("سلام")
        self.assertFalse(trie.delete("ساختمان"))
        self.assertFalse(trie.delete("سل"))
        self.assertEqual(trie.word_count, 1)
        self.assertEqual(trie.validate(), [])

    def test_set_frequency_and_increment(self) -> None:
        trie = Trie()
        trie.insert("سلام", 2)
        self.assertTrue(trie.set_frequency("سلام", 10))
        self.assertEqual(trie.frequency("سلام"), 10)
        self.assertTrue(trie.increment("سلام", 5))
        self.assertEqual(trie.frequency("سلام"), 15)
        self.assertFalse(trie.increment("ناموجود", 1))
        self.assertFalse(trie.set_frequency("سلام", 0))
        self.assertFalse(trie.contains("سلام"))
        self.assertEqual(trie.validate(), [])

    def test_set_frequency_creates_word(self) -> None:
        trie = Trie()
        self.assertTrue(trie.set_frequency("تازه", 7))
        self.assertEqual(trie.frequency("تازه"), 7)
        self.assertEqual(trie.validate(), [])

    def test_clear(self) -> None:
        trie = Trie()
        trie.insert("سلام")
        trie.insert("دنیا")
        trie.clear()
        self.assertEqual(trie.word_count, 0)
        self.assertEqual(trie.node_count, 1)
        self.assertEqual(trie.validate(), [])

    def test_alphabet_is_sorted(self) -> None:
        trie = Trie()
        for char in "پباس":
            trie.insert(char)
        self.assertEqual(trie.alphabet, sorted("پباس"))


class TrieFuzzyTests(unittest.TestCase):
    def test_fuzzy_search_distance_one(self) -> None:
        trie = Trie()
        for word in ["کتاب", "کتب", "کتابی", "درب"]:
            trie.insert(word, 1)
        results = trie.fuzzy_search("کتاب", 1)
        by_word = {word: distance for word, _frequency, distance in results}
        self.assertEqual(by_word["کتاب"], 0)
        self.assertEqual(by_word["کتب"], 1)
        self.assertEqual(by_word["کتابی"], 1)
        self.assertNotIn("درب", by_word)

    def test_fuzzy_search_distance_two(self) -> None:
        trie = Trie()
        trie.insert("کتاب")
        results = trie.fuzzy_search("کنتاب", 2)
        self.assertEqual(results, [("کتاب", 1, 1)])
        results = trie.fuzzy_search("کتتب", 2)
        self.assertEqual(results, [("کتاب", 1, 1)])

    def test_fuzzy_search_empty(self) -> None:
        trie = Trie()
        trie.insert("کتاب")
        self.assertEqual(trie.fuzzy_search("", 2), [])


class TrieLargeTests(unittest.TestCase):
    def test_large_insert_and_validate(self) -> None:
        trie = Trie()
        words = [f"واژه{i}" for i in range(2000)]
        for index, word in enumerate(words):
            trie.insert(word, index + 1)
        self.assertEqual(trie.word_count, 2000)
        self.assertEqual(trie.validate(), [])
        for word in words[:50]:
            self.assertTrue(trie.contains(word))
        self.assertEqual(trie.top_k("واژه1", 5)[0][0], "واژه1999")


if __name__ == "__main__":
    unittest.main()
