import { useState } from "react";
import { playClip, stopClip, unlockSound } from "../lib/player";

// Seconds of silence before each clip. The long one copies a slow turn.
const WAITS = [0, 3, 3, 45, 3];
const CLIP_SECONDS = 10;

const sleep = (seconds: number) => new Promise((done) => setTimeout(done, seconds * 1000));
const reason = (error: unknown) => (error instanceof Error ? `${error.name}: ${error.message}` : String(error));

export function SoundTest() {
  const [running, setRunning] = useState(false);
  const [status, setStatus] = useState("Tap once, then don't touch the screen. It takes about 2 minutes.");
  const [results, setResults] = useState<string[]>([]);

  async function run() {
    setRunning(true);
    setResults([]);
    try {
      await unlockSound();
    } catch (error) {
      setStatus(`Sound didn't turn on. ${reason(error)}`);
      setRunning(false);
      return;
    }
    for (const [i, wait] of WAITS.entries()) {
      setStatus(wait ? `Clip ${i + 1} starts by itself in ${wait} seconds` : "Loading clip 1");
      await sleep(wait);
      let result = "played";
      try {
        const response = await fetch(`/api/sound-test/${i}`);
        if (!response.ok) throw new Error(`Server answered ${response.status}`);
        const { url } = (await response.json()) as { url: string };
        const played = await playClip(url);
        if (played !== "playing") throw new Error(played);
        setStatus(`Playing clip ${i + 1}`);
        await sleep(CLIP_SECONDS);
        stopClip();
      } catch (error) {
        result = `failed. ${reason(error)}`;
      }
      setResults((before) => [...before, `Clip ${i + 1} ${result}`]);
    }
    setStatus("Finished. Did you hear all 5 clips?");
    setRunning(false);
  }

  return (
    <main className="sound-test">
      <h1>Sound test</h1>
      <p role="status">{status}</p>
      <ul>
        {results.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <button onClick={run} disabled={running}>
        Turn on sound
      </button>
    </main>
  );
}
