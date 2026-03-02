from __future__ import annotations

import logging
import re

_SENSITIVE_PATTERNS = [
    re.compile(r"(x-organization-key[\"\s:]+)\S+", re.IGNORECASE),
    re.compile(r"(api[_\-]?key[\"\s:=]+)\S+", re.IGNORECASE),
    re.compile(r"(token[\"\s:=]+)\S+", re.IGNORECASE),
    re.compile(r"(Bearer\s+)\S+", re.IGNORECASE),
]


class SanitizingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        msg = super().format(record)
        for pat in _SENSITIVE_PATTERNS:
            msg = pat.sub(r"\1***", msg)
        return msg


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    fmt = SanitizingFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(level.upper())
    root.handlers.clear()
    root.addHandler(handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("aiosqlite").setLevel(logging.WARNING)
