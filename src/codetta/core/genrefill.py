"""Filling in missing genres (Auto-match, when "Also add genres" is on).

Only ever adds: a song with no genre gets one, and a song whose only genre says next to nothing
("Electronic") gets the finer styles after it. Any other genre someone set stays as it is.
"""

from __future__ import annotations

from collections import Counter

from codetta.core.genres import SEPARATOR, genre_key

BROAD = frozenset({"electronic"})  # so broad that the styles are worth adding beside it
MAX_STYLES = 3


def parts(values: list[str]) -> list[str]:
    """A genre tag's genres, however the file separates them."""
    return [p.strip() for v in values for p in SEPARATOR.split(v) if p.strip() and not SEPARATOR.fullmatch(p)]


def wants_genre(values: list[str]) -> bool:
    return all(genre_key(g) in BROAD for g in parts(values))


def merged(old: list[str], new: list[str]) -> list[str]:
    """What the song has, then what's new to it (as separate values)."""
    out, seen = [], set()
    for g in parts(old) + parts(new):
        if genre_key(g) not in seen:
            seen.add(genre_key(g))
            out.append(g)
    return out


def common_styles(found: list[list[str]]) -> list[str]:
    """The styles most releases of a song agree on: those on at least half of them (at most
    three), or else the single most frequent one."""
    found = [f for f in found if f]
    counts = Counter(s for f in found for s in dict.fromkeys(f))
    ranked = [s for s, _ in counts.most_common()]
    agreed = [s for s in ranked if counts[s] * 2 >= len(found)][:MAX_STYLES]
    return agreed or ranked[:1]
