"""Polish month names for titles and chapters: nominative ("listopad 2026") and genitive ("tematy listopada")."""
NOM = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień", "październik",
       "listopad", "grudzień"]
GEN = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września", "października",
       "listopada", "grudnia"]


def split(month: str) -> tuple[int, int]:
    """'2026-11' -> (2026, 11)"""
    y, m = month.split("-")
    if not (y.isdigit() and m.isdigit() and 1 <= int(m) <= 12): raise ValueError(f"month {month!r}: want YYYY-MM")
    return int(y), int(m)


def nominative(month: str) -> str:
    y, m = split(month)
    return f"{NOM[m - 1]} {y}"


def genitive(month: str) -> str:
    return GEN[split(month)[1] - 1]
