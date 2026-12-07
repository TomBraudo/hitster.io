import { act, useGame } from "../lib/game";

/** The song plays on the host's phone, but the active player can restart it too. */
export function Replay() {
  const { isHost, isActive } = useGame();
  if (!isHost && !isActive) return null;
  return (
    <button className="quiet" onClick={() => act({ type: "replay" })}>
      Replay
    </button>
  );
}
