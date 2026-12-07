import type { CSSProperties } from "react";
import type { SongView } from "../lib/messages";

export const DECADES = [1960, 1970, 1980, 1990, 2000, 2010, 2020];
export const decadeOf = (year: number) => Math.floor(year / 10) * 10;
/** "60s", "00s" */
export const decadeName = (decade: number) => `${String(decade % 100).padStart(2, "0")}s`;
export const decadeColour = (decade: number) => `var(--d${String(decade % 100).padStart(2, "0")})`;

export function SongSpine({ song, style }: { song: SongView; style?: CSSProperties }) {
  return (
    <div className="spine" style={{ background: decadeColour(decadeOf(song.year)), ...style }}>
      <b>{song.year}</b>
      <span>
        <strong dir="auto">{song.title}</strong>
        <small dir="auto">{song.artist}</small>
      </span>
    </div>
  );
}

export function BlankSpine({ label, style }: { label: string; style?: CSSProperties }) {
  return (
    <div className="spine blank" style={style}>
      <span dir="auto">{label}</span>
    </div>
  );
}
