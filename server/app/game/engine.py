"""The game rules. No networking, timers or clocks: the room decides when to call these."""

import random
from dataclasses import dataclass, field
from enum import StrEnum

from app.game.check_answer import artist_matches, matches

START_TOKENS = 2
MAX_TOKENS = 5
STEAL_COST = 1
SKIP_COST = 1
TARGETS = (5, 7, 10)
MIN_PLAYERS, MAX_PLAYERS = 2, 8


class RuleError(Exception):
    """The action isn't allowed right now. The game is unchanged."""


class Phase(StrEnum):
    PLACING = "placing"
    STEALING = "stealing"
    REVEAL = "reveal"
    FINISHED = "finished"


@dataclass(frozen=True)
class Song:
    id: int
    title: str
    artists: tuple[str, ...]
    year: int
    title_aliases: tuple[str, ...] = ()
    artist_aliases: tuple[str, ...] = ()


@dataclass
class Player:
    id: str
    tokens: int = START_TOKENS
    timeline: list[Song] = field(default_factory=list)


@dataclass
class Steal:
    player_id: str
    slot: int | None = None


@dataclass
class Turn:
    song: Song
    slot: int | None = None
    title: str = ""
    artist: str = ""
    steals: list[Steal] = field(default_factory=list)
    steals_closed: bool = False
    # Set at the reveal.
    card_to: str | None = None
    answer_correct: bool = False


def fits(timeline: list[Song], slot: int, year: int) -> bool:
    """Slot 0 is before the first song. Songs from the same year fit in either order."""
    after_previous = slot == 0 or timeline[slot - 1].year <= year
    before_next = slot == len(timeline) or year <= timeline[slot].year
    return after_previous and before_next


class Game:
    def __init__(self, player_ids: list[str], songs: list[Song], target: int = 7, rng: random.Random | None = None):
        if not MIN_PLAYERS <= len(player_ids) <= MAX_PLAYERS or len(set(player_ids)) != len(player_ids):
            raise RuleError("A game needs 2 to 8 players")
        if target not in TARGETS:
            raise RuleError("Choose 5, 7 or 10 cards")
        # The bare minimum. The real list is far longer, to cover misses and skips.
        if len(songs) <= len(player_ids) * target:
            raise RuleError("Not enough songs")
        self.deck = list(songs)
        (rng or random.Random()).shuffle(self.deck)
        self.target = target
        self.players = [Player(id, timeline=[self.deck.pop()]) for id in player_ids]
        self.active_index = 0
        self.winner_id: str | None = None
        self._start_turn()

    @property
    def active(self) -> Player:
        return self.players[self.active_index]

    def player(self, player_id: str) -> Player:
        for player in self.players:
            if player.id == player_id:
                return player
        raise RuleError("You're not in this game")

    # The active player's actions

    def lock_in(self, player_id: str, slot: int, title: str = "", artist: str = "") -> None:
        self._require_active(player_id)
        self._require_slot(slot)
        self.turn.slot, self.turn.title, self.turn.artist = slot, title, artist
        self.phase = Phase.STEALING

    def skip_song(self, player_id: str) -> None:
        self._require_active(player_id)
        self._pay(self.active, SKIP_COST)
        self.swap_song()

    # Stealing

    def steal(self, player_id: str) -> None:
        """Join the queue. Slots are then picked in queue order."""
        self._require(Phase.STEALING)
        player = self.player(player_id)
        if player is self.active:
            raise RuleError("You can't steal your own song")
        if self.turn.steals_closed:
            raise RuleError("Too late to steal")
        if any(s.player_id == player_id for s in self.turn.steals):
            raise RuleError("You're already stealing")
        # One slot per song plus one, minus the active player's: one slot per song.
        if len(self.turn.steals) >= len(self.active.timeline):
            raise RuleError("No places left to steal")
        self._pay(player, STEAL_COST)
        self.turn.steals.append(Steal(player_id))

    @property
    def anyone_can_steal(self) -> bool:
        stealing = {s.player_id for s in self.turn.steals}
        return len(stealing) < len(self.active.timeline) and any(
            p.tokens >= STEAL_COST and p is not self.active and p.id not in stealing for p in self.players
        )

    @property
    def next_to_pick(self) -> str | None:
        if self.phase is not Phase.STEALING:
            return None
        return next((s.player_id for s in self.turn.steals if s.slot is None), None)

    def pick_steal(self, player_id: str, slot: int) -> None:
        self._require(Phase.STEALING)
        if self.next_to_pick != player_id:
            raise RuleError("It's not your pick")
        self._require_slot(slot)
        if slot == self.turn.slot or any(s.slot == slot for s in self.turn.steals):
            raise RuleError("That place is taken")
        next(s for s in self.turn.steals if s.player_id == player_id).slot = slot

    def drop_steal(self, player_id: str) -> None:
        """A stealer took too long or left. Their token stays spent."""
        self._require(Phase.STEALING)
        self.turn.steals = [s for s in self.turn.steals if s.player_id != player_id or s.slot is not None]

    def close_steals(self) -> None:
        self._require(Phase.STEALING)
        self.turn.steals_closed = True

    def reveal(self) -> None:
        self._require(Phase.STEALING)
        if not self.turn.steals_closed or self.next_to_pick is not None:
            raise RuleError("Players are still stealing")
        turn, timeline = self.turn, self.active.timeline
        song = turn.song
        turn.answer_correct = matches(turn.title, (song.title, *song.title_aliases)) and artist_matches(
            turn.artist, (*song.artists, *song.artist_aliases)
        )
        if turn.answer_correct:
            self._earn_token()
        if fits(timeline, turn.slot, song.year):
            self._finish_turn(self.active)
        else:
            right = next((s for s in turn.steals if fits(timeline, s.slot, song.year)), None)
            self._finish_turn(self.player(right.player_id) if right else None)

    # After the reveal

    @property
    def can_count_it(self) -> bool:
        turn = self.turn
        typed_both = bool(turn.title.strip() and turn.artist.strip())
        return self.phase is Phase.REVEAL and typed_both and not turn.answer_correct

    def count_it(self, player_id: str) -> None:
        """Another player accepts an answer the checker rejected."""
        if self.player(player_id) is self.active:
            raise RuleError("Another player has to count it")
        if not self.can_count_it:
            raise RuleError("There's no answer to count")
        self.turn.answer_correct = True
        self._earn_token()

    def next_turn(self) -> None:
        self._require(Phase.REVEAL)
        if self.winner_id is not None:
            self.phase = Phase.FINISHED
            return
        self.active_index = (self.active_index + 1) % len(self.players)
        self._start_turn()

    # Host and server actions

    def swap_song(self) -> None:
        """Free replacement, for a song that won't play."""
        self._require(Phase.PLACING)
        self._start_turn()

    def skip_turn(self) -> None:
        """Move on from an active player who dropped out."""
        self._abandon_turn()
        self.active_index = (self.active_index + 1) % len(self.players)
        self._start_turn()

    def remove_player(self, player_id: str) -> None:
        player = self.player(player_id)
        if self.phase is Phase.FINISHED:
            raise RuleError("The game is over")
        index = self.players.index(player)
        was_active = index == self.active_index
        mid_turn = self.phase is not Phase.REVEAL
        if was_active and mid_turn:
            self._abandon_turn()
        elif self.phase is Phase.STEALING:
            self.turn.steals = [s for s in self.turn.steals if s.player_id != player_id]
        self.players.remove(player)
        if self.winner_id == player_id:
            self.winner_id = None
        if len(self.players) < MIN_PLAYERS:
            self.active_index = 0
            self.phase = Phase.FINISHED
            return
        if index < self.active_index:
            self.active_index -= 1
        if was_active:
            self.active_index %= len(self.players)
            if self.winner_id is not None:
                self.phase = Phase.FINISHED
            else:
                self._start_turn()

    # Helpers

    def _start_turn(self) -> None:
        """Each song is used once. If they ever run out, the most cards wins; a tie has no winner."""
        if not self.deck:
            most = max(len(p.timeline) for p in self.players)
            leaders = [p.id for p in self.players if len(p.timeline) == most]
            self.winner_id = leaders[0] if len(leaders) == 1 else None
            self.phase = Phase.FINISHED
            return
        self.turn = Turn(self.deck.pop())
        self.phase = Phase.PLACING

    def _finish_turn(self, owner: Player | None) -> None:
        song = self.turn.song
        if owner is not None:
            owner.timeline.append(song)
            owner.timeline.sort(key=lambda s: s.year)
            self.turn.card_to = owner.id
            if len(owner.timeline) >= self.target:
                self.winner_id = owner.id
        self.phase = Phase.REVEAL

    def _abandon_turn(self) -> None:
        """Drop the current song and give stealers their tokens back."""
        if self.phase not in (Phase.PLACING, Phase.STEALING):
            raise RuleError("There's no turn to skip")
        for steal in self.turn.steals:
            self.player(steal.player_id).tokens += STEAL_COST

    def _earn_token(self) -> None:
        self.active.tokens = min(MAX_TOKENS, self.active.tokens + 1)

    def _pay(self, player: Player, cost: int) -> None:
        if player.tokens < cost:
            raise RuleError("Not enough tokens")
        player.tokens -= cost

    def _require(self, phase: Phase) -> None:
        if self.phase is not phase:
            raise RuleError("You can't do that right now")

    def _require_active(self, player_id: str) -> None:
        self._require(Phase.PLACING)
        if self.player(player_id) is not self.active:
            raise RuleError("It's not your turn")

    def _require_slot(self, slot: int) -> None:
        if not 0 <= slot <= len(self.active.timeline):
            raise RuleError("No such place in the timeline")
