"""Interactive command-line interface for Vajehyab.

The processor is separated from ``input()`` so that tests can feed commands
and inspect the produced text without spawning a subprocess.
"""

from __future__ import annotations

import sys
import time
from typing import List, TextIO

from .engine import WordFinder
from .utils import format_number, parse_positive_int

_QUOTE_PAIRS = {
    '"': '"',
    "'": "'",
    "«": "»",
    "“": "”",
}


def split_command_line(line: str) -> List[str]:
    """Split a command line without depending on ``shlex``.

    The parser supports ASCII single/double quotes and Persian/typographic
    quotes.  Backslashes are treated literally, which is important for Windows
    paths.  A quote can be used around a path that contains spaces.
    """
    tokens: List[str] = []
    buffer: List[str] = []
    closing_quote: str | None = None

    for char in line:
        if closing_quote is not None:
            if char == closing_quote:
                closing_quote = None
            else:
                buffer.append(char)
            continue

        if char in _QUOTE_PAIRS:
            closing_quote = _QUOTE_PAIRS[char]
            continue
        if char.isspace():
            if buffer:
                tokens.append("".join(buffer))
                buffer.clear()
            continue
        buffer.append(char)

    if closing_quote is not None:
        raise ValueError("گیومه‌ی بسته‌نشده در فرمان")
    if buffer:
        tokens.append("".join(buffer))
    return tokens

HELP_TEXT = """فرمان‌های واژه‌یاب:

  load-corpus <مسیر> [--bigrams]   بارگذاری پیکره‌ی متنی
  load <مسیر>                      بارگذاری جدول واژه/بسامد
  save <مسیر>                      ذخیره‌ی جدول واژه/بسامد
  load-bigrams <مسیر>              بارگذاری جدول جفت‌واژه‌ها
  save-bigrams <مسیر>              ذخیره‌ی جدول جفت‌واژه‌ها
  complete <پیشوند> [k]            k تکمیل خودکار پرتکرار
  suggest <واژه> [k]               پیشنهاد املایی با فاصله‌ی ۱
  suggest2 <واژه> [k]              پیشنهاد املایی با فاصله‌ی ۲ (امتیازی)
  next <واژه> [k]                  پیشنهاد واژه‌ی بعدی با جفت‌واژه (امتیازی)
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

نام‌های فارسی نیز پذیرفته می‌شوند: تکمیل، پیشنهاد، بعدی، شمارش، بسامد،
افزودن، حذف، یادگیری، آمار، راهنما، خروج.
"""

_ALIASES = {
    "load-corpus": "load-corpus",
    "پیکره": "load-corpus",
    "load": "load",
    "بارگذاری": "load",
    "save": "save",
    "ذخیره": "save",
    "load-bigrams": "load-bigrams",
    "save-bigrams": "save-bigrams",
    "complete": "complete",
    "تکمیل": "complete",
    "suggest": "suggest",
    "پیشنهاد": "suggest",
    "suggest2": "suggest2",
    "پیشنهاد۲": "suggest2",
    "next": "next",
    "بعدی": "next",
    "count": "count",
    "شمارش": "count",
    "freq": "freq",
    "بسامد": "freq",
    "add": "add",
    "افزودن": "add",
    "remove": "remove",
    "حذف": "remove",
    "learn": "learn",
    "یادگیری": "learn",
    "top": "top",
    "برترین": "top",
    "stats": "stats",
    "آمار": "stats",
    "validate": "validate",
    "reset": "reset",
    "help": "help",
    "راهنما": "help",
    "exit": "quit",
    "quit": "quit",
    "خروج": "quit",
}


class CommandProcessor:
    """Execute Vajehyab commands against a :class:`WordFinder`."""

    def __init__(self, finder: WordFinder | None = None, out: TextIO | None = None) -> None:
        self.finder = finder if finder is not None else WordFinder()
        self.out = out if out is not None else sys.stdout

    # ------------------------------------------------------------------
    # Output helpers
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

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------
    @staticmethod
    def _parse(line: str) -> List[str]:
        """Split a command line, keeping Windows paths and Persian quotes."""
        return split_command_line(line)

    @staticmethod
    def _optional_k(tokens: List[str], index: int, default: int = 10) -> int:
        if len(tokens) <= index:
            return default
        return parse_positive_int(tokens[index], default)

    # ------------------------------------------------------------------
    # Command execution
    # ------------------------------------------------------------------
    def execute(self, line: str) -> bool:
        """Execute one line.  Returns ``False`` when the user asks to quit."""
        try:
            tokens = self._parse(line)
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
        except (ValueError, OSError, FileNotFoundError) as exc:
            self._write(f"خطا: {exc}")
        return True

    def _dispatch(self, command: str, tokens: List[str]) -> None:
        finder = self.finder

        if command == "help":
            self._write(HELP_TEXT)
            return

        if command == "load-corpus":
            if len(tokens) < 2:
                raise ValueError("مسیر پیکره را وارد کنید")
            path = tokens[1]
            use_bigrams = "--bigrams" in tokens[2:] or "بزرگ" in tokens[2:]
            started = time.perf_counter()
            token_count = finder.load_corpus(path, build_bigrams=use_bigrams)
            elapsed = time.perf_counter() - started
            stats = finder.stats()
            self._write(
                f"پیکره بارگذاری شد: {self._fa(token_count)} توکن، "
                f"{self._fa(stats['words'])} واژه‌ی یکتا، "
                f"{self._fa(stats['nodes'])} گره "
                f"({elapsed:.3f} ثانیه)."
            )
            if use_bigrams:
                self._write(
                    f"درخت جفت‌واژه‌ها: {self._fa(stats['bigram_pairs'])} جفت، "
                    f"{self._fa(stats['bigram_nodes'])} گره."
                )
            return

        if command == "load":
            if len(tokens) < 2:
                raise ValueError("مسیر فایل را وارد کنید")
            count = finder.load_frequencies(tokens[1])
            stats = finder.stats()
            self._write(
                f"{self._fa(count)} ردیف بارگذاری شد؛ "
                f"{self._fa(stats['words'])} واژه و {self._fa(stats['nodes'])} گره."
            )
            return

        if command == "save":
            if len(tokens) < 2:
                raise ValueError("مسیر فایل را وارد کنید")
            count = finder.save_frequencies(tokens[1])
            self._write(f"{self._fa(count)} واژه در «{tokens[1]}» ذخیره شد.")
            return

        if command == "load-bigrams":
            if len(tokens) < 2:
                raise ValueError("مسیر فایل را وارد کنید")
            count = finder.load_bigrams(tokens[1])
            self._write(f"{self._fa(count)} جفت‌واژه بارگذاری شد.")
            return

        if command == "save-bigrams":
            if len(tokens) < 2:
                raise ValueError("مسیر فایل را وارد کنید")
            count = finder.save_bigrams(tokens[1])
            self._write(f"{self._fa(count)} جفت‌واژه در «{tokens[1]}» ذخیره شد.")
            return

        if command == "complete":
            if len(tokens) < 2:
                raise ValueError("پیشوند را وارد کنید")
            prefix = tokens[1]
            k = self._optional_k(tokens, 2)
            results = finder.complete(prefix, k)
            if not results:
                self._write(f"هیچ تکمیلی برای «{prefix}» یافت نشد.")
            else:
                self._write(self._numbered(results))
            return

        if command == "suggest":
            if len(tokens) < 2:
                raise ValueError("واژه را وارد کنید")
            word = tokens[1]
            k = self._optional_k(tokens, 2)
            if finder.contains(word):
                self._write(
                    f"«{word}» در فرهنگ لغت موجود است "
                    f"(بسامد {self._fa(finder.frequency(word))})."
                )
                return
            results = finder.suggest(word, k)
            if not results:
                self._write(f"«{word}» در فرهنگ لغت نیست. پیشنهادی یافت نشد.")
            else:
                self._write(f"«{word}» در فرهنگ لغت نیست. پیشنهادها:")
                self._write(self._numbered(results))
            return

        if command == "suggest2":
            if len(tokens) < 2:
                raise ValueError("واژه را وارد کنید")
            word = tokens[1]
            k = self._optional_k(tokens, 2)
            if finder.contains(word):
                self._write(
                    f"«{word}» در فرهنگ لغت موجود است "
                    f"(بسامد {self._fa(finder.frequency(word))})."
                )
                return
            results = finder.suggest_distance2(word, k)
            if not results:
                self._write(f"«{word}» در فرهنگ لغت نیست. پیشنهادی تا فاصله‌ی ۲ یافت نشد.")
            else:
                self._write(f"«{word}» در فرهنگ لغت نیست. پیشنهادها (فاصله‌ی ۱ و ۲):")
                self._write(self._numbered(results, with_distance=True))
            return

        if command == "next":
            if len(tokens) < 2:
                raise ValueError("واژه را وارد کنید")
            word = tokens[1]
            k = self._optional_k(tokens, 2)
            if finder.bigram_trie is None:
                self._write("درخت جفت‌واژه‌ها فعال نیست.")
                return
            results = finder.next_words(word, k)
            if not results:
                self._write(f"برای «{word}» پیشنهاد واژه‌ی بعدی یافت نشد.")
            else:
                self._write(f"واژه‌های بعدی پیشنهادی پس از «{word}»:")
                self._write(self._numbered(results))
            return

        if command == "count":
            if len(tokens) < 2:
                raise ValueError("پیشوند را وارد کنید")
            prefix = tokens[1]
            self._write(
                f"تعداد واژه‌های با پیشوند «{prefix}»: "
                f"{self._fa(finder.count_prefix(prefix))}"
            )
            return

        if command == "freq":
            if len(tokens) < 2:
                raise ValueError("واژه را وارد کنید")
            word = tokens[1]
            frequency = finder.frequency(word)
            if frequency == 0:
                self._write(f"«{word}» در فرهنگ لغت نیست.")
            else:
                self._write(f"بسامد «{word}»: {self._fa(frequency)}")
            return

        if command == "add":
            if len(tokens) < 2:
                raise ValueError("واژه را وارد کنید")
            word = tokens[1]
            frequency = self._optional_k(tokens, 2, default=1)
            is_new = finder.add_word(word, frequency)
            new_frequency = finder.frequency(word)
            if is_new:
                self._write(
                    f"واژه‌ی «{word}» با بسامد {self._fa(frequency)} افزوده شد."
                )
            else:
                self._write(
                    f"بسامد «{word}» به {self._fa(new_frequency)} افزایش یافت."
                )
            return

        if command == "remove":
            if len(tokens) < 2:
                raise ValueError("واژه را وارد کنید")
            word = tokens[1]
            if finder.remove_word(word):
                self._write(f"واژه‌ی «{word}» حذف شد.")
            else:
                self._write(f"واژه‌ی «{word}» در فرهنگ لغت نبود.")
            return

        if command == "learn":
            if len(tokens) < 2:
                raise ValueError("واژه را وارد کنید")
            word = tokens[1]
            delta = self._optional_k(tokens, 2, default=1)
            finder.learn(word, delta)
            self._write(
                f"بسامد «{word}» به {self._fa(finder.frequency(word))} افزایش یافت."
            )
            return

        if command == "top":
            k = self._optional_k(tokens, 1)
            results = finder.complete("", k)
            if not results:
                self._write("فرهنگ لغت خالی است.")
            else:
                self._write(f"{self._fa(k)} واژه‌ی پرتکرار:")
                self._write(self._numbered(results))
            return

        if command == "stats":
            stats = finder.stats()
            self._write("آمار واژه‌یاب:")
            self._write(f"  تعداد واژه‌ها: {self._fa(stats['words'])}")
            self._write(f"  تعداد گره‌ها: {self._fa(stats['nodes'])}")
            self._write(f"  مجموع بسامدها: {self._fa(stats['total_frequency'])}")
            self._write(f"  اندازه‌ی الفبا: {self._fa(stats['alphabet_size'])}")
            if stats["bigram_pairs"]:
                self._write(f"  تعداد جفت‌واژه‌ها: {self._fa(stats['bigram_pairs'])}")
                self._write(f"  گره‌های درخت جفت‌واژه: {self._fa(stats['bigram_nodes'])}")
            return

        if command == "validate":
            errors = finder.validate()
            if not errors:
                self._write("همه‌ی بررسی‌های سازگاری درخت درست است.")
            else:
                self._write("ناسازگاری‌های یافت‌شده:")
                for error in errors:
                    self._write("  - " + error)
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
