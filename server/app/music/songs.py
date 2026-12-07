import json
from pathlib import Path

from app.game.engine import Song

SONGS_FILE = Path(__file__).resolve().parents[2] / "data" / "songs.json"


def load_songs() -> list[Song]:
    """`id` is the Deezer track ID."""
    return [
        Song(
            id=entry["id"],
            title=entry["title"],
            artists=tuple(entry["artists"]),
            year=entry["year"],
            title_aliases=tuple(entry.get("title_aliases", ())),
            artist_aliases=tuple(entry.get("artist_aliases", ())),
        )
        for entry in json.loads(SONGS_FILE.read_text(encoding="utf-8"))
    ]
