import { useMemo, useState } from "react";
import { renderSVG } from "uqr";
import { notify, startGame, useGame } from "../lib/game";
import { count, Header } from "../parts/Header";

const TARGETS = [5, 7, 10];

export function Lobby() {
  const { state, code, isHost, host } = useGame();
  const [target, setTarget] = useState(7);
  const address = `${location.origin}/?room=${code}`;
  const qr = useMemo(() => renderSVG(address, { border: 2, blackColor: "#0b2b27", whiteColor: "#f5f7f2" }), [address]);

  async function share() {
    try {
      if (navigator.share) {
        await navigator.share({ url: address });
      } else {
        await navigator.clipboard.writeText(address);
        notify("Link copied");
      }
    } catch {
      // The share sheet was closed.
    }
  }
  // Browsers only offer these on https.
  const canShare = "share" in navigator || "clipboard" in navigator;

  return (
    <main className="screen">
      <div className="main">
        <Header title="Room code" />
        <div className="invite">
          <p className="code">{code}</p>
          <div className="qr" role="img" aria-label={`QR code for ${address}`} dangerouslySetInnerHTML={{ __html: qr }} />
        </div>
        {canShare ? (
          <button className="quiet share" onClick={share}>
            Share link
          </button>
        ) : (
          <p className="sub address">{address}</p>
        )}
        <h2>{count(state.players.length, "player")}</h2>
        <ul className="joined">
          {state.players.map((player) => (
            <li key={player.id}>
              <bdi>{player.name}</bdi>
              {!player.connected && <small> Disconnected</small>}
            </li>
          ))}
        </ul>
        {!isHost && <Rules />}
      </div>
      <div className="rail">
        {isHost ? (
          <>
            <fieldset className="pick">
              <legend>Cards to win</legend>
              {TARGETS.map((n) => (
                <label key={n}>
                  <input type="radio" name="target" checked={target === n} onChange={() => setTarget(n)} />
                  <span>{n}</span>
                </label>
              ))}
            </fieldset>
            <p className="sub">Music plays from this phone, so turn the volume up.</p>
            <button onClick={() => startGame(target)} disabled={state.players.length < 2}>
              {state.players.length < 2 ? "Waiting for players" : "Start game"}
            </button>
          </>
        ) : (
          <p>
            Waiting for <bdi>{host?.name}</bdi> to start the game
          </p>
        )}
      </div>
    </main>
  );
}

function Rules() {
  return (
    <section className="rules">
      <h2>How to play</h2>
      <p>Listen to the song, then drag it to its place in your timeline, oldest at the top.</p>
      <p>Name the title and artist too, and you earn a token.</p>
      <p>Spend a token to skip a song, or to steal one that someone else put in the wrong place.</p>
    </section>
  );
}
