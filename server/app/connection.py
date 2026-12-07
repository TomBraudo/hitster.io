"""One phone's WebSocket. Sending never blocks the game: messages wait in a queue."""

import asyncio

from fastapi import WebSocket
from pydantic import BaseModel

MAX_WAITING = 200

# Close codes. The phone doesn't reconnect after the first two.
REFUSED = 4000
REPLACED = 4001
TRY_AGAIN = 4008


class Disconnected(Exception):
    pass


class Connection:
    def __init__(self, socket: WebSocket):
        self._socket = socket
        self._waiting: asyncio.Queue[str | int] = asyncio.Queue()
        self._writer = asyncio.create_task(self._write())

    def send(self, message: BaseModel) -> None:
        if self._waiting.qsize() < MAX_WAITING:
            self._waiting.put_nowait(message.model_dump_json())
        else:
            # A phone this far behind is gone. It can reconnect and get the current state.
            self._writer.cancel()

    def close(self, code: int) -> None:
        """Hang up once the waiting messages are sent."""
        self._waiting.put_nowait(code)

    async def receive(self) -> str:
        """The next message. Ends when the phone leaves or the connection is closed here."""
        reading = asyncio.create_task(self._socket.receive())
        try:
            await asyncio.wait({reading, self._writer}, return_when=asyncio.FIRST_COMPLETED)
            if not reading.done():
                raise Disconnected
            event = reading.result()
        finally:
            reading.cancel()
        if event["type"] == "websocket.disconnect":
            raise Disconnected
        return event.get("text") or ""

    async def finish(self) -> None:
        """Let a goodbye message out, then stop."""
        if not self._waiting.empty():
            await asyncio.wait({self._writer}, timeout=2)
        self._writer.cancel()

    async def _write(self) -> None:
        try:
            while True:
                item = await self._waiting.get()
                if isinstance(item, int):
                    await self._socket.close(item)
                    return
                await self._socket.send_text(item)
        except Exception:
            return  # The phone has gone, and receive() reports it.
