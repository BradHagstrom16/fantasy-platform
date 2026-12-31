---
name: The Docket — Design Doctrine
description: Per-game design doctrine for The Docket (NFL+CFB weekly pick'em) at cccfantasy.com. A light court-paper room layered on the platform foundation (repo root DESIGN.md). Substrate, palette, courtroom register, and the .docket-* sheet primitives.
extends: ../../DESIGN.md
colors:
  # The Docket game palette (body.game-docket). Full ramp + usage in §Palette below.
  docket-oxblood: "#6E1F2E"       # --game-primary: room identity, hero terminus, .btn-game
  docket-chambers: "#421219"      # --game-primary-dark: hero gradient origin
  docket-worn-spine: "#8A3B4A"    # --game-primary-light: hover lift for oxblood fills
  docket-garnet: "#A63446"        # --game-accent: the docket stamp, subnav accent, slot badges
  docket-faded-stamp: "#C4707E"   # --game-accent-light: tints, dark-surface accent text
  docket-rule: "#D8CFC0"          # ruled-line hairline for ledger rules (bone family)
  docket-subnav-black: "#180C10"  # warm oxblood-cast near-black; the .subnav-docket bar
# The root DESIGN.md's typography block, restated verbatim: `impeccable context
# --target games/docket/…` loads this file INSTEAD of the root one, so without it the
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
  # The room's own voices (§6.6), as the .docket-* rules in style.css ship them.
  case-caption:                    # .docket-case-caption, uppercase; 1.2rem under 576px
    fontFamily: "'Teko', sans-serif"
    fontSize: "1.3rem"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "0.02em"
  frozen-number:                   # .docket-side-num, the side's spread or total
    fontFamily: "'Teko', sans-serif"
    fontSize: "1.05rem"
    fontWeight: 600
    letterSpacing: "0.02em"
  caption:                         # .docket-caption, kickoff metadata under a case caption
    fontFamily: "'Newsreader', Georgia, serif"
    fontSize: "0.8rem"
components:
  button-game:                     # .btn-game under body.game-docket
    backgroundColor: "{colors.docket-oxblood}"
    textColor: "#F3EFE6"
    rounded: "0.5rem"
    padding: "0.5rem 1rem"
  button-game-hover:
    backgroundColor: "{colors.docket-worn-spine}"
    textColor: "#F3EFE6"
    rounded: "0.5rem"
  headliner-chip:                  # .docket-headliner-chip, the x2 mark; Teko 600 0.72rem uppercase
    backgroundColor: "{colors.docket-oxblood}"
    textColor: "#F3EFE6"
    rounded: "0.3rem"
    padding: "0.1rem 0.38rem"
---

# Design System: The Docket

> Per-game design contract for The Docket (slug `docket`), layered on the platform foundation
> in the repo-root `DESIGN.md` per `docs/per-game-design-doc-convention.md`. That file owns
> cross-game doctrine (CCC palette framework, typography, elevation, motion, design laws);
> this file owns The Docket's substrate, palette, register, and named primitives. When working
> any surface under `games/docket/`, read both.
>
> Authored 2026-08-12 (T7, design-first); §8 added 2026-08-13 (T10, from the built surfaces).
> §7 is the build contract for the pick sheet, §8 for the season surfaces (ledger, rules).
> Each is reconciled against what shipped at the end of its slice; later slices extend this
> file rather than re-deriving it.

---

## 1. Product Philosophy

### 1.1 The game is season-long bookkeeping as drama

The Docket is a points-accumulation pick'em: eight picks a week against frozen lines, across
FBS and the NFL, from CFB Week 1 through NFL Week 18. Nothing is ever final in one week and
nothing is ever forgotten either. Points accumulate, one worst week is eventually forgiven,
wins accumulate and are never forgiven, and the tiebreaker error account grows all season and
never forgives anyone. The standings ledger is the product; every weekly surface exists to
feed it honestly.

### 1.2 The weekly ritual is filling out a sheet

Unlike Survivor's single agonized choice, The Docket's weekly act is clerical volume with
judgment inside it: scan ~76 cases, commit eight sides, name one headliner, hold one in
reserve, write down one number. The pick sheet must make volume feel orderly, never like a
spreadsheet chore. Progress is visible at all times: how many of eight, headliner named or
not, backup held or not, number written or not.

### 1.3 Lines are frozen; the sheet is a record

Every line locks at Tuesday import and never moves. A pick snapshots the number it was made
against. The interface therefore treats lines as printed facts, not live market data: no
tickers, no movement arrows, no odds-board flash. The register is a court record, not a
sportsbook.

### 1.4 Decisions lock in waves

The week deadline is Sunday 12:00 PM CT, but individual cases lock earlier, at kickoff. A
Thursday-night pick is committed Thursday while the rest of the sheet stays open. The
interface must always distinguish, per case: open to me, held by me, held and locked, locked
before I acted. Locked is procedural and cold, never punitive; a locked case always states
its reason.

### 1.5 The headliner is nerve, the backup is prudence

The best pick doubles and the designation cannot be moved onto a game that already kicked
off. The backup sits dormant in slot 9 and only enters if a case is thrown out (No Contest,
the mistrial's older sibling). Because it is a genuine backup, it must sit on a case the
member holds no scoring side of: a reserve on the second market of an already-picked case
would die on the same No Contest that took the side it was meant to cover, so the sheet
refuses it (enforced both ways — a scoring side never lands on the reserve's case either,
whether the member files it or the deadline autopick deals it).
Both mechanics reward foresight; the design gives the headliner ceremony-in-miniature and
the backup a deliberately quiet, held-in-reserve character. They are not equal-weight
features.

### 1.6 The tiebreaker number matters forever

One designated game per week asks every player for a combined-score prediction to a tenth.
The error accrues season-long as ranking key 3. It is the most easily forgotten input with
the longest memory, so the sheet treats it as a first-class obligation, not a footnote field.

---

## 2. Design Invariants

- **2.1 Sheet progress is immediate.** From anywhere on the pick sheet, one glance answers:
  picks made of 8, headliner set, backup held, number written, time remaining. The rail
  carries this; on mobile a condensed bar carries the same five facts.
- **2.2 Every unfilled obligation is visible while the docket is open.** Empty slots render
  as empty ruled frames, not collapsed space. An unset headliner, missing backup, and blank
  tiebreaker each show as an unfinished line item, calmly, with escalation only near the
  deadline.
- **2.3 Locks are explicit and reasoned.** A case past kickoff shows its state in words
  ("Locked at kickoff"); a market with no frozen line says so ("No line posted"). Never a
  bare disabled control, never a raw opacity collapse.
- **2.4 The pick snapshot is the displayed truth.** A held side always displays the exact
  frozen number (and its slot) the pick was made against. The sheet never displays a
  different number next to a held pick than the one that will grade it.
- **2.5 One side per market, structurally.** Selecting the opposite side of a held market
  moves the pick (same slot, same case, other side); it never creates a second pick or asks
  the player to resolve a conflict the interface created.
- **2.6 The register seasons, comprehension leads.** Courtroom vocabulary carries flavor
  (docket, case, verdict, mistrial, headliner, held in reserve), but every mechanic is also
  stated plainly where a first-time player needs it. Casual is the default; depth is
  available when sought (platform resolution principle).

---

## 3. The Room and the Lounge

The Docket's room lives under `/docket/`, scoped by `body.game-docket`. The platform lounge
(`/`) stays the club's dark purple-and-gold surface; The Docket enters the lounge only
through content and copy, never through this room's palette or substrate. Substrate contrast
at the threshold is by design.

That entry is the **headliner panel set** (multi-featured lounge, ADR-049): The Docket
co-headlines `/` beside CFB Survivor through `games/docket/templates/docket/lounge/` — a
conversion card plus per-state panels (`_conv_card`, `_panel_{pre,live,post}`) rendered by
the composite shell, with `games/docket/services/lounge.py` supplying the state (pure week
math, never the DB) and the panel context. The panels speak the clerk's voice and wear the
game's accent AS SIGNATURE only, through the platform's `--lounge-docket-*` tokens and the
`.hl-panel--docket` / `.join--docket` mapping (root `DESIGN.md` §5) — an oxblood wash, a
garnet action fill, bone text. Still true and still enforced: **no `.docket-*` class reaches
the lounge** — those selectors are global rather than scoped under `body.game-docket`, so
borrowing one there would half-apply and paint `--text-primary` ink on the purple substrate —
and no room variable (`--game-primary`/`--game-accent`/`--docket-rule`) crosses in; the
lounge accent firewall (`tests/test_lounge_accent_firewall.py`) locks both. The `.second-bill`
strip that carried this entry in the interim is dormant (empty under the dual-featured
registry) and the `lounge_cadence` line stays on the registry entry for the strip's possible
future tenants.

**The board and the record (bolder + colorize pass, 2026-09-12).** Brad's ask: the card
"could use more juice" once results come in. The live panel's nine slot chips were a fill
meter (held = garnet tint) and the closed and adjourned beats collapsed to one sentence, while
the CFB panel beside it stacked the 2.7rem verdict word and the live-green pips: the Docket
panel had opted out of the lounge's own strongest moves. Now the panel carries **the board**
(`.hl-board` of nine `.hl-tile`s): the viewer's own slots as verdict tiles. Open = hairline
and digit; held = the accent as a tinted chip (root §1.6); a case that has kicked off wears
the platform live dot (`.is-live`); a final case lights its tile and prints its letter (W /
L / M, `NC` dashed), color **only** through the lounge's `--live-green` / `--live-red` /
`--bone-dim` (never `--success`/`--danger`, never a room hex), the letter in `--purple-950`
because bone on live-red is 3.6:1 and fails (4.6:1 and ~10:1 verified). The reserve's tile
never lights W / L / M (it scores only on a substitution, §7.3): its final case stays a held
`R` with the score on its slip, and only a thrown-out case reads `NC`. The x2 slot carries a
2px accent ring and a garnet `x2` tag on its top edge, the one ceremonial mark reaching the
lounge as a tinted chip. Once any scoring side is final, **the record** (`.hl-record`, wins
green and losses red, e.g. `3-1`) takes the sentence's place at the summons' 2.7rem/700
register, the one size the lounge lets live-red color text at, with "N to play" in the meta
line. The board is a `role="group"` named by the whole sentence ("1 win, 1 loss; 2 to play;
1 in play; x2 on side 3; reserve held"); the letter is the state, color is the second
channel. Closed and adjourned keep painting the board and the record (`_context_live`
attaches `progress` to both open and closed; `_week_result` carries `marks`). Data comes from
`sheets.viewer_marks` — the viewer's ≤9 picks joined to their own games, one query, results by
the engine's rule through the All Sheets final gate — so the card can never disagree with the
sheet, and the record string is `sheets.record_label`, the same words the room prints. Still no
`.docket-*` class, no `--game-*` variable, and the `.hl-cta` untouched. Locked by
`tests/test_docket_lounge.py`.

**Kickoff order (Brad, 2026-12-30).** The tiles run in the order the cases kick off, as All
Sheets already does (§7.13), so verdicts light left to right through the week. Two sides of one
case stay together, open slots follow the held sides, and the reserve is always last. The digit
is the side's place in that order and is spoken as "Side 3", never "Slot 3": the room's rail and
badges keep the slot a pick was filed in. The sort is `lounge.py::_board_marks`;
`viewer_marks` itself stays in slot order, because the sheet receipt reads it too.

**The slip (Brad, 2026-10-30).** Brad's ask: a hover or a click on a tile that holds a pick
should show the pick. A held tile is now a `<button>` that opens its **slip** (`.hl-slip`)
under the board, notched to the tile and laid over the lines below rather than pushing them.
Two lines, and no more (Brad chose "fewer details"): the pick in Teko with its state beside it
(the CT kickoff, the live dot and "In play", "Final 17-24" away-home in the room's order, or
"No Contest"), then the case caption in Newsreader. No slot number, sport, x2, reserve or
autopick line: the tile already says those, and the rest is the room's. A mouse previews the
slip on hover; a click or tap pins it, the same tile closes it, another tile moves it; Esc and
a press outside close it; the held tiles are one tab stop with the arrows, Home and End moving
along them (`static/js/hl-board.js`, loaded only when a tile is held). The server sends a held
tile `inert` and the script lifts it, so a board whose script never ran offers no button that
does nothing. An open slot stays an inert span. Only the viewer's own sides ever reach the
board, which the owner always sees (§7.13), so nothing sealed leaks. The data rides
`viewer_marks`' one query (`SlotMark.pick`, `caption`, `kickoff`, `final_score`). This
withdraws the earlier "never a control" line; the room still owns every case list and every
side control. Hit area: a phone tile is about 25x30px, so a `::before` reaches 44px tall and
half of each gap (about 31px wide, past WCAG 2.5.8's 24px), an informed trade-off for nine
tiles on one row. Locked by `tests/test_docket_lounge.py`.

**The standings board (bolder pass 2026-09-12).** Brad's ask: the panel should carry the
field, like the survivor section. The earlier doctrine kept "standings gravity on the ledger
page" and barred `season_ledger()` from a lounge builder; that is withdrawn. Below the
viewer's own line the panel now prints a standings board (`lounge/_standings.html`, the
survivor `.rolls` shape reused): top-3 plus a you-row when the viewer ranks below the cut,
with a "Full standings ›" link always one tap to the room. The builder
(`lounge.py::_leaderboard`) decides the board and the panel only prints it: the **weekly**
board (`sheets.all_sheets`, ranked exactly as All Sheets ranks the week: points so far, then
wins, `MemberSheet.live_key`, §7.13; Brad 2026-12-09, it was the record, never a point)
once the week is in play and **>=3 members have a final**, and the **season ledger**
(`season_pass.season_ledger`) otherwise (under the threshold, between weeks/adjourned, and
post-season, per Brad's Q1). None when neither can be ranked yet (early Week 1). Both reads
are pure; the module contract still bars the *writer* services. Firewall-clean: only
`.hl-*`/`.roll-*` classes, no `.docket-*`, no room var or hex; "yours" wears the panel
`--hl-accent` (garnet, §6.5), not the survivor gold, so each headliner stays cohesive.
**Both boards lead with the `.roll-pts` figure they rank by:** the season's points ("pts"),
or the week's points so far ("pts so far"; the board only runs on an ungraded week, so every
weekly figure is provisional). The weekly tagline carries the compact two-tone `.roll-record`
(the lounge `--live-green`, upright Teko 0.95rem inside the italic line; the loss in the
lounge's small-text red `#FF8089`, the `.ledger-line .lk--red` value, since `--live-red` is
~4:1 on the row and colors text only at the 2.7rem record above) and
what is left to play. Before the change the board ranked on the record while All Sheets
ranked on points, so an x2 win could put a different member on top of each. On a phone, and
in a three-headliner column, the figure takes the line under the name (the Pay Sheet's rule):
beside a 36px rank it left a name ~110px. It shows to a member only; a non-member sees the
sell, never a you-less board. Locked by `tests/test_docket_lounge.py`.

Two 2026-08-18 design-review amendments (ADR-051). The pre panel opens with the club's
decree seal band — "By Decree of the Commish No 003 · The Docket '26" — the platform
`decree`/`decree-seal` primitives with per-era numbering (WC No 001, CFB No 002). Band
only: the summons below stays the clerk's voice, and the CTA is the garnet `.hl-cta`. Every
Docket action button is that solid garnet fill in every state — the enter and the oath alike
(ADR-052, 2026-08-19, retiring the earlier `.hl-cta--outline` enter treatment); no `.cta-seal`
ever reaches the panel, and gold no longer fills any lounge button (CFB's two seals were
retired the same day, so gold is now purely lounge chrome). And the panel header bills the
registry `lounge_label` ("The Docket · Pick 'Em") so a cold viewer can parse the game;
the conversion card carries a matching genre line, and the oath CTA a join echo
("Join the Docket. One sheet a week, all season.").

The room is a **light court-paper room**: Pressroom Bone body, white paper cards, ink text,
oxblood-and-garnet accents. It deliberately runs opposite Survivor's midnight room; the two
games run concurrently and their rooms must never feel like reskins of each other. CFB
remains the platform's single sanctioned dark-room carve-out; The Docket does not add a
second one.

The room owns participation and inspection: the pick sheet (this slice), then standings,
rules, and admin (T9/T10). The lounge orients and summarizes. When placing any new Docket
surface, ask "lounge or room?" first (platform §1.6).

The walk in from the lounge is The Door (root §4.5, ADR-077 as amended by ADR-079). Two doors
part from a seam down the middle of the Docket panel and the court paper is behind them, shown
through a clip window, never an opacity blend, so the dark lounge and the bone room never mix.
Nothing in the room moves: the oxblood `.page-hero` band and its H1 ("The Week N Docket", or
"Join The Docket" on the redirect for a non-member) are already in their place.

---

## 4. Product State Model

### 4.1 Weekly states

- **Awaiting docket** — the week exists but games have not been imported (or the season has
  not begun). The room states when the docket posts (Tuesday) rather than showing an empty
  table.
- **Docket posted (pre-season preview, 2026-08-19 ruling)** — a future week is imported but
  court has not convened. The room shows the frozen board read-only: full-contrast resting
  pills as static spans (never the Cold-Docket dim — nothing is locked, it has not opened),
  with the hero and rail stating once when picks open. Display only: mutations still resolve
  through `current_week()`, which stays None until the start boundary. Locked by
  `tests/test_docket_preseason_preview.py`.
- **Docket open** — lines frozen, picks editable, cases lock individually at kickoff. A
  member's side is sealed from the rest of the roster until its case locks; All Sheets (7.13)
  opens it at kickoff and everything at the deadline (Brad, 2026-09-04).
- **Docket closed** — Sunday 12:00:00 PM CT reached. The whole sheet is read-only. The
  submission boundary is strict: 11:59:59 is on time, 12:00:00 is late.
- **Verdicts** — scores land, cases resolve to verdicts (win), mistrials (push), losses; the
  week grades (T8+).
- **Adjourned** — the week is graded into the season ledger (T10 renders this).

### 4.2 Case states (per game, within an open docket)

open → held (player has a side) → locked (kickoff reached; held picks freeze, open markets
close) → final (score in) → No Contest (admin-ruled; the case is thrown out and the backup
may substitute). A case with no frozen line for a market shows that market as unavailable
without drama.

### 4.3 Sheet states (per player)

blank → in progress (n of 8) → complete (8 held) → complete-plus (8 + headliner + backup +
number). "Complete" without a headliner, backup, or number is legal at the deadline
(autopick and defaults cover the gaps) but the sheet says plainly what is still unfinished.
The interface never implies an unsubmitted sheet is void; it states what defaults will apply.

---

## 5. Decision Priorities

When two treatments conflict, resolve in this order:

1. **Truth of the record** — frozen numbers, lock states, and progress facts are never
   obscured by styling.
2. **Speed of the weekly task** — eight decisions plus three obligations, mobile-first,
   before Sunday noon. Density serves scanning; ceremony never blocks input.
3. **The ledger's gravity** — season surfaces (T10) get the polish budget; weekly surfaces
   feed them and visually defer to them.
4. **Register flavor** — courtroom voice is applied last and removed first when it costs
   comprehension or speed.

---

## 6. Identity System

### 6.1 Visual character

A working court document, produced by the Commissioner's clerk on good paper. Editorial
Tribune bones (Teko mastheads, Newsreader body) on bone paper, with the docket's own
law-library materials: oxblood leather, stamp-ink garnet, ruled lines. Orderly, procedural,
quietly theatrical. The drama is in the record, not in the chrome.

### 6.2 Light-room doctrine

The Docket is a light room in the WC/Golf substrate family: it consumes the platform's
default bone page, white cards, ink text, and purple-tinted shadow scale unchanged. It does
NOT rebase platform tokens (that is CFB's documented dark-room carve-out, not a pattern).
`body.game-docket` sets only the game-slot variables plus docket-scoped component styles.

### 6.3 Palette

Game-slot variables (set on `body.game-docket` in `style.css`; platform components consume
them automatically):

| Slot | Value | Name | Notes |
|---|---|---|---|
| `--game-primary` | `#6E1F2E` | Law-book Oxblood | Room identity: hero gradient terminus, `.btn-game`, held-side commitment |
| `--game-primary-dark` | `#421219` | Chambers | Hero gradient origin |
| `--game-primary-light` | `#8A3B4A` | Worn Spine | Hover lift for oxblood fills |
| `--game-accent` | `#A63446` | Stamp Garnet | The docket stamp: active/selected accents, subnav accent, slot badges |
| `--game-accent-light` | `#C4707E` | Faded Stamp | Tints, dark-surface accent text |

Docket-scoped additions (defined inside the `/* === THE DOCKET === */` section):

- `--docket-rule: #D8CFC0` — the ruled-line color, a bone-family hairline for ledger rules
  and slot frames (warmer than the platform `--border`, used only inside docket primitives).
- Tint recipe: garnet at 8-12% (`rgba(166, 52, 70, 0.08–0.12)`) is the held/selected tint on
  paper; there is no oxblood tint (oxblood appears as fills and text, never as a wash).

**Accent rank:** oxblood (structure and identity) → garnet (action, selection, the stamp) →
ink (platform text) → gold (platform-ceremonial only, effectively absent from weekly
surfaces). The oxblood family is The Docket's third color under the platform Two-Color Rule
and appears only under `body.game-docket`.

**Distinctness constraint:** oxblood/garnet is the wine family, deliberately darker and
browner than CFB's signal crimson `#C5050C` and the frozen WC red `#BF0A30`. Do not brighten
the docket reds toward either; if a treatment wants a brighter red, it is asking for a
semantic (danger/live) token instead.

### 6.4 Contrast constraints (verified at authoring)

All on the light substrates (bone `#F3EFE6`, card `#FFFFFF`):

- Oxblood `#6E1F2E` text on bone ≈ 9.6:1, on white ≈ 11.1:1 — AA/AAA, unrestricted.
- Garnet `#A63446` text on bone ≈ 5.7:1, on white ≈ 6.6:1 — AA for body sizes; fine for
  accents, labels, and links.
- Bone text on oxblood fill ≈ 9.6:1; on `--game-primary-light` `#8A3B4A` ≈ 6.5:1 — button
  states clear AA at rest and hover.
- Subnav (dark chrome, see 7.8): inactive pills are the shared bone-mute treatment; the
  garnet accent is consumed by the shared `.active` rule the same way WC red and CFB crimson
  are. Verify any NEW dark-surface garnet text against `#180C10` at build time; prefer
  `--game-accent-light` for small text on the subnav family.

### 6.5 Oxblood is identity, not outcome

Wins, losses, and mistrials carry the platform semantic layer (success green, danger red,
neutral) plus structure; oxblood and garnet mark identity, selection, and ceremony. A
verdict surface colored by outcome must not lean on garnet for "loss" — garnet means "yours"
and "chosen," never "wrong." (Mirror of CFB's crimson-is-identity rule.)

### 6.6 Typography

Platform faces only (Teko display, Newsreader body — the Newsroom Rule). Docket-specific
applications:

- **Case caption:** Teko 600 uppercase, the matchup rendered as a caption line,
  away-at-home: "WISCONSIN AT NOTRE DAME". The register may present it caption-style
  ("Wisconsin v. Notre Dame") only in editorial copy, never as the functional matchup line
  on the sheet (comprehension leads; "v." reverses home convention ambiguously).
- **Frozen numbers:** Teko 500 at label scale with explicit signs for spreads (`-3.5`,
  `+3.5`) and bare tenths for totals (`48.5`). Numbers are typographic chips, quiet, never
  odds-board styled.
- **The number field (tiebreaker):** Newsreader for the prompt, Teko for the entered value
  display.
- **Sanctioned caption classes** (≥0.75rem floor per platform §3): `.docket-caption` for
  kickoff time + network-free metadata under a case caption, and `.docket-book` for the
  bookmaker provenance line ("line: DraftKings"). Both report; the case caption leads.

### 6.7 The Docket voice (H1s and copy)

- H1s use the Tribune voice as editorial section names: "The Week 1 Docket", "The Season
  Ledger" (T10). Dynamic-noun dispensation applies (platform §3).
- Copy voice is the clerk's: procedural, dry, factual, with the Commissioner's wry authority
  in headings, leads and empty states, never in error messages. Errors name the problem and the
  recovery plainly ("That case locked at kickoff. Your other picks are safe.").
- Register glossary (use consistently): the **docket** (a week's slate + your sheet), a
  **case** (one game), a **side** (one pick), the **headliner** (best pick, worth double),
  **held in reserve** (the backup, slot 9), a **verdict** (win), a **mistrial** (push),
  **thrown out** (No Contest), the **ledger** (season standings), **find a case** (the
  sheet's week-wide search, §7.7), **court adjourns** may
  flavor the deadline but the deadline line always states the literal time.
- On the sheet itself, one word per object where a first-timer taps (clarity pass 2026-09-01, §7.6a):
  the mark and control are **x2** (every first appearance says "it scores double"; "headliner" stays
  on the ledger, the rules page, and the rail's slot tag), the ninth pick is **Reserve** (spelled
  out, never a bare "R", never "backup" player-facing), the tiebreaker is **the number** with
  "Save number" as its verb, and the destructive slot action is **Remove**.
- No em dashes or double hyphens in UI copy (platform Copy Discipline).

### 6.8 `.docket-eyebrow`

The room's eyebrow primitive, following the platform one-default-plus-variants shape: Teko
500, 0.85rem, 0.14em letter-spacing, uppercase, `--game-accent` (garnet) default on light
surfaces. One tonal variant: `.docket-eyebrow-ink` (`--text-secondary`) for informational
sections where garnet would overreach. No glyphs on game-body eyebrows (platform reservation
of `◈`/`◇` for lounge ceremony).

**Never above a heading (ADR-066, Brad 2026-09-24).** No hero carries an eyebrow: the H1
speaks and the lead carries any fact ("The Week 4 Docket", a week in an admin H1 such as
"Correct a Week 3 Line"). No empty card, verdict banner or panel puts one over its heading
either; "The Commissioner's Court", "Standing orders" and "Argued from the record" were retired
with it. The eyebrow survives as a label that heads something that is not a heading: "The
number" over the case, "Your sheet" over the tally, the "Filed" stamp, "How the sheet works"
over its steps, "The case" and "On file" on the clerk's desk, "How the court works" over the
ruleset. The platform rule is root `DESIGN.md` The Eyebrow Rule; it is restated here because
impeccable's `--target games/docket` loads this file instead of the root one. Locked by
`tests/test_eyebrow_above_heading.py`.

### 6.9 Material rules

- Ruled lines, not boxes: the sheet's internal structure prefers `--docket-rule` hairline
  rules (ledger lines) over nested card borders. Cards remain the platform white card; the
  paper texture is achieved by rules and rhythm, never by a background image or grain.
- The stamp: selection/commitment treatments may use a garnet border plus garnet tint (the
  "stamped" look). Stamps are rectangular with the platform radius, never rotated novelty
  rubber-stamp skeuomorphism.
- Elevation is the platform scale untouched (purple-tinted). Declare elevation once per
  surface (border or shadow, not both fighting).
- 44px touch floor on side controls, day tabs, and the tiebreaker controls (the platform
  floor). Rail slot actions (make/clear headliner, withdraw) are secondary targets and hold
  at least 34px height with 44px width and clear spacing, per the WCAG 2.5.8 minimum rather
  than the 44px AAA target; they never carry a primary obligation.

### 6.10 Prohibited visual directions

- Sportsbook chrome: live-odds boards, movement arrows, flashing numbers, parlay-slip
  styling. The frozen-line register is the anti-sportsbook. **Movement belongs to the
  ledger, never to a line** (amended 2026-09-24, §8.12): a rank's rise or fall since the last
  graded week is a printed change to the record and is welcome on the ledger; a line's
  movement is market chrome and stays banned.
- Legal skeuomorphism: gavel icons, scales-of-justice watermarks, rotated rubber stamps,
  "CONFIDENTIAL" tape. The register is a working document, not a courtroom costume.
- A second dark room. Dark surfaces in this room are limited to the shared subnav chrome and
  **`.docket-verdict-banner`** (§8.4), the one ceremonial primitive this reservation was held
  for. It renders only when every week of the season is graded, so the room is court paper for
  all nineteen weeks and the dark surface arrives once. A banner on every visit would have been
  the second dark room this rule bans, whatever it was named.
- Emoji as icons (platform ban); emoji appear only where the platform already sanctions them
  (registry tile, navbar switcher label, and the `.subnav-game-label` — the established
  cross-game sub-nav pattern: 🏈 CFB, ⛳ Golf, ⚖️ Docket).
- Red-family escalation: no brightening docket reds toward crimson/signal red (6.3).

### 6.11 Named rules

- **The Frozen-Number Rule.** A displayed line next to a held pick is the pick's own
  snapshot, always. (2.4 restated as the component contract.)
- **The Stamped-Side Rule.** Commitment reads as a stamp: garnet border + tint + weight
  step. A tint alone is never a held state.
- **The Cold-Docket Rule.** Locked and lineless states are procedural: reduced contrast,
  stated reason, no interaction. Never punitive, never silent.
- **The Clerk's-Ledger Rule.** Progress facts (n of 8, headliner, reserve, number, time)
  travel together as one unit wherever they appear.

---

## 7. Component Doctrine (build contract, T7 scope)

Components answer: What is still owed? What did I commit and against what number? What is
locked and why? One center of gravity per page (platform law). The pick sheet's center of
gravity is the docket itself (the case list); the rail is its running margin.

### 7.1 The sheet rail — `.docket-rail`, `.docket-slot`

The player's sheet as a clerk's margin column: slots 1–8 as ruled frames (empty = blank
ruled line with its slot number; filled = case caption + side + frozen number), slot 9
(`.docket-slot-backup`) visually recessed and labeled "held in reserve", the headliner
marker on its slot, the tiebreaker line, and the deadline. Desktop: sticky aside beside the
slate. Mobile (<lg): the rail collapses to a fixed bottom bar (`.docket-rail-bar`) carrying
the Clerk's-Ledger facts, expanding to a drawer on tap. Removing a pick leaves its slot
frame empty in place (gaps are real; the next add fills the lowest open frame).

### 7.2 The case row — `.docket-case-row`

One game as one case: sport tag (CFB/NFL), case caption (away at home), `.docket-caption`
kickoff line (CT), then two market groups (spread, total) of two `.docket-side` controls
each. Rows separate by `--docket-rule` hairlines under day heads; the slate is a document,
not a card grid. A case with a held side carries a quiet held indicator at row level so the
scanning eye finds its own commitments without reading every pill — shipped
2026-08-19 as `.docket-held-tag` ("Held · Slot 3", "Held · Slot 3 & Reserve"; "Filed"
until the 2026-09-04 clarity pass, see 7.6a): the Stamped-Side grammar at meta-tag scale
(garnet border + 8% tint + weight step), riding `.docket-case-meta`.

### 7.3 The side control — `.docket-side`

The decision primitive, escalating with commitment (pick-surface doctrine shared with CFB):

- **Resting**: quiet bordered pill, team/side + signed number.
- **Hover/focus**: half-step lift, garnet border hint, visible focus ring. **The room's
  focus ring is garnet** (`outline: 2px solid --game-accent`, offset 2) on docket
  interactive controls: the platform gold ring reads sub-3:1 on bone and this room runs
  its own ring the way CFB's admin desk runs crimson. **The room's inputs take the same
  identity** (`body.game-docket .form-control:focus`: garnet border + a 22% garnet glow,
  the mirror of CFB's crimson re-derive): the platform's gold input focus measured ~2.8:1
  on the white field and ~2.4:1 on bone, and once the find field sat 8px from a
  garnet-ringed Find button, two ring colours inside one control was the inconsistency
  (ruled 2026-09-03; the earlier carve-out that left the tiebreaker input gold is
  withdrawn). Locked by `tests/test_docket_sheet_find.py`.
- **Held** (`.is-picked`): the stamp — garnet border, garnet 8-12% tint, weight step, slot
  number badge. Never tint alone.
- **Opposite-of-held**: available but visibly secondary (selecting it moves the pick, 2.5).
- **Locked** (`.is-locked`): Cold-Docket treatment with the stated reason; a held-and-locked
  side keeps its stamp under reduced contrast.
- **Final (the verdict, `.docket-verdict`, My Sheet bolder pass 2026-09-12)**: once a held
  side's case is final it wears the verdict, the state 4.2 named and this list never carried.
  Brad, looking at his own sheet: "I have no idea how each pick did." The 2026-09-12 verdict
  work had reached All Sheets, the ledger, and the lounge (§7.13, §8.3, §3) but not the one
  surface a member sits on. The stamp reuses the §7.13 grammar so no two docket surfaces
  disagree: **Win** a solid `--success` fill, **Loss** a solid `--danger` fill, both bone
  text; **Mistrial** hollow-ruled; **No Contest** hollow dashed; the word always inside, and
  **garnet never marks an outcome** (§6.5) — it keeps meaning "yours" on the pill under the
  verdict. On the held pill the stamp takes its own full-width row under the marks (the loudest
  thing on a decided pill, on top of the garnet stamp); the case head prints the final score
  (`.docket-final-score`, "Final 17-31", the anti-sportsbook printed record) for **every**
  decided case, held or not, so the slate reflects the day's decisions. The reserve never
  carries a verdict (it scores only on a substitution): its case shows the score, never a
  win or loss. The verdict lands the moment its case is final, before the week grades, because
  a member always sees their own sides; the running record builds the same way, side by side with
  the verdicts as each scoring side finals. **The filed card carries the week's points beside
  the record (Brad, 2026-12-09):** the `.docket-sheet-points` figure All Sheets prints on the
  same member's row, "pts so far" from their final sides until the week grades, then the
  grade's official figure, plain "pts" (`routes._viewer_week_points`). Only the ledger's
  season points still wait for the week grade (§8.3). Data is `sheets.viewer_sheet`, the
  viewer's own picks joined to their games through the same engine gate All Sheets uses.
- **No line** (`.is-no-line`): the market group renders once, disabled, "No line posted."

The rail carries the same verdict on each decided slot (`.docket-verdict--compact`, in the
slot-actions column a decided slot no longer needs), and the **running record** leads both the
rail head and the filed / closed standing card (§7.6a): the shared `_record.html` figure and
mark strip once a scoring side is final, so the sheet answers "how am I doing" in the same
words the ledger and All Sheets do (`sheets.viewer_sheet` returns the viewer's `MemberSheet`).
The hero and the rail deadline line drop "Verdicts to follow" for "Verdicts are landing" once
a tally exists; the `next_step` closed ask keeps "Verdicts to follow" because it refers to the
pending week grade, which genuinely still follows. Locked by `tests/test_docket_sheet_flow.py`.

### 7.4 The headliner — `.docket-headliner-chip`, `.docket-headliner-tag`

The best-pick designation as the docket's one ceremonial mark: an **oxblood** "x2" chip on
the held side it decorates, an oxblood-filled slot number and "HEADLINER x2" tag in the
rail. Oxblood, not garnet, by ruling: the garnet slot badge rides the same stamped pill,
and the double earns the ramp's more ceremonial step rather than a second garnet chip that
would blur into it. Setting it is a one-tap action on a held pick; moving it obeys the
lock rules and refusals state why. It is deliberately the loudest recurring mark on the
sheet and must stay the only one.

### 7.5 The reserve — `.docket-slot-backup`

Slot 9 reads dormant: recessed frame, "held in reserve" label, same side anatomy at reduced
presence. It never carries the headliner. Its explainer copy states the substitution rule in
one clerk's sentence.

### 7.6 The number — `.docket-tiebreaker`

The tiebreaker card: designated case named, one decimal-tenths input (`inputmode="decimal"`),
the frozen total shown as reference ("the line says 51.5"), and the lock time
(min(deadline, kickoff)). Blank state says the default rule plainly.

### 7.6a The ask, and the sheet's words (clarity pass 2026-09-01)

An impeccable critique of the live Week 1 sheet at 375px (23/40) found the record exquisite and the
task under-prompted: the sheet stated facts (`0 of 8 · no x2 · R open · no number`) and never named
an action; x2 and the reserve lived behind a bottom strip with no affordance; pick 8 silently armed
every open pill as the reserve; success was never confirmed in words. Six contracts, all locked by
`tests/test_docket_sheet_flow.py`:

- **The ask.** `picks.next_step(state, week, now)` returns one sentence by priority: sides
  ("5 more sides to pick.") → x2 ("All 8 held. Now pick your x2: it scores double.") → number
  ("Now your number: predict the tiebreaker score.", only while a case is designated and unlocked)
  → reserve ("Sheet filed. A reserve is optional: tap one more side to hold one.") → complete
  ("Sheet filed. Change anything until Sunday 12:00 PM CT."), with preview and closed rungs and
  a "Closes in 3h 0m." prefix inside six hours on every rung but the two filed ones
  (`FILED_STAGES`). `sheet_state` embeds it; `_next_step.html` renders it in the bar, the
  drawer, and the desktop rail so the three cannot disagree; every success message appends it.
  `reminders.outstanding()` is a separate, email-locked prose and never routes through it.
- **Held is one pick; filed is the whole sheet (clarity pass 2026-09-04, ruled by Brad).** A
  member wrote "are my picks submitted? I can't tell": the only confirmation was a 3.5 s toast,
  the complete state rendered no card at all, the reserve rung read as an ask ("Optional: tap one
  more side…") to a member who was done, and "Filed" meant both one saved pick ("Filed · Slot 3")
  and the finished sheet ("Sheet filed."). Now every per-pick surface says **held** (the row tag
  "Held · Slot 3", the toast "Held, slot 3." / "Held as your reserve.", the prompt card "Tap x2 on
  any held pick", the rail's reserve frame) and **filed** is reserved for the sheet. The reserve
  rung leads with the confirmation and is never urgent; the bar and the ask take `is-complete` on
  both filed rungs.
- **The sheet says when it is filed — `_sheet_standing.html`, `.docket-filed`.** One standing card
  at the top of the slate (a refresh region, so it repaints after every tap; never a form), by
  stage: blank → "How the sheet works" (now opening "There is no submit button: every tap is saved
  the moment you make it."); 1–7 held → nothing (the rail and the bar carry `n of 8` and the ask;
  the slate's center of gravity is the docket); x2/number open → "All 8 held. Here is what is
  left"; reserve/complete → the **filed stamp**: a check mark and "Sheet filed", "Your Week N sheet
  is in.", the Clerk's-Ledger facts in one Teko line ("8 sides held · x2 on Utah Utes -3.5 ·
  Reserve held · Number 53.7"), and "Nothing to submit: every tap was saved as you made it.
  Change anything until Sunday 12:00 PM CT." plus, without a reserve, "A reserve is optional:
  your next tap on a case you haven't picked holds one."; closed → the same card cold (`.is-closed`, a lock
  mark, "Sheet closed", "Your Week N sheet is on the record.", "The docket closed Sunday 12:00
  PM CT. Verdicts to follow."). Both close on The Wire nudge (`.docket-wire-note`, ADR-074): "Get
  a push notification the hour each side is decided." with "Turn on The Wire" in the room's
  primary over a garnet underline, until the last scoring side is final (the promise is spent;
  `viewer_record.tally.pending == 0`), and omitted by the server for a member already on The
  Wire on any device (`on_the_wire()`, `core/context.py`). The stamp is the Stamped-Side grammar at card scale (garnet
  border + 8% tint + weight step); the closed state is the Cold-Docket treatment with its reason
  in the note. `sheet_state` carries each pick's `label` (`describe_pick`) so the card names the
  x2 from the same snapshot the rail prints. Locked by `tests/test_docket_sheet_flow.py`.
- **The bar is a handle with two rows.** Row 1 speaks in words, never bare letters: `Sheet` (with a
  drawn caret) · `3 of 8` · `x2 set / x2 open` · `Reserve held / Reserve open` · `Number 53.7 / No
  number`. Row 2 is the ask. Complete takes the stamp tint; urgent takes a heavier garnet top rule
  (an inset top shadow, never a side stripe). Every control inside the drawer clears 44px.
- **x2 is set on the pill.** A held, unlocked, non-reserve pill carries a ghost-oxblood `x2` button
  (`.docket-x2-btn`, 44px) that becomes the filled headliner chip once set; the rail's
  "Make this x2" stays as the second path. Locked pills keep the static chip.
- **The reserve is spelled out.** "Reserve" everywhere on the sheet (pill badge, rail frame, bar,
  held tag, chips, notices); never a bare "R", never "backup" player-facing. The rail's slot-9 frame
  is stage-aware ("Reserve. Opens once your 8 sides are filed." → "Reserve open. Your next tap on
  a case you haven't picked is held here; it only plays if a case is thrown out."). Arming stays
  automatic but only on a case the member holds no side of (§1.5): an already-picked case keeps its
  open pills without the `RESERVE` chip, so the backup can never share a No Contest fate with a
  scoring side. It is announced by the post-8 prompt card, the `RESERVE` chip on eligible open pills,
  and "Filed as your reserve." The rules page keeps "Held in reserve" as register.
- **Success is confirmed.** `_sheet_success` builds one message ("Filed, slot 3. 5 more sides to
  file." / "x2 set: Over 51.5." / "Number saved: 53.7.") for both the flash and the JSON toast, which
  is also the page's `role=status` live region. "Withdraw" is "Remove"; "Record" is "Save number".
- **The number states its default and moves up when it is the ask.** "Skip it and the line stands
  in as your number." on the blank state; "Saved: 53.7. Change it until Sunday 12:00 PM CT." once
  saved; the card is promoted above the slots while it is the next step. A prediction above 200.0 is
  refused as a dropped decimal ("That looks high for a combined score. Enter it like 51.5.").
- **First visit.** At 0 picks the slate opens with "How the sheet works" (three steps, "Everything
  saves as you tap", the deadline, and that blanks are filled for you); at 8 it opens with "All 8
  filed. Here is what is left" naming each unmet obligation and how to meet it.

### 7.7 The court calendar — `.docket-day-tabs`, `.docket-day-head`

The slate is navigated one day at a time (the built structure, seed 7861f3cd):
`.docket-day-tab` links (real hrefs, `?day=YYYY-MM-DD`, server-side active state,
so the no-JS spine extends to navigation) carry the day and its case count; the
active tab takes the stamp treatment. Below them, `.docket-day-head` opens the
day: Teko title, case count, a `--docket-rule` rule. Grouping is computed in the
route. The default day is the first still holding a case that has not kicked off:
pre-deadline that is the first still-pickable day; after the docket closes it is the
next day still to play (the sheet is read-only either way), falling back to the last
day once the week is fully played.

Three calendar aids (design review 2026-08-19, for the ~60-case Saturday):

- **Conference chips — `.docket-conf-chips` / `.docket-conf-chip`.** A second
  chip row under the day tabs (`?conf=<slug>`, plain GET links — the filter is
  navigation, never mutation, so it works identically in preview/open/locked/
  closed). Day-scoped: chips list only the active day's conferences with counts,
  so a chip always yields at least one case. Classification is display-only via
  the CFB master list keyed by Odds-API names (identity stays `api_event_id`,
  D22); an FCS visitor classifies by its mapped opponent; **NFL cases are never
  filtered**. Chips render only when the day holds 2+ conferences. Secondary
  targets per §6.9 (36px height, 44px min width), one visual step quieter than
  the day tabs. A filtered day head states the reduction and the way back:
  "Showing N of M cases · All conferences ›" (`.docket-showing`) — no silent
  caps. Day-tab links drop the param; an unknown slug falls back to all.
- **The sticky calendar — `.docket-calendar`.** Day tabs + chips travel as one
  block; at `lg+` it sticks under the club chrome (bone paint, soft downward
  cast) so the long Saturday can be navigated from anywhere in the scroll.
  Below `lg` it scrolls with the page (tabs wrap there, and the fixed bottom
  drawer bar already persists — a second sticky band would sandwich content).
  The find field rides inside the band (ruled 2026-09-03, measured on the
  60-case Saturday at 1440×815: chrome 106px + calendar 208px = 314px pinned,
  38.5% of the viewport, of which the find row is 55px; the two chip rows are
  78px). It stays because it is the broadest aid and the one a member
  mid-scroll has to *see* rather than remember; if the band's height is ever
  the complaint, the lever is the chip rows, not the find row.
- **Session jumps — `.docket-session-jumps`.** On a multi-wave day the day head
  offers anchor links ("Morning 13 · Afternoon 29 · Evening 25") to the session
  heads, which carry ids + `scroll-margin-top` clearing the sticky chrome. Plain
  hrefs; the no-JS spine covers wayfinding too.

A fourth aid (design review 2026-09-02, from a member's ask: "especially when we
have pros in there as well it's gonna be tough looking for a specific game"):

- **The index — `.docket-find`.** A "Find a case" field that leads the calendar
  block: a `role="search"` GET form (`?q=`, plain navigation, never mutation, so
  it works identically in preview/open/locked/closed and without JS). **Week-wide
  by design**: the member knows the team, not the day, so the query ignores the
  day scope and the hidden `day` it carries is only the way back. Every typed word
  must appear on the case: either team name, the sport's search words (`NFL pro
  pros`, `CFB college NCAA`, so "nfl" or "pros" lists the whole pro slate), a
  conference name via the same display-only classifier the chips use, or the CT
  day's name ("sunday"). The query is whitespace-collapsed and capped at 60
  characters. Anatomy: a visible Teko
  label (never placeholder-as-label), the platform `.form-control` (44px floor,
  the room's garnet input focus per §7.3, the 16px mobile anti-zoom), and a
  44px "Find" button in the day-tab family (a resting tab's
  weight and hover, never louder than a tab); label above the field on a phone,
  inline from `sm` up. Phone: top of the slate, the same reach the day tabs have
  (the no-second-sticky-band ruling above stands); `lg+`: sticky with the
  calendar, whose measured height the sheet script writes to `--docket-cal-h` so
  the session heads' scroll margin clears it on every chip-row count. While a
  query is in force the day-scoped aids step aside (no chips, no session jumps,
  no current day tab) and the results render under `.docket-find-head`:
  "Matching cases" plus the no-silent-caps line "Showing N of M cases matching
  “q” · All cases ›", grouped by day under the session-head primitive (the day as
  an h3, with day jumps when matches span more than one day), rows unchanged and
  pickable in place. Zero matches is the one new state and it is stated once, in
  the clerk's register: the title carries the query ("Nothing filed under “q”"),
  the caption keeps the count and the way back ("0 of M cases · All cases ›"),
  one hint line ("Try a team name, a conference, a day, or NFL."), and the field
  keeps the typed text. With JS the result line is announced through the
  `role=status` notice and the caret returns to the field on pointer devices
  only (on touch a programmatic focus would raise the keyboard over the result).
  Locked by `tests/test_docket_sheet_find.py`.
- **The return fields — `_return_fields.html`.** Every mutation form carries the
  view it was submitted from (`day`, `conf`, `q`) as hidden inputs, and
  `_back_to_sheet` redirects with the same keys, so a no-JS pick from a filtered
  or searched view lands back on that view (before 2026-09-02 a conference filter
  was dropped on the way back).

### 7.8 Sub-nav — `.subnav-docket`

Platform `.game-subnav` shape: background `#180C10` (warm oxblood-cast near-black, distinct
from CFB's purple-cast `#0a080f`), `--subnav-accent: #A63446`, `--subnav-accent-rgb:
166,52,70`, plus both scroll-fade tints matching the background. Label: "⚖️ Docket 2026".
Pills, in order: **My Sheet · All Sheets · Ledger · The Brief · Rules**, then Admin for admins
only. The weekly obligation leads because that is what members arrive for Tuesday through
Sunday; the week's other surface sits beside it (All Sheets, 7.13, added 2026-09-04); the
ledger is what they come back to, and the Brief (8.13, added 2026-09-24) sits beside the ledger
as its analyst layer, before the rules.

### 7.9 Join page

Platform join shape (page-hero + how-it-works + form + `.btn-game`) on the ruled
`.docket-ruleset` dl. **Four beats, plain voice, by ruling (2026-08-19):** Pick 8, Double
Your Best, Break the Tie, That's the Game — then the Sunday lock line and the $60 entry
line via `DOCKET_ENTRY_FEE`. The enrollment page has one job: understanding sufficient to
confidently click Join. Every contingency (the reserve, No Contest, tenths precision,
frozen-Tuesday mechanics) lives on the rules page, which this page links instead of
restating — the simplification is locked by `tests/test_docket_join.py` (fine-print
vocabulary must stay off the page).

### 7.10 Empty states

- **Pre-season / no week:** "Court convenes September 1. The Week 1 docket posts Tuesday
  morning." (Date derived from week math, never hardcoded prose drift.)
- **Week without games:** "This week's docket has not been posted yet. Lines freeze Tuesday
  morning."
Both are calm full-width statements in the room's voice, not error styling.

### 7.11 JS hooks

Behavior hooks are `data-docket-*` attributes (`data-docket-action`, `-game`, `-market`,
`-side`, `-slot`); state classes (`is-picked`, `is-locked`, `is-best`, `is-backup`,
`is-no-line`) ship alongside styling classes and are never renamed for styling reasons
(platform template-restyling rule). The sheet is fully functional without JS (mini-form
PRG); JS is an enhancement layer that repaints from the server's authoritative sheet state.
The find form (§7.7) is the sheet's one GET form: with JS its submit pushes the URL and
rides the same repaint (`refreshRegions`), keeping the caret in the field and announcing
the result line through the page's `role=status` notice; Back and Forward across a search
repaint the slate for the URL they land on (`popstate`); without JS it is an ordinary
navigation.

### 7.12 Settle the Tab — `.settle-tab` (platform partial `templates/_settle_tab.html`)

The how-to-pay card for an enrolled, unpaid member (gate: `games/docket/services/payment.py`,
ADR-056). A platform primitive on the room's white paper card: gold top rule (money = CCC
gold; not garnet, which is commitment, not debt), its heading "You're in. Now square up." with
no eyebrow above it (ADR-066), `.btn-game` (oxblood) for the Venmo link with the amount and memo pre-filled, and
the copyable Zelle number. Bill layout — the ask left, the rails right, stacking on a phone.
It heads the sheet page **including the pre-season "awaiting the docket" state** (§7.10) — a
new member's first visit is when they are primed to pay — and the ledger. Payment stays
admin-confirmed (the court costs desk, §admin); the card carries no self-mark.

---

### 7.13 All Sheets — `.docket-sheet`, `.docket-sheet-line` (2026-09-04)

Everyone's picks for the week, at `/docket/sheets`, by member. A member asked to see the
master sheet on Thursday; before this the room had no everyone's-picks surface at all. Brad's
ruling: **once a pick locks it releases visibility for everyone.**

- **The reveal rule is the sheet's own lock, reused.** A side shows the moment its case locks
  (`picks.game_locked`, t ≥ kickoff); at the deadline every side shows. Until then a member's
  row states what is sealed **in words and counts, never a side**: "5 sides sealed until
  kickoff · x2 named · reserve held · number in." A member with nothing held reads "Nothing
  held yet." (the progress count is shown by ruling). The number shows at its own lock,
  min(deadline, designated kickoff).
- **Shape.** One stacked composition at every width: each member is a collapsible drawer
  (`<details class="docket-sheet">`, default closed — the 2026-09-08 override of the original
  always-open article; the roster grew and a wall of open sheets buried the reader's own row
  and the person they came to check). **On a wide screen the page is one column (2026-12-09):**
  the week nav, the note, find, sort and the list cap at 46rem, flush left under the hero's
  H1 (`.docket-sheets-page > :not(.docket-empty)`), because at the full container a member's
  record and points sat ~730px from their name at 1280. The summary reuses the ledger drawer's grammar
  (`.docket-sheet-head` as `<summary>`, suppressed marker, the drawn `.docket-entry-caret`
  that rotates on `[open]`, a 44px target, the garnet focus ring) and the ledger's head row:
  avatar, name, "You" tag and the record (the `docket/_record.html` macro since 2026-09-12,
  below; it carries the summary "3 of 8 held" → "2 of 8 locked" → "1-1 · 5 to play"). Inside, the lines are kickoff-ordered with
  the reserve last: Teko kickoff, the side as the sheet prints it with the same marks as
  the case row (x2 chip, Auto tag), the case caption, and the result word.
  Your row takes the garnet tint (garnet means "yours"). No JS: native disclosure is the whole
  mechanism, the room's no-JS spine (§7.11).
- **The reserve is hidden until it comes into use (Brad, 2026-09-12).** The reserve (slot 9)
  is noise ~99% of weeks, so it is left off `/docket/sheets` and the ledger drawers entirely
  (the line, the "Reserve" badge, its mark-strip square, and the "reserve held" sealed
  phrase) until it actually substitutes. "Came into use" is derived at read time in
  `sheets._reserve_in_use`, matching the grading engine's condition exactly (a reserve
  exists, its own game is not thrown out, and a scoring case IS thrown out — the No Contest
  substitution), so the sheet never disagrees with the ledger. When it does substitute it
  shows last, marked "Reserve substituted" (the garnet stamp, `is_substituted`).
  `viewer_marks` (the viewer's own lounge board) keeps all nine slots — that is the owner's
  own status, not the everyone's-sheet noise this hides.
- **The record counts a No Contest once the week grades (Brad, 2026-12-17; before it the
  record left both the No Contest and the reserve out).** A live reserve's result replaces one
  No Contest side and every other one is a push, as the engine scored it, so the record and the
  points agree on All Sheets, My Sheet, the lounge and the record letter
  (`sheets._counted`, one rule for every reader). Until the grade a No Contest adds nothing to
  either. The reserve's lounge tile still shows no verdict. `tests/test_docket_record.py`.
- **Find and sort (Brad, 2026-09-08), the ledger's aids reused (8.9).** A `role="search"` GET
  find field (`.docket-find.docket-sheets-find`, the §7.7 anatomy) filters by display name;
  **your sheet always leads a result set**, matching or not, and the count line never caps
  silently ("Showing 3 of 12 sheets matching "adams", yours first · All sheets ›"), zero
  matches state the query and keep the typed text. Sort is a pair of text links
  (`.docket-sheets-sort`, `?sort=name|record&dir=asc|desc`, derived in the route via
  `SHEETS_SORTS`, never Jinja `sort(attribute=…)`): name (natural ascending) and record (wins,
  then fewer losses, then more sides held; natural descending). The active link states its
  order with the entry caret and `aria-sort`. Find and sort compose (the form carries the
  sort; the links carry the query). Both are plain GETs — navigation, never mutation — so the
  page's one form is the search form; the sheets themselves stay formless. **The default sort
  is points on every week (Brad, 2026-12-09; record on an active week before it):** the links
  read `Points · Record · Name`. With no `?sort` (or an unrecognized one), a graded week
  orders by its official standing (points, wins, off by; §8.11) and an ungraded week by
  points so far, then wins, then fewer losses. The stable sort falls to the all_sheets name
  order, so equal standings read alphabetically. The Points link reads active without the
  "Default order" reset caption (`sort_explicit` gates it). The rank on a row is always the
  standing's (competition rank: on a live week over points, then wins, ties sharing with the
  "tied" label), whatever the order.
- **The points-led row (Brad, 2026-12-09).** A ranked drawer head is the week's leaderboard
  line: rank, avatar, name with its tags (`.docket-sheet-who`), the record figure and strip,
  then **the points** (`.docket-sheet-points`). The points are a Teko 600 figure at 2.1rem
  over a small "PTS" unit ("PTS SO FAR" before the grade), right-aligned in a fixed column so
  the figures stack. They are the largest thing on the line, in ink: garnet means "yours",
  and green and red belong to outcomes. Under 576px the head becomes a two-line grid. The
  name sits on top, the record (1.15rem) and its strip under it, and the points (2.35rem)
  span both lines on the right, so a phone reads each member's week at a glance. An unranked
  head (before any final) keeps the one-line flex row.
- **Result marks are the engine's rule** (`grading.engine.grade_pick_outcome`) behind the
  week grade's final gate (`is_final and not no_contest`); the words are Win / Loss /
  Mistrial / No Contest on the platform semantic layer (6.5), with "Final 17-31" in the
  caption. **Points so far, before the week grades (Brad, 2026-12-09; it was "no points
  before the week grades").** The page is the week's standings, so each row carries
  provisional points from its **revealed final scoring sides only**, scored by the engine's
  own `slot_points` (`MemberSheet.points_so_far`): a win 1, a mistrial ½, the x2 doubling
  either. The x2 is visible on a revealed line, so nothing sealed leaks. A No Contest line
  adds nothing until the grade, because the reserve substitution and the No Contest push
  resolve there. The week grade is the official number and replaces it. The ranked note
  says so: "Points so far count finished cases … The week's official points post when it
  grades." Before any side is final there is no leaderboard: no rank, no points
  (`WeekSheets.any_final`). **The same figure reaches the lounge's weekly board (§3) and My
  Sheet's filed card (§7.3) since 2026-12-09**, so no two surfaces name a different week
  leader. **The ledger's live board keeps the record only (§8.3):** its "this week" column sits
  beside the official season points, and a provisional figure there invites adding the two.
- **A side the clerk filed** keeps the dashed treatment (a dashed rule on the line plus the
  Auto tag); an assigned x2 is the hollow chip.
- **Empty states, each with its reason:** no week ("Court convenes September 1"), no cases
  posted, the pre-season preview ("Court convenes Thursday, September 3"), and the pre-first-lock week
  ("Nothing has locked yet. Sheets open here case by case at kickoff; the first case kicks off
  Thursday 7:15 PM CT."). **The mid-week running lede is retired (Brad, 2026-09-12):** the
  "N of M cases locked · next to open · the number is sealed until …" count read as noise
  against the sheets, and each drawer already carries its own case's lock state; only the two
  edge ledes (every sheet on record; nothing locked yet) remain.
- The rules page states the rule under "Who sees what"; the join page says it in one
  sentence. The scores timer now runs Friday and Saturday mornings as well, so Thursday's and
  Friday's finals are on the page the next morning (rulings Amendments 2026-09-04).
- **The verdict stamp and the record figure (bolder + colorize pass, 2026-09-12).** Brad:
  the records "feel muted, it's what matters." The result word was a color-only Teko word
  beside filled garnet marks (Reserve, x2), so the outcome was outranked by the chips, and
  the record sat in `--text-secondary` as the quietest text in the row. Now
  `.docket-sheet-result` is a **stamp**: Win a solid `--success` fill and Loss a solid
  `--danger` fill with bone text (4.7:1 each), Mistrial hollow-ruled, No Contest hollow dashed,
  rectangular at the platform radius (6.9), the word always inside (6.5); a pending line
  prints nothing there. **The record** is the shared `docket/_record.html` macro on every
  summary row (the All Sheets drawer head, the ledger board cell, the ledger phone card):
  once a scoring side is final, a Teko 1.45rem figure with wins in success and losses in
  danger (large text; both clear 3:1 with room), pushes and the "N to play" tail quiet, the
  whole figure one `role="img"` whose label is the service's own `summary` string; before
  that, the held/locked count in ink at label weight. Under it **the mark strip**
  (`.docket-marks`, `MemberSheet.marks()`): nine 10px squares in the order the lines print,
  finals filled (win / loss / push), a revealed side still playing hollow, a sealed side cold
  (a count, never a side: the reveal rule stands), an open slot dotted, the reserve round and
  last, only when held; `aria-hidden`, the figure carries the words. Garnet never touches an
  outcome, and the ledger phone card's garnet record (a 6.5 slip) is corrected by the same
  macro. Locked by `tests/test_docket_all_sheets.py` and `tests/test_docket_ledger_routes.py`.

Locked by `tests/test_docket_all_sheets.py` (the reveal boundary, the words-only sealed
facts, the engine parity of every mark, the as-of-deadline roster, the query count, the
collapsed-by-default drawers, the you-first find, and the name/record sort) and the
conformance matrix.

## 8. Component Doctrine (season surfaces, T10 scope)

The weekly surfaces answer "what do I still owe?"; the season surfaces answer "where do I
stand, and how did I get here?". §5 gives these the polish budget, and §1.1 is the reason:
the ledger is the product. They inherit §7's world unchanged. One center of gravity: the
ledger's is the ranked table, and the weekly entries are its drawer.

### 8.1 The ledger table — `.docket-ledger-table`, `.docket-ledger-figure`

Extends the platform `.table` (which already carries the Teko head treatment) rather than
re-deriving it the way `.docket-desk-table` did; the overrides are only the `--docket-rule`
ruling and the figures. Three ranking keys, three columns: **Points · Wins · Off by**.
Figures are Teko 500 with `tabular-nums`, right-aligned, so the column reads as an account
rather than a scoreboard.

**The ranking is taught in words, not in head tags (clarify pass 2026-09-09).** The heads
carried a `.docket-ledger-keytag` ("Key 1/2/3") that read as jargon and was the reader's
reported confusion ("how do two level lines differ on Off by?"). The tags are gone; a single
`.docket-ledger-key` line under the standing sentence states the order and answers the
question where the reader is: "Lines rank by points, then wins, then off by. Off by is the
season-long gap between a player's weekly tiebreaker guesses and the real combined scores;
level on points and wins, the smaller off by ranks ahead." The rules page keeps the fuller
"Key 1/2/3" statement; the ledger no longer sends the reader there to parse its own columns.

**The player reaches their season page (§8.10) two ways, by board mode** (§8.3). On the flat
off-season board, the name is a link (`.docket-ledger-namelink` in the cell, oxblood at rest,
garnet on hover/focus, the room's garnet focus ring per §7.3; on the phone cards the whole card
is the `.docket-card-link` anchor, 44px). On the live expandable board, the summary toggles the
drawer, so the member-page link rides a "full season ›" line inside the drawer rather than the
summary name (a link inside a `<summary>` fights the toggle). The avatar stays `aria-hidden`, so
the link's accessible name is the display name.

**Precision is uniform.** Points render to one decimal everywhere (`13.0`, not `13`). A
ruled account column with ragged precision stops scanning as a column, which is the whole
reason the ledger is a ledger.

**Key 3 is divided by ten at render and nowhere else** (D20-eng). The template performs the
only `/ 10` in the system.

**Ties.** Render `SeasonStanding.rank` (competition rank: shares and gaps, `1, 1, 3, 4`) and
mark a shared rank with an inline `.docket-ledger-tied`. Inline, not stacked, or the tied
rows grow taller than their neighbours and break the ruled rhythm. Never `loop.index`: it
renders row position, which disagrees with the ranking engine on every tie.

### 8.2 The current-user row

`.row-current-user` with a **garnet tint only** — the platform Tables rule allows a game to
override the tint colour and nothing else, and §6.5 is why garnet is the right colour here:
this row is *yours*, which is the one thing the accent is permitted to mean. Never a side
stripe, and never garnet on an outcome.

### 8.3 The one leaderboard — `.docket-board` (Brad, 2026-09-09)

The season standing IS the board, and each ranked line expands to that member's **current-week
selections**. The old weekly-entries list of a member's *past* weeks is gone: it duplicated the
member page (§8.10), which is now the sole home of the per-week breakdown (the struck week, the
no-sheet charge, the prize receipt, and each graded week's sheet). Two additions fold the live
board (§8.11) and a drill-down into one surface:

- **The "this week" column.** Each line carries its record in the open week so far (the live
  `Tally` from `all_sheets`, e.g. `3-1 · 4 to play`), **marks only, never a side and never a
  point** (the ledger's own rule, kept when All Sheets, the lounge and My Sheet took points so
  far on 2026-12-09: beside the season Points column a provisional week figure reads as
  addable, §7.13). The season keys (Points · Wins · Off by)
  keep the official ranking; the record is a supplementary column, not a ranking key. Since
  the 2026-09-12 bolder pass the cell is the shared record figure plus mark strip (§7.13,
  `docket/_record.html`) on the desktop board (`.dbc-week`, widened to 9.5rem) and the phone
  card alike, so the ledger reads green and red at a glance without a single point moving.
- **The line opens onto the current week.** Expanding a line shows that member's open-week sheet
  through the same `all_sheets` read and the same `.docket-sheet-line` primitive All Sheets
  prints, under the **same reveal rule** (§7.13): a side shows once its case locks at kickoff,
  else it is stated in words ("4 sides sealed until kickoff"), never shown early — the reader's
  own sealed sides included. A "full season ›" link inside the drawer reaches the member page
  (§8.10) for the past weeks and their graded sheets.

Not a `<table>`: a native `<details>` cannot expand a `<tr>` without JS and the room's no-JS
spine (§7.11) stands, so the board is a header row plus a list of `<details>` rows that share
one CSS grid so the columns line up. The summary carries the drawn `.docket-entry-caret`
(geometry, not a glyph), a 44px target, the garnet focus ring, and the garnet "yours" tint on
the current-user row (§8.2). Sort heads (§8.9) ride the header row; the rank column is never a
sort. **One `all_sheets` read feeds every drawer**, so the board stays flat with the roster.

Off-season, or once the current week grades (no open week), there is nothing to expand: the
board falls back to the flat ranked `.docket-ledger-table` / `.docket-card` compositions (§8.1,
§8.5), each line a plain link to the member page. Locked by
`tests/test_docket_ledger_routes.py` and `tests/test_docket_ledger_history.py`.

### 8.4 The verdict — `.docket-verdict-banner`

**The room's one ceremonial dark surface**, the reservation §6.10 was holding. Chambers to
oxblood through the game slots (the same ramp `.page-hero` uses, so it reads as the room's
terminus rather than a foreign surface), bone text, the champion's name as the heading with no
eyebrow above it (ADR-066; "The record is closed." ends the totals line instead).

It renders **only when every week of the season is graded**, so it appears once, in January.
That gate is the primitive's whole justification: a dark band on a page members visit weekly
would be a second dark room wearing a ceremonial name.

### 8.5 Mobile composition

Below `md` the ledger's three keys plus a name do not fit 375px as table columns, so a phone
gets ruled cards (rank and name on one line, the keys beneath) rather than a sideways scroll
that hides two of the three keys behind a gesture with no affordance. On the live expandable
board (§8.3) the card is the `<details>` summary (`.docket-board-card-summary`: rank, name, the
`Wk N record` line, the keys, and the caret) opening onto the same current-week selections; off
the open week it is the plain `.docket-card` link to the member page. The platform leaderboard
precedent: one source, two compositions.

### 8.6 The rules page — `.docket-ruleset`, `.docket-article`

Articles under a jump index, inheriting the join page's ruled `dl` (promoted from
`.docket-join-rules` now that two surfaces use it). The clerk's voice: state the awkward
cases plainly rather than explaining the easy half.

**Every number is read from the engine, the week math, or config — never a literal.** The
scoring table calls `slot_points`, the perfect week derives from `SCORING_SLOTS`, the season
length from `TOTAL_WEEKS`. A rules page that restates the scoring as prose is a rules page
that will eventually be wrong, and it is the one surface where being wrong is a dispute.

Two rulings are published here because they say so in as many words: **D17-eng** (bookmaker
provenance and the fallback order, via `.docket-book`) and **D23-eng** (overtime, NFL ties).

### 8.7 Empty and partial states

The ledger ships empty: prod docket tables stay empty until the Week-1 import, so the
pre-verdict state is the state members see first. Per §4.1 and §7.10, never an empty table.

- **No graded week** — a calm statement of when the first verdicts land, plus an "Appearing
  this season" roster so the page is about the people rather than about the absence.
- **One graded week** — the standings render and the page says the drop has not started yet.
  That is a rule surfacing, not a placeholder.
- **A member with no sheet filed** — 0 points and the week's default error, said out loud
  ("no sheet filed, charged 18.0"). The late-joiner rule made visible so it does not read as
  a bug.

### 8.8 The purse and the weekly verdicts — `.docket-purse-line`, `.docket-verdict`

Brad's ruling of 2026-09-03 (rulings doc, Amendments; ADR-059): a fixed prize to each
week's top sheet across all nineteen weeks, then what is left of the entries split by
percent into first, second, and third. The room states it in three places and derives it
in one.

- **Every dollar is derived, never typed.** `games/docket/services/purse.py` computes the
  purse from the live roster count, `DOCKET_ENTRY_FEE`, `DOCKET_WEEKLY_PRIZE`, and
  `DOCKET_PODIUM_SPLIT` (default `65,25,10`), with `TOTAL_WEEKS` from the week math. Second
  and third floor to the dollar and first takes the remainder, so the three always sum to
  the pot; the pot floors at zero. Enrollment is open until the Week 1 deadline, which is
  the whole reason a percent rule beat fixed dollars: a typed number is wrong the moment
  the roster moves. Thousands get a separator (`$1,080`), the same as a bank statement.
- **The rules page** (§8.6) carries the rule under "The season": entry, the weekly verdict
  (the three keys applied to one week; a level week splits the prize), and the season pot
  with its arithmetic shown in full, ending on the standing line that a season-long tie on
  all three keys is the Commissioner's call.
- **The ledger** states the purse in one caption line (`.docket-purse-line`) directly under
  the standings — the table on desktop, the cards on a phone, the roster before any week
  grades — linking to the rule. Under the table, **the weekly verdicts** (`.docket-verdicts`)
  list each graded week's top sheet on the week-row primitives (`W1`, avatar + name,
  points, "7 wins, off by 3.5 · $20"); a level week reads "amy and zed … split $20". Inside
  the drawers the week that won carries a `.docket-week-verdict` receipt ("$20" / "split
  $20"): Teko, ink on a bone tint, **never garnet** (§6.5 — garnet means yours, not won).
  The January verdict banner (§8.4) gains one sentence, the first prize; nothing else
  about it moves.
- **Never the lounge.** The purse is room content, like the fee and Settle the Tab.
- **The weekly winner is the engine's** (`grading/season.py::week_winners`): points, then
  wins, then that week's tiebreaker error, in `player_id` order when level; a roster member
  with no sheet is absent from the rollup and never in the running. The season pass joins
  the enrollments on (`LedgerVerdict`, `LedgerRow.prize_weeks`) and adds no query.

Locked by `tests/test_docket_purse.py`, `tests/test_docket_season_pass.py`, and the purse
tests in `tests/test_docket_ledger_routes.py` (a config flip must move every number).

---

### 8.9 Find a line, sort the account — `.docket-ledger-find`, `.docket-ledger-sort` (2026-09-07)

Brad's Phase 3 ask: find a player, sort by the keys, expand to the sheet (§8.3). Both aids
are plain GETs on `/docket/ledger`; the room's no-JS spine (§7.11) holds.

- **The find field is the sheet's own control** (§7.7 anatomy, reused verbatim: visible Teko
  label "Find a line", 44px field and Find button in the tab family, garnet focus). Every
  typed word must appear in a display name; whitespace-collapsed, capped at 60. **Your line
  always leads a result set**, matching or not — the ask behind the field is "me against the
  ones I typed", and the You tag plus the official rank on the pinned line say what it is.
  The count line never caps silently ("Showing 3 of 19 lines matching "tierney", yours first ·
  All lines ›"); zero matches state the query in the title, keep the typed text in the field,
  and offer one hint. The filter applies to the table, the cards and the drawers together.
- **Sort is a header link, never a control bar.** `?sort=name|points|wins|error&dir=asc|desc`,
  derived in the route (`LEDGER_SORTS`; never Jinja `sort(attribute=…)`), stable over the
  official order so ties keep their rank order; each key has its natural first direction
  (name and error ascending, points and wins descending) and the active head flips it. The
  active head states its order twice: `aria-sort` and a drawn caret (the entry caret's
  geometry, never a glyph). **The rank column prints the competition rank in every order**
  (§8.1) — an alternate sort reorders lines, it never invents a rank — and a caption under the
  find row says "Sorted by points, descending; the rank column keeps the official order" with
  the way back. The `#` head is not a sort: it *is* the official order. Sort and find compose
  (the form carries the sort; the heads carry the query).

Locked by `tests/test_docket_ledger_find_sort.py`.

### 8.10 The member page — `.docket-member-page` (`/docket/ledger/<enrollment_id>`, 2026-09-09)

Brad's ask: a line on the ledger opens onto that member's whole season on its own page, the
World Cup rosters→player-detail pattern (a season-scoped `first_or_404` on `DocketEnrollment`;
the path id is the enrollment id, never a rank or a user id). Since the one leaderboard's drawer
now opens on the *current* week (§8.3), this page is the **sole home of a member's past-week
record**: the struck week, the no-sheet charge, the prize receipt, and each graded week's sheet
all live here, laid open for reading a season end to end.

- **Hero:** the platform `.page-hero docket-hero`, the name with the avatar (no eyebrow above
  it, ADR-066; the rank opens the body instead, "Sits 4th of 7"), and the three season totals
  in one Newsreader line (points after the drop, wins, off by, across N weeks). Before any week
  grades, it says so plainly and the body is the "Nothing graded yet" empty card.
- **The standing sentence** (`.docket-your-standing`, reused): where the line sits, the gap to
  the leader and to the next line, and which week the drop forgave. Same voice as the ledger's
  own "You stand…" line.
- **The weekly record** is the week strip and sheet-line primitives (`.docket-week`,
  `.docket-week-sheet`, `.docket-sheet-line`, the last shared with All Sheets §7.13), read by
  `pick_history` (graded weeks only, nothing sealed). The struck week is `<s>` with its reason
  in words, an unfiled week states its charge, and the prize receipt (`.docket-week-verdict`)
  rides the week it won — the per-week breakdown that used to sit in the ledger drawer. Each
  week links to that week's All Sheets (§8.11) via `.docket-member-seelink`.
- Back to the ledger by the platform `.back-link`. Locked by `tests/test_docket_member_detail.py`.

### 8.11 All Sheets, by week — week nav, the finished-week merge, the live board (2026-09-09)

Brad's ask: step back to a finished week to see how it went (standings + who picked who), and
watch the current week's record build. All on the room's no-JS spine.

- **Week navigation — `.docket-week-nav`.** All Sheets takes `?week=N` and reads any posted
  week (a week holding at least one imported game); an absent or unposted week falls back to
  this week rather than 404ing the reader out of the room. Prev/next are real anchors among
  posted weeks with a "This week" way back; the bounds and the current week render as static,
  never a jump to an unposted week. `all_sheets(week, now)` was already week-agnostic, so a
  past week reads fully revealed (deadline passed) and the current week keeps the case-by-case
  reveal (§7.13).
- **The finished week is one ranked list (Brad, 2026-09-09).** The setup is good for an active
  week and was bad for a previous one — a separate `.docket-week-standings` table stacked over a
  separate drawer list, the same roster twice. Once a week grades, its standings ARE the sheet
  list: the table is gone and each `.docket-sheet` drawer summary carries its **rank**
  (`.docket-sheet-rank`) and **this-week points** (`.docket-sheet-points`), ranked by the same
  three keys the ledger uses applied to that week alone (`week_standings`, competition rank; the
  roster All Sheets reveals so ranks and selections name the same members; an absent member is
  charged the week's default error at 0/0, marked "no sheet filed"). The default order is that
  rank; Points/Record/Name re-sort (§7.13). **An active week ranks by points so far** (Brad,
  2026-12-09; it was selections only, no points): provisional points from revealed finals,
  then wins, marked "PTS SO FAR", with no rank before any side is final (§7.13). Locked by `tests/test_docket_all_sheets.py`
  and `tests/test_docket_week_standings.py`.
- **The live current-week board is the ledger's own leaderboard now (§8.3), not a slab here.**
  Brad's "current active record" is folded into the one leaderboard: the "this week" column
  carries each line's record so far (`all_sheets`'s `Tally`, **marks only, never points and
  never a sealed side**), and expanding a line opens that member's current selections. The
  standalone `.docket-liveweek` section is retired. On court paper, never a dark band (§6.10).
  Locked by `tests/test_docket_ledger_routes.py` and `tests/test_docket_ledger_history.py`.

### 8.12 The ledger moves — `.docket-move`, `.roll-move` (2026-09-24)

Brad's ruling (2026-09-24): the Docket's ledger prints what the latest graded week did to each
line's rank; CFB's ban on rank-movement surfaces stands (`games/cfb/DESIGN.md`). §6.10's
amendment is the rule: **movement belongs to the ledger, never to a line.** A rank's rise or
fall is a printed change to the record; a line's movement is market chrome and stays banned.

- **Derived, never stored.** `season_pass.season_movement` runs the same pure `season_standings`
  over every graded week but the last, so the drop moves the movement exactly as it moves the
  ledger. `LedgerRow.move` is a `Movement` (rank, previous_rank, week_number; delta positive
  going up; direction up / down / held; label "up 2" / "down 1" / "held"; sentence "up 2 in
  Week 4"; spoken "up 2 places in Week 4"); `SeasonLedger.movement_week` names the week and
  `.biggest_mover` is the furthest climber. One graded week has no movement: nothing prints.
- **The mark (`.docket-move`)** follows the rank on the board rows, the phone board cards and the
  flat table via ledger.html's `move` macro: one `role="img"` labelled `spoken`, holding
  `.docket-move-mark` (the entry caret's clip-path geometry, .55rem by .36rem, turned up for
  `is-up`, down for `is-down`) and `.docket-move-fig` (the absolute delta, hidden from AT; no
  rule of its own, it inherits the mark's Teko 600 .85rem tabular figure). Colors are the
  semantic layer only: `--success` up, `--danger` down, a flat .8rem bar at 55% opacity in
  `--text-secondary` for `is-held`. **Garnet never touches it** (§6.5): a rise is not "yours".
  Inline, so a moved row is no taller than a held one.
- **The words.** The key line gains "Movement is what Week N did to each standing." The
  standing sentence folds the clause in when the struck week is the movement week ("You stand
  1st of 6 on 9.0 points, held in Week 2 after its 7.0 was struck from the record."); otherwise
  the two clauses stay separate. The member page hero sentence (§8.10) is tie-aware: "Shares
  the lead with X, up 1 in Week 2." / "Leads the field, level on points with X and ahead on
  wins, held in Week 2." / "Sits 2nd of 6, down 1 in Week 2, level on points with the leader
  and behind on wins." / "Sits 3rd of 6, 2.0 behind the leader and level on points with X,
  behind on wins." / "Sits 4th of 6, tied with X, 5.0 behind the leader and 3.0 ahead of the
  next line." / "Sits 2nd of 6, tied with X, level on points with the leader and behind on
  wins." The next line is the first ranked below; when it is level on points the sentence says
  so ("level on points with X, ahead on wins"), never "0.0 ahead".
- **The record letter:** the Season fact gains "· up 2" (the `label`); Around the docket gains
  "Biggest mover: Dana Whitfield, up 6 to 3rd". All three read the season as the letter's own
  week left it (`season_ledger(through_week=…)`: its graded weeks over its deadline roster,
  ADR-048), so a letter held back by a mail outage never carries a later week's standing or
  movement, and a later joiner is never charged into it.
- **The lounge's season board** (`.home-shell .roll-move` under the rank) carries the mark at
  row scale in lounge tokens only: `--live-green` up, `--live-red` down, `--bone-mute` held.
  The context builder passes a plain `move` dict (label, direction, delta, spoken); no room
  class, var or hex crosses the firewall. Names are now `.roll-name-link` to the member page.

Locked by `tests/test_docket_movement.py`, `tests/test_docket_record.py`,
`tests/test_docket_lounge.py` and `tests/test_lounge_accent_firewall.py`.

### 8.13 The Brief — `.docket-brief-*` (`/docket/brief`, 2026-09-24)

The room's analyst layer, for the members who ask "does anyone win taking dogs" and "who keeps
fading the field". Members only. The record argues; the page does not.

- **The rule of evidence: graded weeks only.** `services/brief.py::build_brief` reads the picks,
  games and tiebreaker predictions of `SeasonLedger.week_numbers` and nothing else, grades every
  side with `sheets._result` (the engine's rule, never a second one), excludes reserve slots,
  and makes no market call and no API call. Every count carries its denominator. The hero
  lead states the evidence (every count from the N graded weeks on the record; no eyebrow,
  ADR-066), held to a 60ch measure (`.docket-brief-hero .lead`); the foot restates it with the
  way back ("The ledger ›").
- **The short of it (critique P1, 2026-09-25).** The page answers before it details: the
  first section is `ShortOf`, three plain sentences on `.docket-brief-line--short` (a step
  larger, the figures in Teko): the market pair whose two sides did most differently, better
  side first ("Unders are 20-7; overs are 7-21."; none until both sides of a pair have a
  decided side, none on a dead-even pair), the week's most-held side's record, and the record of
  every side taken against the field ("No side has been taken against the field yet." before
  one). Counts, never advice. Under it `.docket-brief-toc`, the doors into each section
  (Habits · Consensus · Headliners · The number · Members, 44px tap height).
- **Words (clarify pass 2026-09-25).** The rules page's vocabulary, never the engine's: "side",
  "the frozen line", "the tiebreaker game", "the Headliner" for the x2; no "engine's grade",
  "scoring side" or "designated case" on the page (test-locked).
- **Composition: The Clerk's Tally Sheet** (the dealt lead, seed d7aa686a, Brad's choice on the
  decision page). One white sheet (`.docket-brief-sheet`: `--bg-card`, `--radius-lg`,
  `--shadow-md`, max 62rem) of `.docket-section-head`s over `.docket-brief-line`s ruled by
  `--docket-rule`: Newsreader labels, Teko 500 tabular figures right-aligned
  (`.docket-brief-fig`), records in Teko 600 (`.docket-brief-record`, W success and L danger).
  It refuses the stats dashboard: no cards inside the sheet, no charts. Garnet touches only the
  reader's own line (`.is-you`, the ledger row's 8% tint).
- **The five sections under it.** *The field's habits*: Favorites / Underdogs by the frozen number from
  the picked side (a pick'em is neither) and Overs / Unders, each "N taken" plus its record.
  *Consensus and the lone wolf*: per graded week (`.docket-brief-week`), the most-held side,
  "3 of 6 sheets", its verdict as the room's `.docket-sheet-result` stamp; under it ONE
  `.docket-brief-wolf` line (Brad 2026-09-25: the old every-lone-winner list ran 33 lines on
  Week 1's wide CFB slate, most of them sides nobody opposed): the one sheet alone on a side
  that won against the biggest crowd on the other side of its market, at least two sheets (the
  page's own "against the field"), a tie to the earliest kickoff. "LONE WOLF Name on Clemson
  +7, against 4 sheets · caption", the name linking the member page, else "No lone wolf this
  week: no sheet won alone against a crowd." *The Headliners* (was "The x2 ledger"; the rules page's
  word): "The field's Headliners" first, then every member who named one, by wins. *The number*: the closest call ("said 47.0, it was 45.0", "off
  by 2.0"), guesses over / under / on the frozen total in counts (only once a guess exists), then each
  member's average off by ascending; a member on the ledger with no number in any graded week is
  named under it ("No number saved: …", `NumberSection.unsaved`), and with no guess at all the
  section reads "No number saved in a graded week yet." *How each member plays* (clarify pass 2026-09-25; it was "The members' rows" and nobody,
  the commish included, could say what it showed): rank in ledger order, against the field
  ("6 of 24", sides held by fewer sheets than the market's other side, with the record of those
  sides beside it, which is the "how that went" the hero lead promises), Favorites, Underdogs,
  Overs, Unders, Best week ("9.0 Wk 2"). No x2 and no off-by column: each has its own section
  above and saying it twice was the confusion. The reader's row is `row-current-user` with
  the You tag. Records colour only a non-zero figure (a "2-0" never prints a red 0).
- **The sort contract** (§8.9 inherited): plain GET header links, `BRIEF_SORTS` in the route
  (name, against the field by contrarian share, favorites, underdogs, overs, unders, best week),
  each with its natural first direction, `aria-sort` and the ledger's caret on the active head.
  **The rank column keeps the ledger's official order under any sort.** Sortable heads read as
  controls at rest, a dotted underline in `--game-accent-light` (`.docket-brief-th
  .docket-ledger-sort`); every head but the rank is sortable. The caption states the sort
  and offers "Ledger order ›".
- **Phone (under 576px).** `.docket-brief-wide` hides and `.docket-brief-phone` prints the same
  rows as ruled `.docket-brief-member` lines (Teko rank, name plus You, three stacked
  `.docket-brief-member-keys` figure lines, 44px minimum) under a "Sort by" link row
  (`.docket-brief-sortlink`, the active one on a garnet rule). One source, two compositions,
  the ledger's precedent. The rules live in their own 575.98px block at the end of `style.css`,
  after the file's first such block.
- **The doors.** Sub-nav pill "The Brief" between Ledger and Rules (§7.8); `.docket-ledger-brieflink`
  on the ledger under the key line (Teko 600 uppercase on a garnet rule): "The Brief: who fades
  the field, and how it went ›"; every All Sheets drawer gained `.docket-sheet-season`,
  "<name>'s full season ›", to the member page.
- **Empty state:** before any grade, the room's `.docket-empty` card, "Nothing graded yet".
- **Anti-goals:** no market data or line movement, no projections, no pick grades, no
  sportsbook chrome (§6.10). The Brief counts; it never advises.
- **Hero eyebrow (fix 8), ruled 2026-09-24:** retired with every eyebrow above a heading in
  both rooms (ADR-066, §6.8). The Brief's hero is the H1 and the lead.

Locked by `tests/test_docket_brief.py` and `tests/test_design_p2_s2_3_1.py` (the phone
block's placement).

## 9. Engineering Invariants

Contracts that guard grading correctness and admin operations. All test-locked — change the test with the rule, never around it.

- **The blueprint is `games/docket/blueprint.py`, not the package `__init__`** — the pure grading package's flask-free import graph is a locked contract (D9-eng). It registers **two** route modules: `routes.py` (the player's room) and `admin_routes.py` (the clerk's office; owns `docket_admin_required`).
- **The season pass consumes `WeekRollup`, never `WeekGrade`** (ADR-045): never rebuild a `WeekGrade` from the DB (no slot trace is persisted) — `grading/season.week_rollup()` projects the engine path onto the type `services/season_pass.py` builds from `docket_week` + `docket_week_result`, which is all it may read (D14-eng as a query plan). `tests/test_docket_season_parity.py`.
- **`DocketWeekResult.is_dropped` has no writer by decision** (ADR-046) — the drop is derived on every read; do not add one.
- **`DocketWeek.default_error_tenths` is written by `run_grading_pass`** (ADR-047) and charges a week to members absent from it; a graded week with NULL there is refused loudly, never skipped.
- **A CLOSED week grades `roster_user_ids_as_of(week.deadline_at)`, never the live roster** (ADR-048) — otherwise `recalc` hands a later joiner a full autopick package worth real points.
- **Grading readiness has two shapes:** `grading_pass.WeekNotReady` (a `ValueError` subclass) = "resolves by waiting" (no `kickoff_at_deadline` stamped yet, or no tiebreaker designated) → `try_grade_week` reports `not_ready`; every other `ValueError` is corrupt data and propagates, so a timer fails loudly instead of exiting 0 forever. Don't widen that catch.
- **Pick provenance is two columns:** `is_autopick` = a side the deadline pass filed; `is_auto_best` = a designation it assigned, evaluated on the final 8-slot set, so it can land on a pick the player made (`is_auto_best` implies `is_best`, CHECK-enforced). Both surface through the dashed treatment; the rail states the reason once.
- **Admin rulings all live in `games/docket/services/admin_ops.py`** — designation (re-designating clears the week's predictions and emails the roster), No Contest (auto-recalcs, reversible), D18-eng line correction (pre-deadline AND pre-kickoff, reason required, audit row `docket_line_correction`, picks re-snapshotted, pickers emailed). `flask docket set-tiebreaker` delegates there, so CLI and UI can't drift. **The tiebreaker's default is rule-derived** (`services/tiebreaker_rule.py`, ADR-054: the latest-kickoff NFL game = MNF from `weeks.FIRST_NFL_WEEK`, the whole slate in Week 1; fill-only — never moves a designation on file; waits for the total rather than sliding) — applied by every `setup`/`lines` import; `designate_tiebreaker` is the override (`tests/test_docket_tiebreaker_default.py`).
- **Reminders de-dup on the sent flag (`DocketWeek.last_reminder_tier`), never on cadence** (D24-eng) via `utils/reminders.py::tier_already_sent` — the shape CFB (`CfbWeek.last_reminder_type`) and Golf share (PRs #169/#170); it is why every `*-remind.timer` runs hourly.
- **The sheet receipt is one per sitting, through the hourly desk (Brad, 2026-10-02, amending "Filed only"; ADR-070)** — every member mutation route stamps the member's `docket_sheet_receipt.touched_at` through `services/receipts.py::touch` (nothing mails from a route; a failed stamp is a log line, never a refused pick); each `club-remind` firing mails every owed row (`sent_at` null or behind `touched_at`) whose sheet is filed — eight sides the member held, `is_autopick` never — after `RECEIPT_QUIET` (ten minutes) since the last edit, and stamps `sent_at`. The noon firing (`now >= deadline_at`) waives the quiet period and words the letter as closed; an autopicked sheet is short by construction. A change after a receipt resends once as "Sheet updated"; a member whose letter this firing already carries the Docket's section is marked sent without a receipt (the reminder wins); a refused send leaves the row owed. The letter lists every side through `describe_pick` (the member's own x2 only, never an auto-designation) and the open items through `reminders.outstanding()`. A case already final when the letter goes out carries its score and verdict word ("· Final 17-24 · Win"; Mistrial; a thrown-out case "· No Contest" with no score) from `sheets.viewer_marks`, the lounge board's own per-slot read, so the letter and the room cannot disagree; the reserve shows its score but never a win, loss or mistrial (§7.3; a thrown-out reserve case still reads "· No Contest", as on the lounge board), and once a scoring side is final the list title carries the running record ("Your sheet · 3-1 · 4 to play", `sheets.record_label`), never points (Brad, Week 13 2026). `tests/test_docket_sheet_receipt.py`, `tests/test_club_desk_matrix.py`.
- **The second-bill strip is dormant machinery:** `games.registry.second_bill_games(user)` returns open non-headliner games (empty under the dual-featured registry; retained for a future open-unfeatured game; reappearance-locked in `tests/test_docket_lounge_strip.py`); whenever it renders it is registry-generic and static (D21-eng) with its gold `.cta-outline`.
- **All Sheets reveals on the sheet's own lock and grades with the engine's own rule** (7.13, Brad 2026-09-04): `services/sheets.py::all_sheets(week, now)` reveals a side iff `now >= week.deadline_at or picks.game_locked(game, now)`; result marks come from `grading.engine.grade_pick_outcome` behind the `is_final and not no_contest` gate `grading_pass.build_week_snapshot` uses, never a second rule; points before the week grades are provisional (`MemberSheet.points_so_far`: revealed finals only, through the engine's `slot_points`, a No Contest adding nothing until the grade; Brad 2026-12-09), and the grade is official; a closed week reads `roster_user_ids_as_of(deadline_at)` (ADR-048); five queries whatever the roster size (roster ids, enrollments with users, games, picks, predictions), the count locked. `tests/test_docket_all_sheets.py`.
- **A scores run never leaves week N-1 ungraded** (D12-eng amendment 2026-09-07): `cli._catch_up_previous_week` syncs and grades the previous week while its `default_error_tenths` is NULL (ADR-047's graded marker — an empty roster grades to zero result rows but still stamps it), then stops costing anything. The Tuesday 05:15 CT run is the normal grader, not the only chance; a Monday-night final that lands late still grades on Wednesday. `tests/test_docket_cli.py`.
