import { useState } from "react";
import { act, useGame } from "../lib/game";
import { count, Header } from "../parts/Header";
import { PlacingTimeline, Timeline } from "../parts/Timeline";

export function Turn() {
  const { isActive } = useGame();
  return isActive ? <MyTurn /> : <TheirTurn />;
}

const replay = () => act({ type: "replay" });

function MyTurn() {
  const { state, me } = useGame();
  const songs = me!.timeline;
  const [slot, setSlot] = useState(() => Math.ceil(songs.length / 2));
  const [title, setTitle] = useState("");
  const [artist, setArtist] = useState("");
  const song_number = state.song_number;

  return (
    <main className="screen">
      <div className="main">
        <Header title="Your turn">
          {songs.length} of {state.target} cards, {count(me!.tokens, "token")}
        </Header>
        <PlacingTimeline songs={songs} label="Mystery song" slot={slot} onSlot={setSlot} />
      </div>
      <form
        className="rail"
        onSubmit={(event) => {
          event.preventDefault();
          act({ type: "lock_in", song_number, slot, title, artist });
        }}
      >
        <div className="two">
          <label>
            Title
            <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} autoComplete="off" dir="auto" />
          </label>
          <label>
            Artist
            <input value={artist} onChange={(e) => setArtist(e.target.value)} maxLength={100} autoComplete="off" dir="auto" />
          </label>
        </div>
        <div className="two uneven">
          <button type="button" className="quiet" onClick={replay}>
            Replay
          </button>
          <button
            type="button"
            className="quiet"
            disabled={me!.tokens < 1}
            onClick={() => act({ type: "skip_song", song_number })}
          >
            Skip for 1 token
          </button>
        </div>
        <button>Lock in</button>
      </form>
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
          <button className="quiet" onClick={replay}>
            Replay
          </button>
        </div>
      )}
    </main>
  );
}
