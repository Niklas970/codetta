"""Auto-match's "Also add missing genres": only ever adds, from the release or Discogs, undoably."""

import shutil
import time

from fastapi.testclient import TestClient

from codetta.core import genrefill
from codetta.core.activity import PER_SONG, ActivityLog
from codetta.core.engine import MetadataEngine
from codetta.core.providers import ProviderError
from codetta.web.app import Settings, create_app
from tests.conftest import FIXTURES_DIR
from tests.test_librarycare import wait_done
from tests.test_musicbrainz import PASSWORD, FakeMB, album_dir  # noqa: F401 (fixture)


def test_only_missing_or_broad_genres_are_wanted():
    assert genrefill.wants_genre([]) and genrefill.wants_genre(["Electronic"])
    assert not genrefill.wants_genre(["Rock"]) and not genrefill.wants_genre(["Electronic; House"])
    assert genrefill.merged(["Electronic"], ["electronic", "Hardstyle"]) == ["Electronic", "Hardstyle"]


def test_styles_most_releases_agree_on():
    assert genrefill.common_styles([["Hardstyle"], ["Hardstyle", "Trance"], ["Hardstyle"]]) == ["Hardstyle"]
    assert genrefill.common_styles([["A"], ["B"], ["B"], ["C"], ["D"]]) == ["B"]
    assert genrefill.common_styles([[], []]) == []


def discogs(url, headers):
    if "Somebody" not in url:
        return {"results": []}
    return {"results": [{"title": "Somebody - Bootleg", "style": ["Hardstyle"], "genre": ["Electronic"]},
                        {"title": "Somebody Else Entirely - Other", "style": ["Polka"]},
                        {"title": "Unrelated - Thing", "style": ["Polka"]}]}


def song(root, name, **tags):
    folder = root / "Somebody"
    folder.mkdir(exist_ok=True)
    shutil.copy2(FIXTURES_DIR / "sample.flac", folder / name)
    MetadataEngine().update_tags(folder / name, {"genre": [], "musicbrainz_albumid": [], "artist": "Somebody",
                                                 "title": name, "album": name, **tags})
    return f"Somebody/{name}"


def test_auto_match_adds_genres_to_unmatched_songs_and_can_undo(album_dir, tmp_path):  # noqa: F811
    bare = song(album_dir, "a.flac")
    broad = song(album_dir, "b.flac", genre="Electronic")
    own = song(album_dir, "c.flac", genre="Rock")
    app = create_app(Settings(music_dir=album_dir, config_dir=tmp_path / "config", care_pause_seconds=0.01,
                              discogs_token="secret"),
                     fetch_mb=FakeMB(), fetch_art=lambda url: None, fetch_discogs=discogs)
    with TestClient(app) as c:
        c.post("/api/auth/setup", json={"username": "owner", "password": PASSWORD})
        c.put("/api/connections", json={"enabled": {"musicbrainz": True, "discogs": True}})
        while c.get("/api/library-health/summary").json()["indexing"]:
            time.sleep(0.05)

        def genre(path):
            return genrefill.parts(c.get("/api/track", params={"path": path}).json()["tags"].get("genre", []))

        c.put("/api/library-care", json={"mode": "tags"})
        wait_done(c)
        assert genre(bare) == []  # off unless asked for
        assert c.put("/api/library-care", json={"genres": True}).json()["genres"] is True
        wait_done(c)
        assert genre(bare) == ["Hardstyle"]
        assert genre(broad) == ["Electronic", "Hardstyle"]
        assert genre(own) == ["Rock"]
        entry = next(e for e in c.get("/api/activity").json() if e["message"].startswith("Added genres"))
        assert entry["can_undo"]
        assert c.post(f"/api/activity/{entry['id']}/undo").status_code == 200
        assert genre(bare) == [] and genre(broad) == ["Electronic"]


def test_artists_own_genres_and_lastfm_tags():
    assert genrefill.artist_genres([["Hardstyle"], ["Hardstyle"], [], ["Electronic"]]) == ["Hardstyle"]
    assert genrefill.artist_genres([["Hardstyle"]]) == []  # one song is not enough
    assert genrefill.artist_genres([["Rock"], ["Pop"]]) == []  # they don't agree
    tags = [{"name": "seen live", "count": 100}, {"name": "hardstyle", "count": 80}, {"name": "trance", "count": 3}]
    assert genrefill.known_tags(tags, {"hardstyle": "Hardstyle", "trance": "Trance"}) == ["Hardstyle"]


def start(album_dir, tmp_path, **kwargs):  # noqa: F811
    settings = dict(music_dir=album_dir, config_dir=tmp_path / "config", care_pause_seconds=0.01,
                    care_retry_seconds=0.05, discogs_token="secret")
    app = create_app(Settings(**settings), fetch_art=lambda url: None, **{"fetch_mb": FakeMB(), **kwargs})
    c = TestClient(app)
    c.__enter__()
    c.post("/api/auth/setup", json={"username": "owner", "password": PASSWORD})
    c.put("/api/connections", json={"enabled": {"musicbrainz": True}})
    while c.get("/api/library-health/summary").json()["indexing"]:
        time.sleep(0.05)
    return c


def test_an_artists_other_songs_fill_what_nothing_online_knows(album_dir, tmp_path):  # noqa: F811
    bare = song(album_dir, "a.flac")
    for name in ("b.flac", "c.flac"):
        song(album_dir, name, genre="Hardstyle")
    c = start(album_dir, tmp_path)
    c.put("/api/library-care", json={"mode": "tags", "genres": True})
    wait_done(c)
    assert c.get("/api/track", params={"path": bare}).json()["tags"]["genre"] == ["Hardstyle"]
    c.__exit__(None, None, None)


def test_a_busy_service_is_asked_again(album_dir, tmp_path):  # noqa: F811
    fake, calls = FakeMB(), []

    def busy_once(url):
        calls.append(url)
        if len(calls) == 1:
            raise ProviderError("MusicBrainz is busy right now. Try again in a moment.")
        return fake(url)

    c = start(album_dir, tmp_path, fetch_mb=busy_once)
    c.put("/api/library-care", json={"mode": "tags"})
    d = wait_done(c, timeout=40)
    assert d["counts"]["tagged"] == 1 and d["counts"]["error"] == 0
    c.__exit__(None, None, None)


def test_each_song_on_its_own_is_a_saved_choice(album_dir, tmp_path):  # noqa: F811
    c = start(album_dir, tmp_path)
    d = c.put("/api/library-care", json={"mode": "tags", "per_song": True}).json()
    assert d["per_song"] is True
    d = wait_done(c)
    assert d["done"] == d["total"]
    c.__exit__(None, None, None)


def test_activity_lists_each_songs_genre_and_source(album_dir, tmp_path):  # noqa: F811
    bare = song(album_dir, "a.flac")
    for name in ("b.flac", "c.flac"):
        song(album_dir, name, genre="Hardstyle")
    c = start(album_dir, tmp_path)
    c.put("/api/library-care", json={"mode": "tags", "genres": True})
    wait_done(c)
    entry = next(e for e in c.get("/api/activity").json() if e["message"].startswith("Added genres") and bare in e["files"])
    assert {"key": "genre", "song": "a", "old": "", "new": "Hardstyle", "source": "same artist"} in entry["changes"]
    c.__exit__(None, None, None)


def test_older_entries_show_each_song_from_their_undo_record():
    log = ActivityLog()
    entry = log.add("edit", "Added genres to 1 track", changes=[dict(PER_SONG)],
                    undo={"type": "tags", "files": {"X/Song.mp3": {"before": {"genre": []}, "after": {"genre": ["Trance"]}}}})
    assert entry["changes"] == [{"key": "genre", "song": "Song", "old": "", "new": "Trance", "source": ""}]


def test_one_busy_song_does_not_stop_the_other_loose_songs(album_dir, tmp_path):  # noqa: F811
    song(album_dir, "a.flac", title="Alpha")
    song(album_dir, "b.flac", title="Bravo")
    fake, calls = FakeMB(), []

    def busy_for_alpha(url):
        calls.append(url)
        if "Alpha" in url:
            raise ProviderError("MusicBrainz is busy right now. Try again in a moment.")
        return fake(url)

    c = start(album_dir, tmp_path, fetch_mb=busy_for_alpha)
    c.put("/api/library-care", json={"mode": "tags"})
    wait_done(c, timeout=60)
    # Each loose song is looked up as a song (not as an album of one), and Bravo still gets its turn.
    assert any("/recording?" in url and "Bravo" in url for url in calls)
    c.__exit__(None, None, None)


def test_a_busy_musicbrainz_does_not_hold_back_genres(album_dir, tmp_path):  # noqa: F811
    bare = song(album_dir, "a.flac")

    def always_busy(url):
        raise ProviderError("MusicBrainz is busy right now. Try again in a moment.")

    c = start(album_dir, tmp_path, fetch_mb=always_busy, fetch_discogs=discogs)
    c.put("/api/connections", json={"enabled": {"musicbrainz": True, "discogs": True}})
    c.put("/api/library-care", json={"mode": "tags", "genres": True})
    wait_done(c, timeout=60)
    assert c.get("/api/track", params={"path": bare}).json()["tags"]["genre"] == ["Hardstyle"]
    c.__exit__(None, None, None)


def test_song_lists_know_each_songs_playlists(album_dir, tmp_path):  # noqa: F811
    a, b = song(album_dir, "a.flac"), song(album_dir, "b.flac")
    c = start(album_dir, tmp_path)
    assert c.post("/api/playlists", json={"name": "Party", "paths": [a]}).status_code == 200
    found = c.get("/api/yours/in-playlists", params={"paths": [a, b]}).json()["playlists"]
    assert {p: [pl["name"] for pl in lists] for p, lists in found.items()} == {a: ["Party"]}
    c.__exit__(None, None, None)
