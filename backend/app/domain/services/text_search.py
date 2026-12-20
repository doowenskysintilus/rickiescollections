"""Word search that ignores case, accents, plurals and word order.

Done here rather than in SQL: SQLite and TiDB compare accents differently.
"""

import unicodedata

_SMALL_WORDS = frozenset(
    "a au aux avec d de des du en et l la le les ou par pour sans un une sur the and for".split()
)


def fold(text: str) -> list[str]:
    """Plain lower-case words: "Mèches ondulées" gives ["meches", "ondulees"]."""

    plain = unicodedata.normalize("NFKD", text.casefold().replace("œ", "oe"))
    return "".join(c if c.isalnum() else " " for c in plain if not unicodedata.combining(c)).split()


def terms(query: str) -> list[str]:
    words = fold(query)
    return [_stem(w) for w in words if w not in _SMALL_WORDS] or [_stem(w) for w in words]


def matches(wanted: list[str], *texts: str | None) -> bool:
    """Every wanted term starts a word somewhere in the texts. No term matches nothing."""

    words = fold(" ".join(t for t in texts if t))
    return bool(wanted) and all(any(w.startswith(t) for w in words) for t in wanted)


def _stem(word: str) -> str:
    if len(word) <= 3:
        return word
    if word[-1] in "sx":
        word = word[:-1]
    # "dorée" also finds "doré", "noire" finds "noir"; "soie" must not find "soin".
    return word[:-1] if len(word) > 4 and word[-1] == "e" else word
