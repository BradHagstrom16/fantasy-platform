---
name: CFP Confidence Pool — Design Doctrine
description: Per-game design doctrine for the CFP Confidence Pool at cccfantasy.com. A light bracket-teal room layered on the platform foundation (repo root DESIGN.md). Palette, voice, and the .cfp-* ladder primitives.
extends: ../../DESIGN.md
colors:
  # The room's palette (body.game-cfp).
  cfp-bracket: "#0B4F4A"          # --game-primary: hero terminus, .btn-game, the numerals
  cfp-deep: "#06302E"             # --game-primary-dark: hero origin, the save bar
  cfp-lift: "#12736B"             # --game-primary-light: hover lift
  cfp-teal: "#0E6F68"             # --game-accent: a held side, links, focus, "yours"
  cfp-pale: "#6FC3BA"             # --game-accent-light: focus ring on the save bar
  cfp-rule: "#CBD5CF"             # hairline between rungs
  cfp-subnav-black: "#061A19"     # the .subnav-cfp bar
# The root DESIGN.md's typography block, restated verbatim: `impeccable context
# --target games/cfp/…` loads this file INSTEAD of the root one, so without it the
# room has no type ramp. tests/test_design_room_frontmatter.py keeps it equal to the root.
typography:
  display:
    fontFamily: "'Teko', sans-serif"
    fontSize: "2.4rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.03em"
  headline:
    fontFamily: "'Teko', sans-serif"
    fontSize: "1.9rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.03em"
  title:
    fontFamily: "'Teko', sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.03em"
  body:
    fontFamily: "'Newsreader', Georgia, serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.65
  label:
    fontFamily: "'Teko', sans-serif"
    fontSize: "0.9rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "0.06em"
  eyebrow:
    fontFamily: "'Teko', sans-serif"
    fontSize: "0.85rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "0.14em"
  # The enumerated type ramp. The six roles above name the canonical voices;
  # this map is the full set of steps the platform + game rooms are allowed to
  # use, so anything off it reads as drift. Round increments only: near
  # neighbours (0.66/0.68/0.72/0.74/0.76/0.78rem and friends) resolve to the
  # nearest step rather than earning one of their own.
  scale:
    step-0-60: "0.6rem"
    step-0-65: "0.65rem"
    step-0-70: "0.7rem"
    step-0-75: "0.75rem"
    step-0-80: "0.8rem"
    step-0-95: "0.95rem"
    step-1-05: "1.05rem"
    step-1-10: "1.1rem"
    step-1-15: "1.15rem"
    step-1-20: "1.2rem"
    step-1-25: "1.25rem"
    step-1-30: "1.3rem"
    step-1-35: "1.35rem"
    step-1-40: "1.4rem"
    step-1-60: "1.6rem"
    step-1-70: "1.7rem"
    step-1-80: "1.8rem"
    step-2-00: "2rem"
    step-2-20: "2.2rem"
    step-2-60: "2.6rem"
    step-2-80: "2.8rem"
    step-3-00: "3rem"
    step-3-50: "3.5rem"
    step-4-00: "4rem"
    step-4-50: "4.5rem"
    step-5-00: "5rem"
    step-6-00: "6rem"
    step-7-00: "7rem"
components:
  button-game:                     # .btn-game under body.game-cfp
    backgroundColor: "{colors.cfp-bracket}"
    textColor: "#F3EFE6"
    rounded: "0.5rem"
  side-held:                       # a checked .cfp-side-face
    backgroundColor: "{colors.cfp-teal}"
    textColor: "#F3EFE6"
    rounded: "0.5rem"
  save-bar:                        # .cfp-savebar, bone button on it
    backgroundColor: "{colors.cfp-deep}"
    textColor: "#F3EFE6"
---

# Design System: CFP Confidence Pool

> Read with the root `DESIGN.md`, which owns everything this file does not name.

## 1. The room

A light room on the platform's bone, no token rebase. Members use it standing up,
on a phone, in the hour before a kickoff. Teal is the one identity hue: Survivor
owns crimson, the Docket wine, golf pen blue, the club purple and gold.

## 2. The ladder (`.cfp-ladder`, `.cfp-row`)

The sheet is one ruled list, one row per pick, most points on top. Never cards.

- **A member only ever sees points (ADR-087).** Members ranked the list upside down, because a
  bare "8" reads as eighth place. Every figure on a pick is what it pays, with its unit beside it
  (`.cfp-num-unit`): 16 down to 2 in the quarterfinals. The stored rung (1 to N) stays in the
  select's `value` and a locked row's `data-rung`, and never on the page.
- **The points are the control and the biggest thing on the row** (`.cfp-num-select`,
  2.6rem Teko, "points" in the same box). Arrows sit above and below it. Giving a pick points
  puts it at that rung and slides the others by one; nothing ever falls from the top to the bottom.
- **The ladder says which end is which** (`.cfp-how`, above the list on the sheet and the draft
  alike, because it lives in `_ladder.html`): "Put 16 points on the pick you trust most and 2 on
  the one you trust least." The column heads say "Points" and "Surest pick on top". Until a first
  save it adds that the picks start in kickoff order. With every game locked it is gone.
- **A save reads both ends back**: "Most points: Utah Utes +1.5 (16). Fewest: Over 51.5 (2)." An
  upside-down sheet shows itself there. With either end open it says how many picks are open.
- **A held side is a solid teal fill** (`.cfp-side input:checked + .cfp-side-face`).
  An open pick has two outlined sides and nothing else marks it.
- **A drafted side is ringed on a pale wash, never filled** (`.is-draft`, on `/cfp/draft`, the same
  ladder from `_ladder.html`): the fill means a pick that counts. Each row reads "Early spread" or
  "Early total", and the save bar carries the day the lines change under its count.
- **A kicked-off row** takes a pale teal wash and loses its controls. It keeps its rung. A
  pick that lost or was missed has its points struck, as in the lounge; the unit is never struck.
- **The save bar** (`.cfp-savebar`) sticks to the bottom of the screen and says how many
  picks are made and whether the sheet is saved. The button is "Save Sheet": the sheet
  stays editable, so nothing here says "lock".
- Without JavaScript the selects and radios still work, and the server checks the points.

## 3. Results

The word carries it ("Won", "Lost", "Push", "No Contest", "Missed"), then the points.
Green and red color the word only. Half points show ("4.5"); whole ones stay whole.

- **What a member can still score is "Points left"**, never "still to play", which reads as games.
- **The leaderboard folds open per member** (`.cfp-board`, `.cfp-lb-row`): one `<details>`
  per member on a shared grid, never a `<table>`. A drawer lists that member's picks for the
  round, most points first (`.cfp-line`). Others' picks show only after kickoff; the
  viewer's own line also shows their sealed picks, with the lock time.
- **Everyone's picks fold per game** (`details.cfp-reveal`): the newest game and any game in
  play start open; a final folds to its score line.

- **The preview is read, and drafted on its own page** (`.cfp-preview-list`, on the sheet page
  between rounds 1 and 2): one ruled list, a game a row, with the favorite's spread and the total
  in teal Teko. No points, no outlined side, no fill: those mean a pick. The line above says the
  lines will move and when the final ones post; the line below says when they were read, and the
  one button opens the draft.
- **The notice is the room's one filled block** (`.cfp-notice`, deep teal, bone type): above the
  draft ("These lines change Tuesday, Dec 29") and above a sheet filled in from one ("Your draft is
  not saved yet"). It says what changes, what to do and what happens otherwise. Use it for nothing
  else. A pick whose line moved names the old one under its game (`.cfp-moved`).

## 4. Voice

Plain. This room borrows none of the Docket's court terms. Say pick, points, sheet, lock.
A spread or a total is a line. A "draft" is never a sheet, and only a sheet counts.

- **Never "rank" a pick, and never a bare number on one.** To rank is to put a 1 on the best, the
  opposite of this pool. "Rank" is a place in the standings only (`tests/test_cfp_routes.py`).
- **Say "trust most" and "trust least"**, with both figures, whenever the points are explained.
- **Never say the points double, or that every pick pays more each round.** The multiplier
  doubles, but the top pick pays 16 in the quarterfinals, the semifinals and the final. Give the
  round's figures, or "After the first round, a pick pays up to 16 points".

"x2" is written with a plain x, in the lounge's round label only. No label sits above a heading (ADR-066).

## 5. The lounge

`templates/cfp/lounge/` uses the lounge's own primitives with the `--lounge-cfp-*` accents.
The member's ladder is the shared `.hl-board`, most points first. No `.cfp-*` class, room
variable or hex crosses in (`tests/test_lounge_accent_firewall.py`).

- **The board is the ladder (2026-12-21, `.hl-board--ranked`).** Each tile stands as tall as
  its rung, so the sheet's shape is the board's. What the pick pays (rung × multiplier) sits
  under it, struck through once lost or missed. A face carries only its verdict letter; before
  that a picked tile is a tinted bar, one in play has the live dot, an open pick a dashed outline.
- **Every tile opens its slip** (the Docket's `hl-board.js`): the pick and its state (the lock
  time, In play, the final, No Contest), the game, then the points in the letters' words
  ("Won, 8 points", "Worth 8 points"). An open pick reads "No pick on the total". Slip ids carry
  `cfp` so they never meet the Docket's on the same page.
- **Hit area: the Docket board's informed trade-off** (games/docket/DESIGN.md §3, the slip). The
  ladder is one row or it is not a ladder, so 8 tiles at 375px are about 27px wide: the `::before`
  reaches half of each gap (about 33px wide, past WCAG 2.5.8's 24px, short of the 44px AAA target)
  and 48px tall at the shortest rung. The semifinals' 4 tiles and the final's 2 clear 44px. The
  board is a read-back, never an obligation: the sheet holds every pick, the toolbar's arrow keys
  reach every tile, and adjacent hit areas meet at the gap without overlapping.
- **Once a pick settles, the round's points lead** (`.hl-points`: "16 of 36 points", the record
  over it as a ◇ label over a value), and "to play · points still live" sits under the board
  until the round is decided. Before that the sentence stays. "Your draft is not saved." outranks
  the points until every game has locked: a member who never saved has only missed picks to count.

## 6. Letters

Every letter is a Club Letter (`render_letter`, `game_slug='cfp'`: the teal strip and
button). The headline names the pool and the round, with digits after the colon.

- **One pick, one line**, most points first, the same in every letter:
  `8 points: Texas Longhorns -13 (Boise State Broncos at Texas Longhorns)`, then `· Locked` once
  the game is under way, or its verdict: `· Final 17-30 · Push, 2 points`. A pick never
  taken reads `No pick on the total`. Points always say "points".
- **The receipt** (`services/receipts.py`): "your sheet is saved" (or updated, or in, once
  every game has kicked off). Its facts: the next lock, then both ends of the sheet, "Most points:
  Utah Utes -3, 16 points" and "Fewest points: Over 51.5, 2 points".
- **The record** (`services/record.py`): "First Round: 3-1-3, 24.5 points". The record is
  won-lost, then pushes and No Contests together, since both pay half. Facts: the round
  (record, points, place), the pool (from round 2 on: after one round the pool is the
  round), and "Still in play", the points the later rounds can still pay: the doubling is
  what keeps a trailing member in it. Around the pool: best sheet, pool leader (from
  round 2), best call. The closing line says what the next round pays.
- **The final standings**: the place, the pool's points out of 172, and the podium.
  A tied place names no dollars.
- "You" stands in for the reader's own name wherever the pool is named.
