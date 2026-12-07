import { type KeyboardEvent, useRef, useState } from "react";
import { act, useGame } from "../lib/game";
import { count, Header } from "../parts/Header";
import { Replay } from "../parts/Replay";
import { PlacingTimeline, Timeline } from "../parts/Timeline";

export function Turn() {
  const { isActive } = useGame();
  return isActive ? <MyTurn /> : <TheirTurn />;
}

function MyTurn() {
  const { state, me } = useGame();
  const songs = me!.timeline;
  const [slot, setSlot] = useState(() => Math.ceil(songs.length / 2));
  const [title, setTitle] = useState("");
  const [artist, setArtist] = useState("");
  const song_number = state.song_number;
  const artistInput = useRef<HTMLInputElement>(null);

  // Enter only moves on. Locking in can't be undone, so it takes a tap on the button.
  const onEnter = (next: () => void) => (event: KeyboardEvent) => {
    if (event.key === "Enter" && !event.nativeEvent.isComposing) next();
  };

  return (
    <main className="screen">
      <div className="main">
        <Header title="Your turn">
          {songs.length} of {state.target} cards, {count(me!.tokens, "token")}
        </Header>
        <PlacingTimeline songs={songs} label="Mystery song" slot={slot} onSlot={setSlot} />
      </div>
      <div className="rail">
        <div className="two">
          <label>
            Title
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              onKeyDown={onEnter(() => artistInput.current?.focus())}
              enterKeyHint="next"
              maxLength={100}
              autoComplete="off"
              dir="auto"
            />
          </label>
          <label>
            Artist
            <input
              ref={artistInput}
              value={artist}
              onChange={(e) => setArtist(e.target.value)}
              onKeyDown={onEnter(() => artistInput.current?.blur())}
              enterKeyHint="done"
              maxLength={100}
              autoComplete="off"
              dir="auto"
            />
          </label>
        </div>
        <div className="two uneven">
          <Replay />
          <button
            className="quiet"
            disabled={me!.tokens < 1}
            onClick={() => act({ type: "skip_song", song_number })}
          >
            Skip for 1 token
          </button>
        </div>
        <button onClick={() => act({ type: "lock_in", song_number, slot, title, artist })}>Lock in</button>
      </div>
    </main>
  );
}

function TheirTurn() {
  const { active, isHost } = useGame();
  return (
    <main className="screen">
      <div className="main">
        <Header
          title={
            <>
              <bdi>{active!.name}</bdi>'s turn
            </>
          }
        >
          Listen, and be ready to steal
        </Header>
        <Timeline songs={active!.timeline} />
      </div>
      {isHost && (
        <div className="rail">
          <Replay />
        </div>
      )}
    </main>
  );
}
