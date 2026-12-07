# Phone-based music timeline game: v1

## Context
A Hitster-style party game with no physical cards. Everyone is in the same room: the host creates a private room, friends join by code or link, and each plays on their own phone. v1 is for one real game night with friends.

## Decisions
- **Music:** 30-second Deezer previews, played inside the game on the host's phone. No music account, extra device or phone passing.
- **Nobody sees the song,** so the host plays normally and everyone except the active player can steal.
- **Songs:** about 200 well-known international hits, 1960s to today, shuffled. Each song is used once per game, including skipped and missed ones. If they ever run out, the most cards wins. No AI or location in v1.
- **Language:** English. Titles and artists use automatic text direction, so Hebrew displays correctly.
- **Name:** a placeholder, kept in one setting.
- **My defaults for the two questions left open:** a token needs both title and artist, and another player can overrule a wrongly rejected answer.

## How a game works
1. **Lobby:** the host shares a 4-letter code, link or QR code. 2-8 players. The host chooses 5, 7 (default) or 10 cards to win.
2. **Start:** each player gets 1 song card and 2 tokens. The host taps once to turn on sound.
3. **Each turn:**
   - The host's phone plays the clip and shows only "Mystery song". The host or active player can replay it.
   - The active player drags the mystery song into place in their timeline, can type the title and artist, and locks in.
   - Everyone else has 10 seconds to tap "Steal". It costs 1 token; the first tap gets first choice, and each slot can be claimed once. Each stealer has 15 seconds to pick. The wait is skipped when nobody can steal.
   - The song is revealed. If the active player is right, they keep the card; otherwise a correct stealer gets it. Same-year songs can go in either order.
   - A correct title and artist earn 1 token (max 5).
4. **Other token use:** 1 to skip a song.
5. **Song won't play:** the server swaps it for free. The host also has a "Different song" button.
6. **Someone drops out:** their place is held, and the host can skip or remove them. If the host's phone disconnects, the game pauses until it returns. If the host chooses to leave, the next player becomes host.

## Checking typed answers
- Ignore capitals, accents, punctuation, a leading "the", "feat." and anything in brackets.
- Allow about one typo per five letters, and none in names of three letters or fewer.
- Accept any one credited artist, plus aliases listed in the song data.
- If an answer is rejected, any other player can tap "Count it" after the reveal.

## Technical approach
The project lives in `~/hitster.io` in WSL. FastAPI serves the built website and runs the live game, so it deploys as one service.

| Part | Choice |
|---|---|
| Server | Python 3.12, FastAPI, managed with `uv` |
| Live updates | FastAPI's built-in WebSockets, with automatic reconnecting on the phone |
| Message checks | Pydantic models, also used to generate the frontend's TypeScript types |
| Typo matching | RapidFuzz |
| Deezer requests | httpx |
| Frontend | React, Vite, TypeScript and plain CSS, designed with the `frontend-design` skill |
| Storage | Server memory: no database or sign-up, and one server process only |
| Tests | pytest for the server, Playwright for full games |

| Path | Purpose |
|---|---|
| `server/app/main.py` | FastAPI app, WebSocket endpoint, rate limits |
| `server/app/messages.py` | Pydantic models for every message |
| `server/app/rooms.py` | Codes, joining, reconnecting, timers, expiry, what phones see |
| `server/app/game/engine.py` | Pure rules: turns, placement, steals, tokens, winning |
| `server/app/game/check_answer.py` | Typo-tolerant title and artist check |
| `server/app/music/deezer.py` | Gets a fresh preview link; kept separate so the source can be swapped |
| `server/data/songs.json` | Title, artists, original year, aliases, Deezer track ID |
| `server/scripts/verify_songs.py` | Checks years against MusicBrainz and that each preview exists |
| `server/tests/` | pytest tests |
| `client/src/screens/` | Home, Lobby, Turn, Steal, Reveal, Winner |
| `client/src/lib/` | Sound player, game connection, generated types |

**Deezer, tested today:** search and a preview download both worked without a key. The link expired after 15 minutes, so the server fetches one per turn. Clips are streamed, never stored.

**Hiding the answer:** only the host's phone gets the clip link, and nobody gets the title, artist or year before the reveal. The lock screen title is set to "Mystery song".

**Look and design process:** bold, colourful and mobile-first, with a colour per decade and no Hitster branding. To get the most from the `frontend-design` skill:
- **React with plain CSS,** and no Tailwind, component library or template, so nothing brings a ready-made look.
- **Design before screens:** load the skill, then write `DESIGN.md` with the palette, fonts, layout sketches and one memorable idea. Check it against the skill's list of generic looks, and get your OK before coding screens.
- **Design tokens:** colours, type sizes and spacing live in `client/src/styles/tokens.css`.
- **Fonts** are chosen for this game and served from our own site.
- **Motion:** CSS animation, with one big moment: the song reveal.
- **Screenshot review:** capture every screen at phone size with Playwright, critique it and fix it. Also check contrast, keyboard focus and reduced motion.

## Build order
1. Set up Git, the FastAPI server and the React frontend. Node is still needed to build the frontend, so install it in WSL.
2. **Sound test:** a small page that plays clips one after another. You try it on an iPhone and an Android phone. This is the riskiest part, so it comes first.
3. Game rules and answer checker, with tests.
4. Rooms, WebSockets and reconnecting.
5. Song list. You remove songs your friends wouldn't know.
6. Design: `DESIGN.md`, your OK, then the screens and screenshot review.
7. Full test, then free hosting. I'll ask before deploying or creating any account.

## Verification
- **Unit tests (pytest):** placement, same-year songs, steals, token limits, winning, and answers that should and shouldn't pass.
- **Leak test:** no phone receives the title, artist or year before the reveal.
- **Browser test (Playwright):** 3 phone-sized players finish a game, including a mid-turn refresh and a failed clip.
- **Real phones (you):** clips play on iPhone and Android, the lock screen hides the title, and players reconnect after switching apps.

## Risks
- **Deezer's terms** allow only private, non-commercial use, restrict some games and describe an approval process. Previews working without a key doesn't mean we have permission. Read the terms before game night, and get Deezer's OK before any public launch.
- **Clips may start mid-song**, and some songs may have no preview in your country. The song check will catch missing ones.

## Later
AI song picking with a Groq key, location, Israeli songs, public launch and a real name.
