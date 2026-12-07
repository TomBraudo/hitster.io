"""Check data/songs.json: every preview exists, and years agree with MusicBrainz.

From server/:  PYTHONPATH=. uv run python scripts/verify_songs.py [--previews-only]

A song's year is when that recording first came out, on a single or an album.
MusicBrainz has gaps and errors, so a year it disputes needs a human look. Once
checked, add "year_checked": true to the song. Full runs take about 10 minutes,
because MusicBrainz allows one request a second.
"""

import json
import sys
import time
from collections import Counter

import httpx

from app.game.check_answer import artist_matches, matches
from app.game.engine import Song
from app.music.songs import SONGS_FILE, load_songs

DEEZER = "https://api.deezer.com/track/"
MUSICBRAINZ = "https://musicbrainz.org/ws/2/recording"


def get(client: httpx.Client, url: str, pause: float, **params: str) -> dict:
    for attempt in range(5):
        time.sleep(pause + 3 * attempt)
        try:
            response = client.get(url, params=params)
            data = response.json()
        except (httpx.HTTPError, ValueError):
            continue
        # Deezer reports its rate limit as error code 4, with status 200.
        if response.is_success and (data.get("error") or {}).get("code") != 4:
            return data
    raise SystemExit(f"No answer from {url}")


def musicbrainz_year(client: httpx.Client, song: Song, isrc: str) -> int | None:
    """The earliest year for this exact recording, or any with the same title and artist."""
    phrase = song.title.replace('"', "")
    query = f'isrc:{isrc} OR (recording:"{phrase}" AND artist:"{song.artists[0]}")'
    found = get(client, MUSICBRAINZ, 1.1, query=query, fmt="json", limit="100")
    years = [
        int(recording["first-release-date"][:4])
        for recording in found.get("recordings", [])
        if recording.get("first-release-date")
        and matches(recording["title"], [song.title])
        and any(artist_matches(credit["name"], song.artists) for credit in recording["artist-credit"])
    ]
    return min(years, default=None)


def main() -> None:
    songs = load_songs()
    checked = {entry["id"] for entry in json.loads(SONGS_FILE.read_text(encoding="utf-8")) if entry.get("year_checked")}
    problems = [f"Track {id} is listed {n} times" for id, n in Counter(s.id for s in songs).items() if n > 1]
    with httpx.Client(headers={"User-Agent": "music-timeline-game-check/1.0"}, timeout=20) as client:
        for song in songs:
            name = f"{song.title} ({song.artists[0]}, {song.year})"
            track = get(client, DEEZER + str(song.id), 0.12)
            if not track.get("preview"):
                problems.append(f"{name}: no preview")
            elif "--previews-only" not in sys.argv and song.id not in checked:
                year = musicbrainz_year(client, song, track["isrc"])
                if year != song.year:
                    problems.append(f"{name}: MusicBrainz says {year}")
    print(*problems, sep="\n")
    print(f"{len(songs)} songs, {len(problems)} problems")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
