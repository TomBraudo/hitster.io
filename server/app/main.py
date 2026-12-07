from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles

from app.music.deezer import PreviewUnavailable, get_preview_url

CLIENT_DIST = Path(__file__).resolve().parents[2] / "client" / "dist"
SOUND_TEST_TRACKS = [664507, 884025, 3133738, 908604612, 904732]


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient() as client:
        app.state.http = client
        yield


app = FastAPI(lifespan=lifespan)


@app.get("/api/sound-test/{index}")
async def sound_test(index: int, request: Request, response: Response) -> dict[str, str]:
    if not 0 <= index < len(SOUND_TEST_TRACKS):
        raise HTTPException(404, "No such clip")
    response.headers["Cache-Control"] = "no-store"
    try:
        return {"url": await get_preview_url(request.app.state.http, SOUND_TEST_TRACKS[index])}
    except PreviewUnavailable as error:
        raise HTTPException(502, "Clip unavailable") from error


# Last, so it doesn't hide the API routes.
app.mount("/", StaticFiles(directory=CLIENT_DIST, html=True, check_dir=False), name="client")
