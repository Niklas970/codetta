"""Filling in missing genres (Auto-match, when "Also add genres" is on).

Only ever adds: a song with no genre gets one, and a song whose only genre says next to nothing
("Electronic") gets the finer styles after it. Any other genre someone set stays as it is.
"""

from __future__ import annotations

from collections import Counter

from codetta.core.genres import SEPARATOR, genre_key

BROAD = frozenset({"electronic"})  # so broad that the styles are worth adding beside it
MAX_STYLES = 3
ARTIST_SONGS = 2  # an artist's genre needs at least this many of their songs to go by
ARTIST_SHARE = 0.7  # ... and to be on this share of them
TAG_WEIGHT = 20  # Last.fm weighs its tags up to 100: below this they're noise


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


def artist_genres(songs: list[list[str]]) -> list[str]:
    """The genres an artist's own tagged songs agree on (empty when they don't)."""
    tagged = [parts(v) for v in songs if not wants_genre(v)]
    if len(tagged) < ARTIST_SONGS:
        return []
    counts: Counter = Counter()
    names: dict[str, str] = {}
    for genres in tagged:
        for key in {genre_key(g): g for g in genres}:
            counts[key] += 1
        for g in genres:
            names.setdefault(genre_key(g), g)
    return [names[k] for k, n in counts.most_common(MAX_STYLES) if n >= ARTIST_SHARE * len(tagged)]


def known_tags(tags: list[dict], known: dict[str, str]) -> list[str]:
    """Of Last.fm's free-form tags, those that are a genre already in this library (``known``:
    genre key -> spelling), so "seen live" or "favourite" never become genres."""
    out = []
    for t in tags:
        try:
            weight = int(t.get("count") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        key = genre_key(str(t.get("name") or ""))
        if weight >= TAG_WEIGHT and key in known and key not in BROAD:
            out.append(known[key])
    return out[:2]
