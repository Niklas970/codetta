"""Auto-match's "Also add missing genres": only ever adds, from the release or Discogs, undoably."""

import shutil

from fastapi.testclient import TestClient

from codetta.core import genrefill
from codetta.core.engine import MetadataEngine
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
        import time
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
