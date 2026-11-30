import re


def count_words(text: str) -> int:
    """
    Count words according to IELTS conventions.

    Strips extra whitespace, hyphens, and counts alphanumeric tokens.
    """
    if not text or not isinstance(text, str):
        return 0

    tokens = re.findall(r"\b[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?\b", text)
    return len(tokens)


def normalize_text(value: str | None, max_length: int = 15000) -> str:
    """Normalize text by trimming whitespace and enforcing max length."""
    if not value or not isinstance(value, str):
        return ""

    safe = " ".join(value.split()).strip()
    return safe[:max_length]
