import { startGame, useGame } from "../lib/game";
import { count, Header } from "../parts/Header";
import { Timeline } from "../parts/Timeline";

export function Winner() {
  const { state, code, isHost, host, myId, player } = useGame();
  const winner = player(state.winner_id);
  const enough = state.players.length >= 2;
  return (
    <main className="screen">
      <div className="main">
        <Header title={winner ? winner.id === myId ? "You win" : <><bdi>{winner.name}</bdi> wins</> : "No winner this time"}>
          {winner ? `${count(winner.timeline.length, "card")} in order` : "The game ended early or in a tie"}
        </Header>
        {winner && <Timeline songs={winner.timeline} />}
      </div>
      <div className="rail">
        <p className="sub">New players can join now with {code}</p>
        {isHost ? (
          <button onClick={() => startGame(state.target!)} disabled={!enough}>
            {enough ? "Play again" : "Waiting for players"}
          </button>
        ) : (
          <p>
            Waiting for <bdi>{host?.name}</bdi> to start another game
          </p>
        )}
      </div>
    </main>
  );
}
