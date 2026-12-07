# Design proposal

Status: approved. Open `design/preview.html` to see it. The preview is throwaway, not game code.

## The idea: the room changes colour

Friends sit together, often in low light, each holding a phone. At the reveal, every phone does the same thing at the same moment. Seven decade bands fill the screen and close one by one. The last two hold for a beat, then one floods the screen and the year appears. The whole room turns pink for the 80s, or lime for the 2020s.

This is the only big moment. Everything else stays quiet.

- It always takes the same time, so its length never hints at the answer.
- The server picks the closing order and sends it with the reveal, so all phones match.
- Bands shrink rather than flash.
- With reduced motion on, the screen goes straight to the result.

## Principles

1. **Colour belongs to songs.** Buttons, players and tokens are only white and green. If something has a bright colour, it's a decade.
2. **An unknown song is blank.** It's a white spine with no colour until the reveal.
3. **Your timeline is a stack of cassette spines.** Full-width bars, oldest at the top, readable at arm's length.
4. **Colour is never the only clue.** Every spine shows its year, and every band its decade.

## Colour

| Name | Hex | Use |
|---|---|---|
| Felt | `#12453E` | Background, like a card table |
| Rail | `#0C332E` | Bottom control area, input fields |
| Ink | `#0B2B27` | Text on white and on decade colours |
| Blank | `#F5F7F2` | Mystery song, main button, text on felt |
| Chalk | `#A9C7BE` | Secondary text |

| Decade | Name | Hex |
|---|---|---|
| 60s | Tomato | `#FF7350` |
| 70s | Amber | `#F2A922` |
| 80s | Pink | `#FF8CC3` |
| 90s | Aqua | `#4FD0C0` |
| 00s | Ice | `#B9D6F5` |
| 10s | Lilac | `#B79CF2` |
| 20s | Lime | `#CBE54E` |

Ink on every decade colour is at least 5.6:1, and chalk on felt is 6:1.

## Type

- **Anybody**, a typeface that stretches from very narrow to very wide: years, room code and screen headings. The revealed year is narrow, heavy and very tall, so it reads across the room.
- **Open Sans**, at 75-100% width: everything else. The narrow setting fits long song titles, and it includes Hebrew.
- Sizes: 14, 16, 20, 32 and 64px, plus the revealed year, which fills the screen width.

## Layout

Left-aligned, one column, controls within thumb reach. Spines are nearly square (3px corners), and buttons are fully round, so songs and controls never look alike.

```
Turn                   Steal                  Reveal
+------------------+   +------------------+   +------------------+
| Maya, your turn  |   | Maya locked in   |   |##################|
| 1967 Respect     |   | 1967 Respect     |   |##################|
| 1976 Dancing Q.  |   | 1976 Dancing Q.  |   |# 1989 ###########|
| [ Mystery song ] |   | [ Maya's pick  ] |   |# Like a Prayer ##|
| 1996 Wannabe     |   | 1996 Wannabe     |   |# Madonna ########|
| 2003 Crazy in L. |   | 2003 Crazy in L. |   |##################|
|------------------|   |------------------|   |# Maya keeps it ##|
| title   artist   |   | 7 seconds left   |   |##################|
| ( Lock in )      |   | ( Steal )        |   | ( Next song )    |
+------------------+   +------------------+   +------------------+
```

**Placing a song:** drag the blank spine up or down, and the other songs slide apart to make room. It snaps into place on release. Dragging is the only touch control: tapping does nothing. Arrow keys also move it, for keyboard and screen reader users. Nothing counts until "Lock in". Songs already in the timeline can't be moved.

Only the blank spine captures the drag, so swiping elsewhere still scrolls. In the real game, long timelines also scroll when the drag nears an edge.

## Words

Short and literal: "Lock in", "Steal", "Count it", "Different song". A button keeps its name everywhere.

## Considered and dropped

- **Neon on black, vinyl records:** the obvious music-game look, and too close to Hitster.
- **A radio dial for the years:** nice on a wide screen, but ten songs don't fit on a phone.
- **Counting up from the 60s at the reveal:** old songs would stop early and have no suspense.
