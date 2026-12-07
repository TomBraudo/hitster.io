import { useEffect, useState } from "react";
import { act, useGame } from "../lib/game";
import { DECADES, decadeColour, decadeName, decadeOf } from "../parts/Spine";

const LOOK = 900;
const CLOSE = 330;
const HOLD = 900;
const FLOOD = 300;

/** Every phone closes the same decades in the same order, until one floods the screen. */
export function Reveal() {
  const { state } = useGame();
  const { song, closing_decades: closing } = state.reveal!;
  const [closed, setClosed] = useState(0);
  const [done, setDone] = useState(() => matchMedia("(prefers-reduced-motion: reduce)").matches);

  useEffect(() => {
    if (done) return;
    const lastTwo = closing.length - 1;
    const wait = closed === 0 ? LOOK : closed < lastTwo ? CLOSE : closed === lastTwo ? CLOSE + HOLD : FLOOD;
    const timer = setTimeout(() => (closed === closing.length ? setDone(true) : setClosed(closed + 1)), wait);
    return () => clearTimeout(timer);
  }, [closed, done, closing.length]);

  const decade = decadeOf(song.year);
  useEffect(() => {
    if (!done) return;
    // The browser's own bar changes colour too.
    const bar = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')!;
    const before = bar.content;
    bar.content = getComputedStyle(document.documentElement).getPropertyValue(`--d${String(decade % 100).padStart(2, "0")}`);
    return () => {
      bar.content = before;
    };
  }, [done, decade]);

  if (done) return <Result />;
  const shut = new Set(closing.slice(0, closed));
  return (
    <main className="reveal" aria-label="Revealing the year">
      {DECADES.map((d) => (
        <div key={d} className={shut.has(d) ? "band shut" : "band"} style={{ background: decadeColour(d) }}>
          {decadeName(d)}
        </div>
      ))}
    </main>
  );
}

function Result() {
  const { state, myId, active, isActive, isHost, player, nameOf } = useGame();
  const { song, card_to, answer_correct, can_count_it, typed_title, typed_artist } = state.reveal!;
  const won = (player(card_to)?.timeline.length ?? 0) >= state.target!;
  const typed = typed_title.trim() || typed_artist.trim();
  const who = isActive ? "You" : active!.name;

  let outcome = "Nobody gets the card";
  if (card_to === active!.id) outcome = isActive ? "You keep the card" : `${active!.name} keeps the card`;
  else if (card_to) outcome = card_to === myId ? "You steal the card" : `${nameOf(card_to)} steals the card`;

  return (
    <main className="result" style={{ background: decadeColour(decadeOf(song.year)) }}>
      <div className="song">
        <p className="year">{song.year}</p>
        <h1 dir="auto">{song.title}</h1>
        <p className="by" dir="auto">
          {song.artist}
        </p>
      </div>
      <div className="outcome" aria-live="polite">
        <p className="who" dir="auto">
          {outcome}
        </p>
        {answer_correct && <p dir="auto">{who} named the song: 1 token earned</p>}
        {typed && !answer_correct && (
          <p dir="auto">
            {who} answered: {typed_title.trim() || "no title"}, {typed_artist.trim() || "no artist"}
          </p>
        )}
      </div>
      {can_count_it && !isActive && (
        <button className="quiet" onClick={() => act({ type: "count_it" })}>
          Count it
        </button>
      )}
      {isActive || isHost ? (
        <button onClick={() => act({ type: "next_turn" })}>{won ? "See the winner" : "Next song"}</button>
      ) : (
        <p dir="auto">Waiting for {active!.name} to go on</p>
      )}
    </main>
  );
}
