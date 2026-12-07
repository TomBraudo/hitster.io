import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Response, WebSocket
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app.connection import REFUSED, TRY_AGAIN, Connection, Disconnected
from app.game.engine import RuleError, Song
from app.messages import Action, Create, Error, Join, Ping, Pong, Rejoin, client_message
from app.limits import Limiter
from app.music.deezer import PreviewUnavailable, get_preview_url
from app.music.songs import load_songs
from app.rooms import GetPreview, Member, OldAttempt, Room, Rooms, Settings

CLIENT_DIST = Path(__file__).resolve().parents[2] / "client" / "dist"
MAX_MESSAGE = 4000
MESSAGES_PER_SECOND = 30
SOUND_TEST_TRACKS = [664507, 884025, 3133738, 908604612, 904732]

def create_app(songs: list[Song] | None = None, get_preview: GetPreview | None = None, **settings: float) -> FastAPI:
    """`settings` overrides the timings in rooms.Settings."""
    http = httpx.AsyncClient()

    async def deezer_preview(track_id: int) -> str:
        return await get_preview_url(http, track_id)

    get_preview = get_preview or deezer_preview
    config = Settings(load_songs() if songs is None else songs, get_preview, **settings)
    rooms = Rooms(config)
    tries = Limiter(config.tries_per_minute, 60)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with http:
            yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/api/sound-test/{index}")
    async def sound_test(index: int, response: Response) -> dict[str, str]:
        if not 0 <= index < len(SOUND_TEST_TRACKS):
            raise HTTPException(404, "No such clip")
        response.headers["Cache-Control"] = "no-store"
        try:
            return {"url": await get_preview(SOUND_TEST_TRACKS[index])}
        except PreviewUnavailable as error:
            raise HTTPException(502, "Clip unavailable") from error

    def enter(text: str, connection: Connection, address: str) -> tuple[Room, Member]:
        message = client_message.validate_json(text)
        if tries.full(address) and not isinstance(message, Rejoin):
            raise RuleError("Too many tries. Wait a minute.")
        match message:
            case Create(name=name):
                tries.add(address)
                return rooms.create(name, connection)
            case Join(code=code, name=name):
                try:
                    room = rooms.find(code)
                except RuleError:
                    tries.add(address)
                    raise
                return room, room.join(name, connection)
            case Rejoin():
                return rooms.rejoin(message, connection)
        raise RuleError("Join a room first")

    @app.websocket("/ws")
    async def play(socket: WebSocket) -> None:
        await socket.accept()
        connection = Connection(socket)
        address = socket.client.host if socket.client else ""
        recent = Limiter(MESSAGES_PER_SECOND, 1)
        room = member = None

        async def receive(seconds: float) -> str:
            async with asyncio.timeout(seconds):
                text = await connection.receive()
            if len(text) > MAX_MESSAGE or recent.full():
                raise Flooded
            recent.add()
            return text

        try:
            room, member = enter(await receive(config.enter_seconds), connection, address)
            while True:
                text = await receive(config.quiet_seconds)
                try:
                    message = client_message.validate_json(text)
                    if isinstance(message, Ping):
                        connection.send(Pong())
                    elif isinstance(message, Action):
                        room.act(member, message)
                except ValidationError:
                    connection.send(Error(message="The server didn't understand that"))
                except RuleError as error:
                    connection.send(Error(message=str(error)))
        except Disconnected:
            pass
        except (TimeoutError, Flooded, OldAttempt):
            # Not a refusal: a phone that was asleep must be able to take its place back.
            connection.close(TRY_AGAIN)
        except ValidationError:
            refuse(connection, "The server didn't understand that")
        except RuleError as error:
            refuse(connection, str(error))
        finally:
            if room and member:
                room.disconnect(member, connection)
            await connection.finish()

    # Last, so it doesn't hide the routes above.
    app.mount("/", StaticFiles(directory=CLIENT_DIST, html=True, check_dir=False), name="client")
    return app


class Flooded(Exception):
    """Too many messages, or one that's too long."""


def refuse(connection: Connection, reason: str) -> None:
    connection.send(Error(message=reason, fatal=True))
    connection.close(REFUSED)


app = create_app()
