import { useState } from "react";
import { act, useGame } from "../lib/game";
import { Header } from "../parts/Header";
import { Replay } from "../parts/Replay";
import { Seconds } from "../parts/Seconds";
import { PlacingTimeline, Timeline } from "../parts/Timeline";

export function Steal() {
  const { state, myId, me, active, isActive, nameOf } = useGame();
  const songs = active!.timeline;
  const pickLabel = (id: string) => (id === myId ? "Your pick" : `${nameOf(id)}'s pick`);
  const picks = [
    { slot: state.slot!, label: pickLabel(active!.id) },
    ...state.steals.flatMap((s) => (s.slot === null ? [] : [{ slot: s.slot, label: pickLabel(s.player_id) }])),
  ];
  const taken = new Set(picks.map((pick) => pick.slot));
  const firstFree = songs.findIndex((_, slot) => !taken.has(slot));
  const [slot, setSlot] = useState<number | null>(null);
  const mySlot = slot ?? (firstFree === -1 ? songs.length : firstFree);

  if (state.next_to_pick === myId) {
    return (
      <main className="screen">
        <div className="main">
          <Header title="Your steal">Drag the song to a free place</Header>
          <PlacingTimeline key={picks.length} songs={songs} picks={picks} label="Mystery song" slot={mySlot} onSlot={setSlot} />
        </div>
        <div className="rail">
          {state.pick_seconds_left !== null && <Seconds left={state.pick_seconds_left} />}
          <Replay />
          <button disabled={taken.has(mySlot)} onClick={() => act({ type: "pick_steal", slot: mySlot })}>
            {taken.has(mySlot) ? "That place is taken" : "Lock in"}
          </button>
        </div>
      </main>
    );
  }

  const open = state.steal_seconds_left !== null;
  const iAmStealing = state.steals.some((s) => s.player_id === myId);
  return (
    <main className="screen">
      <div className="main">
        <Header
          title={
            isActive ? (
              "Locked in"
            ) : (
              <>
                <bdi>{active!.name}</bdi> locked in
              </>
            )
          }
        >
          {isActive ? "The others can try to steal it" : "Think it goes somewhere else?"}
        </Header>
        <Timeline songs={songs} picks={picks} />
      </div>
      <div className="rail">
        {open ? (
          <Seconds left={state.steal_seconds_left!} />
        ) : (
          <p>
            <bdi>{nameOf(state.next_to_pick)}</bdi> is picking a place
          </p>
        )}
        <Replay />
        {!isActive && open && !iAmStealing && (
          <button disabled={me!.tokens < 1} onClick={() => act({ type: "steal" })}>
            {me!.tokens < 1 ? "No tokens left to steal" : "Steal for 1 token"}
          </button>
        )}
        {iAmStealing && <p>{picks.some((p) => p.label === "Your pick") ? "Your steal is in" : "You pick next"}</p>}
      </div>
    </main>
  );
}
