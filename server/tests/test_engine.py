import random

import pytest

from app.game.engine import Game, Phase, RuleError, Song, fits


def song(year, id=0):
    return Song(id or year, f"Song from {year}", ("Some Band",), year)


def make(players="abc", target=5, year=1985):
    """Player a is active, with 1970, 1980 and 1990. The mystery song is from `year`."""
    game = Game(list(players), [song(1950 + i % 75, i + 1) for i in range(200)], target, random.Random(1))
    game.players[0].timeline = [song(1970), song(1980), song(1990)]
    game.turn.song = song(year, 999)
    return game


def finish(game):
    game.close_steals()
    game.reveal()


def test_start():
    game = Game(["a", "b"], [song(1950 + i) for i in range(20)])
    assert [(len(p.timeline), p.tokens) for p in game.players] == [(1, 2), (1, 2)]
    assert game.phase is Phase.PLACING


@pytest.mark.parametrize("players, target, songs", [("a", 5, 99), ("abcdefghi", 5, 99), ("aa", 5, 99), ("ab", 6, 99), ("ab", 5, 10)])
def test_bad_setup(players, target, songs):
    with pytest.raises(RuleError):
        Game(list(players), [song(1900 + i) for i in range(songs)], target)


@pytest.mark.parametrize("slot, year, ok", [(0, 1960, True), (0, 1975, False), (1, 1975, True), (2, 1975, False), (2, 1990, True), (0, 1970, True), (1, 1970, True), (1, 1980, True), (2, 1980, True), (0, 1980, False)])
def test_fits(slot, year, ok):
    assert fits([song(1970), song(1980)], slot, year) is ok


def test_correct_placement_keeps_card_and_passes_turn():
    game = make()
    game.lock_in("a", 2)
    finish(game)
    assert game.turn.card_to == "a"
    assert [s.year for s in game.active.timeline] == [1970, 1980, 1985, 1990]
    game.next_turn()
    assert game.active.id == "b"


def test_wrong_placement_wins_nothing():
    game = make()
    game.lock_in("a", 0)
    finish(game)
    assert game.turn.card_to is None
    assert len(game.active.timeline) == 3


def test_correct_stealer_gets_card():
    game = make()
    game.lock_in("a", 0)
    game.steal("c")
    game.steal("b")
    with pytest.raises(RuleError):
        game.pick_steal("b", 2)  # c tapped first
    game.pick_steal("c", 1)
    for taken in (0, 1):
        with pytest.raises(RuleError):
            game.pick_steal("b", taken)
    with pytest.raises(RuleError):
        finish(game)  # b hasn't picked
    game.pick_steal("b", 2)
    game.reveal()
    assert game.turn.card_to == "b"
    assert [game.player(p).tokens for p in "abc"] == [2, 1, 1]


def test_active_player_beats_stealer_on_same_year():
    game = make(year=1980)
    game.lock_in("a", 1)
    game.steal("b")
    game.pick_steal("b", 2)
    finish(game)
    assert game.turn.card_to == "a"


def test_steal_limits():
    game = make()
    with pytest.raises(RuleError):
        game.steal("b")  # nothing locked in yet
    game.lock_in("a", 0)
    game.player("c").tokens = 0
    game.steal("b")
    for player in "abc":  # own song, twice, no tokens
        with pytest.raises(RuleError):
            game.steal(player)
    game.close_steals()
    game.player("c").tokens = 1
    with pytest.raises(RuleError):
        game.steal("c")


def test_no_more_stealers_than_places():
    game = make()
    game.active.timeline = [song(1970)]
    game.lock_in("a", 0)
    game.steal("b")
    with pytest.raises(RuleError):
        game.steal("c")
    assert game.player("c").tokens == 2


def test_slow_stealer_is_dropped():
    game = make()
    game.lock_in("a", 0)
    game.steal("b")
    game.drop_steal("b")
    finish(game)
    assert game.turn.card_to is None and game.player("b").tokens == 1


@pytest.mark.parametrize("title, artist, tokens", [("song from 1985", "some band", 3), ("song from 1985", "", 2), ("", "some band", 2), ("", "", 2)])
def test_token_needs_title_and_artist(title, artist, tokens):
    game = make()
    game.lock_in("a", 0, title, artist)
    finish(game)
    assert game.active.tokens == tokens


def test_token_maximum():
    game = make()
    game.active.tokens = 5
    game.lock_in("a", 0, "song from 1985", "some band")
    finish(game)
    assert game.active.tokens == 5


def test_count_it_once_by_someone_else():
    game = make()
    game.lock_in("a", 0, "that 1985 one", "sum bnd")
    finish(game)
    with pytest.raises(RuleError):
        game.count_it("a")
    game.count_it("b")
    with pytest.raises(RuleError):
        game.count_it("c")
    assert game.active.tokens == 3


def test_count_it_needs_a_full_answer():
    game = make()
    game.lock_in("a", 0, "only a title", "")
    finish(game)
    with pytest.raises(RuleError):
        game.count_it("b")


def test_skip_and_swap():
    game = make()
    game.skip_song("a")
    assert game.turn.song.id != 999 and game.active.tokens == 1
    game.swap_song()
    assert game.active.id == "a" and game.active.tokens == 1
    game.active.tokens = 0
    with pytest.raises(RuleError):
        game.skip_song("a")


def test_stealer_can_win():
    game = make()
    game.player("b").timeline = [song(1960 + i) for i in range(4)]
    game.lock_in("a", 0)
    game.steal("b")
    game.pick_steal("b", 2)
    finish(game)
    assert game.winner_id == "b"
    game.next_turn()
    assert game.phase is Phase.FINISHED


@pytest.mark.parametrize("slot", [-1, 4])
def test_bad_slot(slot):
    with pytest.raises(RuleError):
        make().lock_in("a", slot)


def test_skipping_a_turn_refunds_stealers():
    game = make()
    game.lock_in("a", 0)
    game.steal("b")
    game.skip_turn()
    assert game.active.id == "b" and game.active.tokens == 2


def test_remove_active_player():
    game = make()
    game.lock_in("a", 0)
    game.steal("c")
    game.remove_player("a")
    assert game.active.id == "b" and game.phase is Phase.PLACING and game.player("c").tokens == 2


def test_remove_last_player_in_order_while_active():
    game = make()
    game.skip_turn()
    game.skip_turn()
    game.remove_player("c")
    assert game.active.id == "a"


def test_remove_earlier_player_keeps_turn():
    game = make()
    game.skip_turn()
    current = game.turn.song
    game.remove_player("a")
    assert game.active.id == "b" and game.turn.song is current


def test_remove_down_to_one_ends_game():
    game = make("ab")
    game.remove_player("b")
    assert game.phase is Phase.FINISHED and game.winner_id is None


def test_running_out_of_songs_ends_game():
    game = make()
    game.deck = []
    game.swap_song()
    assert game.phase is Phase.FINISHED and game.winner_id == "a"


def test_running_out_of_songs_tied():
    game = make()
    game.active.timeline = [song(1970)]
    game.deck = []
    game.skip_turn()
    assert game.phase is Phase.FINISHED and game.winner_id is None


def test_random_games_never_repeat_a_song():
    for seed in range(300):
        rng = random.Random(seed)
        game = Game(list("abcd"), [song(1960 + i % 60, i + 1) for i in range(200)], 5, rng)
        seen = {s.id for p in game.players for s in p.timeline}
        while game.phase is not Phase.FINISHED:
            if rng.random() < 0.1:
                seen.add(game.turn.song.id)
                game.swap_song()
            assert game.turn.song.id not in seen
            seen.add(game.turn.song.id)
            game.lock_in(game.active.id, rng.randint(0, len(game.active.timeline)))
            for player in game.players:
                try:
                    game.steal(player.id)
                except RuleError:
                    continue
            while picker := game.next_to_pick:
                taken = {game.turn.slot, *(s.slot for s in game.turn.steals)}
                game.pick_steal(picker, rng.choice([i for i in range(len(game.active.timeline) + 1) if i not in taken]))
            finish(game)
            for player in game.players:
                years = [s.year for s in player.timeline]
                assert years == sorted(years) and 0 <= player.tokens <= 5
            game.next_turn()
        assert game.winner_id


def test_removing_the_winner_continues_the_game():
    game = make()
    game.player("b").timeline = [song(1960 + i) for i in range(4)]
    game.lock_in("a", 0)
    game.steal("b")
    game.pick_steal("b", 2)
    finish(game)
    game.remove_player("b")
    game.next_turn()
    assert game.winner_id is None and game.active.id == "c"
