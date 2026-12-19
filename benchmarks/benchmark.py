"""Empirical measurements for the Vajehyab report.

Run from the project root::

    python benchmarks/benchmark.py

The script builds tries of increasing size and reports build time, peak memory
(``tracemalloc``), node count and the cost of the main operations.  It is
deterministic: the same words are generated every time.
"""

from __future__ import annotations

import gc
import os
import random
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vajehyab.engine import WordFinder
from vajehyab.trie import Trie

LETTERS = "ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی"


def configure_console() -> None:
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


configure_console()


def make_word(index: int) -> str:
    """Create a deterministic, unique Persian-looking word."""
    number = index
    suffix = []
    while True:
        suffix.append(LETTERS[number % len(LETTERS)])
        number //= len(LETTERS)
        if number == 0:
            break
    return "واژه" + "".join(reversed(suffix))


def make_words(count: int) -> list[str]:
    return [make_word(index) for index in range(count)]


def make_misspelled(word: str) -> str:
    """Return a deterministic unknown word one substitution away from *word*.

    The generated words use only the Persian letters in ``LETTERS``.  Replacing
    the last character with a Latin ``x`` keeps the query outside the
    dictionary (the normalizer does not fold Latin letters), while the original
    word remains a distance-one suggestion.  This keeps both the correctness
    sanity check and the measured work meaningful.
    """
    return word[:-1] + "x"


def best_seconds(action, repeats: int = 3) -> float:
    """Run *action* a few times and return its fastest observed runtime."""
    best = float("inf")
    for _ in range(repeats):
        started = time.perf_counter()
        action()
        elapsed = time.perf_counter() - started
        if elapsed < best:
            best = elapsed
    return best


def measure(count: int) -> dict:
    words = make_words(count)
    gc.collect()
    tracemalloc.start()
    started = time.perf_counter()
    trie = Trie()
    for index, word in enumerate(words):
        trie.insert(word, index % 100 + 1)
    build_seconds = time.perf_counter() - started
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    rng = random.Random(42)
    sample = [words[rng.randrange(count)] for _ in range(2000)]
    started = time.perf_counter()
    for word in sample:
        trie.contains(word)
    search_seconds = time.perf_counter() - started

    prefix = words[count // 2][:6]
    prefix_seconds = best_seconds(lambda: trie.count_prefix(prefix), repeats=100)
    topk_seconds = best_seconds(lambda: trie.top_k(prefix, 10), repeats=3)

    finder = WordFinder()
    finder.trie = trie
    source = words[count // 2]
    misspelled = make_misspelled(source)
    if trie.contains(misspelled):
        raise AssertionError("benchmark query must not be in the dictionary")
    # Sanity check: the source word is a distance-one suggestion, so the
    # measured call actually exercises candidate generation and lookup.
    one_edit = finder.suggest(misspelled, 100_000)
    if not any(word == source for word, _frequency in one_edit):
        raise AssertionError("distance-one suggestion benchmark is not meaningful")
    suggest1_seconds = best_seconds(lambda: finder.suggest(misspelled, 10), repeats=3)
    suggest2_seconds = best_seconds(
        lambda: finder.suggest_distance2(misspelled, 10), repeats=3
    )

    return {
        "count": count,
        "build_seconds": build_seconds,
        "peak_mb": peak / (1024 * 1024),
        "nodes": trie.node_count,
        "search_us": search_seconds / len(sample) * 1_000_000,
        "prefix_us": prefix_seconds * 1_000_000,
        "topk_ms": topk_seconds * 1_000,
        "suggest1_ms": suggest1_seconds * 1_000,
        "suggest2_ms": suggest2_seconds * 1_000,
    }


def markdown(rows: list[dict]) -> str:
    lines = [
        "| تعداد واژه | ساخت (ثانیه) | اوج حافظه (مگابایت) | گره‌ها | جست‌وجو (میکروثانیه) | شمارش پیشوند (میکروثانیه) | top-k (میلی‌ثانیه) | پیشنهاد ۱ (میلی‌ثانیه) | پیشنهاد ۲ (میلی‌ثانیه) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {count:,} | {build_seconds:.3f} | {peak_mb:.2f} | {nodes:,} | "
            "{search_us:.2f} | {prefix_us:.2f} | {topk_ms:.3f} | "
            "{suggest1_ms:.3f} | {suggest2_ms:.3f} |".format(**row)
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    rows = [measure(count) for count in (1_000, 10_000, 50_000, 100_000)]
    table = markdown(rows)
    print(table)
    output = ROOT / "benchmarks" / "results.md"
    output.write_text(table, encoding="utf-8")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
