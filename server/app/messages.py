"""Every message between a phone and the server. The frontend's types are generated from these."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

# Phone to server. A song_number says which song the tap was meant for.


class Create(BaseModel):
    type: Literal["create"]
    name: str


class Join(BaseModel):
    type: Literal["join"]
    code: str
    name: str


class Rejoin(BaseModel):
    type: Literal["rejoin"]
    code: str
    secret: str
    # A higher attempt from the same tab wins, whatever order they arrive in.
    tab: str = Field("", max_length=40)
    attempt: int = 0


class Ping(BaseModel):
    type: Literal["ping"]


class Start(BaseModel):
    type: Literal["start"]
    target: int


class LockIn(BaseModel):
    type: Literal["lock_in"]
    song_number: int
    slot: int
    title: str = Field("", max_length=200)
    artist: str = Field("", max_length=200)


class SkipSong(BaseModel):
    type: Literal["skip_song"]
    song_number: int


class StealSong(BaseModel):
    type: Literal["steal"]


class PickSteal(BaseModel):
    type: Literal["pick_steal"]
    slot: int


class CountIt(BaseModel):
    type: Literal["count_it"]


class NextTurn(BaseModel):
    type: Literal["next_turn"]


class Replay(BaseModel):
    type: Literal["replay"]


class DifferentSong(BaseModel):
    type: Literal["different_song"]
    song_number: int


class ClipFailed(BaseModel):
    type: Literal["clip_failed"]
    song_number: int


class SkipPlayer(BaseModel):
    type: Literal["skip_player"]
    song_number: int


class RemovePlayer(BaseModel):
    type: Literal["remove_player"]
    player_id: str


class Leave(BaseModel):
    """Give up the seat for good. If the host leaves, the next player becomes host."""

    type: Literal["leave"]


Action = (
    Start
    | LockIn
    | SkipSong
    | StealSong
    | PickSteal
    | CountIt
    | NextTurn
    | Replay
    | DifferentSong
    | ClipFailed
    | SkipPlayer
    | RemovePlayer
    | Leave
)
ClientMessage = Annotated[Create | Join | Rejoin | Ping | Action, Field(discriminator="type")]
client_message = TypeAdapter(ClientMessage)

# Server to phone


class Welcome(BaseModel):
    """Keep the secret: it lets this phone take its place back."""

    type: Literal["welcome"] = "welcome"
    code: str
    player_id: str
    secret: str


class Error(BaseModel):
    """If fatal, the server hangs up and reconnecting won't help."""

    type: Literal["error"] = "error"
    message: str
    fatal: bool = False


class Pong(BaseModel):
    type: Literal["pong"] = "pong"


class Play(BaseModel):
    """Only ever sent to the host's phone."""

    type: Literal["play"] = "play"
    song_number: int
    url: str


class SongView(BaseModel):
    title: str
    artist: str
    year: int


class PlayerView(BaseModel):
    id: str
    name: str
    connected: bool
    tokens: int = 0
    timeline: list[SongView] = []


class StealView(BaseModel):
    player_id: str
    slot: int | None


class Reveal(BaseModel):
    song: SongView
    typed_title: str
    typed_artist: str
    answer_correct: bool
    can_count_it: bool
    card_to: str | None
    steals: list[StealView]
    # Every decade but the song's own, in the order the bands close.
    closing_decades: list[int]


class State(BaseModel):
    """What every phone may know. The current song appears only in `reveal`."""

    type: Literal["state"] = "state"
    phase: Literal["lobby", "placing", "stealing", "reveal", "finished"]
    host_id: str
    players: list[PlayerView]
    # True while the host's phone is disconnected. The clock stops.
    paused: bool = False
    target: int | None = None
    active_id: str | None = None
    # Goes up with every new song, including swaps.
    song_number: int = 0
    slot: int | None = None
    steals: list[StealView] = []
    next_to_pick: str | None = None
    steal_seconds_left: float | None = None
    pick_seconds_left: float | None = None
    reveal: Reveal | None = None
    winner_id: str | None = None


ServerMessage = Annotated[Welcome | Error | Pong | Play | State, Field(discriminator="type")]
