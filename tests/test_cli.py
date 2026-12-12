"""Unit tests for the command-line processor."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path

from vajehyab.cli import CommandProcessor
from vajehyab.engine import WordFinder
from vajehyab.utils import format_number


class CommandProcessorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.finder = WordFinder()
        self.finder.load_text(
            "ساختار ساختار ساختار ساختن ساختمان کتاب کتاب کتاب"
        )
        self.output = io.StringIO()
        self.processor = CommandProcessor(self.finder, self.output)

    def run_command(self, line: str) -> tuple[bool, str]:
        self.output.seek(0)
        self.output.truncate(0)
        keep_running = self.processor.execute(line)
        return keep_running, self.output.getvalue()

    def test_complete(self) -> None:
        _keep, text = self.run_command("complete ساخت 2")
        self.assertIn("ساختار", text)
        self.assertIn("ساختمان", text)
        self.assertNotIn("ساختن", text)
        self.assertIn(format_number(3), text)
        self.assertLess(text.find("ساختار"), text.find("ساختمان"))

    def test_persian_alias(self) -> None:
        _keep, text = self.run_command("تکمیل ساخت 1")
        self.assertIn("ساختار", text)
        self.assertNotIn("ساختن", text)

    def test_count_and_freq(self) -> None:
        _keep, text = self.run_command("count ساخت")
        self.assertIn(format_number(3), text)
        _keep, text = self.run_command("freq کتاب")
        self.assertIn(format_number(3), text)
        _keep, text = self.run_command("freq ناموجود")
        self.assertIn("نیست", text)

    def test_suggest_unknown_and_known(self) -> None:
        _keep, text = self.run_command("suggest کتاتب")
        self.assertIn("پیشنهاد", text)
        self.assertIn("کتاب", text)
        _keep, text = self.run_command("suggest کتاب")
        self.assertIn("موجود است", text)

    def test_suggest2(self) -> None:
        _keep, text = self.run_command("suggest2 کنتاب 5")
        self.assertIn("کتاب", text)
        self.assertIn("فاصله", text)

    def test_add_remove_learn(self) -> None:
        _keep, text = self.run_command("add دنیا 2")
        self.assertIn("افزوده شد", text)
        self.assertEqual(self.finder.frequency("دنیا"), 2)
        _keep, text = self.run_command("learn دنیا 3")
        self.assertEqual(self.finder.frequency("دنیا"), 5)
        _keep, text = self.run_command("remove دنیا")
        self.assertIn("حذف شد", text)
        self.assertFalse(self.finder.contains("دنیا"))

    def test_stats_and_validate(self) -> None:
        _keep, text = self.run_command("stats")
        self.assertIn("تعداد واژه‌ها", text)
        self.assertIn("تعداد گره‌ها", text)
        _keep, text = self.run_command("validate")
        self.assertIn("درست", text)

    def test_unknown_command(self) -> None:
        keep, text = self.run_command("blah")
        self.assertTrue(keep)
        self.assertIn("ناشناخته", text)

    def test_missing_arguments(self) -> None:
        _keep, text = self.run_command("complete")
        self.assertIn("خطا", text)

    def test_quit(self) -> None:
        keep, _text = self.run_command("exit")
        self.assertFalse(keep)
        keep, _text = self.run_command("خروج")
        self.assertFalse(keep)

    def test_parse_quoted_windows_path(self) -> None:
        tokens = CommandProcessor._parse('load "C:\\A B\\freq.tsv"')
        self.assertEqual(tokens, ["load", "C:\\A B\\freq.tsv"])

    def test_parse_persian_quotes(self) -> None:
        tokens = CommandProcessor._parse("complete «ساخت» 3")
        self.assertEqual(tokens, ["complete", "ساخت", "3"])

    def test_load_corpus_and_next(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corpus.txt"
            path.write_text("سلام دنیا. سلام دنیا. سلام کشور.", encoding="utf-8")
            _keep, text = self.run_command(f'load-corpus "{path}" --bigrams')
            self.assertIn("پیکره بارگذاری شد", text)
            _keep, text = self.run_command("next سلام 5")
            self.assertIn("دنیا", text)
            self.assertIn(format_number(2), text)

    def test_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "freq.tsv"
            _keep, text = self.run_command(f'save "{path}"')
            self.assertIn("ذخیره شد", text)
            self.assertTrue(path.exists())
            new_finder = WordFinder()
            new_processor = CommandProcessor(new_finder, io.StringIO())
            new_processor.execute(f'load "{path}"')
            self.assertEqual(new_finder.frequency("کتاب"), 3)

    def test_top_and_reset(self) -> None:
        _keep, text = self.run_command("top 1")
        self.assertIn("ساختار", text)
        _keep, text = self.run_command("reset")
        self.assertIn("پاک شد", text)
        self.assertEqual(self.finder.stats()["words"], 0)


if __name__ == "__main__":
    unittest.main()
