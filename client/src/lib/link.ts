// The phone's link to the server. It takes its place back after a dropped
// connection, a page refresh or a locked screen.
import type { ClientMessage, Create, Join, ServerMessage } from "./messages";

const SAVED = "room";
const REFUSED = 4000;
const REPLACED = 4001;
const FIRST_RETRY = 500;
const LAST_RETRY = 5000;
const CONNECT_WITHIN = 10_000;
// The server drops a phone that is silent for 12 seconds.
const PING_EVERY = 5000;
const ANSWER_WITHIN = 3000;

export type LinkStatus =
  | "connecting"
  | "online"
  | "reconnecting"
  | "offline"
  // Opened in another tab. resume() takes over again.
  | "replaced";

export interface LinkEvents {
  onStatus(status: LinkStatus): void;
  onMessage(message: ServerMessage): void;
}

interface Seat {
  code: string;
  secret: string;
}

interface Outside {
  openSocket(): WebSocket;
  storage: Pick<Storage, "getItem" | "setItem" | "removeItem">;
}

const browser = (): Outside => ({
  openSocket: () => new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`),
  storage: localStorage,
});

export function createLink(events: LinkEvents, outside: Outside = browser()) {
  let socket: WebSocket | null = null;
  let online = false;
  // Kept here as well as in storage, which another tab may overwrite.
  let seat: Seat | null = null;
  const tab = Math.random().toString(36).slice(2);
  let attempt = 0;
  let retryDelay = FIRST_RETRY;
  let retryTimer: ReturnType<typeof setTimeout> | undefined;
  let pingTimer: ReturnType<typeof setTimeout> | undefined;
  let answerTimer: ReturnType<typeof setTimeout> | undefined;

  function savedSeat(): Seat | null {
    const text = outside.storage.getItem(SAVED);
    return text ? JSON.parse(text) : null;
  }

  /** Let go of the current socket, ignoring anything it still says. */
  function letGo() {
    clearTimeout(retryTimer);
    retryTimer = undefined;
    clearTimeout(pingTimer);
    clearTimeout(answerTimer);
    online = false;
    if (socket) {
      socket.onopen = socket.onmessage = socket.onclose = null;
      socket.close();
      socket = null;
    }
  }

  function open(first: ClientMessage, status: LinkStatus) {
    letGo();
    events.onStatus(status);
    const current = (socket = outside.openSocket());
    current.onopen = () => current.send(JSON.stringify(first));
    current.onmessage = (event) => receive(JSON.parse(event.data));
    current.onclose = (event) => lost(event.code);
    // A socket can hang while connecting, too.
    answerTimer = setTimeout(lost, CONNECT_WITHIN);
  }

  function rejoin(status: LinkStatus): boolean {
    seat ??= savedSeat();
    if (!seat) return false;
    open({ type: "rejoin", ...seat, tab, attempt: ++attempt }, status);
    return true;
  }

  function receive(message: ServerMessage) {
    clearTimeout(answerTimer);
    if (message.type === "pong") return;
    if (message.type === "welcome") {
      seat = { code: message.code, secret: message.secret };
      outside.storage.setItem(SAVED, JSON.stringify(seat));
      pingTimer = setTimeout(ping, PING_EVERY);
      online = true;
      retryDelay = FIRST_RETRY;
      events.onStatus("online");
    }
    events.onMessage(message);
    if (message.type === "error" && message.fatal) {
      giveUpSeat();
    }
  }

  function giveUpSeat() {
    if (seat && savedSeat()?.secret === seat.secret) outside.storage.removeItem(SAVED);
    seat = null;
    lost(REFUSED);
  }

  function ping() {
    socket?.send(JSON.stringify({ type: "ping" }));
    clearTimeout(pingTimer);
    pingTimer = setTimeout(ping, PING_EVERY);
    clearTimeout(answerTimer);
    answerTimer = setTimeout(lost, ANSWER_WITHIN);
  }

  function lost(code?: number) {
    letGo();
    if (code === REPLACED) {
      events.onStatus("replaced");
    } else if (code === REFUSED || !seat) {
      events.onStatus("offline");
    } else {
      events.onStatus("reconnecting");
      retryTimer = setTimeout(() => rejoin("reconnecting"), retryDelay);
      retryDelay = Math.min(retryDelay * 2, LAST_RETRY);
    }
  }

  return {
    /** Create or join a room. */
    enter(first: Create | Join) {
      seat = null;
      open(first, "connecting");
    },
    /** Go back to the saved room. False if there isn't one. */
    resume: () => rejoin("connecting"),
    /** The room a refreshed page would go back to. */
    savedCode: () => savedSeat()?.code ?? null,
    /** Leave for good on this phone. The host still sees the empty place. */
    leave: giveUpSeat,
    /** False if the message couldn't be sent. Nothing is queued: the game may have moved on. */
    send(message: ClientMessage): boolean {
      if (!online || !socket) return false;
      socket.send(JSON.stringify(message));
      return true;
    },
    /** Call when the phone wakes or gets its network back. */
    wake() {
      if (online) ping();
      else if (retryTimer !== undefined) rejoin("reconnecting");
    },
  };
}
