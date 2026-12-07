// One audio element for the whole game. iPhones only let an element play
// without a tap if that same element was first started by a tap.
const audio = new Audio();

// A very short silent WAV, built here so unlocking needs no network request.
function silence(): string {
  const samples = 800;
  const view = new DataView(new ArrayBuffer(44 + samples));
  const text = (at: number, s: string) => [...s].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF");
  view.setUint32(4, 36 + samples, true);
  text(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 8000, true);
  view.setUint32(28, 8000, true);
  view.setUint16(32, 1, true);
  view.setUint16(34, 8, true);
  text(36, "data");
  view.setUint32(40, samples, true);
  for (let i = 0; i < samples; i++) view.setUint8(44 + i, 128);
  return URL.createObjectURL(new Blob([view], { type: "audio/wav" }));
}

function hideTitle() {
  if ("mediaSession" in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({ title: "Mystery song" });
  }
}

/** Call directly from a tap. */
export async function unlockSound() {
  audio.src = silence();
  await audio.play();
}

export type PlayResult = "playing" | "failed" | "needs tap" | "replaced";

export async function playClip(url: string): Promise<PlayResult> {
  audio.src = url;
  hideTitle();
  try {
    await audio.play();
    return "playing";
  } catch (error) {
    const name = error instanceof Error ? error.name : "";
    if (name === "NotAllowedError") return "needs tap";
    // A newer clip, or stopClip(), interrupted this one.
    if (name === "AbortError") return "replaced";
    return "failed";
  }
}

export function stopClip() {
  audio.pause();
}
