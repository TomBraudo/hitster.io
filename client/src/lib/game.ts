// The one live game on this phone: what the server last said, the music, and how to act.
import { useSyncExternalStore } from "react";
import { createLink, type LinkStatus } from "./link";
import type { ClientMessage, Create, Join, PlayerView, State } from "./messages";
import { playClip, stopClip, unlockSound } from "./player";

const NOTICE_SECONDS = 5;
// After the screen changes, a new button can sit where the last one was. Taps this
// soon were meant for the old one.
const STRAY_TAP = 400;

export interface Snapshot {
  status: LinkStatus;
  code: string;
  myId: string;
  state: State | null;
  /** When `state` arrived, for countdowns. */
  receivedAt: number;
  /** A short message that goes away by itself. */
  notice: string;
  /** Why this phone isn't in a room, if the server said. */
  refusal: string;
  /** Creating or joining a room, rather than going back to one. */
  joining: boolean;
  /** The browser wants a tap before it plays music. */
  needsTap: boolean;
}

let snapshot: Snapshot = {
  status: "offline",
  code: "",
  myId: "",
  state: null,
  receivedAt: 0,
  notice: "",
  refusal: "",
  joining: false,
  needsTap: false,
};
let screenChangedAt = 0;
const listeners = new Set<() => void>();
let noticeTimer: ReturnType<typeof setTimeout> | undefined;

function update(change: Partial<Snapshot>) {
  snapshot = { ...snapshot, ...change };
  listeners.forEach((listener) => listener());
}

export function notify(notice: string) {
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => update({ notice: "" }), NOTICE_SECONDS * 1000);
  update({ notice });
}

const link = createLink({
  onStatus(status) {
    if (status === "offline") {
      stopClip();
      const refusal = snapshot.refusal || (snapshot.joining ? "Can't reach the game. Check your connection." : "");
      update({ status, state: null, needsTap: false, joining: false, refusal });
    } else if (status === "replaced") {
      stopClip();
      update({ status, needsTap: false });
    } else {
      update({ status });
    }
  },
  onMessage(message) {
    switch (message.type) {
      case "welcome":
        update({ code: message.code, myId: message.player_id, refusal: "", joining: false });
        break;
      case "state":
        if (message.song_number !== snapshot.state?.song_number) stopClip();
        if (screenOf(message) !== screenOf(snapshot.state)) screenChangedAt = Date.now();
        update({ state: message, receivedAt: Date.now() });
        break;
      case "play":
        void play(message.url, message.song_number);
        break;
      case "error":
        if (message.fatal) update({ refusal: message.message });
        else notify(message.message);
    }
  },
});

const screenOf = (state: State | null) =>
  state && `${state.phase} ${state.song_number} ${state.next_to_pick === snapshot.myId}`;
const isStrayTap = () => Date.now() - screenChangedAt < STRAY_TAP;

async function play(url: string, songNumber: number) {
  const result = await playClip(url);
  if (result === "needs tap") update({ needsTap: true });
  if (result === "playing") update({ needsTap: false });
  if (result === "failed") link.send({ type: "clip_failed", song_number: songNumber });
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") link.wake();
});
addEventListener("online", () => link.wake());

export function act(message: ClientMessage) {
  if (isStrayTap()) return;
  if (!link.send(message)) notify("Not connected. Try again in a moment.");
}

/** Call directly from a tap, so the browser allows music from then on. */
export function startGame(target: number) {
  if (isStrayTap()) return;
  unlockSound().catch(() => {});
  act({ type: "start", target });
}

/** Call directly from a tap. */
export function turnOnSound() {
  unlockSound().catch(() => {});
  update({ needsTap: false });
  act({ type: "replay" });
}

export function enter(message: Create | Join) {
  update({ refusal: "", joining: true });
  link.enter(message);
}

export function leave() {
  link.send({ type: "leave" });
  link.leave();
}
export const resume = () => link.resume();
export const savedCode = () => link.savedCode();

export function useSnapshot(): Snapshot {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => snapshot,
  );
}

/** Everything a game screen needs. Only for use inside a room. */
export function useGame() {
  const { state, myId, code, receivedAt } = useSnapshot();
  if (!state) throw new Error("Not in a room");
  const player = (id: string | null): PlayerView | undefined => state.players.find((p) => p.id === id);
  return {
    state,
    code,
    receivedAt,
    myId,
    me: player(myId),
    host: player(state.host_id),
    active: player(state.active_id),
    isHost: myId === state.host_id,
    isActive: myId === state.active_id,
    player,
    nameOf: (id: string | null) => player(id)?.name ?? "A player who left",
  };
}
