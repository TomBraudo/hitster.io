import { useEffect, useState } from "react";
import { useGame } from "../lib/game";

/** A countdown from the server's last update. It stands still while the game is paused. */
export function Seconds({ left }: { left: number }) {
  const { state, receivedAt } = useGame();
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 200);
    return () => clearInterval(timer);
  }, []);
  const passed = state.paused ? 0 : Math.max(0, now - receivedAt) / 1000;
  const shown = Math.ceil(Math.max(0, left - passed));
  return (
    <p className="seconds">
      <b>{shown}</b> {shown === 1 ? "second" : "seconds"} left
    </p>
  );
}
