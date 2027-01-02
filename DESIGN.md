---
name: Corrupt Commish Club
description: A members-only sports bulletin for private fantasy pools. Editorial Tribune meets gilded clubhouse.
colors:
  # CCC house palette (canonical brand colors)
  council-purple: "#3A1D72"
  chamber-purple: "#1C0A3A"
  tribunal-black: "#140828"
  press-purple: "#6B3FAD"
  ink-purple: "#0A0612"
  commish-gold: "#C9A227"
  trophy-light: "#F2D36B"
  gold-dark: "#8A6A1A"
  gold-hi: "#FFF1B8"
  pressroom-bone: "#F3EFE6"
  bone-dim: "#D8D1BE"
  # Platform text + surface aliases
  text-ink: "#1C1730"
  text-secondary: "#5A5470"
  text-muted: "#8A849B"
  surface-card: "#FFFFFF"
  surface-muted: "#EDEBF4"
  border-default: "#D8DDE8"
  border-light: "#E8E5F0"
  # Semantic state
  success: "#1A7A45"
  danger: "#C0392B"
  info: "#3B5998"
  # Live-game indicators (used in scoring + status surfaces only)
  live-red: "#E63946"
  live-green: "#64DBA0"
  live-orange: "#FF8A3C"
  # Per-game tertiary palettes (headline colors; full ramps + doctrine live in each game's DESIGN.md)
  golf-pen: "#2439C8"       # --game-primary AND --game-accent on body.game-golf: the ballpoint pen, the room's one hue (full family + the paper rebase in games/golf/DESIGN.md)
  golf-paper: "#E9EBE4"     # --bg-page on body.game-golf: the Pay Sheet's cool waterproof paper (a documented four-token light rebase)
  cfb-crimson: "#C5050C"
  cfb-midnight: "#0E0A0C"   # --cfb-canvas, the dark room's body substrate (full warm ramp in games/cfb/DESIGN.md)
  wc-navy: "#001A4D"        # --wc-navy (tokens.css) — the WC brand-token navy (text/accent consumers)
  wc-navy-slot: "#002868"   # body.game-worldcup --game-primary — the game-slot navy platform components consume; two navies by construction (frozen)
  wc-red: "#BF0A30"
  docket-oxblood: "#6E1F2E" # --game-primary on body.game-docket (light court-paper room; full family in games/docket/DESIGN.md)
  docket-garnet: "#A63446"  # --game-accent on body.game-docket — the docket stamp
  cfp-bracket: "#0B4F4A"    # --game-primary on body.game-cfp (light bracket-teal room; full family in games/cfp/DESIGN.md)
  cfp-teal: "#0E6F68"       # --game-accent on body.game-cfp: a held side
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
rounded:
  hairline: "1px"
  xxs: "2px"
  xs: "3px"
  xs-lg: "4px"
  sm-tight: "5px"
  sm-mid: "6px"
  sm: "0.5rem"
  md-tight: "10px"
  md: "12px"
  lg: "0.875rem"
  lg-plus: "16px"
  xl: "22px"
  xxl: "2rem"
  pill: "999px"
spacing:
  card-padding: "1rem"
  hero-padding-y: "3.5rem"
  auth-card-padding: "2.5rem 2rem"
components:
  button-primary:
    backgroundColor: "{colors.council-purple}"
    textColor: "{colors.pressroom-bone}"
    rounded: "{rounded.sm}"
    padding: "0.5rem 1rem"
  button-primary-hover:
    backgroundColor: "{colors.press-purple}"
    textColor: "{colors.pressroom-bone}"
    rounded: "{rounded.sm}"
  button-trophy:
    backgroundColor: "{colors.commish-gold}"
    textColor: "{colors.chamber-purple}"
    rounded: "{rounded.sm}"
    padding: "0.65rem 1.5rem"
  button-trophy-hover:
    backgroundColor: "{colors.trophy-light}"
    textColor: "{colors.chamber-purple}"
    rounded: "{rounded.sm}"
  button-game:
    backgroundColor: "{colors.council-purple}"
    textColor: "{colors.pressroom-bone}"
    rounded: "{rounded.sm}"
    padding: "0.5rem 1rem"
  card-default:
    backgroundColor: "{colors.surface-card}"
    textColor: "{colors.text-ink}"
    rounded: "{rounded.lg}"
    padding: "1rem"
  form-control:
    backgroundColor: "{colors.surface-card}"
    textColor: "{colors.text-ink}"
    rounded: "{rounded.sm}"
    padding: "0.6rem 0.9rem"
    height: "44px"
  form-control-focus:
    backgroundColor: "{colors.surface-card}"
    textColor: "{colors.text-ink}"
    rounded: "{rounded.sm}"
---

# Design System: Corrupt Commish Club

## 1. Overview

**Creative North Star: "The Commissioner's Club Tribune."**

The official sports paper of an exclusive members' club. Every leaderboard reads as published. Every result archives itself into club history. The UI combines editorial hierarchy with lounge-level exclusivity.

A private sports bulletin assembled inside the club itself. Editorial hierarchy, trophy-room warmth, live-game intensity, and insider rivalry coexist on the same surface. Gold accents feel ceremonial and noble, never corporate. Purple feels like the room itself: deep, social, competitive, royal.

> "Tonight's results matter because the club will remember them."

### Visual Energy

- **Mastheads above the fold.** Every primary page opens with a Teko-display banner, not a flowing navbar-into-content.
- **Condensed sports-headline display type.** Teko is the masthead voice; Newsreader is the editorial body.
- **Gold divider rules between sections.** Borders and underlines in `var(--gold)` separate sections, never colored side-stripes on cards (an absolute ban, see Don'ts).
- **Purple press-room shadows.** Card depth uses the brand-tinted `--shadow-sm/md/lg` scale (purple-cast). Never neutral gray.
- **Trophy-case metallic accents on primary CTAs only.** The `--metal-gold` and `--metal-gold-flat` gradients are reserved for primary buttons. Gold gradients on cards, headers, or backgrounds dilute the trophy.
- **Structured layouts that break for moments of drama.** Default rhythm is orderly columns; hero, champion, and live-state moments interrupt that order on purpose.

### Key Characteristics

- Editorial newspaper hierarchy, not SaaS-dashboard density
- Brand-tinted depth (purple shadows, gold glow), never neutral gray
- Quiet authority in chrome, loud moments at primary CTAs
- Mobile-first surfaces (375 px viewport is the design floor)
- Four game palettes layered over CCC chrome via `body.game-<slug>` overrides
- Newsreader serif paragraphs, Teko condensed-sans headlines, no third font

The system explicitly rejects: ESPN/Yahoo fantasy chrome (banner ads, untiered tables, navigation overload); generic SaaS dashboards (Inter on gray-on-white, hero-metric template, identical card grids); Bootstrap-starter regression (stock `.card`, unscoped `.btn-primary`, default navbar); crypto/Web3 aesthetic (neon-on-black, glassmorphism); generic sports skeuomorphism (stadium textures, scoreboard fonts).

## 1.5. Per-game specialization

This file is the platform foundation. Per-game design doctrine — palette specialization, game-scoped primitives, register vocabulary, copy voice — lives in each game's own `DESIGN.md` so the foundation stays lean and a game's doctrine evolves on its own cadence.

- **World Cup**: `games/worldcup/DESIGN.md` (archived game; doc frozen). Owns the WC accent rank (red → white → navy → gold-quaternary), the Casual-Light substrate pattern, the `.wc-champion-banner` ceremonial primitive, the `.wc-stat-card` reference, the `.wc-eyebrow` variants (`-red` / `-gold`), the team-tier palette (`--wc-tier1`…`--wc-tier5`), the three tier primitives (`.wc-tier-dot` / `.tier-badge` / `.wc-multiplier-chip`), the Tribune voice for WC H1s.
- **CFB**: `games/cfb/DESIGN.md` — the flagship's design contract. Owns the dark-first midnight room (the sanctioned §6 dark-room carve-out), the warm midnight ramp + crimson accent rank + survivor-state color layer, the OPEN/HELD/LOCKED/VERDICT state model, the Survivor voice for CFB H1s, the shipped `.cfb-*` component vocabulary (incl. `.championship-hero`, the `.cfb-verdict` family, the Commissioner's Desk admin register), the CFB-era lounge contract (C1), and CFB implementation guidance.
- **The Pay Sheet (golf, "Golf One & Done")**: `games/golf/DESIGN.md` (authored 2026-10-06, U0, design-first; reconciled per Phase U cluster). The light paper room: a cool grey-white paper ground, graphite ink, pencil for projected money and ink for banked, one identity hue (the ballpoint pen `#2439C8`: blue is personal), course green only as the live mark (green is environmental), marker red only as a deduction, a strike for a spent golfer, no gold in the room, no podium. Owns the `.golf-*` sheet primitives and the bookkeeper's register (the sheet, your line, the board, spend, banked, the pot). Rebases exactly four platform tokens under `body.game-golf` (`--bg-page`, `--surface-card`, `--text-primary`, `--text-secondary`), the documented light carve-out.
- **The Docket**: `games/docket/DESIGN.md` — the light court-paper room (bone substrate, WC/Golf family). Owns the law-book oxblood + stamp-garnet palette, the courtroom register (docket/case/verdict/mistrial/headliner), the `.docket-*` sheet primitives (rail, slot, side control, headliner, reserve, tiebreaker), and the frozen-number doctrine.
- **CFP Confidence Pool**: `games/cfp/DESIGN.md`, the light bracket-teal room. Owns the teal palette and the `.cfp-*` ladder (one ruled list where the number on a pick is the control).

When working on a game's surfaces, treat the game-scoped file as authoritative for game-specific decisions; this top-level file remains authoritative for cross-game concerns (the palette framework, typography, elevation, motion, design laws). Tooling note: the stock impeccable loader emits only the top-level `PRODUCT.md`/`DESIGN.md` — it does **not** discover per-game files. The layering is enforced by the CLAUDE.md hard rule instead: read `games/<slug>/DESIGN.md` yourself, alongside this file, before producing design output (contract + history in `docs/per-game-design-doc-convention.md`).

## 1.6. Lounge and rooms

The platform's surface architecture has two registers; the distinction is by-design separation, not inconsistency:

- **The lounge** — platform home (`/`). The club's own dark surface: purple radial atmosphere, gold ceremony, the Commissioner's voice. It bills every headliner as an equal — since the 2026-08-18 multi-featured rework, CFB Survivor and The Docket share it as co-headliners (The Undercard: two accent-washed panels meeting at a thin gold seam), and The Pay Sheet is the third since January 2027. Three games are a pair at the seam and a wide card, never three columns (ADR-090, which reverses U7's trio grid: three columns left each panel about 240px of text); the wide card goes to the game the viewer is not playing yet, so it reads as what is next, not as the undercard, and a game alone on the bill is that same wide card — but its identity is always the club's: a game's room palette never restyles the lounge substrate. Games enter the lounge through **content, copy, state, and their lounge accent signature** (ADR-049): each headliner's panel and conversion card may wear its game's accent as thin strokes — the panel wash, a hairline border, tinted chips, the accent CTA fill — via the `--lounge-*` tokens in tokens.css and the `--hl-*` mapping only, never the room's `--game-*` variables, never room-scoped classes, and never accent-colored text below large/bold sizes (both accent families are dark pigments). Gold is the shared chrome only: the seam, the seal band, the hero eyebrow, the ◇/◈ glyphs. Since ADR-052 (2026-08-19) no lounge panel button is gold — every action wears the game's own solid accent `.hl-cta` (crimson / garnet) in every state; the metal-gold `.cta-seal` is retired from the headliner panels and survives only in the frozen WC archived lounge. Three 2026-08-18 design-review amendments (ADR-051): the decree seal band is platform lounge vocabulary worn by **every** headliner's pre panel, numbered per era (No 001 WC, No 002 CFB Survivor, No 003 The Docket, No 004 The Pay Sheet — band only outside CFB; the asks keep their accent fills); the season ledger is a **shell-owned full-width Informational strip** (`main/_lounge_ledger.html`, fed by a registry-generic `ctx['ledger']` lift), never a panel interior; and the shell greet is enrollment-aware — a joined-nothing viewer gets the welcome/Choose Your Games variant while any join window is open, and the instruction retires with the asks (ADR-050).
- **The rooms** — each game's own body surfaces under `/<slug>/`, scoped by `body.game-<slug>`. A room carries specialized identity that may diverge hard from both the lounge and the other rooms (WC: Casual-Light bone body; CFB: dark-first midnight). Substrate contrast at the lounge↔room threshold is intentional — don't converge substrates (small handoff polish is fine).

A surface's home follows its depth: the lounge orients and summarizes; a room completes and operates. When placing a new surface, ask "lounge or room?" first — the answer decides its substrate, its palette authority (this file vs. the game's DESIGN.md), and how much of the game's accent system it may use.

## 2. Colors: The Commissioner's Club Palette

A two-color brand system (deep purple + ceremonial gold) on a warm bone neutral, with four per-game palettes layered selectively. Shadows tint with the purple. Live indicators are the only saturated reds and greens permitted; everything else routes through the brand's two-axis identity.

### Primary

The CCC purple ramp. Used for chrome (navbar, footer, page heroes), primary CTAs, and as the canonical brand surface.

- **Council Purple** (`#3A1D72`): the CCC signature purple. Navbar background, primary button fill, page-hero gradient terminus, eyebrow link color. The most-used brand color in the system.
- **Chamber Purple** (`#1C0A3A`): the deeper companion. Page-hero gradient origin, footer voice band, dark text on gold.
- **Masthead Purple** (`#2A1150`, `--purple-800`): the step between Council and Chamber. The Club Letter's masthead band (the seal's gold arcs were tuned against it); never a page background.
- **Tribunal Black** (`#140828`): the deepest purple, used on full-page atmospheric backdrops (auth pages, home shell). Effectively the system's "dark surface" without ever being literal black.
- **Press Purple** (`#6B3FAD`): the lighter purple, used for primary-button hover and as a brighter accent inside dark contexts.
- **Ink Purple** (`#0A0612`): a near-black purple used as ink for the deepest text on light surfaces. Never `#000`.

### Secondary

The CCC gold family. The trophy-case accent. Reserved for ceremonial moments (active nav state, primary CTA gradient, focus rings, masthead dividers).

- **Commish Gold** (`#C9A227`): the canonical brand gold. Active nav indicator, focus ring color, eyebrow text color, `--warning` semantic alias.
- **Trophy Light** (`#F2D36B`): the lighter gold. Hover states for gold elements, mid-stop in the metal-gold gradient.
- **Gold Dark** (`#8A6A1A`): the deeper gold. Anchor stop in the vertical `--metal-gold` gradient, link-hover color on auth pages.
- **Gold Dark Anchor** (`#A88420`): the diagonal `--metal-gold-flat` gradient's terminal stop. Lifted from `#8A6A1A` so chamber-purple text (`var(--purple-900)`) on the navbar `.btn-warning` clears WCAG AA 4.5:1 at the bottom-right pixel-corner where the 135° gradient terminates.
- **Gold Hi** (`#FFF1B8`): the highlight tone. Top stop in the metal-gold gradient (the chrome-y shimmer).

The two metal-gold gradients (`--metal-gold` for vertical, `--metal-gold-flat` for diagonal) are the literal trophy. They appear on primary CTAs (`btn-primary` on auth pages, navbar `btn-warning`) and nowhere else. The diagonal variant carries a slightly lifted dark stop (`#A88420` vs the vertical's `#8A6A1A`) so chamber-purple text clears AA at the gradient's worst-corner pixel — the diagonal's terminal sits exactly at the button's bottom-right corner where text descenders can land.

### Tertiary: Per-game Palettes

Each game blueprint adds a palette layered over the CCC chrome via a `body.game-<slug>` class. Game palettes override `--game-primary` / `--game-primary-dark` / `--game-primary-light` / `--game-accent` / `--game-accent-light`. Platform components like `.btn-game`, `.page-hero`, and `.stat-block` consume these slots automatically; game CSS must NOT duplicate.

- **The Pay Sheet / golf** (`body.game-golf`): the ballpoint pen (`#2439C8`) on cool paper (`#E9EBE4`); the pen fills both the primary and the accent slot by design. Course green `#006747` survives only as the live-tournament state mark and marker red `#B3261E` only as a deduction, never as identity. Money is the score; the sheet is the game.
- **CFB** (`body.game-cfb`): Crimson (`#C5050C`) + a warm midnight ramp (canvas `#0E0A0C`) + bone accent. Survivor pressure, weekly spreads. CFB is the sanctioned dark-first room — it rebases the platform surface/text tokens onto its midnight ramp under `body.game-cfb`; full doctrine in `games/cfb/DESIGN.md`.
- **World Cup** (`body.game-worldcup`): Navy + Match Red (`#BF0A30`). Knockout urgency, multipliers. WC carries **two navies by construction**: the brand token `--wc-navy` (`#001A4D`, tokens.css — text/accent consumers) and the game-slot `--game-primary` (`#002868` — what platform components consume, echoed by literal `rgba(0,40,104,…)` tints). Both are frozen with the WC surfaces; don't "correct" one into the other. WC additionally specializes the accent rank (red primary, gold quaternary) and adds a team-tier color set — see `games/worldcup/DESIGN.md`.
- **The Docket** (`body.game-docket`): Law-book Oxblood (`#6E1F2E`) + Stamp Garnet (`#A63446`). Frozen-line pick'em on court paper; a light room (no token rebase). The wine family is deliberately darker and browner than CFB's signal crimson and WC's match red — don't brighten it toward either. Full ramp + register in `games/docket/DESIGN.md`.

### Neutral

The bone family. The pressroom paper. Default page background, light card text on dark surfaces, low-contrast utility text.

- **Pressroom Bone** (`#F3EFE6`): the warm off-white that backs every default page. Never `#fff`. Page background, dark-surface foreground.
- **Bone Dim** (`#D8D1BE`): the dimmer bone, used for secondary borders on light dark-mode auth cards.
- **Bone Mute** (`rgba(243, 239, 230, 0.55)`): muted bone for navbar inactive links, footer utility band.
- **Surface Card** (`#FFFFFF`): the only literal white in the system, used as card fill on light pages. Always nested inside a Pressroom Bone page.
- **Surface Muted** (`#EDEBF4`): a lavender-tinted muted gray for table heads and inactive zones.
- **Border Default** (`#D8DDE8`) / **Border Light** (`#E8E5F0`): the divider colors on light surfaces.
- **Text Ink** (`#1C1730`) / **Text Secondary** (`#5A5470`) / **Text Muted** (`#8A849B`): the three text shades for light surfaces. All carry a subtle purple tint, never neutral gray.

### Live and State

- **Live Red** (`#E63946`) / **Live Green** (`#64DBA0`) / **Live Orange** (`#FF8A3C`): live-game scoring and status. Reserved for live indicators, momentum arrows, deadline urgency. Never decorative.
- **Success** (`#1A7A45`) / **Danger** (`#C0392B`) / **Info** (`#3B5998`): semantic state for forms, alerts, and admin flash messages. Always paired with a tinted background (`--success-bg`, `--danger-bg`, `--info-bg`) and a leading icon, never color alone.

### Named Rules

**The Trophy Rule.** The metal-gold gradients (`--metal-gold` / `--metal-gold-flat`) are reserved for primary CTAs and the active navbar button. Gold gradients on cards, page backgrounds, badges, or decorative chrome dilute the trophy. If you find yourself reaching for `--metal-gold` on a non-CTA surface, you want a flat gold (`--gold` or `--gold-light`) or no gold at all.

**The Two-Color Rule.** CCC is purple plus gold on bone. Game tertiaries (the Pay Sheet's pen blue, CFB crimson, WC navy/red, Docket oxblood/garnet) layer **only** when the surface is scoped under a `body.game-<slug>` class. A platform-chrome surface that introduces a third color outside the CCC duo without that scoping is a design failure.

**The No-Pure-White Rule.** The page background is Pressroom Bone (`#F3EFE6`), not white. The literal white (`#FFFFFF`) is reserved for `.card` interiors nested on bone. The body of a CCC page should never read as a white SaaS surface.

**The Tinted-Neutral Rule.** All text colors and all gray-feeling utility colors carry a subtle purple cast (look at `text-ink #1C1730` versus a neutral `#1F1F1F`). Don't introduce neutrally-gray text or neutrally-gray dividers; pull them toward the purple family.

## 3. Typography

**Display Font:** Teko (with `sans-serif` fallback). Condensed, geometric, broadcast-sport energy. Loaded weights 400 / 500 / 600 / 700.

**Body Font:** Newsreader (with `Georgia, serif` fallback). Editorial transitional serif with optical sizing. Loaded weights 300 / 400 / 500 / 600 plus italic 400.

**Character:** Teko is the masthead voice; Newsreader is the editorial paragraph. Together they read as a sports paper printed for a private subscriber list. There is no third font in the system.

### Hierarchy

- **Display** (Teko 600, `2.4rem`, line-height `1.1`, letter-spacing `0.03em`): page-level h1, hero mastheads. The largest type on any page. Per-game surfaces may apply a **Tribune voice** rule to H1s that converts functional chrome labels into editorial section names; the World Cup register codifies this in `games/worldcup/DESIGN.md`. Two dispensations carry across games: (a) dynamic H1s that interpolate a noun (`{{ team.name }}` / `{{ current_user.get_display_name() }}`) read functionally because the value carries the voice; (b) the logged-in utility auth register (§5 Auth Surface Composition) keeps functional H1s because the Tribune voice carries through the eyebrow + Newsreader copy inside the card.
- **Headline** (Teko 600, `1.9rem`, line-height `1.1`): section h2, admin page titles (`2.25rem` variant on admin pages).
- **Title** (Teko 600, `1.5rem`, line-height `1.1`): card-header level h3, table sub-heads.
- **Body** (Newsreader 400, `1rem`, line-height `1.65`): paragraphs, list items, default text. Cap line length at 65 to 75 characters per line. The `≥16px` body floor applies to body text and primary read-targets; explicit caption/metadata classes may step down to `≥0.75rem` (12px) when the primary read-target on the same row carries the dominant hierarchy — captions report, they don't lead. (Each game's `DESIGN.md` lists its sanctioned caption classes; WC's are in `games/worldcup/DESIGN.md` §3.)
- **Label** (Teko 500, `0.9rem`, letter-spacing `0.06em`, uppercase): form labels, tab labels, eyebrow-style metadata.
- **Eyebrow** — the platform foundation defines one primitive; games may add their own variants:
    - **`.admin-eyebrow`** (Teko 500, `0.85rem`, letter-spacing `0.14em`, uppercase, `var(--gold)`): the bone-canvas admin masthead label. One color, one size.
    - Per-game eyebrow primitives (e.g., the World Cup `.wc-eyebrow` with its `-red` / `-gold` tonal variants and bone-mute default calibrated for navy substrates) are documented in the game's own `DESIGN.md`. New games adopt the same "one default + tonal variants" shape rather than inventing parallel "kicker" patterns.
    - **An eyebrow never sits above a heading** (ADR-066): see The Eyebrow Rule below.

### Named Rules

**The Newsroom Rule.** Every heading is Teko. Every paragraph is Newsreader. The two fonts never mix mid-sentence. If a heading reads in serif, you've broken the masthead. If a paragraph reads in condensed sans, you've broken the editorial.

**The Eyebrow Rule (ADR-066, 2026-09-24).** No eyebrow above a heading: the heading carries its own weight (the impeccable craft floor's one ban no brief earns back). An eyebrow is a label that heads something that is not a heading: a value ("Picks Lock / in 3d"), a stamp ("Filed"), a list or paragraph, a fold's summary, a desk letter's game section. When a heading needs context (game, week, state, rank), put the fact in the heading ("Your Week 4 Card", "The Docket, Week 3: 5-3") or in the line under it (the lead, the hero field line), never in a label over it. Where a label is right, reach for the matching Eyebrow primitive (`.admin-eyebrow`, or the game's variant in its `DESIGN.md`); don't invent a "kicker" or "subhead" pattern. Enforced in the CFB, Docket and Pay Sheet rooms, The Record, `/app` (its 2026-10-08 rework, ADR-074), the Settle the Tab card and every member email, and since ADR-076 (2026-10-29) the lounge, the logged-out page, the platform admin and auth (`tests/test_eyebrow_above_heading.py`). In the lounge a ◇/◈ label over the 2rem summons line became the **dateline** under it (`.summons-dateline`, the label's own type); a label over a value (a record, the decree's countdown numeral, the meta row) stays a `.summons-eyebrow` above it, and a label that only repeated the line was dropped. The platform admin masthead lost "The Commish's Desk" the way the rooms' admin mastheads lost theirs. Out of scope: the frozen World Cup.

**The Uppercase Rule.** Uppercase is for Teko (labels, eyebrows, button text, table heads, navbar links). Newsreader is never uppercased. Mixing is a slop signal.

**The Line-Length Rule.** Newsreader paragraphs cap at 65 to 75 ch. Wider paragraphs read as a wall of text and lose the editorial register.

**The Ramp Rule.** The frontmatter's `typography.scale` enumerates the size steps the platform and its game rooms are allowed to use. Two things make the ramp larger than that list looks, and both are deliberate:

- **The six role sizes are steps too.** Each role's own `fontSize` (`display` through `eyebrow`) counts as a documented step, so `scale` does not repeat them. Read the ramp as the roles plus the scale, never the scale alone.
- **Steps carry a ±0.5px tolerance.** A value within half a pixel of a step resolves to that step, so `0.72rem` and `0.92rem` are sanctioned by `0.7rem` and the `label` role rather than being drift. This is why the ramp lists round increments instead of every literal in `style.css`: enumerating the near neighbours individually would fuse the small-text band into one continuous allowed range and stop the ramp from catching anything.

A size outside that tolerance is drift, not a new step, and the mechanical detector reports it as such. If a surface genuinely needs a step the ramp lacks, add it to the frontmatter deliberately rather than letting the value land loose in `style.css`. The same applies to `rounded` for corner radii.

## 4. Elevation

**Tinted ambient lift.** Cards rest with a subtle purple-tinted shadow at all times. A card that is a door (a linked card) lifts on hover or focus to a stronger purple shadow on the platform ease-out; a card that only holds content stays at rest, because a lift says "click me" (ADR-076). Gold CTAs cast a gold-tinted glow on hover. Shadows always carry brand color, never neutral gray. The home and auth surfaces add radial gradient atmospheres on top of (not in place of) tinted shadows.

### Shadow Vocabulary

- **`--shadow-sm`** (`0 2px 8px rgba(58, 29, 114, 0.07)`): card resting state, subtle hover for interactive list items. Always present on cards by default.
- **`--shadow-md`** (`0 4px 20px rgba(58, 29, 114, 0.12)`): card hover state. Lift when an interactive surface acknowledges intent.
- **`--shadow-lg`** (`0 8px 40px rgba(58, 29, 114, 0.17)`): auth cards, modals, the substantial substrates that carry critical flows. Used at rest, not as a hover lift.
- **`--shadow-gold`** (`0 4px 24px rgba(201, 162, 39, 0.25)`): gold CTA hover glow. The literal trophy glint. Reserved for `.btn-warning:hover` and equivalent primary-CTA hover states.
- **`--shadow-lift-strong`** (`0 6px 20px rgba(58, 29, 114, 0.30)`): a heavier hover lift than `--shadow-md`, for surfaces that need stronger acknowledgment.
- **`--shadow-navbar`** (`0 2px 20px rgba(58, 29, 114, 0.35)`): sticky navbar ambient.
- **`--shadow-dropdown`** (`0 12px 40px rgba(58, 29, 114, 0.50)`): dropdown panels — a genuine overlay layer, cast harder.
- **`--shadow-sticky-up`** (`0 -4px 20px rgba(58, 29, 114, 0.35)`): bottom-anchored bars (upward cast).
- **`--shadow-btn-primary-hover`** (`0 4px 14px rgba(58, 29, 114, 0.30)`): the Quiet-primary CTA hover (consumed by §5 Buttons).

New elevated surfaces consume a token from this scale — never a fresh `rgba(...)` literal; an undocumented shadow literal is how the scale rots. (CFB neutralizes this scale to warm near-black inside its dark room — see `games/cfb/DESIGN.md` §6.)

### Card Hover Curve

`.card` transitions `transform` and `box-shadow` over `.25s` on `var(--ease-out)` (`cubic-bezier(.16, 1, .3, 1)`), and only a door moves: `a.card` and a card holding an `a.stretched-link` lift `translateY(-2px)` to `--shadow-md` on hover and focus, `-1px` when pressed. A content card answers no pointer (CFB's elevation-by-lightness hover follows the same rule). `.stat-block` holds a value, never a link, and no longer lifts; the platform admin tiles (`.admin-action`, links) lift 2px on the same curve. The `cubic-bezier(.34, 1.56, .64, 1)` overshoot this section once defended is retired (ADR-076, 2026-10-29): impeccable bans bounce and elastic easing, and no curve in the system overshoots (`tests/test_motion_doctrine.py`).

### Named Rules

**The Press-Room Shadow Rule.** All shadows tint with brand purple (or gold on CTA-hover). Neutral-gray shadows are slop and break the press-room atmosphere. Never use `rgba(0, 0, 0, ...)` directly; always tint toward `rgba(58, 29, 114, ...)` or `rgba(201, 162, 39, ...)`.

**The Lift-At-Rest Rule.** Cards lift slightly (`--shadow-sm`) at rest, and a card that is a link lifts harder on hover (`--shadow-md`). Flat-at-rest is the wrong elevation philosophy for CCC; the Tribune is a printed object, not a wireframe.

**The Atmospheric-Layer Rule.** When a surface needs more than a card-level shadow (auth backdrops, home shells), add a radial gradient atmosphere (e.g., `radial-gradient(ellipse at top, var(--purple-900) 0%, var(--purple-950) 60%)`) on top of, not in place of, the tinted shadow scale.

## 4.5. Motion

The one cross-game motion doctrine (ADR-076, 2026-10-29); each room's `DESIGN.md` adds its own moments and may narrow, never widen, what follows. Locked by `tests/test_motion_doctrine.py`.

**Thesis.** Motion explains something (a state change, a relationship, the answer to a tap) or it is the one authored moment a surface has earned. Motion that only decorates is debt. A page has at most one authored moment; supporting motion stays quiet so the moment reads. The Wire's three moments (ADR-074) are the precedent: one per surface, so they never compete on a screen.

**Easing.** `--ease-out` (`cubic-bezier(.16, 1, .3, 1)`, tokens.css) for confident arrivals; `--transition` (`.2s cubic-bezier(.4, 0, .2, 1)`) for routine state; `--ease-door` (`cubic-bezier(.33, 1, .68, 1)`, a cubic ease-out) and `--ease-door-part` (`cubic-bezier(.5, 0, .85, .65)`, a soft start that ends at speed) for The Door alone, whose long run needs its travel spread across the time and its first frames kept quiet; `--ease-moment`, the same curve under its own name, for a terminal moment's long parts (ADR-078). No curve overshoots: no bounce, no elastic, no `y` outside 0 to 1, card hover included.

**Duration.** 100–150ms immediate feedback; 150–300ms a routine state change; 300–500ms a layout, overlay or view transition; 500–800ms only for an authored entrance. Exits run faster than entrances. Long feedback reads as latency.

**Material by meaning.** Transform and opacity are the foundation, not the whole palette. Continuity can use view transitions and shared-element morphs; focus and depth can use a bounded blur, filter or shadow change; a reveal can use a mask or clip-path; color and gradient position (through `@property`) can carry energy. Each stays bounded to its region and smooth on a mid-range phone. Decorative glass stays out: a frosted panel standing in for depth is the glassmorphism anti-reference (PRODUCT.md), and a blur that marks focus is not. Never animate layout properties (`width`, `height`, `top`, `left`, margins); use transforms or FLIP.

**Loops.** Only a live indicator loops (a game in play), and it stops offscreen. Nothing autoplays that a member did not start (the Pay Sheet's season race is opt-in).

**Reduced motion keeps the confirmation.** Under `prefers-reduced-motion`, spatial movement stops (translate, scale, rotate, smooth scroll, the decorative page-load entrance, every loop) and the opacity or color change that confirms an action or lands a state stays, as the shared `fade-in` (opacity only) at `--motion-feedback` (150ms) or as the surface's own color transition. Examples: the CFB commit bar and its name swap fade in without the rise; the /app subscribed card fades in where the morph would run; a flash alert and the navbar menu fade in without the drop; a hover keeps its glow and drops its lift. No JS means the still state, and the still state is complete. A reduced-motion override must sit **below** the rule it overrides: a media query adds no specificity, so an equal selector later in the file wins (the platform `.animate-in` guard sat above `.animate-in` until 2026-10-29 and did nothing).

**Terminal moments.** A game's ending (a champion, an elimination) may carry one authored sequence sized to its consequence; the room's `DESIGN.md` says how far (CFB §6.14, §6.16). Celebration never answers an ordinary action. A terminal moment plays once per member, not once per device: the server records that it played (a POST when it starts in view, never a GET) and stops serving it (ADR-078). The first built is CFB's Observer's Seat, the member's own elimination (games/cfb/DESIGN.md §6.14); it waits out The Door with `html:active-view-transition { animation-play-state: paused }`.

**The Door** (`static/js/door.js` + the `/* === THE DOOR */` block in `style.css`; ADR-077, amended by ADR-079 on 2026-11-11). The club's one cross-document view transition: the walk from a lounge headliner panel into its room, and Back out of it. It is a pair of doors with the room behind them.
- **Trigger.** Any navigation between the lounge (`/`) and a page of a seated panel's game that opens on a masthead: the panel head, a panel CTA (Choose Team, Open Your Sheet), the navbar game link, the brand link home, Back and Forward. Every other navigation is a plain load, including room to room, lounge to the Tribune, The Record or `/app`, and any trip whose panel is offscreen.
- **The latch.** A plain tap on any of those links draws a seam down the middle of the panel at once, before the room has loaded: a 2px line in the panel's `--hl-accent-bright`, drawn top to bottom in 180ms (`.hl-panel.is-unlatched::after`), and the chevron steps forward. It is the door answering the hand, and it is the line the doors part from. It never sticks: it lets go after 4s if no navigation follows, on `pageshow`, and when the door out lands. Under reduced motion the seam appears without the draw and the chevron stays put.
- **Nothing is named.** door.js lifts no element into its own group; only the navbar is pinned, through CSS (`ccc-nav`: no animation, the old image hidden). The first build flew the masthead and the panel's name on their own paths, out of step with the doorway (Brad, 2026-11-11: "clunky"). A room behind a door does not rearrange itself.
- **Door in** (`--door-in`, 800ms, the club's one authored entrance), two beats run as two animations:
  - The doors part (the first two fifths, `door-part` on `--ease-door-part`): the room's clip window widens from a zero-width seam at the panel's centre to the panel's rectangle (`inset(--door-t/r/b/l round 14px)`).
  - The walk through (the rest, `door-walk` on `--ease-door`): the doorway grows to the screen and the room, which stood a step back (`scale(.985)`), comes up to full size.
  - The lounge falls back the whole way (`door-recede`): `scale(.96)` about the doorway's centre and down to 55% over the club's `--ink`, so there is somewhere to have come from.
  - Every pixel is still lounge or room, never a blend: the room is only ever a clip window, so the dark lounge never passes through a muddy middle on its way to a light room.
- **Door out** (`--door-out`, 500ms; exits run faster). The same film backwards, the same keyframes and curves under `animation-direction: reverse`: the doorway draws in to the panel, the doors shut onto the seam, the lounge comes back up, and the seam fades.
- **The soft start is the stutter fix.** Measured 2026-11-11 at 4x CPU throttle: the arriving page drops frames only in its first ~110ms (its own start-up), then holds 60fps. A curve that leaves at speed spent its biggest jump on those frames; the parting beat leaves from rest.
- **The door is the arriving page's entrance.** door.js finishes the page's own load-in animations before the first frame (both ways), so the room seen through the doorway is already in its place. Loops, terminal moments (`[data-moment]`) and flash messages (`[role="alert"]`, whose timed fade ends hidden) are left alone.
- **Back on a phone.** A signed-in lounge is `no-store`, so Back reloads it, and it reveals at the top before the browser restores the scroll. door.js keeps the lounge's scroll position on the way in and puts it back first on a history traversal, so a panel further down the page still has its doorway.
- **A keyframe's own `animation-timing-function` drops a `var()`**, which is why each beat is its own animation taking its curve from the shorthand.
- **Fallback.** Firefox, and Safari before 26 (no `navigation.activation`), get a plain load (the latch still answers the tap).
- **Reduced motion, or no JS.** The `@view-transition` opt-in sits inside `@media (scripting: enabled) and (prefers-reduced-motion: no-preference)`, so no transition is ever offered: the page itself is the confirmation.
- **Rejected.** A literal hinged door in 3D (a slideshow effect, and the likeliest to stutter on a phone; Brad agreed 2026-11-11). Light spilling from the seam (a clip window casts no glow; faking one adds a layer back; the next thing to try if the door still wants more). Prerendering the room on intent (Speculation Rules): it would run each blueprint's `before_request` before the click (golf's commits tournament statuses and spends its 5-minute throttle), count every prerender against the 200/hr/IP limiter, and can show a sheet stale against a lock.
- Locked by `tests/test_lounge_door.py`.

## 5. Components

### Buttons

CCC has three button registers: Quiet (purple primary, the default), Loud Trophy (metal-gold gradient, the ceremonial CTA), and Game (game-aware, scoped under `body.game-<slug>`).

- **Shape:** `--radius` (`0.5rem`, ~8px). Modest rounding; never pill-shaped, never sharp-square.
- **Type:** `Teko 500`, uppercase, letter-spacing `0.08em` on the navbar variant. Body text on standard `.btn-primary`.
- **Primary (Quiet)** (`.btn-primary`): `var(--platform-primary)` (Council Purple) fill, `var(--text-on-dark)` (Pressroom Bone) text. Hover: lift `translateY(-2px)`, `--shadow-btn-primary-hover`, fill brightens to `var(--platform-primary-light)` (Press Purple).
- **Trophy (Loud)** (`.btn-warning` on navbar; `body.auth-page .btn-primary`): `--metal-gold-flat` gradient fill, `var(--purple-900)` (Chamber Purple) text. Hover: `filter: brightness(1.05)` plus `--shadow-gold` glow. The ceremonial CTA. Reserved.
- **Game-aware** (`.btn-game`): `var(--game-primary)` fill, bone text. The game-blueprint primary; per-game palettes override automatically via `body.game-<slug>`. Hover lifts `-2px`.
- **Outline Primary** / **Outline Secondary**: `1.5px` border, transparent fill. Hover fills the border color. Use for secondary actions.

### Cards

The platform foundation defines one card register — the default light Tribune card — plus the home-shell ceremonial / informational recipes below. Games may add their own card primitives (e.g., the World Cup `.wc-stat-card` reference and the `.wc-champion-banner` ceremonial dark surface); those primitives are documented in the game's `DESIGN.md`.

- **Default** (`.card`): `var(--bg-card)` (white) fill on a Pressroom Bone page, `--radius-lg` (`0.875rem`, ~14px) corner radius, `1px solid var(--border)` border, `--shadow-sm` at rest; a linked card (`a.card`, or one holding an `a.stretched-link`) takes `--shadow-md` on hover with a `translateY(-2px)` lift on `var(--ease-out)`, and a content card stays at rest (§4 Card Hover Curve, ADR-076).
- **Card Header** (`.card-header`): transparent fill, `1px solid var(--border)` bottom border, Teko 600 uppercase title.
- **Game Card** (`.game-card`): default card with a `3px solid var(--platform-accent)` (gold) top border. Used on the home page game grid.

#### Card recipes inside `.home-shell`

The home shell is a dark editorial surface (purple radial atmosphere), not the bone page. Its panels split into two registers; a returning user should be able to predict, from the silhouette alone, whether a card is a ceremonial CTA or an informational fixture.

- **Ceremonial** (`.decree`, `.cta-card--join`, `.cta-card--seal`): `linear-gradient(180deg, var(--purple-800), var(--purple-900))` + `1px solid rgba(201, 162, 39, 0.3)` + `border-radius: 14px`. Optional dashed-gold internal rules separate multi-band layouts (`.decree-seal` border-bottom). Used for time-sensitive moments: the countdown decree, the join-pool CTA, the seal-your-roster CTA. The gold-30% border is the visual contract; it tells a returning user "this asks something of you before a deadline."
- **Informational** (`.match-card`, `.cta-card--view`, `.commish-note-body`, `.farewell-strip` — rendered since 2026-08-18 by the shell-owned `main/_lounge_ledger.html` as a full-width `.hl-stage` sibling, data lifted registry-generically into `ctx['ledger']` — `.second-bill`): `linear-gradient(180deg, var(--purple-850), var(--purple-950))` + `1px solid rgba(243, 239, 230, 0.08)` + `border-radius: 12px`. The bone-opacity-8 border reads as the standing-affordance baseline (fixtures, the view-only dossier shell, the Commish's Note long-form). It carries no deadline pressure; the recipe says "this is the record, look as long as you want." `.commish-note-body` adds the §6 Do canonical `border-top: 2px solid var(--gold)` major-section separator on top of the Informational recipe — a documented variant for editorial long-form, not a third register.

The two recipes are non-overlapping by construction — a new home-shell panel picks one, not both. Two single-instance hero silhouettes layer on top of the two-tier system: `.ballot-card` (green-tinted "sealed" state on the pre-state ballot, a third narrower register) and `.dossier` (live-state standing hero — Ceremonial recipe with an extended `purple-800 → purple-950` gradient terminus for the live hero's gravitas; same `1px solid rgba(201, 162, 39, 0.3)` + 14px radius as Ceremonial). Both are locked to a single surface; do not duplicate the silhouette onto a new card.

**The second bill** (`.second-bill`, T13). An open game that is not a headliner gets one strip under the bill, from `games.registry.second_bill_games()`: Survivor since ADR-082, and the Docket and the CFP pool once their seats end (ADR-089). A game whose join window has closed is listed for its own members only, because the strip's other button is Join. No label sits above its name. An enrolled member's strip (`.second-bill--member`, ADR-090) drops the tagline, which is a pitch, and is one row from 768px: the name, the cadence line, the way in. Its rules: registry-generic (mark, name, tagline, static cadence copy from `strip_cadence` (`lounge_cadence`, or `final_cadence` past the seat's end), enrollment-aware outline CTA), Informational recipe, static by ruling (D21-eng), `.cta-outline` never `.cta-seal`.

**The headliner panel system** (`.hl-*`, ADR-049 — The Undercard). The multi-featured shell's vocabulary: `.hl-stage` (the wide composite container), `.hl-duo` (one row of the bill, `home_context.bill_rows`, ADR-090: `--paired` draws the gold seam and centers the `.hl-seal` for two headliners; `--wide` is one panel on a row of its own, which from 768px splits inside, the viewer's line left and `.hl-standings` right, or with no standings the words left and the action right when the panel opts in with `.summons--split`; `--solo` keeps a lone card on the logged-out bill at a pair's width; that bill's seal reads "Choose" only while both games can be joined; the line above the bill, `main/_bill_line.html`, counts the games still taking entries, never the panels, and those games come first for a visitor or a member of nothing, ADR-089), `.hl-panel` (Ceremonial ground carrying the game's `--hl-wash`; the panel IS the card, so interior `.summons`/`.decree`/`.wl-card` chrome strips inside it), `.hl-conv` (the conversion-card variant of `.join`), `.hl-tape` (tale-of-the-tape stat lines), `.hl-board` / `.hl-tile` (a headliner's slot board as verdict tiles: accent-tinted when held, the live dot while a case plays, lit through the `--live-*` tokens with the letter inside once it is final; The Docket's, 2026-09-12), `.hl-slip` (a held tile's read-back under the board, notched to the tile and laid over the lines below: the pick and its state, then the case; a held tile is the button that opens it, `static/js/hl-board.js`; The Docket's, 2026-10-30), `.hl-board--ranked` (a confidence ladder: each tile as tall as its number through an inline `--rung`, what it pays under it in `.hl-tile-worth`, struck through once lost, and a third slip line `.hl-slip-points`; the CFP pool's, 2026-12-21), `.hl-points` (a round's points in the same 2.7rem register, the total it is out of beside it), `.hl-record` (a record in the 2.7rem verdict register, wins and losses each in their live token), and `.hl-cta` (the accent-filled action, with an `--outline` variant). **ADR-052 (2026-08-19): the solid `.hl-cta` is the single action-button treatment across every panel state and every game — join, enter, choose, open your sheet — so gold never fills a lounge button; the accent `.hl-cta--outline` is reserved for a genuinely secondary, already-acted action (CFB's HELD "Review Pick"), and every pre panel opens with a matched ◇ `.summons-eyebrow--info` (the CFB decree's former `<h2>` folded into it). Locked by `tests/test_lounge_cta_parity.py`.** (Amended by ADR-076, 2026-10-29: a ◇/◈ label over the summons line moved under it as the `.summons-dateline`; the CFB decree's ◇ label stays over its countdown numeral, a value.) Panels take slug-suffixed modifiers (`.hl-panel--cfb`, `.join--docket`, `.hl-panel--golf`) that map onto the lounge accent tokens (`--lounge-cfb-*`, `--lounge-docket-*`, `--lounge-golf-*`, the pen pair); adding a headliner costs one token pair and one mapping rule. Bone text throughout; `--hl-accent-bright` appears only at large-text sizes. Since the 2026-08-18 design review (ADR-051): composite order is greet → the bill's rows → ledger strip → second bill → tiles (left out when the only tile would repeat the only panel) → commish note, and the dark ground runs to the footer with no gap; panel headers bill the registry `lounge_label` full game names ("CFB Survivor", "The Docket · Pick 'Em", "The Pay Sheet"), and since 2026-09-25 the mark and name are one `.hl-panel-link` into the game's room (bone at rest, a large-text `--hl-accent-bright` chevron, the accent underline on hover and focus; every state shares `core/main/templates/main/_hl_panel_head.html`, whose `data-door-slug` is where The Door opens from, §4.5); every pre panel opens with the decree seal band (per-era numbering); and lounge roster counts are floor-gated (`ROSTER_COUNT_FLOOR`, shared by all three lounge services) so a tiny pre-launch pool never reads dead.

**The Wire strip** (`_lounge_wire.html`, ADR-074): members only, between the greet and the headliners. Club chrome between two `rgba(242,211,107,.35)` gold hairlines, never a card: an `h2` in Teko 600 `1.45rem` uppercase with the name "The Wire" in `--gold-light`, a 50% gold middot, then "Push notifications from the Club" in bone (a space on each side of the middot, so the accessible name keeps the two phrases apart); one Newsreader line in `--bone-dim` saying what lands; one action, the shared `.cta-outline` at gold strength (gold border, `--gold-light` text, a 10% gold wash on hover) with a `bi-bell`, "Turn on The Wire". Centered under the greet on phones, a copy | action row from `md`. The server omits the whole section for a member already on The Wire on any device (`on_the_wire()`, `core/context.py`): this member, not this device, so nothing paints and vanishes. Lounge classes and tokens only (the accent firewall scans it).

**The Live Wire** (`.wire-strip-art`, ADR-074 PR B): inside the strip, an inline SVG hairline at 30% gold runs from the copy into a phone glyph drawn in one `--gold-light` stroke, with a `--gold` ring beside it. When the strip first enters view (`static/js/wire-strip.js`, one `IntersectionObserver`, then disconnect), `.is-live` runs the moment once: a gold pulse (a dashed copy of the wire, `stroke-dashoffset`) travels the wire in 1.1s, the phone gives one 6° shake and the ring lights. Stroke, transform and opacity only; nothing loops, nothing runs offscreen. **Reduced motion, or no JS:** the still wire with the phone lit (the lit state is the default; `.is-live` only adds the motion). The art hides under 360px so the heading keeps its line; the strip's heading, copy and action are untouched by it.

Scope note: the Ceremonial/Informational recipe pair is **platform lounge vocabulary** — any featured game's lounge modules pick one of the two registers (a CFB summons that asks something before a deadline is Ceremonial; a CFB verdict record is Informational). The current consumers (`.decree`, `.ballot-card`, `.dossier`, `.match-card`, the CTA cards) are the WC-era lounge partials; the transition plan §5 moves them into a per-game WC lounge module at the CFB changeover. The recipes stay; the consumers are era-specific.

### Form Controls

- **Style:** `1.5px solid var(--border)` border, `--radius` corners, `var(--bg-card)` fill, `Newsreader 400` body type, `0.6rem 0.9rem` padding, `min-height: 44px` (touch-friendly, the floor).
- **Focus:** border shifts to `var(--platform-accent)` (Commish Gold), plus a `0 0 0 3px rgba(212, 168, 32, 0.18)` gold glow. The trophy whisper applied to interaction.
- **Label** (`.form-label`): Teko 500, `0.9rem`, uppercase, letter-spacing `0.06em`, `var(--text-muted)`. Sits tight against the control (`margin-bottom: 0.3rem`).
- **Disabled:** `var(--bg-muted)` fill, `var(--text-muted)` text.

### Navigation

- **Navbar** (`.navbar.navbar-dark`): `var(--purple-700)` (Council Purple) fill, `1px solid var(--purple-800)` bottom border. The dark editorial chrome that anchors every page.
- **Brand** (`.navbar-brand`): Teko 700, `1.25rem`, uppercase, letter-spacing `0.04em`, Pressroom Bone color, with brand mark image at 28px. The full lockup (head mark + bone wordmark) renders at every width; only ≤350px does the wordmark yield to the head mark alone. Hover does not shift color: the brand wordmark is a masthead, not a CTA, so the Trophy Rule keeps gold off it (no color hover, no gold halo). Cursor change carries the affordance.
- **Nav Link**: Teko, uppercase, letter-spacing `0.08em`, `var(--bone-mute)` color at rest. Hover brightens to `var(--gold-light)`. Active goes `var(--gold)` with a `2px solid var(--gold)` underline rule beneath. Keyboard focus paints a `2px solid var(--gold-light)` outline with `2px` offset (the canonical CCC focus ring) so keyboard users see the same target the mouse does.
- **Solo-Game Hoist** (`.navbar-solo-game`): when a member is joined to exactly one game, that game's switcher link sits in the bar itself below `lg` (right-aligned beside the toggler, 44px touch floor) instead of inside the hamburger; its collapse copy hides below `lg` so the link renders once per breakpoint. Same nav-link voice — no pill, no extra chrome. With 0 or 2+ joined games the switcher lives in the collapse as usual.
- **Club Links** (`.nav-item--club`): for members, the switcher list ends with the club's two pages, "Tribune" (`/tribune`) and "Record" (`/records`), after the rooms. Same nav-link voice as the games, text only: no icon on any bar link (adding glyphs to the rooms would be navigation overload; the admin link's gear stays, the one thing that tells the Commish's desk from his own account). On desktop the brand's faint bone hairline repeats before Tribune so rooms and club pages read as two groups; in the mobile collapse they stack under the rooms with no rule. Anonymous visitors see neither; the footer is their door to The Record (`tests/test_navbar_club_links.py`).
- **Member Chip** (`.nav-account`): the account toggle is avatar + name + `bi-chevron-down` inside a 1px bone hairline outline (`rgba(243,239,230,.22)`, `--radius`), so it reads as a menu rather than one more link. It carries no gold underline and no Bootstrap caret; hover, keyboard focus and the open state (`[aria-expanded="true"]`) turn the outline gold, and the chevron turns 180° (no transition under reduced motion). Desktop truncates the name at 12rem; the mobile collapse makes it a full-width row with the chevron alone on the right. The dropdown holds Profile, Change Password, The Wire (`bi-bell`, to `/app`; shown to every member, on The Wire or not, since `/app` is also where a member turns it off or sends a test: the one Wire surface the `on_the_wire()` omission never touches; ADR-074), The Archive and Step Out.
- **Game Sub-nav** (per blueprint, e.g. `.game-subnav .subnav-worldcup`): a horizontal pill bar that sits under the navbar, scoped per game. The active pill carries the game's accent color via `--subnav-accent` plus its RGB triplet for translucent backgrounds. Each game must register its own `.subnav-<slug>` class with `background`, `--subnav-accent`, and `--subnav-accent-rgb`. The container is a semantic `<nav>` with `aria-label="<Game> section"` so screen-reader users hear the game context when the inline `.subnav-game-label` text is hidden on mobile. Pills carry the same `2px gold-light` keyboard-focus ring as nav-links.

### Auth Surface Composition

CCC auth surfaces split into two registers. The split is intentional: marketing-context surfaces serve users who haven't joined the Club yet (or are returning to it) and earn the brand re-introduction; logged-in utility surfaces serve members who are already inside the Club and just need the form.

- **Marketing-context (`.auth-page > .auth-panel-brand + .auth-form-panel`)**: split panel. Brand panel on the left at `md+` (council-purple gradient, brand mark, headline, games preview); form panel on the right (bone card on the Tribunal Black backdrop). Used by `login.html`, `register.html`, `forgot_password.html`, `reset_password.html`. The brand panel collapses on `<768px`; the form panel goes transparent so the body radial gradient bleeds through (`body.auth-page main` centers the card on the atmosphere).
- **Logged-in utility (`.auth-wrapper > .card.auth-card`)**: single bone card centered on the Tribunal Black backdrop, no brand panel. The Tribune voice carries through the glyph and copy inside the card (no eyebrow: the icon sits over the heading, never a label). Used by `change_password.html` and `profile.html`. Both surfaces are reached through the navbar dropdown after login; the brand re-introduction would be redundant.
  - **`.auth-card--letter`** is the left-aligned variant of the utility card for pages made of steps, carrying the Club Letter anatomy top to bottom (H1 → lede → steps/facts → one CTA → supporting line; no eyebrow since the 2026-10-08 rework, ADR-066); profile and change-password keep the centered default. Used by `/app` (the installable-app page, The Wire). Every `/app` panel a member can rest on names The Wire as the Club's push notifications in its heading, lede or status line (the transient "checking" excepted), and the one verb is "Turn on The Wire". The iPhone steps follow the iOS 26 share sheet (Share at the bottom center, View More, Add to Home Screen, with a "Tap ⋯ first" recovery for the Compact tab layout); any non-iOS browser not classed as desktop that can take push (Android Chrome, a narrow or touch laptop window) skips the steps and gets the button in the tab; one that cannot (an Android in-app WebView), or whose service worker never registers, gets the `nopush` panel ("open it in Chrome, or reload"), never the iPhone steps and never a "Checking" that does not end. Step numerals are Teko in Council Purple; the single CTA is the auth-page Trophy `.btn-primary`.
  - **The Notification Preview** (`.app-wire`, ADR-074 PR B): the member's real next push, drawn as a lock-screen banner in the Club's own tokens on the `tab`, `unsubscribed` and `subscribed` panels: a Council Purple screen (`--purple-900`, 14px radius, no shadow) holding one bone tile (`rgba(243,239,230,.94)`, 12px) with the app's own icon, "CCC" and "now" in small Teko `--text-secondary` as the chrome the phone draws, the title in Newsreader 600 on one line, the body under it. A depiction, never a nested card. The Teko label over it names the moment ("What lands: Saturday, Sep 5 · 11:00 AM CT", "Next on your lock screen: When Navy goes final"), a label over a value (ADR-066). The words are the sender's own (`games/<slug>/services/wire_preview.py` over the pure copy functions), else the real test dispatch; nothing is invented, and "from CCC" is never written. **The morph:** `#push-cta` and the subscribed panel's screen share `view-transition-name: wire-card`, so Allow turns the button into the notification (.36s, `cubic-bezier(.2,0,0,1)`); a browser without View Transitions gets the `app-swap-in`; **reduced motion** gets no morph and no rise, only the subscribed card's 150ms `fade-in` (push.js skips the view transition; every `::view-transition-*` animation is none; ADR-076).
  - **The Install Coach** (`.app-steps--coach`, `.app-coach`, ADR-074 PR B): each iPhone step carries a 1.2em glyph of the control it names (the share box, the chevron in a circle, the plus in a square, the phone), one 1.75 stroke in Council Purple, beside the Teko numeral. The pointer is a fixed Council Purple pill at the bottom center of the viewport (`--coach-x: 50%`, the one place to move it; `env(safe-area-inset-bottom)` above the bar), "Start here" in Teko with a `--gold-light` chevron, shown only on the Safari tab panel and the no-JS default, hidden in standalone and on every other state; it bounces twice toward Safari's Share (`coach-bounce`, .7s, after .5s) and rests. **Reduced motion:** no bounce. On Android, a quieter second button, "Install CCC on your home screen" (`.app-install`, the outline `.app-secondary`), sits under Turn on and is hidden until `beforeinstallprompt` fires.

Both registers share `body.auth-page` (the Tribunal Black radial-gradient backdrop) and `.card.auth-card` (the bone card primitive). The split is purely the wrapper: marketing surfaces wrap with `.auth-page > .auth-panel-brand + .auth-form-panel`; utility surfaces wrap with `.auth-wrapper`. A new auth surface picks one register and never both.

### Tables

- **Header** (`.table thead th`): Teko 500, `0.88rem`, uppercase, letter-spacing `0.07em`, `var(--text-muted)` text on `var(--bg-muted)` fill, `2px solid var(--border)` bottom rule.
- **Row hover**: `var(--bg-muted)` fill on `0.15s` transition.
- **Cell typography**: Newsreader, `0.92rem` (`.table` opt-in size).
- **Current-user row** (`.row-current-user`): tint-only highlight — the platform fallback is a gold tint; game tables override the tint color only (CFB crimson, WC red — red per the WC accent rank; Docket garnet, which in that room means "yours" and never an outcome). Never a side-stripe (the last one, Golf's, was removed 2026-07-20). The highlight is the user's own line in the standings; it should be subtle, not loud.

### Per-game primitives

Games define their own primitives for surfaces and patterns specific to that game (tier indicators, ceremonial slots, sub-nav accents, etc.). See each game's `DESIGN.md` — World Cup at `games/worldcup/DESIGN.md` codifies the three-primitive tier trio (`.wc-tier-dot` / `.tier-badge` / `.wc-multiplier-chip`), the `.wc-stat-card` Casual-Light reference, the `.wc-champion-banner` ceremonial dark surface, and the `.wc-eyebrow` variants; The Docket at `games/docket/DESIGN.md` codifies the `.docket-side` pick primitive, the `.docket-ledger-*` season-surface family, and the `.docket-verdict-banner` ceremonial dark surface (gated on a completed season, so the light room stays light).

### Eyebrow and Label Primitives

- **Eyebrow** — see §3 for the platform-foundation primitive. Quick reference:
    - **`.admin-eyebrow`**: Teko 500, `0.85rem`, `0.14em`, uppercase, `var(--gold)`. Admin masthead label on bone canvas.
    - Per-game eyebrow variants are documented in the game's own `DESIGN.md` (e.g., the WC `.wc-eyebrow` with its `-red` / `-gold` tonal variants).
    
    - **`.summons-eyebrow` / `.summons-dateline`** (the lounge, ADR-076): the same Teko 500 `0.85rem` `0.14em` label, gold for ◈ ceremony and `--info` bone-mute for ◇. The eyebrow heads a value (a record, the decree numeral, the meta row); the dateline carries the same facts under the summons line when the line is the headline.

    Reuse the matching primitive for a label that heads a value, list, paragraph or fold (game name, week, deadline, status), never one above a heading (The Eyebrow Rule, ADR-066). Don't invent a new "kicker" pattern.
- **Form Label**: see Form Controls above.

### Live Indicators

- **Live dot**: `0.5rem × 0.5rem` circle, `var(--live-red)` for in-progress games, `var(--live-green)` for completed wins, `var(--live-orange)` for warnings or attention. Always paired with text (e.g., "Live", "Final", "Locked"), never color alone.
- **Lives indicator** (CFB Survivor `.lives-indicator`): inline row of filled/hollow dots, one per remaining life. Filled = active; hollow = lost.

### Page Hero

- **`.page-hero`**: linear gradient from `var(--game-primary-dark)` to `var(--game-primary)` at `135deg`, `var(--text-on-dark)` text, `3.5rem 0 3rem` vertical padding, halftone-dot pattern overlay (`radial-gradient(circle, rgba(212, 168, 32, 0.06) 1px, transparent 1px)` at `24px` tile). The masthead band that opens game pages. Game palettes flow through automatically.
- Game-specific hero variants follow the `.page-hero.<game>-hero-grad` shape (e.g., World Cup's `.page-hero.wc-hero-grad` navy-+-red gradient documented in `games/worldcup/DESIGN.md`).

### Email: the Club Letter

An email is the club's letter, not a room (ADR-058). It arrives From "Corrupt Commish Club", so it wears club chrome the way the lounge does, and a game enters it the way a game enters the lounge (§1.6, ADR-049/052): through copy, state, and thin strokes of its own accent. One shell for every member email: `templates/email/letter.j2`, rendered only by `utils/email_layout.render_letter(Letter)`; games supply fields and module-built blocks, never markup, and the plain-text part is generated from the same fields.

- **Material:** 560px Pressroom Bone page, white card (`--radius` 8px) with the purple-tinted `--shadow-md`, Masthead Purple band carrying the 56px `seal-email.png` (raster only; Gmail drops SVG) and the gold Teko-stack wordmark, Chamber Purple footer ("Corrupt Commish Club · cccfantasy.com" + the membership line). Stacks that actually render: display `'Teko','Arial Narrow',Arial`, body `'Newsreader',Georgia`; one Google Fonts link for the clients that honor it.
- **Anatomy:** a 4px rule over the letter in the game's lounge accent (crimson `#C5050C`, garnet `#A63446`, the Pay Sheet's pen `#2439C8`, the CFP pool's teal `#0E6F68`; Text Secondary `#5A5470` on club business) → Teko-stack H1 in Council Purple, the letter's first line, which names the game and week when the letter speaks for one ("The Docket, Week 3: 5-3", "CFB Survivor, Week 4: picks are open"; no eyebrow above it, ADR-066) → greeting only on personal mail → lede → the **fact block** (a bone inset ringed `1px #E8E5F0`, label above value, at most three facts, the deadline first; never a side-stripe, never the hero-metric trio) → extras the CTA acts on → **exactly one CTA** (solid game accent with bone text; club business wears flat Commish Gold with Chamber text; gold never fills a game button) → one supporting line → footnotes (the "Settle the tab" strip, a text link that names its game).
- **Copy:** no em dashes, no emoji, "CT" never "CDT", one deadline formatter (`utils.time.format_deadline_short`), subjects read `{What}: {Game}, Week {n}` within 45 characters, game headlines read `{Game}, Week {n}: {what}`, results in words (Survived / Lost a life) never colour, each letter states its consequence once, the tab strip names its game.

- **The announcement's blocks** (the Commish's markup, `utils/letter_markup.py`): section heading (the H1's Teko a step down, ink), label sub-head, bold/italic, Council Purple underlined links, lists (a numbered list keeps its first number), a pull quote in large italic Newsreader between two short gold rules with its credit as a small label (no dash rendered), a callout in the bone inset, a short centered gold divider, and big numbers stacked one per row in the bone inset, never side by side as a hero-metric trio. Live boards render as `result_block`s.

Locked on rendered output by `tests/test_email_letter.py`, which also fails on any second `role="presentation"` / `<!DOCTYPE html>` outside the shell.

#### The desk letter

The second Club Letter shape (`docs/designs/unified-email.md`, the Tuesday Paper and the merged reminder): one letter that speaks for more than one game. Games still supply content only; the two blocks live in `utils/email_layout.py` and `render_letter` refuses a letter that breaks the rules below.

```
 masthead   (club, unchanged)
 rule       4px, Text Secondary #5A5470      (club business)
 H1         The Morning Line, Week 4         (the Paper's name and week)
 lede       Both boards are open. One sentence.   (the state opens it)
 ─────────────────────────────────────────── hairline
 section    CFB SURVIVOR · WEEK 4            (game accent)   <- sections in DEADLINE order
 verdict    Last week: Survived with Oregon. Two lives in hand. 27 of 31 still alive.
 inset      SURVIVOR LOCKS  Saturday, Sep 26 · 11:00 AM CT   (one fact inset per section)
 button     MAKE YOUR PICK                   (solid game accent, bone text)
 ─────────────────────────────────────────── hairline
 section    THE DOCKET · WEEK 4
 verdict    Last week: 6-2, 7 points. 4th of 31 sheets. Dana Whitfield went 7-1 and takes the $20 weekly purse.
 inset      THE DOCKET CLOSES  Sunday, Sep 27 · 12:00 PM CT
 button     OPEN YOUR SHEET
 ─────────────────────────────────────────── hairline
 tab strip(s)  one per owed game, section order (footnotes)
 footer     club band, "a member of the Corrupt Commish Club"
```

- **Blocks:** `game_section(slug, title, lines, deadline=, deadline_label=, button=, url=)` is one game's section, a mini-letter: hairline, the section head in the game's lounge accent (a label heading the section's lines, not an eyebrow over a heading), one paragraph per line, the one-row bone inset (the deadline through `format_deadline_short`), one solid game-accent button (`section-cta`, never `cta`). A spectator section (an eliminated Survivor member) passes no deadline and no button: section head and lines only. `rider_block(slug, sentence, link_label, url)` is the merged reminder's footnote: the tab strip's register, bold "Also on your desk.", the game's name, one sentence carrying that game's deadline, one accent text link, its only tap target.
- **Rules (locked in `render_letter`):** one section per game with something to say; one CTA per section and no club-gold button when any game button is present; sections in deadline order, undated sections last; `game_slug=None` chrome only when two or more sections render (a single-section Paper is that game's own letter: its headline, accent, subject). Subjects read `The Morning Line, Week {n}: {state}` within 50 characters, the Paper's one relaxation of the 45-character rule; the preheader carries the personal hook. One tab strip per owed game, in section order, after the sections.
- **Merged reminder:** the anchor letter is byte-identical to its single-game self (one `cta`, three facts, 45-character subject); the rider goes in `notes`, after the supporting line and before the tab strip, never between the deadline inset and the button. Subject and headline belong to the anchor.

Locked on rendered output by `tests/test_email_letter.py` (section 4), which keeps the single-CTA lock for single letters and adds the desk locks above.

#### The Tribune: the letter as page content

The third Club Letter shape (`core/tribune`; The Dateline Calendar, chosen 2026-09-24 on the decision page, seed `ccd3946d`): every sent `Announcement` is a back issue of the Commissioner's Club Tribune, read at `/tribune` (the calendar) and `/tribune/<id>` (one issue as printed). Members only, reached from the lounge line and the navbar's club links; no comments, reactions or read state; the platform's light world with no new token.

- **The calendar:** Teko 700 "The Tribune" masthead and a one-line Newsreader lede in `--text-secondary` over a 2px gold rule, then the weeks, latest first, in a 40rem column. A week head (`.tribune-week-head`) is Teko 600 1.5rem ink, "Week N" plus that week's Saturday as its dateline (Teko 500 .95rem, `--text-secondary`, from the Docket week math), on a 2px Commish Gold rule; sticky under the navbar at `top: 58px`, static at 575.98px. An entry is one link and no card (`.tribune-entry-link`): gold "No. N" (`.tribune-no`, `--gold-dark`) and the send date in Teko, the Teko 600 1.7rem headline in Council Purple with a 2px gold underline on hover and focus, the Newsreader deck in `--text-secondary` at 62ch; one `--border-light` hairline between entries. Letters with no week file last under "Between seasons". Empty state: "Nothing on the record yet." over "The first letter goes out when the Commish has something to say. It will be kept here, under its week."
- **The issue as printed:** `.back-link` and the issue line ("No. N · Week N, Saturday, Sep 19") over `.tribune-sheet`, a white card with `--shadow-md`, 12px radius at every width, 44rem. Inside, `.letter-page` (`templates/letters/page.j2`, rendered only by `render_letter_page`) is the letter without its shell: 40rem measure, the Teko 600 headline first (no eyebrow, ADR-066; issues sent before ADR-066 shipped keep theirs, frozen in `sent_page_html`, which is why `.letter-page-eyebrow` stays in `style.css`), in Council Purple clamped 1.9 to 2.4rem, the letter's blocks untouched, the one CTA a Teko text link on a 2px gold underline (`.letter-page-cta a`), never a button. The foot says the audience and send date, then the week around it, always: "Also filed under Week N: …", "Filed under Week N, the only letter that week.", or "Filed between seasons." Under the sheet, the walk (`.tribune-walk`): "‹ Earlier · No. N" and "Later · No. N ›" with their headlines in purple; "The first issue" / "The latest issue" at the ends.
- **The lounge line** (`_tribune_line.html`, under From the Commish): `.home-shell .tribune-line*` only. A hairline above, no card: gold Teko "Latest letter", the headline as a bone italic Newsreader link with a bone-mute underline, the `--bone-mute` Teko date, "All issues ›" in gold pushed right. Headline and date are one unit (`.tribune-line-issue`); on phones All issues takes its own row. Absent when nothing has been sent. Lounge classes and tokens only (the accent firewall).
- **The filing rule.** A letter files under the "Week N" its headline or subject names, else the club week of its send (`filed_week`), else between seasons.
- **The frozen-at-send rule.** `sent_page_html` and `week_number` are stored when the desk sends, so a live board reads as it went out (`flask tribune backfill` fills older rows).

Locks: `tests/test_tribune.py`; `tests/test_email_letter.py`'s shell lock (`templates/email/` holds only `letter.j2`, so the page shell is `templates/letters/page.j2`); `tests/test_lounge_accent_firewall.py`; `tests/test_design_p2_s2_3_1.py`, which reads the file's first 575.98px block, so the lounge line's phone rule lives in the Tribune section's breakpoint block at the end of `style.css`, not the HOME section.

#### The Record: every finished season, on the record

The club's permanent record (`core/records`, ADR-068), read at `/records`: the roll of champions, then one board per closed season, every finish as the season recorded it. Public like `/cfb/history`; reached from the navbar's club links beside the Tribune (members) and from the footer's one utility link (`.ccc-footer-link`, underlined, the anonymous door). The Tribune's reading-room register in the platform's light world with no new token, no new type step, no new radius; `.records-*` classes only, never `.tribune-*`.

- **The masthead and the roll:** Teko 700 "The Record" (`.records-title`, Council Purple, clamped 2.4 to 3.2rem) over a one-line Newsreader lede in `--text-secondary` (`.records-lede`, 60ch) on a 2px Commish Gold rule (`.records-masthead`), then a 40rem column. Each section head (`.records-head`) is Teko 600 1.5rem ink on its own 2px gold rule. The roll (`.records-roll-list`) is one link per champion, so a tied season lists each co-champion, and no card (`.records-champion-link`): the year and the game's short name in Teko 500 .95rem uppercase (`.records-line`), the year in `--gold-dark` at 600 (`.records-year`, before `.records-game`), the champion's name at Teko 600 1.7rem Council Purple with a 2px gold underline on hover and focus (`.records-champion-name`, 1.5rem on phones), the finish line in Newsreader `--text-secondary` (`.records-finish`); one `--border-light` hairline between champions. The name is the door: it links to that season's board and opens it.
- **The boards:** one `<details>` per season and division (`.records-board`; golf's two leagues are two boards of one year, ADR-075, headed by the game and the division's name), newest first, the first open. The summary (`.records-board-summary`) is the register's week head: Teko 600 1.5rem title in Council Purple on its own 2px gold rule, `--bg-page` behind it, the finisher count (`.records-board-count`, Teko 500 .95rem) with the icon system's chevron (`bi-chevron-down` as `.records-board-chevron`, `--gold-dark`, turned 180° when open); sticky under the navbar at `top: 58px` only while open, static at 575.98px. Rows (`.records-rows` > `.records-row`) are a three-column grid and never cards: place in tabular Teko 600 `--gold-dark` (`.records-place`), avatar and name in Newsreader ink (`.records-name`), the finish line right in `--text-secondary` (`.records-finish`, dropping under the name on phones); a `--border-light` hairline over every row, the first included. The champion's row (`.records-row--first`) wears the platform's tint-only convention, gold at 8%, the band reaching .5rem past the column each side and padding its content back in, so place and finish never touch its edge. Under each board whose room keeps a public archive of that season (`SEASON_ARCHIVES`; a members-only room page never qualifies, the page is public), one Teko text link on a 2px gold underline (`.records-archive-link`, "The season as the room keeps it ›"); the 2025 archive answers with its provenance line's link back (`.cfb-archive-provenance a`, `--cfb-bone-muted` on the midnight room, never the room's default link pigment).
- **The facts it prints:** competition rank as stored (ties share and gap); the recorded name always, the member's current name only when it differs ("now …", `.records-now`, Teko 500 .9rem `--text-secondary`); the avatar through `User.get_avatar()` on linked rows only, so the reigning champion wears the trophy and the admin the crown.
- **Empty state:** "Nothing on the record yet." (`.records-empty-line`, Teko 600 1.9rem) over "A season goes on the record the day its game closes it. It will be kept here, with everyone's finish." (`.records-empty-sub`, Newsreader, 48ch).
- **The rules it obeys.** No eyebrow above a heading (ADR-066): the year-and-game line labels a champion's name, a span inside the link, and no label sits over `.records-title` or a `.records-head`. The hijack seam: the route reads `models.records` and `games.registry` only, naming each room's archive by endpoint (`SEASON_ARCHIVES`), never importing a game.

Locks: `tests/test_records_page.py` (public and cacheable, roll before boards with the first open, avatar and current-name rules, the archive link, the empty promise, both entry points, the 2025 provenance link, the CSS section with its own phone block); `tests/test_eyebrow_above_heading.py`, which now walks `core/records/templates`; `tests/test_design_p0_side_stripes.py`, which walks every single-class rule in `style.css`, the Record's included, so the fold's marker is the icon system's glyph and no rule draws a leading edge.

## 6. Do's and Don'ts

Concrete guardrails. Each is forceful on purpose; the design director is in the room.

### Do:

- **Do** open every primary page with a Teko-display masthead, not a navbar that flows directly into content.
- **Do** use Teko for every heading, eyebrow, button label, table head, and navbar link.
- **Do** use Newsreader for every paragraph, body text, list item, and editorial caption.
- **Do** reserve the metal-gold gradients (`--metal-gold` / `--metal-gold-flat`) for primary CTAs and the active navbar button. Nothing else.
- **Do** use the brand-tinted shadow scale (`--shadow-sm/md/lg/gold`) on every elevated surface. Cards lift slightly at rest; a card that is a link lifts harder on hover.
- **Do** scope every non-platform color through a `body.game-<slug>` class. Game palettes layer on the chrome; they never replace it.
- **Do** use Pressroom Bone (`#F3EFE6`) as the page background. White (`#FFFFFF`) is for nested cards only.
- **Do** apply gold dividers (`border-top: 2px solid var(--gold)`) between major page sections when separation is needed, not colored side-stripes on cards.
- **Do** scope any light-foreground overrides needed on a game's dark-substrate primitive to that surface (e.g., `.wc-champion-banner .text-muted`). Bootstrap defaults will read black-on-dark without it; broadcasting `tbody td { color: light }` globally breaks the masked-by-Bootstrap rows on every other surface.
- **Do** keep button and form min-height at 44px or larger (mobile-first touch floor).
- **Do** cap Newsreader paragraph line length at 65 to 75 ch.
- **Do** carry the Eyebrow primitive (Teko 500, 0.85rem, 0.14em letter-spacing, gold, uppercase) over a value, list, paragraph or fold that needs a label; never above a headline (ADR-066).

### Don't:

- **Don't** use `border-left`/`border-right` greater than 1px as a colored accent on cards, list items, callouts, alerts, or table rows. The settled platform alternatives: state cards use a full `1px` border plus a 5–6% background tint (the `.card.border-success` / `-danger` / `-warning` / `-primary` rules already follow this shape), and current-user table rows use a background tint only (the last stripe, Golf's, was removed 2026-07-20). Structural gridlines (e.g., `.col-divider` between table column groups) are separators, not accents, and are exempt.
- **Don't** apply `background-clip: text` plus a gradient background (gradient text). The metal-gold gradient is for surfaces, never for type.
- **Don't** use `#000` or `#fff` as text or background colors. Tint every neutral toward the brand purple; chroma 0.005 to 0.01 is enough.
- **Don't** use Inter, system-ui, or any other font. Teko and Newsreader define the system; a third font is a regression.
- **Don't** use neutral-gray shadows. CCC shadows are purple-tinted by design; replacing them with `rgba(0, 0, 0, ...)` breaks the press-room atmosphere.
- **Don't** apply `--metal-gold` outside primary-CTA contexts. It is the trophy; decorating with it dilutes it.
- **Don't** introduce repeating identical card grids (icon + heading + text, same size, eight in a row). PRODUCT.md flags this as an anti-reference under "generic SaaS dashboards."
- **Don't** apply the hero-metric template (big number + small label + supporting stats + gradient accent) without justification. Listed in shared design laws as an absolute ban for SaaS cliches.
- **Don't** add a third top-level color outside CCC purple plus gold without scoping it under a game class. WC navy/red, CFB crimson, the Pay Sheet's pen blue only ever appear on `body.game-worldcup` / `body.game-cfb` / `body.game-golf` surfaces.
- **Don't** use `match.stage|title` in Jinja templates. Use the `stage_label` SSoT helper. (Documented gotcha in `CLAUDE.md`; surfaces as a typography slip.)
- **Don't** mock dark mode on light surfaces. The auth pages (Tribunal Black backdrop) plus each game's named ceremonial dark primitive (the World Cup `.wc-champion-banner`, The Docket's `.docket-verdict-banner`) are the platform-default first-party dark surfaces; otherwise bone-on-light is the default. **Carve-out:** a game may establish a *dark room* as its entire body substrate when its `games/<slug>/DESIGN.md` documents the choice and scopes it under `body.game-<slug>` only (never a global dark mode) — e.g., CFB Survivor's warm-midnight room (`games/cfb/DESIGN.md`). What stays banned is an *undocumented* third dark register. New game-scoped dark primitives, or a documented dark room, belong in the game's `DESIGN.md`. A *light* room may likewise re-paper itself only by documenting it: The Pay Sheet rebases four tokens (`--bg-page`, `--surface-card`, `--text-primary`, `--text-secondary`) under `body.game-golf` and nothing else (`games/golf/DESIGN.md` §6.2, `tests/test_golf_design_doc.py`).
- **Don't** use bounce or elastic easing on motion. No curve in the system overshoots, card hover included (ADR-076 retired its `1.56` peak); ease out with `var(--ease-out)`, `cubic-bezier(0.4, 0, 0.2, 1)` or a steeper exponential curve, and The Door with `var(--ease-door)` and `var(--ease-door-part)` (§4.5).
- **Don't** lift a card that is not a link. A hover lift says "click me"; a card that only holds content stays at rest (§4).
- **Don't** turn reduced motion into no feedback. Under `prefers-reduced-motion` the movement stops and the confirming fade or color change stays (§4.5).
- **Don't** use em dashes (`—`) or double hyphens (`--`) in UI copy, error messages, button labels, or any prose generated for CCC surfaces. Replace with commas, colons, semicolons, periods, or parentheses. (Carried from PRODUCT.md's Copy Discipline.)
- **Don't** add a navbar item beyond the joined-games list, the club's two pages (The Tribune, The Record) and the auth links. PRODUCT.md flags "navigation overload" as an ESPN/Yahoo anti-reference.
- **Don't** introduce a "Powered by" footer, trust badges, marketing-style hero aimed at strangers, or any platform signal. The site belongs to the club, not to a vendor. PRODUCT.md design principle #1.
