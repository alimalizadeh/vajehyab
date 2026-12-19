"""Command-line interface for Vajehyab.

Interactive with the bundled sample corpus::

    python main.py --corpus data/sample_corpus.txt

Run one command and exit::

    python main.py --corpus data/sample_corpus.txt --command "complete ساخت 3"

Show the guided demo::

    python main.py --demo
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import List, TextIO

from vajehyab.engine import WordFinder, format_number, parse_positive_int

_QUOTE_PAIRS = {'"': '"', "'": "'", "«": "»", "“": "”"}


def split_command_line(line: str) -> List[str]:
    """Split a command line, supporting quotes and Windows paths."""
    tokens: List[str] = []
    buffer: List[str] = []
    closing_quote: str | None = None

    for char in line:
        if closing_quote is not None:
            if char == closing_quote:
                closing_quote = None
            else:
                buffer.append(char)
        elif char in _QUOTE_PAIRS:
            closing_quote = _QUOTE_PAIRS[char]
        elif char.isspace():
            if buffer:
                tokens.append("".join(buffer))
                buffer.clear()
        else:
            buffer.append(char)

    if closing_quote is not None:
        raise ValueError("گیومه‌ی بسته‌نشده در فرمان")
    if buffer:
        tokens.append("".join(buffer))
    return tokens


HELP_TEXT = """فرمان‌های واژه‌یاب:

  load-corpus <مسیر>               بارگذاری پیکره‌ی متنی
  load <مسیر>                      بارگذاری جدول واژه/بسامد
  save <مسیر>                      ذخیره‌ی جدول واژه/بسامد
  complete <پیشوند> [k]            k تکمیل خودکار پرتکرار
  suggest <واژه> [k]               پیشنهاد املایی با فاصله‌ی ۱
  suggest2 <واژه> [k]              پیشنهاد املایی با فاصله‌ی ۲ (امتیازی)
  count <پیشوند>                   شمارش واژه‌های دارای پیشوند
  freq <واژه>                      بسامد یک واژه
  add <واژه> [بسامد]               افزودن واژه
  remove <واژه>                    حذف واژه
  learn <واژه> [مقدار]             افزایش بسامد (یادگیری از کاربر)
  top [k]                          k واژه‌ی پرتکرار کل فرهنگ
  stats                            آمار ساختار
  validate                          بررسی سازگاری درخت
  reset                            پاک کردن همه‌ی داده‌ها
  help                             نمایش این راهنما
  exit / quit                      خروج

نام‌های فارسی: پیکره، بارگذاری، ذخیره، تکمیل، پیشنهاد، پیشنهاد۲، شمارش،
بسامد، افزودن، حذف، یادگیری، برترین، آمار، راهنما، خروج.
"""

_ALIASES = {
    "load-corpus": "load-corpus", "پیکره": "load-corpus",
    "load": "load", "بارگذاری": "load",
    "save": "save", "ذخیره": "save",
    "complete": "complete", "تکمیل": "complete",
    "suggest": "suggest", "پیشنهاد": "suggest",
    "suggest2": "suggest2", "پیشنهاد۲": "suggest2",
    "count": "count", "شمارش": "count",
    "freq": "freq", "بسامد": "freq",
    "add": "add", "افزودن": "add",
    "remove": "remove", "حذف": "remove",
    "learn": "learn", "یادگیری": "learn",
    "top": "top", "برترین": "top",
    "stats": "stats", "آمار": "stats",
    "validate": "validate", "reset": "reset",
    "help": "help", "راهنما": "help",
    "exit": "quit", "quit": "quit", "خروج": "quit",
}


class CommandProcessor:
    """Execute Vajehyab commands against a :class:`WordFinder`."""

    def __init__(
        self, finder: WordFinder | None = None, out: TextIO | None = None
    ) -> None:
        self.finder = finder if finder is not None else WordFinder()
        self.out = out if out is not None else sys.stdout

    # ------------------------------------------------------------------
    # Output and parsing helpers
    # ------------------------------------------------------------------
    def _write(self, text: str = "") -> None:
        self.out.write(text + "\n")
        self.out.flush()

    @staticmethod
    def _fa(value: int) -> str:
        return format_number(value)

    def _numbered(self, items, with_distance: bool = False) -> str:
        lines: List[str] = []
        for index, item in enumerate(items, start=1):
            if with_distance:
                word, frequency, distance = item
                lines.append(
                    f"{self._fa(index)}. {word} "
                    f"(بسامد {self._fa(frequency)}، فاصله {self._fa(distance)})"
                )
            else:
                word, frequency = item
                lines.append(f"{self._fa(index)}. {word} (بسامد {self._fa(frequency)})")
        return "\n".join(lines)

    @staticmethod
    def _optional_int(tokens: List[str], index: int, default: int = 10) -> int:
        if len(tokens) <= index:
            return default
        return parse_positive_int(tokens[index], default)

    @staticmethod
    def _require(tokens: List[str], message: str) -> str:
        if len(tokens) < 2:
            raise ValueError(message)
        return tokens[1]

    # ------------------------------------------------------------------
    # Command execution
    # ------------------------------------------------------------------
    def execute(self, line: str) -> bool:
        """Execute one line; return ``False`` when the user asks to quit."""
        try:
            tokens = split_command_line(line)
        except ValueError as exc:
            self._write(f"خطا: {exc}")
            return True
        if not tokens:
            return True

        command = _ALIASES.get(tokens[0].lower()) or _ALIASES.get(tokens[0])
        if command is None:
            self._write(f"فرمان ناشناخته: {tokens[0]}")
            self._write("برای دیدن فرمان‌ها «help» را اجرا کنید.")
            return True
        if command == "quit":
            return False

        try:
            self._dispatch(command, tokens)
        except (ValueError, OSError) as exc:
            self._write(f"خطا: {exc}")
        return True

    def _dispatch(self, command: str, tokens: List[str]) -> None:
        finder = self.finder

        if command == "help":
            self._write(HELP_TEXT)
            return

        if command == "load-corpus":
            path = self._require(tokens, "مسیر پیکره را وارد کنید")
            started = time.perf_counter()
            token_count = finder.load_corpus(path)
            elapsed = time.perf_counter() - started
            stats = finder.stats()
            self._write(
                f"پیکره بارگذاری شد: {self._fa(token_count)} توکن، "
                f"{self._fa(stats['words'])} واژه‌ی یکتا، "
                f"{self._fa(stats['nodes'])} گره "
                f"({elapsed:.3f} ثانیه)."
            )
            return

        if command == "load":
            path = self._require(tokens, "مسیر فایل را وارد کنید")
            count = finder.load_frequencies(path)
            stats = finder.stats()
            self._write(
                f"{self._fa(count)} ردیف بارگذاری شد؛ "
                f"{self._fa(stats['words'])} واژه و {self._fa(stats['nodes'])} گره."
            )
            return

        if command == "save":
            path = self._require(tokens, "مسیر فایل را وارد کنید")
            count = finder.save_frequencies(path)
            self._write(f"{self._fa(count)} واژه در «{path}» ذخیره شد.")
            return

        if command == "complete":
            prefix = self._require(tokens, "پیشوند را وارد کنید")
            results = finder.complete(prefix, self._optional_int(tokens, 2))
            if results:
                self._write(self._numbered(results))
            else:
                self._write(f"هیچ تکمیلی برای «{prefix}» یافت نشد.")
            return

        if command in ("suggest", "suggest2"):
            word = self._require(tokens, "واژه را وارد کنید")
            k = self._optional_int(tokens, 2)
            if finder.contains(word):
                self._write(
                    f"«{word}» در فرهنگ لغت موجود است "
                    f"(بسامد {self._fa(finder.frequency(word))})."
                )
                return
            if command == "suggest":
                results = finder.suggest(word, k)
                empty = f"«{word}» در فرهنگ لغت نیست. پیشنهادی یافت نشد."
                title = f"«{word}» در فرهنگ لغت نیست. پیشنهادها:"
                with_distance = False
            else:
                results = finder.suggest_distance2(word, k)
                empty = f"«{word}» در فرهنگ لغت نیست. پیشنهادی تا فاصله‌ی ۲ یافت نشد."
                title = f"«{word}» در فرهنگ لغت نیست. پیشنهادها (فاصله‌ی ۱ و ۲):"
                with_distance = True
            if results:
                self._write(title)
                self._write(self._numbered(results, with_distance))
            else:
                self._write(empty)
            return

        if command == "count":
            prefix = self._require(tokens, "پیشوند را وارد کنید")
            self._write(
                f"تعداد واژه‌های با پیشوند «{prefix}»: "
                f"{self._fa(finder.count_prefix(prefix))}"
            )
            return

        if command == "freq":
            word = self._require(tokens, "واژه را وارد کنید")
            frequency = finder.frequency(word)
            if frequency == 0:
                self._write(f"«{word}» در فرهنگ لغت نیست.")
            else:
                self._write(f"بسامد «{word}»: {self._fa(frequency)}")
            return

        if command == "add":
            word = self._require(tokens, "واژه را وارد کنید")
            frequency = self._optional_int(tokens, 2, default=1)
            if finder.add_word(word, frequency):
                self._write(
                    f"واژه‌ی «{word}» با بسامد {self._fa(frequency)} افزوده شد."
                )
            else:
                self._write(
                    f"بسامد «{word}» به {self._fa(finder.frequency(word))} افزایش یافت."
                )
            return

        if command == "remove":
            word = self._require(tokens, "واژه را وارد کنید")
            if finder.remove_word(word):
                self._write(f"واژه‌ی «{word}» حذف شد.")
            else:
                self._write(f"واژه‌ی «{word}» در فرهنگ لغت نبود.")
            return

        if command == "learn":
            word = self._require(tokens, "واژه را وارد کنید")
            delta = self._optional_int(tokens, 2, default=1)
            finder.learn(word, delta)
            self._write(
                f"بسامد «{word}» به {self._fa(finder.frequency(word))} افزایش یافت."
            )
            return

        if command == "top":
            k = self._optional_int(tokens, 1)
            results = finder.complete("", k)
            if results:
                self._write(f"{self._fa(k)} واژه‌ی پرتکرار:")
                self._write(self._numbered(results))
            else:
                self._write("فرهنگ لغت خالی است.")
            return

        if command == "stats":
            stats = finder.stats()
            self._write("آمار واژه‌یاب:")
            self._write(f"  تعداد واژه‌ها: {self._fa(stats['words'])}")
            self._write(f"  تعداد گره‌ها: {self._fa(stats['nodes'])}")
            self._write(f"  مجموع بسامدها: {self._fa(stats['total_frequency'])}")
            self._write(f"  اندازه‌ی الفبا: {self._fa(stats['alphabet_size'])}")
            return

        if command == "validate":
            errors = finder.validate()
            if errors:
                self._write("ناسازگاری‌های یافت‌شده:")
                for error in errors:
                    self._write("  - " + error)
            else:
                self._write("همه‌ی بررسی‌های سازگاری درخت درست است.")
            return

        if command == "reset":
            finder.clear()
            self._write("همه‌ی داده‌ها پاک شد.")
            return

        raise ValueError(f"فرمان پشتیبانی‌نشده: {command}")

    # ------------------------------------------------------------------
    # Interactive loop
    # ------------------------------------------------------------------
    def run_interactive(self, prompt: str = "واژه‌یاب> ") -> int:
        self._write("به واژه‌یاب خوش آمدید. برای راهنما «help» را بنویسید.")
        while True:
            try:
                line = input(prompt)
            except (EOFError, KeyboardInterrupt):
                self._write()
                break
            if not self.execute(line):
                break
        return 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _configure_console() -> None:
    """Use UTF-8 in the Windows console and in Python's streams."""
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _demo_commands() -> List[str]:
    return [
        "stats",
        "complete ساخت 3",
        "count ساخت",
        "suggest ساختمن",
        "suggest2 ساختمن 5",
        "learn ساختار 50",
        "complete ساخت 3",
        "stats",
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vajehyab",
        description="واژه‌یاب: تکمیل خودکار و پیشنهاد املایی فارسی با درخت پیشوندی",
    )
    parser.add_argument("-c", "--corpus", help="مسیر پیکره‌ی متنی UTF-8 برای بارگذاری")
    parser.add_argument("-l", "--load", help="مسیر فایل جدول واژه/بسامد برای بارگذاری")
    parser.add_argument(
        "-x", "--command", action="append", default=[],
        help="یک فرمان برای اجرا و خروج (قابل تکرار)",
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="اجرای نمایش هدایت‌شده روی پیکره‌ی نمونه",
    )
    return parser


def main(argv: List[str] | None = None) -> int:
    _configure_console()
    args = build_parser().parse_args(argv)

    if args.demo:
        sample = Path(__file__).resolve().parent / "data" / "sample_corpus.txt"
        if not sample.exists():
            print(f"پیکره‌ی نمونه پیدا نشد: {sample}", file=sys.stderr)
            return 1
        args.corpus = str(sample)
        args.load = None
        args.command = _demo_commands()

    finder = WordFinder()
    try:
        if args.corpus:
            finder.load_corpus(args.corpus)
        if args.load:
            finder.load_frequencies(args.load)
    except (OSError, ValueError) as exc:
        print(f"خطا در بارگذاری: {exc}", file=sys.stderr)
        return 1

    if args.demo:
        print("=== نمایش واژه‌یاب ===")

    processor = CommandProcessor(finder)
    if args.command:
        for command in args.command:
            print(f"\n> {command}" if args.demo else f"> {command}")
            if not processor.execute(command):
                break
        return 0

    return processor.run_interactive()


if __name__ == "__main__":
    raise SystemExit(main())
