import { type KeyboardEvent, type PointerEvent, useEffect, useRef, useState } from "react";
import type { SongView } from "../lib/messages";
import { BlankSpine, SongSpine } from "./Spine";

/** Height of a spine plus the gap below it. Matches .spine in game.css. */
const ROW = 55;
const EDGE = 56;

/** Blank spines already sitting in the timeline, by slot. */
export type Picks = { slot: number; label: string }[];

type Row = { song: SongView } | { label: string };

function toRows(songs: SongView[], picks: Picks): Row[] {
  const rows: Row[] = [];
  for (let slot = 0; slot <= songs.length; slot++) {
    rows.push(...picks.filter((pick) => pick.slot === slot).map(({ label }) => ({ label })));
    if (slot < songs.length) rows.push({ song: songs[slot] });
  }
  return rows;
}

export function Timeline({ songs, picks = [] }: { songs: SongView[]; picks?: Picks }) {
  return (
    <div className="timeline">
      {toRows(songs, picks).map((row, i) =>
        "song" in row ? <SongSpine key={i} song={row.song} /> : <BlankSpine key={i} label={row.label} />,
      )}
    </div>
  );
}

interface PlacingProps {
  songs: SongView[];
  picks?: Picks;
  label: string;
  slot: number;
  onSlot(slot: number): void;
}

/** A timeline with one blank spine to drag into place. The others slide to make room. */
export function PlacingTimeline({ songs, picks = [], label, slot, onSlot }: PlacingProps) {
  const rows = toRows(songs, picks);
  const songsAbove = (position: number) => rows.slice(0, position).filter((row) => "song" in row).length;
  const firstIn = (wanted: number) => rows.findIndex((_, i) => songsAbove(i) === wanted);

  const box = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState(() => {
    const first = firstIn(slot);
    return first === -1 ? rows.length : first;
  });
  const [dragTop, setDragTop] = useState<number | null>(null);
  const drag = useRef<{ pointer: number; grab: number; y: number } | null>(null);

  function moveTo(next: number) {
    const kept = Math.max(0, Math.min(rows.length, next));
    setPosition(kept);
    if (songsAbove(kept) !== slot) onSlot(songsAbove(kept));
  }

  function follow() {
    if (!drag.current || !box.current) return;
    const top = drag.current.y - box.current.getBoundingClientRect().top - drag.current.grab;
    const kept = Math.max(-12, Math.min(rows.length * ROW + 12, top));
    setDragTop(kept);
    moveTo(Math.round(kept / ROW));
  }

  // In a long timeline the blank spine can start out of view.
  const mine = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Braces matter: newer browsers return a promise here, and React would call it as a cleanup.
    mine.current?.scrollIntoView({ block: "center" });
  }, []);

  // Scroll a long timeline while the spine is held near the top or bottom.
  const latestFollow = useRef(follow);
  latestFollow.current = follow;
  const held = dragTop !== null;
  useEffect(() => {
    const scroller = box.current?.closest(".main");
    if (!held || !scroller) return;
    let frame = requestAnimationFrame(function step() {
      const { top, bottom } = scroller.getBoundingClientRect();
      const y = drag.current?.y ?? 0;
      const push = y < top + EDGE ? -6 : y > bottom - EDGE ? 6 : 0;
      if (push) {
        scroller.scrollTop += push;
        latestFollow.current();
      }
      frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
  }, [held]);

  function start(event: PointerEvent<HTMLDivElement>) {
    if (drag.current || event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const grab = event.clientY - event.currentTarget.getBoundingClientRect().top;
    drag.current = { pointer: event.pointerId, grab, y: event.clientY };
    setDragTop(position * ROW);
  }
  function move(event: PointerEvent) {
    if (drag.current?.pointer !== event.pointerId) return;
    drag.current.y = event.clientY;
    follow();
  }
  function end(event: PointerEvent) {
    if (drag.current?.pointer !== event.pointerId) return;
    drag.current = null;
    setDragTop(null);
  }
  function key(event: KeyboardEvent) {
    const step = { ArrowUp: -1, ArrowDown: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    moveTo(position + step);
  }

  const where =
    slot === 0
      ? `Before ${songs[0].year}`
      : slot === songs.length
        ? `After ${songs[slot - 1].year}`
        : `Between ${songs[slot - 1].year} and ${songs[slot].year}`;

  return (
    <div className="timeline placing" ref={box} style={{ height: (rows.length + 1) * ROW }}>
      {rows.map((row, i) => {
        const style = { transform: `translateY(${(i + (i >= position ? 1 : 0)) * ROW}px)` };
        return "song" in row ? (
          <SongSpine key={i} song={row.song} style={style} />
        ) : (
          <BlankSpine key={i} label={row.label} style={style} />
        );
      })}
      <div
        ref={mine}
        className={held ? "spine blank mine held" : "spine blank mine"}
        style={{ transform: `translateY(${dragTop ?? position * ROW}px)` }}
        role="slider"
        tabIndex={0}
        aria-orientation="vertical"
        aria-label={`${label}, place in the timeline`}
        aria-valuemin={0}
        aria-valuemax={songs.length}
        aria-valuenow={slot}
        aria-valuetext={where}
        onPointerDown={start}
        onPointerMove={move}
        onPointerUp={end}
        onPointerCancel={end}
        onKeyDown={key}
      >
        <span>{label}</span>
      </div>
    </div>
  );
}
