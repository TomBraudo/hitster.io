import httpx


class PreviewUnavailable(Exception):
    """Deezer has no playable preview for this track right now."""


async def get_preview_url(client: httpx.AsyncClient, track_id: int) -> str:
    """Fetch a fresh preview link. Links expire after about 15 minutes, so don't cache them."""
    try:
        response = await client.get(f"https://api.deezer.com/track/{track_id}", timeout=8)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise PreviewUnavailable(f"Deezer request failed for track {track_id}") from error
    # Deezer reports errors with status 200 and no "preview" field.
    url = data.get("preview")
    if not url:
        raise PreviewUnavailable(f"No preview for track {track_id}")
    return url
