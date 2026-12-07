import { type ReactNode, useEffect, useRef, useState } from "react";
import { act, leave, useGame } from "../lib/game";

/** The screen's heading, and the Players panel with the scores and host controls. */
export function Header({ title, children }: { title: ReactNode; children?: ReactNode }) {
  const panel = useRef<HTMLDialogElement>(null);
  const [timesClosed, setTimesClosed] = useState(0);
  return (
    <header>
      <div>
        <h1>{title}</h1>
        {children && <p className="sub">{children}</p>}
      </div>
      <button className="small" onClick={() => panel.current?.showModal()}>
        Players
      </button>
      <dialog
        ref={panel}
        aria-label="Players"
        onClick={(e) => e.target === panel.current && panel.current.close()}
        onClose={() => setTimesClosed((n) => n + 1)}
      >
        {/* A new key forgets any half-confirmed button. */}
        <PlayersPanel key={timesClosed} close={() => panel.current?.close()} />
      </dialog>
    </header>
  );
}

export const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

function PlayersPanel({ close }: { close(): void }) {
  const { state, code, isHost, active } = useGame();
  const canSwap = state.phase === "placing";
  const canSkip = canSwap || state.phase === "stealing";
  const song_number = state.song_number;
  return (
    <div className="panel">
      <h2>Room {code}</h2>
      <ul className="people">
        {state.players.map((player) => (
          <li key={player.id}>
            <div>
              <bdi>{player.name}</bdi>
              <small>
                {!player.connected && "Disconnected. "}
                {state.phase !== "lobby" &&
                  `${count(player.timeline.length, "card")}, ${count(player.tokens, "token")}`}
              </small>
            </div>
            {isHost && player.id !== state.host_id && (
              <Confirm
                label="Remove"
                again={`Remove ${player.name}?`}
                onConfirm={() => act({ type: "remove_player", player_id: player.id })}
              />
            )}
          </li>
        ))}
      </ul>
      {isHost && canSwap && (
        <button
          className="quiet"
          onClick={() => {
            act({ type: "different_song", song_number });
            close();
          }}
        >
          Different song
        </button>
      )}
      {isHost && canSkip && active && (
        <button
          className="quiet"
          onClick={() => {
            act({ type: "skip_player", song_number });
            close();
          }}
        >
          Skip <bdi>{active.name}</bdi>'s turn
        </button>
      )}
      <Confirm
        label="Leave room"
        again={isHost && state.players.length > 1 ? "Leave? Someone else becomes host" : "Leave this room?"}
        onConfirm={leave}
      />
      <button onClick={close}>Close</button>
    </div>
  );
}

/** A button that asks for a second tap within a few seconds. */
export function Confirm({ label, again, onConfirm }: { label: string; again: string; onConfirm(): void }) {
  const [asked, setAsked] = useState(false);
  useEffect(() => {
    if (!asked) return;
    const timer = setTimeout(() => setAsked(false), 4000);
    return () => clearTimeout(timer);
  }, [asked]);
  return (
    <button className="quiet" onClick={() => (asked ? onConfirm() : setAsked(true))}>
      {asked ? again : label}
    </button>
  );
}
