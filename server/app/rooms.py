"""Rooms: who is in them, the clock, the music, and what each phone sees."""

import asyncio
import random
import secrets
import time
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from app.connection import REFUSED, REPLACED, Connection
from app.game.engine import MAX_PLAYERS, Game, Phase, RuleError, Song, Turn
from app.messages import (
    Action,
    ClipFailed,
    CountIt,
    DifferentSong,
    Error,
    Leave,
    LockIn,
    NextTurn,
    PickSteal,
    Play,
    PlayerView,
    RemovePlayer,
    Rejoin,
    Replay,
    Reveal,
    SkipPlayer,
    SkipSong,
    SongView,
    Start,
    State,
    StealSong,
    StealView,
    Welcome,
)
from app.music.deezer import PreviewUnavailable
from app.timer import Timer

# No vowels, so codes don't spell words.
CODE_LETTERS = "BCDFGHJKLMNPQRSTVWXZ"
MAX_NAME = 20
NOT_IN_ROOM = "You're no longer in this room"
DECADES = range(1960, 2030, 10)
# Songs swapped in a row before deciding the problem isn't the song.
MAX_SWAPS = 3
# Deezer links last about 15 minutes.
CLIP_LINK_SECONDS = 5 * 60

GetPreview = Callable[[int], Awaitable[str]]


@dataclass
class Settings:
    songs: list[Song]
    get_preview: GetPreview
    steal_seconds: float = 10
    pick_seconds: float = 15
    empty_room_seconds: float = 30 * 60
    # How long a new connection has to create or join a room.
    enter_seconds: float = 10
    # Phones ping every 5 seconds. One silent for this long has gone.
    quiet_seconds: float = 12
    # Failed joins and new rooms, per network address. A whole party can share one.
    tries_per_minute: int = 30
    max_rooms: int = 200


@dataclass
class Member:
    name: str
    connection: Connection | None = None
    id: str = field(default_factory=lambda: secrets.token_hex(4))
    secret: str = field(default_factory=lambda: secrets.token_urlsafe(16))
    tab: str = ""
    attempt: int = 0


class OldAttempt(Exception):
    """A rejoin from a socket the phone has already given up on."""


def clean_name(name: str) -> str:
    """Drop control and text-direction characters, but keep the joiner inside emoji."""
    name = " ".join(name.split())
    name = "".join(c for c in name if c == "\u200d" or unicodedata.category(c)[0] != "C").strip()
    return name if any(unicodedata.category(c)[0] not in "CZM" for c in name) else ""


class Room:
    def __init__(self, code: str, settings: Settings, on_expire: Callable[[], None]):
        self.code = code
        self.settings = settings
        self.members: list[Member] = []
        self.game: Game | None = None
        self._steal_timer = Timer(self._steal_time_up)
        self._pick_timer = Timer(self._pick_time_up)
        self._close_room = on_expire
        self._expiry = Timer(on_expire)
        self._picker: str | None = None
        self._turn: Turn | None = None
        self._song_number = 0
        self._loading: asyncio.Task | None = None
        self._clip: tuple[Play, float] | None = None
        self._swaps = 0
        self._closing_decades: list[int] = []

    @property
    def host(self) -> Member:
        return self.members[0]

    @property
    def playing(self) -> bool:
        return self.game is not None and self.game.phase is not Phase.FINISHED

    @property
    def paused(self) -> bool:
        return self.playing and self.host.connection is None

    # Coming and going

    def join(self, name: str, connection: Connection) -> Member:
        name = clean_name(name)
        if not name:
            raise RuleError("Enter a name")
        if len(name) > MAX_NAME:
            raise RuleError(f"Names can be up to {MAX_NAME} characters")
        if self.playing:
            raise RuleError("The game has already started")
        if any(m.name.casefold() == name.casefold() for m in self.members):
            raise RuleError("That name is taken")
        if len(self.members) >= MAX_PLAYERS:
            raise RuleError("This room is full")
        member = Member(name)
        self.members.append(member)
        self._attach(member, connection)
        return member

    def rejoin(self, request: Rejoin, connection: Connection) -> Member:
        member = next((m for m in self.members if secrets.compare_digest(m.secret.encode(), request.secret.encode())), None)
        if member is None:
            raise RuleError(NOT_IN_ROOM)
        if request.tab and request.tab == member.tab and request.attempt <= member.attempt:
            raise OldAttempt
        member.tab, member.attempt = request.tab, request.attempt
        if member.connection:
            member.connection.close(REPLACED)
        self._attach(member, connection)
        return member

    def disconnect(self, member: Member, connection: Connection) -> None:
        if member.connection is not connection:
            return  # Replaced by a newer connection, or removed.
        member.connection = None
        self._pause_if_needed()
        self._expire_if_empty()
        self._broadcast()

    def _pause_if_needed(self) -> None:
        if self.paused:
            self._steal_timer.pause()
            self._pick_timer.pause()
            self._stop_loading()

    def _expire_if_empty(self) -> None:
        if not any(m.connection for m in self.members):
            self._expiry.start(self.settings.empty_room_seconds)

    def _attach(self, member: Member, connection: Connection) -> None:
        self._expiry.stop()
        member.connection = connection
        connection.send(Welcome(code=self.code, player_id=member.id, secret=member.secret))
        host_is_back = member is self.host and self.playing
        if host_is_back:
            self._steal_timer.resume()
            self._pick_timer.resume()
        self._broadcast()
        if host_is_back:
            self._load_clip()

    def _remove(self, player_id: str) -> None:
        member = next((m for m in self.members if m.id == player_id), None)
        if member is None:
            raise RuleError("That player isn't here")
        if member is self.host:
            raise RuleError("The host can't be removed")
        self._give_up_seat(member, "The host removed you from the room")

    def _leave(self, member: Member) -> None:
        was_host = member is self.host
        self._give_up_seat(member, "You left the room")
        if not self.members:
            self._steal_timer.stop()
            self._pick_timer.stop()
            self._stop_loading()
            self._close_room()
            return
        self._expire_if_empty()
        self._update()
        if was_host and self.playing:
            self._load_clip()
        self._pause_if_needed()

    def _give_up_seat(self, member: Member, goodbye: str) -> None:
        if self.playing:
            self.game.remove_player(member.id)
        self.members.remove(member)
        if member.connection:
            member.connection.send(Error(message=goodbye, fatal=True))
            member.connection.close(REFUSED)
            member.connection = None

    # Playing

    def act(self, member: Member, action: Action) -> None:
        if member not in self.members:
            return  # Removed, with messages still on the way.
        if isinstance(action, Leave):
            self._leave(member)
            return
        if self.paused:
            raise RuleError("Waiting for the host to come back")
        if isinstance(action, Start):
            self._require_host(member)
            self._start(action.target)
        elif isinstance(action, RemovePlayer):
            self._require_host(member)
            self._remove(action.player_id)
        elif not self.playing:
            raise RuleError("There's no game running")
        else:
            self._play(self.game, member, action)
        if not isinstance(action, ClipFailed | Replay):
            self._swaps = 0
        self._update()

    def _start(self, target: int) -> None:
        if self.playing:
            raise RuleError("The game has already started")
        self.game = Game([m.id for m in self.members], self.settings.songs, target)

    def _play(self, game: Game, member: Member, action: Action) -> None:
        if isinstance(action, LockIn | SkipSong | SkipPlayer | DifferentSong) and action.song_number != self._song_number:
            raise RuleError("The song just changed")
        match action:
            case LockIn():
                game.lock_in(member.id, action.slot, action.title, action.artist)
                self._steal_timer.start(self.settings.steal_seconds)
            case SkipSong():
                game.skip_song(member.id)
            case StealSong():
                game.steal(member.id)
            case PickSteal():
                game.pick_steal(member.id, action.slot)
            case CountIt():
                game.count_it(member.id)
            case NextTurn():
                self._require_host_or_active(member)
                game.next_turn()
            case Replay():
                self._require_host_or_active(member)
                self._load_clip()
            case DifferentSong():
                self._require_host(member)
                game.swap_song()
            case SkipPlayer():
                self._require_host(member)
                game.skip_turn()
            case ClipFailed():
                self._require_host(member)
                if action.song_number == self._song_number:
                    self._clip_failed()

    def _require_host(self, member: Member) -> None:
        if member is not self.host:
            raise RuleError("Only the host can do that")

    def _require_host_or_active(self, member: Member) -> None:
        if member is not self.host and member.id != self.game.active.id:
            raise RuleError("Only the host or active player can do that")

    @property
    def _can_still_steal(self) -> bool:
        return not self.game.turn.steals_closed and self.game.anyone_can_steal

    def _steal_time_up(self) -> None:
        self.game.close_steals()
        self._update()

    def _pick_time_up(self) -> None:
        self.game.drop_steal(self._picker)
        self._update()

    def _update(self) -> None:
        """Bring the clock and music in line with the game, then tell everyone."""
        game = self.game
        if game is None:
            self._broadcast()
            return
        # Not closed for good until the reveal: removing a stealer can free a place.
        if game.phase is Phase.STEALING and not self._can_still_steal and game.next_to_pick is None:
            game.close_steals()
            game.reveal()
            self._closing_decades = [d for d in DECADES if d != game.turn.song.year // 10 * 10]
            random.shuffle(self._closing_decades)
        if game.phase is not Phase.STEALING:
            self._steal_timer.stop()
        if game.phase in (Phase.REVEAL, Phase.FINISHED):
            self._stop_loading()
        if game.next_to_pick != self._picker:
            self._picker = game.next_to_pick
            if self._picker:
                self._pick_timer.start(self.settings.pick_seconds)
            else:
                self._pick_timer.stop()
        new_song = game.phase is Phase.PLACING and game.turn is not self._turn
        if new_song:
            self._turn = game.turn
            self._song_number += 1
        self._broadcast()
        if new_song:
            self._load_clip()

    # Music

    def _load_clip(self) -> None:
        """Play the current song on the host's phone."""
        self._stop_loading()
        if self.game.phase not in (Phase.PLACING, Phase.STEALING):
            return
        if self._clip:
            play, fetched = self._clip
            if play.song_number == self._song_number and time.monotonic() - fetched < CLIP_LINK_SECONDS:
                self._tell_host(play)
                return
        self._loading = asyncio.create_task(self._fetch_clip(self.game.turn.song.id))

    def _stop_loading(self) -> None:
        if self._loading:
            self._loading.cancel()
        self._loading = None

    async def _fetch_clip(self, track_id: int) -> None:
        # Cancelled if the song changes, so it's still the current one below.
        try:
            url = await self.settings.get_preview(track_id)
        except PreviewUnavailable:
            self._loading = None
            self._clip_failed()
            self._update()
            return
        play = Play(song_number=self._song_number, url=url)
        self._clip = play, time.monotonic()
        self._tell_host(play)

    def _clip_failed(self) -> None:
        self._clip = None
        if self.game.phase is Phase.PLACING and self._swaps < MAX_SWAPS:
            self._swaps += 1
            self.game.swap_song()
        elif self.game.phase in (Phase.PLACING, Phase.STEALING):
            self._tell_host(Error(message="The music isn't loading. Check the connection, then tap Replay."))

    def _tell_host(self, message: Play | Error) -> None:
        if self.host.connection:
            self.host.connection.send(message)

    # What phones see

    def _broadcast(self) -> None:
        state = self._state()
        for member in self.members:
            if member.connection:
                member.connection.send(state)

    def _state(self) -> State:
        game = self.game
        in_game = {p.id: p for p in game.players} if game else {}
        players = []
        for member in self.members:
            view = PlayerView(id=member.id, name=member.name, connected=member.connection is not None)
            if player := in_game.get(member.id):
                view.tokens = player.tokens
                view.timeline = [song_view(s) for s in player.timeline]
            players.append(view)
        state = State(phase=game.phase.value if game else "lobby", host_id=self.host.id, players=players)
        state.paused = self.paused
        if game is None:
            return state
        state.target = game.target
        state.song_number = self._song_number
        if game.phase is Phase.FINISHED:
            state.winner_id = game.winner_id
            return state
        state.active_id = game.active.id
        state.slot = game.turn.slot
        state.steals = [StealView(player_id=s.player_id, slot=s.slot) for s in game.turn.steals]
        state.next_to_pick = game.next_to_pick
        state.steal_seconds_left = self._steal_timer.seconds_left if self._can_still_steal else None
        state.pick_seconds_left = self._pick_timer.seconds_left
        if game.phase is Phase.REVEAL:
            turn = game.turn
            state.reveal = Reveal(
                song=song_view(turn.song),
                typed_title=turn.title,
                typed_artist=turn.artist,
                answer_correct=turn.answer_correct,
                can_count_it=game.can_count_it,
                card_to=turn.card_to,
                steals=state.steals,
                closing_decades=self._closing_decades,
            )
        return state


def song_view(song: Song) -> SongView:
    return SongView(title=song.title, artist=" & ".join(song.artists), year=song.year)


class Rooms:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._rooms: dict[str, Room] = {}

    def create(self, name: str, connection: Connection) -> tuple[Room, Member]:
        if len(self._rooms) >= self._settings.max_rooms:
            raise RuleError("The server is full. Try again later.")
        code = self._new_code()
        room = Room(code, self._settings, on_expire=lambda: self._rooms.pop(code, None))
        member = room.join(name, connection)
        self._rooms[code] = room
        return room, member

    def find(self, code: str) -> Room:
        room = self._rooms.get(code.strip().upper())
        if room is None:
            raise RuleError("No room with that code")
        return room

    def rejoin(self, request: Rejoin, connection: Connection) -> tuple[Room, Member]:
        room = self._rooms.get(request.code)
        if room is None:
            # The same answer as for a wrong secret, so this can't be used to find rooms.
            raise RuleError(NOT_IN_ROOM)
        return room, room.rejoin(request, connection)

    def _new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(CODE_LETTERS) for _ in range(4))
            if code not in self._rooms:
                return code
