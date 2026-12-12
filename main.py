"""Command-line entry point for the Vajehyab project.

Examples
--------
Interactive with the bundled sample corpus::

    python main.py --corpus data/sample_corpus.txt --bigrams

Run one command and exit::

    python main.py --corpus data/sample_corpus.txt --command "complete ساخت 3"

Show the guided demo::

    python main.py --demo
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from vajehyab.cli import CommandProcessor
from vajehyab.engine import WordFinder


def _configure_console() -> None:
    """Make Persian output work in the Windows console.

    The default Windows code page is often cp1252, which cannot encode Persian
    letters.  Switching the console and the three standard streams to UTF-8 is
    the least surprising behaviour for a Persian CLI.
    """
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


def _project_root() -> Path:
    return Path(__file__).resolve().parent


def _demo_commands() -> list[str]:
    return [
        "stats",
        "complete ساخت 3",
        "count ساخت",
        "suggest ساختمن",
        "suggest2 ساختمن 5",
        "next ساختار 4",
        "learn ساختار 50",
        "complete ساخت 3",
        "stats",
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vajehyab",
        description="واژه‌یاب: تکمیل خودکار و پیشنهاد املایی فارسی با درخت پیشوندی",
    )
    parser.add_argument(
        "-c",
        "--corpus",
        help="مسیر پیکره‌ی متنی UTF-8 برای بارگذاری",
    )
    parser.add_argument(
        "-l",
        "--load",
        help="مسیر فایل جدول واژه/بسامد برای بارگذاری",
    )
    parser.add_argument(
        "-b",
        "--bigrams",
        action="store_true",
        help="ساخت درخت جفت‌واژه‌ها هنگام بارگذاری پیکره",
    )
    parser.add_argument(
        "-x",
        "--command",
        action="append",
        default=[],
        help="یک فرمان برای اجرا و خروج (قابل تکرار)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="اجرای نمایش هدایت‌شده روی پیکره‌ی نمونه",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    args = build_parser().parse_args(argv)
    finder = WordFinder(build_bigrams=args.bigrams)

    try:
        if args.corpus:
            finder.load_corpus(args.corpus, build_bigrams=args.bigrams)
        if args.load:
            finder.load_frequencies(args.load)
    except (OSError, ValueError) as exc:
        print(f"خطا در بارگذاری: {exc}", file=sys.stderr)
        return 1

    processor = CommandProcessor(finder)

    if args.demo:
        sample = _project_root() / "data" / "sample_corpus.txt"
        if not sample.exists():
            print(f"پیکره‌ی نمونه پیدا نشد: {sample}", file=sys.stderr)
            return 1
        finder = WordFinder(build_bigrams=True)
        finder.load_corpus(str(sample), build_bigrams=True)
        processor = CommandProcessor(finder)
        print("=== نمایش واژه‌یاب ===")
        for command in _demo_commands():
            print(f"\n> {command}")
            processor.execute(command)
        return 0

    if args.command:
        for command in args.command:
            print(f"> {command}")
            if not processor.execute(command):
                break
        return 0

    return processor.run_interactive()


if __name__ == "__main__":
    raise SystemExit(main())
