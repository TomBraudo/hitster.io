import { useEffect, useState } from "react";
import { resume, savedCode, turnOnSound, useGame, useSnapshot } from "./lib/game";
import { Home } from "./screens/Home";
import { Lobby } from "./screens/Lobby";
import { Reveal } from "./screens/Reveal";
import { Steal } from "./screens/Steal";
import { Turn } from "./screens/Turn";
import { Winner } from "./screens/Winner";

const invitedTo = (new URLSearchParams(location.search).get("room") ?? "").toUpperCase();
// A link to another room beats going back to the last one.
if (!invitedTo || invitedTo === savedCode()) resume();

export function App() {
  const { status, state, code, notice, needsTap } = useSnapshot();
  const inRoom = state !== null;
  // Once in a room, a refresh should come back here rather than follow the old link.
  const [invite, setInvite] = useState(invitedTo);
  useEffect(() => {
    if (!inRoom) return;
    history.replaceState(null, "", "/");
    setInvite("");
  }, [inRoom, code]);
  useScreenOn(inRoom);

  if (status === "replaced") {
    return (
      <main className="screen">
        <div className="main">
          <h1>Open in another tab</h1>
          <p className="sub">This game is being played in another tab or window.</p>
        </div>
        <div className="rail">
          <button onClick={resume}>Play here instead</button>
        </div>
      </main>
    );
  }
  return (
    <>
      {state ? <Room /> : <Home key={invite} invitedTo={invite} />}
      <div className="notices" role="status">
        {state && status !== "online" && <p>Reconnecting</p>}
        {state?.paused && status === "online" && <Paused />}
        {notice && <p>{notice}</p>}
      </div>
      {needsTap && (
        <div className="tap">
          <button onClick={turnOnSound}>Turn on sound</button>
        </div>
      )}
    </>
  );
}

function Paused() {
  const { host } = useGame();
  return (
    <p>
      Paused until <bdi>{host?.name}</bdi>'s phone is back
    </p>
  );
}

function Room() {
  const { state } = useGame();
  const song = state.song_number;
  switch (state.phase) {
    case "lobby":
      return <Lobby />;
    case "placing":
      return <Turn key={song} />;
    case "stealing":
      return <Steal key={song} />;
    case "reveal":
      return <Reveal key={song} />;
    case "finished":
      return <Winner />;
  }
}

/** Keep the phone from locking during a game. Browsers only allow it on https. */
function useScreenOn(wanted: boolean) {
  useEffect(() => {
    if (!wanted || !("wakeLock" in navigator)) return;
    let lock: WakeLockSentinel | undefined;
    let stopped = false;
    async function keepOn() {
      if (document.visibilityState !== "visible") return;
      try {
        const next = await navigator.wakeLock.request("screen");
        if (stopped) void next.release();
        else lock = next;
      } catch {
        // Refused, for example on low battery.
      }
    }
    void keepOn();
    document.addEventListener("visibilitychange", keepOn);
    return () => {
      stopped = true;
      document.removeEventListener("visibilitychange", keepOn);
      void lock?.release();
    };
  }, [wanted]);
}
