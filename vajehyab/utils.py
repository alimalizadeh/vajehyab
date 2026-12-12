"""Small helpers used by the command-line interface and the report tools."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

_PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_ASCII_DIGITS = "0123456789"
_THOUSANDS_SEPARATOR = "٬"


def to_persian_digits(value: int | str) -> str:
    """Convert ASCII digits in *value* to Persian digits."""
    text = str(value)
    result = []
    for ch in text:
        if "0" <= ch <= "9":
            result.append(_PERSIAN_DIGITS[ord(ch) - ord("0")])
        else:
            result.append(ch)
    return "".join(result)


def to_ascii_digits(value: str) -> str:
    """Convert Persian/Arabic-Indic digits in *value* to ASCII digits."""
    result = []
    for ch in value:
        if ch in _PERSIAN_DIGITS:
            result.append(_ASCII_DIGITS[_PERSIAN_DIGITS.index(ch)])
        elif "\u0660" <= ch <= "\u0669":  # Arabic-Indic digits
            result.append(str(ord(ch) - ord("\u0660")))
        elif "\u06f0" <= ch <= "\u06f9":  # Eastern Arabic-Indic digits
            result.append(str(ord(ch) - ord("\u06f0")))
        else:
            result.append(ch)
    return "".join(result)


def format_number(value: int) -> str:
    """Format an integer with Persian digits and a Persian thousands marker."""
    # ``format`` already inserts ASCII commas; replace them afterwards.
    grouped = f"{value:,}".replace(",", _THOUSANDS_SEPARATOR)
    return to_persian_digits(grouped)


def parse_positive_int(text: str, default: int | None = None) -> int:
    """Parse a positive integer, accepting Persian digits.

    ``ValueError`` is raised for non-positive or malformed values.
    """
    if text is None or text == "":
        if default is not None:
            return default
        raise ValueError("عدد وارد نشده است")
    normalized = to_ascii_digits(text).strip()
    try:
        value = int(normalized)
    except ValueError as exc:
        raise ValueError(f"«{text}» یک عدد صحیح معتبر نیست") from exc
    if value <= 0:
        raise ValueError("عدد باید بزرگ‌تر از صفر باشد")
    return value


def read_text_file(path: str | Path) -> str:
    """Read a UTF-8 text file, with a tolerant fallback for legacy corpora."""
    file_path = Path(path)
    data = file_path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1256"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    # Last resort: never crash on a corpus that contains a few bad bytes.
    return data.decode("utf-8", errors="replace")


def write_text_file(path: str | Path, text: str) -> None:
    """Write UTF-8 text with Unix newlines."""
    file_path = Path(path)
    if file_path.parent and not file_path.parent.exists():
        file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def join_lines(lines: Iterable[str]) -> str:
    """Join pre-formatted lines with a trailing newline."""
    return "\n".join(lines) + "\n"
