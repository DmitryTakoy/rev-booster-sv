from __future__ import annotations

import re
from typing import Sequence, TypeVar

T = TypeVar("T")

DEFAULT_PAGE_SIZE = 8


def paginate(items: Sequence[T], page: int, page_size: int = DEFAULT_PAGE_SIZE) -> list[T]:
    start = (page - 1) * page_size
    return list(items[start : start + page_size])


def total_pages(total_items: int, page_size: int = DEFAULT_PAGE_SIZE) -> int:
    if total_items == 0:
        return 1
    return (total_items + page_size - 1) // page_size


def md_to_tg_html(text: str) -> str:
    """Convert Markdown from LLM output to Telegram-compatible HTML."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    text = re.sub(r"^#{1,3}\s+(.+)$", r"<b>\1</b>", text, flags=re.MULTILINE)

    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)

    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", text)

    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)

    return text


def split_text(text: str, max_len: int = 4000) -> list[str]:
    """Split long text into chunks safe for Telegram messages."""
    if len(text) <= max_len:
        return [text]
    chunks: list[str] = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        cut = text.rfind("\n", 0, max_len)
        if cut == -1:
            cut = max_len
        chunks.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return chunks
