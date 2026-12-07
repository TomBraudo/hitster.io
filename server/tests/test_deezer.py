import asyncio

import httpx
import pytest

from app.music.deezer import PreviewUnavailable, get_preview_url


def fetch(handler):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await get_preview_url(client, 1)

    return asyncio.run(run())


def test_returns_preview_link():
    assert fetch(lambda _: httpx.Response(200, json={"preview": "https://x/a.mp3"})) == "https://x/a.mp3"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, json={"error": {"code": 800}}),
        httpx.Response(200, json={"preview": ""}),
        httpx.Response(200, text="not json"),
        httpx.Response(500),
    ],
)
def test_missing_preview_raises(response):
    with pytest.raises(PreviewUnavailable):
        fetch(lambda _: response)
