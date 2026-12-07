"""Fake phones that play over real WebSockets against a real server."""

import json
import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

from app.game.engine import Song
from app.main import create_app

WAIT = 3


class Phone:
    def __init__(self, url, **first):
        self.socket = connect(url).__enter__()
        self.received = []
        self.state = None
        self.welcome = None
        if first:
            self.send(**first)

    def send(self, type, **fields):
        if type in ("lock_in", "skip_song", "skip_player", "different_song") and self.state:
            fields.setdefault("song_number", self.state["song_number"])
        self.socket.send(json.dumps({"type": type, **fields}))

    def receive(self, timeout=WAIT):
        message = json.loads(self.socket.recv(timeout=timeout))
        self.received.append(message)
        if message["type"] == "state":
            self.state = message
        return message

    def until(self, type, check=lambda message: True):
        deadline = time.monotonic() + WAIT
        while True:
            message = self.receive(max(0.01, deadline - time.monotonic()))
            if message["type"] == type and check(message):
                return message

    def until_phase(self, phase):
        return self.until("state", lambda s: s["phase"] == phase)

    def settle(self):
        """Read everything the server has sent so far."""
        self.send("ping")
        self.until("pong")
        return self.state

    def error(self):
        return self.until("error")["message"]

    def closed(self):
        """Read until the server hangs up, and return the close code."""
        try:
            while True:
                self.receive()
        except ConnectionClosed as closed:
            return closed.rcvd.code if closed.rcvd else None

    def drop(self):
        self.socket.close()

    @property
    def id(self):
        return self.welcome["player_id"]


def make_songs(count=60):
    return [Song(9000 + i, f"Hidden title {i}", (f"Hidden artist {i}",), 1960 + i) for i in range(count)]


@pytest.fixture
def serve():
    """Start a server with a fake Deezer. Returns a table that phones can sit down at."""
    running = []

    def start(songs=None, get_preview=None, **settings):
        async def fake_preview(track_id):
            return "https://clips.test/a.mp3"

        app = create_app(songs=songs or make_songs(), get_preview=get_preview or fake_preview, **settings)
        server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        while not server.started:
            assert thread.is_alive()
            time.sleep(0.01)
        port = server.servers[0].sockets[0].getsockname()[1]
        phones = []
        url = f"ws://127.0.0.1:{port}/ws"

        def phone(**first):
            new = Phone(url, **first)
            phones.append(new)
            return new

        def seat(**first):
            new = phone(**first)
            new.welcome = new.until("welcome")
            new.until("state")
            return new

        def lobby(*names):
            host = seat(type="create", name=names[0])
            code = host.welcome["code"]
            return [host, *(seat(type="join", code=code, name=name) for name in names[1:])]

        running.append((server, thread, phones))
        return SimpleNamespace(phone=phone, seat=seat, lobby=lobby)

    yield start
    for server, thread, phones in running:
        for phone in phones:
            phone.drop()
        server.should_exit = True
        thread.join(5)
