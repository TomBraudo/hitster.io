import re
import time

import pytest
from websockets.exceptions import ConnectionClosed

from app.game.engine import Song
from app.music.deezer import PreviewUnavailable


def names(state):
    return [p["name"] for p in state["players"]]


# Lobby


def test_friends_join_by_code_and_everyone_sees_them(serve):
    host, dan = serve().lobby("Maya", "Dan")
    assert re.fullmatch("[A-Z]{4}", host.welcome["code"])
    for phone in (host, dan):
        state = phone.settle()
        assert names(state) == ["Maya", "Dan"]
        assert state["phase"] == "lobby" and state["host_id"] == host.id


def test_code_can_be_typed_in_lower_case(serve):
    table = serve()
    [host] = table.lobby("Maya")
    table.seat(type="join", code=f" {host.welcome['code'].lower()} ", name="נועה")
    assert names(host.settle()) == ["Maya", "נועה"]


@pytest.mark.parametrize("name, message", [("maya", "That name is taken"), ("   ", "Enter a name"), ("x" * 21, "Names can be up to 20 characters")])
def test_bad_names_are_refused(serve, name, message):
    table = serve()
    [host] = table.lobby("Maya")
    phone = table.phone(type="join", code=host.welcome["code"], name=name)
    refusal = phone.until("error")
    assert (refusal["message"], refusal["fatal"]) == (message, True)
    assert phone.closed() == 4000


def test_wrong_code_is_refused(serve):
    assert serve().phone(type="join", code="AAAA", name="Dan").error() == "No room with that code"


def test_room_holds_eight(serve):
    table = serve()
    host, *_ = table.lobby(*"ABCDEFGH")
    assert table.phone(type="join", code=host.welcome["code"], name="I").error() == "This room is full"


# Playing a turn


def begin(table, *players, target=5):
    phones = table.lobby(*(players or ("Maya", "Dan", "Omer")))
    phones[0].send("start", target=target)
    for phone in phones:
        phone.until_phase("placing")
    return phones


def test_host_starts_the_game(serve):
    maya, dan, _ = begin(serve())
    state = dan.state
    assert state["active_id"] == maya.id and state["target"] == 5
    assert [(len(p["timeline"]), p["tokens"]) for p in state["players"]] == [(1, 2)] * 3


def test_only_the_host_can_start(serve):
    _, dan = serve().lobby("Maya", "Dan")
    dan.send("start", target=7)
    assert dan.error() == "Only the host can do that"


def test_nobody_starts_alone(serve):
    [maya] = serve().lobby("Maya")
    maya.send("start", target=7)
    assert maya.error() == "A game needs 2 to 8 players"


def test_no_joining_mid_game(serve):
    table = serve()
    maya, *_ = begin(table)
    late = table.phone(type="join", code=maya.welcome["code"], name="Late")
    assert late.error() == "The game has already started"


def test_only_the_host_phone_gets_the_clip(serve):
    maya, dan, omer = begin(serve())
    assert maya.until("play")["url"] == "https://clips.test/a.mp3"
    for phone in (dan, omer):
        phone.settle()
        assert "clips.test" not in str(phone.received)


def test_answer_stays_hidden_until_the_reveal(serve):
    maya, dan, omer = phones = begin(serve(steal_seconds=0.3))
    maya.until("play")
    maya.send("lock_in", slot=0, title="my typed title", artist="my typed artist")
    before = []
    for phone in phones:
        phone.until_phase("stealing")
        before.append(str(phone.received))
    song = dan.until_phase("reveal")["reveal"]["song"]
    dealt = {s["title"] for p in dan.received[-2]["players"] for s in p["timeline"]}
    assert song["title"] not in dealt
    for seen in before:
        for secret in (song["title"] + "'", song["artist"] + "'", f"'year': {song['year']}", "my typed"):
            assert secret not in seen


def test_steal_queue_then_reveal(serve):
    maya, dan, omer = begin(serve(steal_seconds=0.6))
    maya.send("lock_in", slot=0)
    dan.until_phase("stealing")
    omer.until_phase("stealing")
    assert 0 < dan.state["steal_seconds_left"] <= 0.6
    dan.send("steal")
    assert dan.until("state")["next_to_pick"] == dan.id
    omer.send("steal")
    assert omer.error() == "No places left to steal"
    dan.send("pick_steal", slot=1)
    result = omer.until_phase("reveal")
    # Slots 0 and 1 are both taken, so somebody was right.
    assert result["reveal"]["card_to"] in (maya.id, dan.id)
    assert {p["id"]: p["tokens"] for p in result["players"]} == {maya.id: 2, dan.id: 1, omer.id: 2}


def test_slow_stealer_is_dropped(serve):
    maya, dan, omer = begin(serve(steal_seconds=0.1, pick_seconds=0.4))
    maya.send("lock_in", slot=0)
    dan.until_phase("stealing")
    dan.send("steal")
    closed = dan.until("state", lambda s: s["steal_seconds_left"] is None)
    assert closed["phase"] == "stealing" and 0 < closed["pick_seconds_left"] <= 0.4
    assert dan.until_phase("reveal")["reveal"]["steals"] == []


def test_reveal_shows_typed_answer_and_can_be_counted(serve):
    maya, dan, omer = begin(serve(steal_seconds=0.05))
    maya.send("lock_in", slot=0, title="wrong", artist="wrong")
    reveal = dan.until_phase("reveal")["reveal"]
    assert (reveal["typed_title"], reveal["typed_artist"]) == ("wrong", "wrong")
    assert reveal["can_count_it"] and not reveal["answer_correct"]
    dan.send("count_it")
    state = dan.until("state")
    assert state["reveal"]["answer_correct"] and state["players"][0]["tokens"] == 3


def test_every_phone_closes_the_decades_in_the_same_order(serve):
    maya, dan, _ = begin(serve(steal_seconds=0.05))
    maya.send("lock_in", slot=0)
    one, two = maya.until_phase("reveal")["reveal"], dan.until_phase("reveal")["reveal"]
    assert one["closing_decades"] == two["closing_decades"]
    decade = one["song"]["year"] // 10 * 10
    assert sorted([*one["closing_decades"], decade]) == [1960, 1970, 1980, 1990, 2000, 2010, 2020]


def test_next_turn_by_host_or_active_player_only(serve):
    maya, dan, omer = begin(serve(steal_seconds=0.05))
    maya.until("play")
    maya.send("lock_in", slot=0)
    omer.until_phase("reveal")
    omer.send("next_turn")
    assert omer.error() == "Only the host or active player can do that"
    maya.send("next_turn")
    state = omer.until_phase("placing")
    assert state["active_id"] == dan.id and state["song_number"] == 2
    assert maya.until("play")["song_number"] == 2


def test_full_game_then_play_again(serve):
    # Same-year songs fit anywhere, so every guess is right.
    songs = [Song(i, f"Song {i}", ("Band",), 1985) for i in range(20)]
    phones = maya, dan = begin(serve(songs=songs, steal_seconds=0.02), "Maya", "Dan")
    by_id = {p.id: p for p in phones}
    for _ in range(10):
        by_id[maya.state["active_id"]].send("lock_in", slot=0, song_number=maya.state["song_number"])
        maya.until_phase("reveal")
        maya.send("next_turn")
        if maya.until("state", lambda s: s["phase"] != "reveal")["phase"] == "finished":
            break
    winner = next(p for p in maya.state["players"] if p["id"] == maya.state["winner_id"])
    assert len(winner["timeline"]) == 5
    maya.send("start", target=7)
    assert maya.until_phase("placing")["target"] == 7


# Music trouble


class Deezer:
    """A fake Deezer that fails for the first `broken` songs it's asked for."""

    def __init__(self, broken=0):
        self.broken = broken
        self.asked = []

    async def __call__(self, track_id):
        self.asked.append(track_id)
        if len(self.asked) <= self.broken:
            raise PreviewUnavailable
        return f"https://clips.test/{len(self.asked)}.mp3"


def test_song_without_a_preview_is_swapped_for_free(serve):
    deezer = Deezer(broken=2)
    maya, *_ = begin(serve(get_preview=deezer))
    assert maya.until("play")["song_number"] == 3
    assert len(set(deezer.asked)) == 3
    assert maya.settle()["players"][0]["tokens"] == 2


def test_swapping_stops_when_deezer_is_down(serve):
    deezer = Deezer(broken=5)
    maya, *_ = begin(serve(get_preview=deezer))
    assert maya.error() == "The music isn't loading. Check the connection, then tap Replay."
    assert len(deezer.asked) == 4
    maya.send("replay")
    maya.error()
    maya.send("replay")
    assert maya.until("play")["song_number"] == 4


def test_clip_that_fails_on_the_host_phone_is_swapped(serve):
    maya, dan, _ = begin(serve(get_preview=Deezer()))
    maya.until("play")
    dan.send("clip_failed", song_number=1)
    assert dan.error() == "Only the host can do that"
    maya.send("clip_failed", song_number=1)
    assert maya.until("play")["song_number"] == 2
    maya.send("clip_failed", song_number=1)  # an old report
    assert maya.settle()["song_number"] == 2


def test_host_can_ask_for_a_different_song(serve):
    maya, dan, _ = begin(serve())
    dan.send("different_song")
    assert dan.error() == "Only the host can do that"
    maya.send("different_song")
    state = dan.until("state")
    assert state["song_number"] == 2 and state["players"][0]["tokens"] == 2


def test_skipping_costs_a_token(serve):
    maya, *_ = begin(serve())
    maya.send("skip_song")
    state = maya.until("state")
    assert state["song_number"] == 2 and state["players"][0]["tokens"] == 1


def test_active_player_can_replay_on_the_host_phone(serve):
    deezer = Deezer()
    maya, dan, omer = begin(serve(get_preview=deezer, steal_seconds=0.02))
    maya.send("lock_in", slot=0)
    maya.until_phase("reveal")
    maya.send("next_turn")
    first = maya.until("play", lambda m: m["song_number"] == 2)
    dan.send("replay")
    assert maya.until("play") == first
    omer.send("replay")
    assert omer.error() == "Only the host or active player can do that"


def test_rematch_plays_a_new_clip(serve):
    table = serve(get_preview=Deezer())
    maya, dan = begin(table, "Maya", "Dan")
    old = maya.until("play")
    maya.send("remove_player", player_id=dan.id)
    maya.until_phase("finished")
    table.seat(type="join", code=maya.welcome["code"], name="Omer")
    maya.send("start", target=5)
    assert maya.until("play")["url"] != old["url"]


# Dropping out


def rejoin(table, phone):
    back = table.phone(type="rejoin", code=phone.welcome["code"], secret=phone.welcome["secret"])
    back.welcome = back.until("welcome")
    back.until("state")
    return back


def test_player_gets_their_place_back(serve):
    table = serve()
    maya, dan, _ = begin(table)
    before = dan.settle()["players"][1]
    dan.drop()
    gone = maya.until("state", lambda s: not s["players"][1]["connected"])
    assert gone["phase"] == "placing" and not gone["paused"]
    dan = rejoin(table, dan)
    assert dan.id == before["id"] and dan.state["players"][1] == before


def test_rejoin_needs_the_right_secret(serve):
    table = serve()
    maya, *_ = begin(table)
    stranger = table.phone(type="rejoin", code=maya.welcome["code"], secret="wrong")
    refusal = stranger.until("error")
    assert refusal["fatal"]
    # The same answer as for a missing room, so this can't be used to find rooms.
    nowhere = table.phone(type="rejoin", code="AAAA", secret="wrong")
    assert nowhere.until("error") == refusal


def test_second_tab_takes_over_from_the_first(serve):
    table = serve()
    maya, dan, _ = begin(table)
    new = rejoin(table, dan)
    assert dan.closed() == 4001
    assert new.settle()["players"][1]["connected"]


def test_game_pauses_until_the_host_returns(serve):
    table = serve(steal_seconds=0.5)
    maya, dan, omer = begin(table)
    maya.until("play")
    maya.send("lock_in", slot=0)
    dan.until_phase("stealing")
    maya.drop()
    paused = dan.until("state", lambda s: s["paused"])
    dan.send("steal")
    assert dan.error() == "Waiting for the host to come back"
    time.sleep(0.7)
    assert dan.settle()["phase"] == "stealing"
    assert dan.state["steal_seconds_left"] == paused["steal_seconds_left"]
    maya = rejoin(table, maya)
    assert maya.state["phase"] == "stealing" and not maya.state["paused"]
    maya.until("play")
    dan.until_phase("reveal")


def test_host_skips_a_player_who_left(serve):
    maya, dan, omer = begin(serve(steal_seconds=0.02))
    maya.send("lock_in", slot=0)
    maya.until_phase("reveal")
    maya.send("next_turn")
    omer.until("state", lambda s: s["active_id"] == dan.id)
    omer.send("skip_player")
    assert omer.error() == "Only the host can do that"
    dan.drop()
    maya.until("state", lambda s: s["active_id"] == dan.id)
    maya.send("skip_player")
    assert omer.until("state", lambda s: s["active_id"] == omer.id)["phase"] == "placing"


def test_host_removes_a_player(serve):
    table = serve()
    maya, dan, omer = begin(table)
    maya.send("remove_player", player_id=dan.id)
    goodbye = dan.until("error")
    assert (goodbye["message"], goodbye["fatal"]) == ("The host removed you from the room", True)
    assert dan.closed() == 4000
    assert names(omer.until("state", lambda s: len(s["players"]) == 2)) == ["Maya", "Omer"]
    again = table.phone(type="rejoin", code=dan.welcome["code"], secret=dan.welcome["secret"])
    assert again.until("error")["fatal"]


def test_host_removes_someone_from_the_lobby_but_not_themselves(serve):
    maya, dan = serve().lobby("Maya", "Dan")
    maya.send("remove_player", player_id=maya.id)
    assert maya.error() == "The host can't be removed"
    maya.send("remove_player", player_id=dan.id)
    maya.until("state", lambda s: names(s) == ["Maya"])


# Limits


def test_empty_room_expires(serve):
    table = serve(empty_room_seconds=0.2)
    [maya] = table.lobby("Maya")
    maya.drop()
    maya = rejoin(table, maya)  # back in time
    time.sleep(0.4)
    maya.settle()
    maya.drop()
    time.sleep(0.4)
    gone = table.phone(type="rejoin", code=maya.welcome["code"], secret=maya.welcome["secret"])
    assert gone.error() == "You're no longer in this room"


def test_guessing_codes_is_limited(serve):
    table = serve(tries_per_minute=3)
    for _ in range(3):
        assert table.phone(type="join", code="AAAA", name="X").error() == "No room with that code"
    assert table.phone(type="join", code="AAAA", name="X").error() == "Too many tries. Wait a minute."


def test_rejoining_never_uses_up_tries(serve):
    table = serve(tries_per_minute=3)
    [maya] = table.lobby("Maya")
    for _ in range(5):
        maya = rejoin(table, maya)


def test_flooding_phone_is_cut_off(serve):
    maya, dan = serve().lobby("Maya", "Dan")
    try:
        for _ in range(500):
            dan.send("ping")
    except ConnectionClosed:
        pass
    dan.closed()
    assert not any(m.get("fatal") for m in dan.received)  # it may come back
    maya.until("state", lambda s: not s["players"][1]["connected"])


def test_silent_phone_is_cut_off(serve):
    assert serve(enter_seconds=0.1).phone().closed() == 4008


@pytest.mark.parametrize("text", ["", "hello", "[]", '{"type": "nope"}', '{"type": "start"}', '{"type": "lock_in", "slot": 0, "title": "%s"}' % ("x" * 201)])
def test_nonsense_is_survived(serve, text):
    [maya] = serve().lobby("Maya")
    maya.socket.send(text)
    assert maya.error() == "The server didn't understand that"
    maya.settle()


def test_huge_message_is_cut_off(serve):
    [maya] = serve().lobby("Maya")
    maya.socket.send("x" * 5000)
    assert maya.closed() == 4008


def test_server_has_a_room_limit(serve):
    table = serve(max_rooms=1)
    table.lobby("Maya")
    assert table.phone(type="create", name="Dan").error() == "The server is full. Try again later."


def test_quiet_phone_counts_as_gone(serve):
    maya, dan, omer = begin(serve(quiet_seconds=0.5))
    for _ in range(4):
        time.sleep(0.2)
        dan.settle()
    assert dan.state["paused"]  # the host's phone has said nothing


# Found in review


def test_actions_meant_for_an_earlier_song_are_refused(serve):
    maya, *_ = begin(serve())
    maya.send("different_song")
    maya.until("state")
    for action in ({"type": "lock_in", "slot": 0}, {"type": "skip_song"}, {"type": "skip_player"}, {"type": "different_song"}):
        maya.send(**action, song_number=1)
        assert maya.error() == "The song just changed"
    state = maya.settle()
    assert (state["phase"], state["song_number"], state["players"][0]["tokens"]) == ("placing", 2, 2)


def test_taps_after_the_game_ends_get_an_error(serve):
    maya, dan = begin(serve(), "Maya", "Dan")
    maya.send("skip_player")
    maya.until("state", lambda s: s["active_id"] == dan.id)
    maya.send("remove_player", player_id=dan.id)
    maya.until_phase("finished")
    for action in ("count_it", "replay", "next_turn"):
        maya.send(action)
        assert maya.error() == "There's no game running"


@pytest.mark.parametrize("typed, shown", [("Maya 👩\u200d🎤", "Maya 👩\u200d🎤"), ("\u200fנועה", "נועה"), ("Da\u202en\x07", "Dan")])
def test_emoji_and_hebrew_names(serve, typed, shown):
    [phone] = serve().lobby(typed)
    assert names(phone.state) == [shown]


def test_invisible_name_is_refused(serve):
    assert serve().phone(type="create", name="\u200d\u200f").error() == "Enter a name"


def test_late_rejoin_from_an_abandoned_socket_is_ignored(serve):
    table = serve()
    [maya] = table.lobby("Maya")
    seat = {"type": "rejoin", "code": maya.welcome["code"], "secret": maya.welcome["secret"]}
    current = table.seat(**seat, tab="one", attempt=2)
    assert table.phone(**seat, tab="one", attempt=1).closed() == 4008
    assert current.settle()["players"][0]["connected"]
    table.seat(**seat, tab="two", attempt=1)
    assert current.closed() == 4001


def test_broken_songs_are_swapped_again_on_the_next_turn(serve):
    class Patchy(Deezer):
        async def __call__(self, track_id):
            self.asked.append(track_id)
            if len(self.asked) != 4 and len(self.asked) < 6:
                raise PreviewUnavailable
            return "https://clips.test/a.mp3"

    maya, *_ = begin(serve(get_preview=Patchy()))
    assert maya.until("play")["song_number"] == 4
    maya.send("skip_player")
    assert maya.until("play")["song_number"] == 6


def test_no_wait_when_nobody_can_steal(serve):
    songs = [Song(i, f"Song {i}", ("Band",), 1985) for i in range(40)]
    maya, dan = begin(serve(songs=songs, steal_seconds=60), "Maya", "Dan")
    for turn in range(2):  # Dan skips twice, leaving him no tokens
        maya.send("skip_player")
        maya.until("state", lambda s: s["active_id"] == dan.id)
        dan.send("skip_song", song_number=maya.state["song_number"])
        maya.until("state", lambda s: s["players"][1]["tokens"] == 1 - turn)
        maya.send("skip_player")
        maya.until("state", lambda s: s["active_id"] == maya.id)
    maya.send("lock_in", slot=0)
    assert maya.until_phase("reveal")["reveal"]["card_to"] == maya.id


def test_no_wait_once_every_place_is_taken(serve):
    maya, dan, omer = begin(serve(steal_seconds=60))
    maya.send("lock_in", slot=0)
    dan.until_phase("stealing")
    dan.send("steal")
    dan.send("pick_steal", slot=1)
    omer.until_phase("reveal")


def test_removing_a_stealer_frees_their_place(serve):
    maya, dan, omer = begin(serve(steal_seconds=60))
    maya.send("lock_in", slot=0)
    dan.until_phase("stealing")
    dan.send("steal")
    omer.until("state", lambda s: s["steals"] and s["steal_seconds_left"] is None)
    maya.send("remove_player", player_id=dan.id)
    omer.until("state", lambda s: not s["steals"] and s["phase"] == "stealing" and s["steal_seconds_left"])
    omer.send("steal")
    omer.until("state", lambda s: s["next_to_pick"] == omer.id)


# Leaving for good


def test_leaving_the_lobby_frees_the_name(serve):
    table = serve()
    maya, dan = table.lobby("Maya", "Dan")
    dan.send("leave")
    maya.until("state", lambda s: names(s) == ["Maya"])
    table.seat(type="join", code=maya.welcome["code"], name="Dan")


def test_next_player_becomes_host_when_the_host_leaves(serve):
    maya, dan, omer = begin(serve())
    maya.until("play")
    maya.send("leave")
    state = omer.until("state", lambda s: s["host_id"] == dan.id)
    assert names(state) == ["Dan", "Omer"] and not state["paused"]
    assert dan.until("play")["song_number"] == state["song_number"]


def test_leaving_works_while_paused(serve):
    maya, dan, omer = begin(serve())
    maya.drop()
    dan.until("state", lambda s: s["paused"])
    dan.send("leave")
    omer.until("state", lambda s: names(s) == ["Maya", "Omer"] and s["paused"])


def test_room_closes_when_the_last_player_leaves(serve):
    table = serve()
    [maya] = table.lobby("Maya")
    maya.send("leave")
    maya.closed()
    assert table.phone(type="join", code=maya.welcome["code"], name="Dan").error() == "No room with that code"
