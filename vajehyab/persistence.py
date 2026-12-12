"""Saving and restoring the word/frequency table.

The on-disk format is a small, human-readable UTF-8 TSV file::

    # vajehyab-frequencies v1
    ساختمان\t15
    ساختار\t78

Only words and their frequencies are stored.  Rebuilding the trie from this
table is deterministic and restores all counts exactly.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from .corpus import split_bigram_key
from .normalizer import normalize_word
from .trie import Trie
from .utils import parse_positive_int, read_text_file

FREQUENCY_HEADER = "# vajehyab-frequencies v1"
BIGRAM_HEADER = "# vajehyab-bigrams v1"


def save_frequencies(trie: Trie, path: str | Path) -> int:
    """Write every (word, frequency) pair and return the number of rows."""
    file_path = Path(path)
    if file_path.parent and not file_path.parent.exists():
        file_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with file_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(FREQUENCY_HEADER + "\n")
        for word, frequency in trie.iter_words():
            handle.write(f"{word}\t{frequency}\n")
            count += 1
    return count


def load_frequencies(path: str | Path) -> List[Tuple[str, int]]:
    """Read a frequency file and return a list of (word, frequency)."""
    text = read_text_file(path)
    rows: List[Tuple[str, int]] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "\t" in line:
            parts = line.split("\t")
        else:
            # Be tolerant of hand-edited files that use spaces.
            parts = line.rsplit(None, 1)
        if len(parts) != 2:
            raise ValueError(
                f"خط {line_number}: قالب باید «واژه<TAB>بسامد» باشد"
            )
        word = normalize_word(parts[0])
        if not word:
            raise ValueError(f"خط {line_number}: واژه خالی است")
        try:
            frequency = parse_positive_int(parts[1])
        except ValueError as exc:
            raise ValueError(f"خط {line_number}: {exc}") from exc
        rows.append((word, frequency))
    return rows


def save_bigrams(bigram_trie: Trie, path: str | Path) -> int:
    """Write every bigram and its count and return the number of rows."""
    file_path = Path(path)
    if file_path.parent and not file_path.parent.exists():
        file_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with file_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(BIGRAM_HEADER + "\n")
        for key, frequency in bigram_trie.iter_words():
            first, second = split_bigram_key(key)
            if not second:
                continue
            handle.write(f"{first}\t{second}\t{frequency}\n")
            count += 1
    return count


def load_bigrams(path: str | Path) -> List[Tuple[str, str, int]]:
    """Read a bigram file and return (first, second, count) rows."""
    text = read_text_file(path)
    rows: List[Tuple[str, str, int]] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            raise ValueError(
                f"خط {line_number}: قالب باید «واژه۱<TAB>واژه۲<TAB>بسامد» باشد"
            )
        first = normalize_word(parts[0])
        second = normalize_word(parts[1])
        if not first or not second:
            raise ValueError(f"خط {line_number}: واژه خالی است")
        try:
            frequency = parse_positive_int(parts[2])
        except ValueError as exc:
            raise ValueError(f"خط {line_number}: {exc}") from exc
        rows.append((first, second, frequency))
    return rows
