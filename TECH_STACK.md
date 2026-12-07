# Tech stack

A phone-based music party game. Players join a private room by code or link, with nothing to install. For the rules and build order, see [PLAN.md](PLAN.md).

## Overview

| Part | Choice | Why |
|---|---|---|
| Server | Python 3.12 + FastAPI | Runs the rooms and rules, and serves the website |
| Python packages | uv | Fast, and already installed |
| Live updates | FastAPI WebSockets | Built in, no extra service |
| Message checks | Pydantic | Validates everything phones send |
| Typo matching | RapidFuzz | Accepts close-enough titles and artists |
| Web requests | httpx | Fetches Deezer preview links |
| Frontend | React + Vite + TypeScript | Suits screens that change constantly |
| Styling | Plain CSS | Leaves the look to the `frontend-design` skill |
| Music | Deezer 30-second previews | No music account or extra device |
| Storage | Server memory | No accounts or history to save |
| Tests | pytest + Playwright | Server rules, and full games on simulated phones |
| Hosting | One free web service | Not chosen yet; Render is a candidate |

## How it fits together

```
Players' phones (React)
      |  WebSocket: actions up, game state down
      v
FastAPI server  --->  Deezer API (preview link for each song)
      |
      v
Host's phone streams the clip from Deezer
```

- **The server decides everything.** Phones send actions such as "place card here", and the server applies the rules and updates everyone.
- **Answers stay on the server.** No phone gets the title, artist or year before the reveal. Only the host's phone gets the clip link.
- **Types stay in sync.** The frontend's TypeScript types are generated from the Pydantic models.

## Frontend rules

- No Tailwind, component library or template.
- Colours, type sizes and spacing live in `client/src/styles/tokens.css`.
- Fonts are served from our own site.
- Animation uses CSS.
- `DESIGN.md` is written with the `frontend-design` skill and approved before any screens are built.

## Things to know

- **Run one server process.** Rooms live in memory, so a second process wouldn't see them. A restart ends any game in progress.
- **Reconnecting is our code.** FastAPI doesn't do it for us, and phones disconnect when they lock or switch apps.
- **Node only builds and tests the frontend.** The server doesn't need it. It still has to be installed in WSL.
- **Preview links expire** after about 15 minutes, so the server fetches a new one each turn. Clips are streamed, never stored.
- **Deezer's terms** allow only private, non-commercial use and restrict some games. Read them before game night, and get Deezer's OK before any public launch.

## Not in v1

- AI song picking (Llama through Groq)
- Location
- A database or user accounts
