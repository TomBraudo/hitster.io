import pytest

from app.game.check_answer import artist_matches, matches


@pytest.mark.parametrize(
    "typed, title",
    [
        ("dancing queen", "Dancing Queen"),
        ("DONT STOP ME NOW", "Don't Stop Me Now"),
        ("danicng queen", "Dancing Queen"),
        ("danceing quen", "Dancing Queen"),
        ("helo", "Hello"),
        ("deja vu", "Déjà Vu"),
        ("final countdown", "The Final Countdown"),
        ("the hello", "Hello"),
        ("satisfaction", "(I Can't Get No) Satisfaction"),
        ("i cant get no satisfaction", "(I Can't Get No) Satisfaction"),
        ("crazy in love", "Crazy in Love (feat. Jay-Z)"),
        ("umbrella", "Umbrella feat. Jay-Z"),
        ("99 luftbalons", "99 Luftballons"),
        ("one", "One"),
        ("שלום", "שָׁלוֹם"),
    ],
)
def test_title_accepted(typed, title):
    assert matches(typed, [title])


@pytest.mark.parametrize(
    "typed, title",
    [
        ("", "Hello"),
        ("   ", "Hello"),
        ("?!", "Hello"),
        ("ome", "One"),
        ("1989", "1999"),
        ("queen", "Dancing Queen"),
        ("like a virgin", "Like a Prayer"),
        ("halo", "Hello"),
    ],
)
def test_title_rejected(typed, title):
    assert not matches(typed, [title])


def test_aliases():
    assert artist_matches("pink", ["P!nk", "Pink"])
    assert not artist_matches("prince", ["P!nk", "Pink"])


@pytest.mark.parametrize("typed", ["beyonce", "Jay Z", "Beyoncé & Jay-Z", "jay-z and beyonce", "Beyonce ft. Jay-Z"])
def test_any_credited_artist(typed):
    assert artist_matches(typed, ["Beyoncé", "Jay-Z"])


def test_listing_guesses_fails():
    assert not artist_matches("Queen, ABBA, Beyoncé", ["Beyoncé", "Jay-Z"])


def test_band_names_with_and():
    assert artist_matches("simon and garfunkel", ["Simon & Garfunkel"])
    assert artist_matches("beatles", ["The Beatles"])
    assert artist_matches("U2", ["U2"]) and not artist_matches("UB", ["U2"])
