from __future__ import annotations


def kopecks_to_rub(kopecks: int) -> float:
    return kopecks / 100


def rub_to_kopecks(rub: float) -> int:
    return int(round(rub * 100))


def format_rub(kopecks: int) -> str:
    rub = kopecks / 100
    if rub == int(rub):
        return f"{int(rub)} ₽"
    return f"{rub:,.2f} ₽".replace(",", "\u202f")
