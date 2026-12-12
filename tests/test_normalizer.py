"""Unit tests for Persian normalisation and tokenisation."""

from __future__ import annotations

import unittest

from vajehyab.normalizer import iter_tokens, normalize_text, normalize_word, tokenize
from vajehyab.utils import (
    format_number,
    parse_positive_int,
    to_ascii_digits,
    to_persian_digits,
)


class NormalizerTests(unittest.TestCase):
    def test_arabic_yeh_and_kaf(self) -> None:
        self.assertEqual(normalize_word("كتاب"), "کتاب")
        self.assertEqual(normalize_word("مي‌سازد"), "میسازد")
        self.assertEqual(normalize_word("علي"), "علی")

    def test_diacritics_and_tatweel(self) -> None:
        self.assertEqual(normalize_word("كِتَاب"), "کتاب")
        self.assertEqual(normalize_word("ساخـتمان"), "ساختمان")
        self.assertEqual(normalize_word("مُحَمَّد"), "محمد")

    def test_alef_variants(self) -> None:
        self.assertEqual(normalize_word("آب"), "اب")
        self.assertEqual(normalize_word("أحمد"), "احمد")
        self.assertEqual(normalize_word("إسلام"), "اسلام")

    def test_half_space_is_removed(self) -> None:
        self.assertEqual(normalize_word("کتاب‌ها"), "کتابها")
        self.assertEqual(normalize_word("می‌رود"), "میرود")

    def test_zero_width_and_punctuation(self) -> None:
        self.assertEqual(normalize_word("\u200bسلام\u200f!"), "سلام")
        self.assertEqual(normalize_word("!!!"), "")
        self.assertEqual(normalize_word(""), "")

    def test_presentation_forms(self) -> None:
        # Arabic presentation forms are normalised by NFKC.
        self.assertEqual(normalize_word("ﻛﺘﺎﺏ"), "کتاب")

    def test_latin_lowercase(self) -> None:
        self.assertEqual(normalize_word("Hello"), "hello")

    def test_tokenize(self) -> None:
        self.assertEqual(
            tokenize("سلام، دنیا! ۱۲۳"),
            ["سلام", "دنیا", "۱۲۳"],
        )
        self.assertEqual(
            tokenize("می‌سازد و کتاب‌ها"),
            ["میسازد", "و", "کتابها"],
        )

    def test_iter_tokens_is_lazy(self) -> None:
        iterator = iter_tokens("یک دو سه")
        self.assertEqual(next(iterator), "یک")
        self.assertEqual(next(iterator), "دو")
        self.assertEqual(next(iterator), "سه")
        with self.assertRaises(StopIteration):
            next(iterator)

    def test_normalize_text_keeps_structure(self) -> None:
        result = normalize_text("كتاب‌ها، مي‌سازد!")
        self.assertEqual(result, "کتابها، میسازد!")


class DigitTests(unittest.TestCase):
    def test_persian_digits(self) -> None:
        self.assertEqual(to_persian_digits("123"), "۱۲۳")
        self.assertEqual(to_ascii_digits("۱۲۳"), "123")
        self.assertEqual(to_ascii_digits("٤٥٦"), "456")

    def test_format_number(self) -> None:
        self.assertEqual(format_number(1234567), "۱٬۲۳۴٬۵۶۷")
        self.assertEqual(format_number(0), "۰")

    def test_parse_positive_int(self) -> None:
        self.assertEqual(parse_positive_int("۱۲"), 12)
        self.assertEqual(parse_positive_int("12"), 12)
        with self.assertRaises(ValueError):
            parse_positive_int("صفر")
        with self.assertRaises(ValueError):
            parse_positive_int("0")


if __name__ == "__main__":
    unittest.main()
