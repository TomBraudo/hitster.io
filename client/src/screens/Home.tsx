import { type FormEvent, useState } from "react";
import { enter, useSnapshot } from "../lib/game";
import { GAME_NAME } from "../lib/settings";
import { DECADES, decadeColour, decadeName } from "../parts/Spine";

const NAME = "name";

export function Home({ invitedTo }: { invitedTo: string }) {
  const { status, refusal } = useSnapshot();
  const [name, setName] = useState(() => localStorage.getItem(NAME) ?? "");
  const [code, setCode] = useState(invitedTo);
  const busy = status === "connecting";

  function go(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const choice = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value");
    localStorage.setItem(NAME, name);
    enter(choice === "create" ? { type: "create", name } : { type: "join", code, name });
  }

  return (
    <main className="screen home">
      <div className="hero">
        {DECADES.slice(0, 4).map((decade) => (
          <div key={decade} className="slab" style={{ background: decadeColour(decade) }}>
            {decadeName(decade)}
          </div>
        ))}
        <h1 className="slab">{GAME_NAME}</h1>
        {DECADES.slice(4).map((decade) => (
          <div key={decade} className="slab" style={{ background: decadeColour(decade) }}>
            {decadeName(decade)}
          </div>
        ))}
      </div>
      <form className="rail" onSubmit={go}>
        {refusal && (
          <p role="alert" className="refusal">
            {refusal}
          </p>
        )}
        <label>
          Your name
          <input value={name} onChange={(e) => setName(e.target.value)} maxLength={20} required autoComplete="off" dir="auto" />
        </label>
        <label>
          Room code
          <input
            className="code-input"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/[^a-z]/gi, "").toUpperCase().slice(0, 4))}
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
          />
        </label>
        <button value="join" disabled={busy || code.length < 4}>
          Join room
        </button>
        <button value="create" className="quiet" disabled={busy}>
          Create a room
        </button>
      </form>
    </main>
  );
}
