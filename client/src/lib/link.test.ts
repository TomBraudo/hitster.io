import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { createLink, type LinkEvents } from "./link";

class FakeSocket {
  static all: FakeSocket[] = [];
  sent: { type: string }[] = [];
  closed = false;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  constructor() {
    FakeSocket.all.push(this);
  }
  send(text: string) {
    this.sent.push(JSON.parse(text));
  }
  close() {
    this.closed = true;
  }
  // What the network does
  open() {
    this.onopen?.();
  }
  deliver(message: object) {
    this.onmessage?.({ data: JSON.stringify(message) });
  }
  drop(code = 1006) {
    this.onclose?.({ code });
  }
}

const latest = () => FakeSocket.all.at(-1)!;
const welcome = { type: "welcome", code: "KQZM", player_id: "p1", secret: "s3cret" };
const rejoin = { type: "rejoin", code: "KQZM", secret: "s3cret" };

let saved: Map<string, string>;
let events: { [K in keyof LinkEvents]: ReturnType<typeof vi.fn> };

function makeLink() {
  return createLink(events as unknown as LinkEvents, {
    openSocket: () => new FakeSocket() as unknown as WebSocket,
    storage: {
      getItem: (key) => saved.get(key) ?? null,
      setItem: (key, value) => void saved.set(key, value),
      removeItem: (key) => void saved.delete(key),
    },
  });
}

function seated() {
  const link = makeLink();
  link.enter({ type: "create", name: "Maya" });
  latest().open();
  latest().deliver(welcome);
  return link;
}

beforeEach(() => {
  vi.useFakeTimers();
  FakeSocket.all = [];
  saved = new Map();
  events = { onStatus: vi.fn(), onMessage: vi.fn() };
});
afterEach(() => vi.useRealTimers());

test("creates a room and passes messages on", () => {
  const link = seated();
  expect(latest().sent).toEqual([{ type: "create", name: "Maya" }]);
  expect(events.onStatus).toHaveBeenLastCalledWith("online");
  latest().deliver({ type: "state", phase: "lobby" });
  expect(events.onMessage).toHaveBeenLastCalledWith({ type: "state", phase: "lobby" });
  expect(link.send({ type: "steal" })).toBe(true);
  expect(latest().sent.at(-1)).toEqual({ type: "steal" });
});

test("takes its place back after a drop", () => {
  const link = seated();
  latest().drop();
  expect(events.onStatus).toHaveBeenLastCalledWith("reconnecting");
  expect(link.send({ type: "steal" })).toBe(false);
  vi.advanceTimersByTime(500);
  latest().open();
  expect(latest().sent).toEqual([expect.objectContaining(rejoin)]);
  latest().deliver(welcome);
  expect(events.onStatus).toHaveBeenLastCalledWith("online");
});

test("keeps trying, at most 5 seconds apart", () => {
  seated();
  latest().drop();
  for (let i = 0; i < 20; i++) {
    const before = FakeSocket.all.length;
    vi.advanceTimersByTime(5000);
    expect(FakeSocket.all.length).toBe(before + 1);
    latest().drop();
  }
});

test("a refreshed page resumes by itself", () => {
  seated();
  const link = makeLink();
  expect(link.resume()).toBe(true);
  latest().open();
  expect(latest().sent).toEqual([expect.objectContaining(rejoin)]);
});

test("nothing to resume on a first visit", () => {
  expect(makeLink().resume()).toBe(false);
  expect(FakeSocket.all).toEqual([]);
});

test("a fatal error forgets the room and stops", () => {
  seated();
  latest().deliver({ type: "error", message: "The host removed you from the room", fatal: true });
  latest().drop(4000);
  vi.advanceTimersByTime(60_000);
  expect(FakeSocket.all.length).toBe(1);
  expect(events.onStatus).toHaveBeenLastCalledWith("offline");
  expect(makeLink().resume()).toBe(false);
});

test("a newer tab wins, and this one can take over again", () => {
  const link = seated();
  latest().drop(4001);
  vi.advanceTimersByTime(60_000);
  expect(FakeSocket.all.length).toBe(1);
  expect(events.onStatus).toHaveBeenLastCalledWith("replaced");
  expect(link.resume()).toBe(true);
});

test("a first join that never gets through isn't retried", () => {
  makeLink().enter({ type: "create", name: "Maya" });
  latest().drop();
  vi.advanceTimersByTime(60_000);
  expect(FakeSocket.all.length).toBe(1);
  expect(events.onStatus).toHaveBeenLastCalledWith("offline");
});

test("notices a dead connection that never closed", () => {
  seated();
  const dead = latest();
  vi.advanceTimersByTime(20_000);
  expect(dead.sent.some((message) => message.type === "ping")).toBe(true);
  expect(dead.closed).toBe(true);
  expect(FakeSocket.all.length).toBeGreaterThan(1);
});

test("a healthy quiet connection stays open", () => {
  seated();
  for (let i = 0; i < 60; i++) {
    vi.advanceTimersByTime(1000);
    if (latest().sent.at(-1)?.type === "ping") latest().deliver({ type: "pong" });
  }
  expect(FakeSocket.all.length).toBe(1);
  expect(events.onMessage).not.toHaveBeenCalledWith({ type: "pong" });
});

test("waking the phone reconnects at once", () => {
  const link = seated();
  latest().drop();
  link.wake();
  expect(FakeSocket.all.length).toBe(2);
});

test("waking with a dead connection replaces it within 3 seconds", () => {
  const link = seated();
  link.wake();
  vi.advanceTimersByTime(3500);
  expect(FakeSocket.all.length).toBe(2);
});

test("late news from an old connection is ignored", () => {
  const link = seated();
  const old = latest();
  link.wake();
  vi.advanceTimersByTime(3500);
  latest().open();
  latest().deliver(welcome);
  old.drop();
  expect(events.onStatus).toHaveBeenLastCalledWith("online");
});

test("waking a replaced tab doesn't fight the newer one", () => {
  const link = seated();
  latest().drop();
  vi.advanceTimersByTime(500);
  latest().open();
  latest().deliver(welcome);
  latest().drop(4001);
  link.wake();
  expect(FakeSocket.all.length).toBe(2);
});

test("each rejoin has a higher attempt number", () => {
  seated();
  const attempts = [0, 1].map(() => {
    latest().drop();
    vi.advanceTimersByTime(5000);
    latest().open();
    return latest().sent[0] as unknown as { tab: string; attempt: number };
  });
  expect(attempts[1].tab).toBe(attempts[0].tab);
  expect(attempts[1].attempt).toBeGreaterThan(attempts[0].attempt);
});

test("pings even while the server is talking", () => {
  seated();
  for (let i = 0; i < 12; i++) {
    vi.advanceTimersByTime(1000);
    latest().deliver({ type: "state" });
  }
  expect(latest().sent.filter((message) => message.type === "ping").length).toBe(2);
});

test("another tab's seat is left alone", () => {
  seated();
  const other = JSON.stringify({ code: "BBBB", secret: "other" });
  saved.set("room", other);
  latest().drop();
  vi.advanceTimersByTime(500);
  latest().open();
  expect(latest().sent).toEqual([expect.objectContaining(rejoin)]);
  latest().deliver({ type: "error", message: "Gone", fatal: true });
  expect(saved.get("room")).toBe(other);
});

test("keeps trying when another tab clears the saved room", () => {
  seated();
  saved.clear();
  latest().drop();
  vi.advanceTimersByTime(500);
  expect(FakeSocket.all.length).toBe(2);
});

test("leaving forgets the room and stays away", () => {
  const link = seated();
  expect(link.savedCode()).toBe("KQZM");
  const left = latest();
  link.leave();
  link.wake();
  vi.advanceTimersByTime(60_000);
  expect(left.closed).toBe(true);
  expect(FakeSocket.all.length).toBe(1);
  expect(events.onStatus).toHaveBeenLastCalledWith("offline");
  expect(link.savedCode()).toBe(null);
});
