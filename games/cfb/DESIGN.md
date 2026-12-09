---
name: CFB Survivor Pool — Design Doctrine
description: Per-game design doctrine for CFB Survivor at cccfantasy.com. A dark-first room layered on the platform foundation (repo root DESIGN.md). Product philosophy, identity system, component doctrine, lounge + room architecture, implementation guidance.
extends: ../../DESIGN.md
colors:
  # Shipped tokens — these ARE the values in static/css/style.css (body.game-cfb block),
  # verified against code 2026-07-20. If doc and CSS ever disagree, the CSS block is the
  # runtime truth; fix whichever one drifted.
  #
  # Environmental midnight ramp (warm crimson-black; elevation = step UP the ramp)
  cfb-canvas: "#0E0A0C"        # page background / room backdrop (deepest)            --bg-page
  cfb-surface: "#150F12"       # standard cards, tables, structural surfaces          --bg-card
  cfb-raised: "#1E1518"        # elevated / active containers                         --bg-muted
  cfb-lifted: "#281D20"        # highest non-ceremonial elevation (overlays, sticky bars)
  cfb-midnight-hero: "#1A0B0D" # --game-primary-dark — the .page-hero gradient origin (5th ramp value)
  cfb-hairline: "rgba(243,239,230,0.08)"         # resting edge — the dark-mode "border" shadows can't draw
  cfb-hairline-strong: "rgba(243,239,230,0.14)"  # hover / lead-surface edge (two-step hairline scale)
  # Competitive identity (single hero color; pressure, not atmosphere)
  cfb-crimson: "#C5050C"       # --game-primary       — identity + interaction + hierarchy
  cfb-crimson-bright: "#E8282F" # --game-primary-light — hover; the ONLY crimson usable as text on midnight (large/bold only)
  # Editorial reading layer (bone/white as TEXT + contrast, never a body surface)
  cfb-bone: "#F3EFE6"          # primary body text on midnight (~16:1)                --game-accent
  cfb-white: "#FBF7F0"         # warm white — headlines, critical numbers
  cfb-bone-muted: "#B4AAA4"    # secondary copy (≥7.1:1 across the whole ramp)
  cfb-bone-subtle: "#938980"   # tertiary metadata (≥4.76:1 incl. --cfb-lifted; warm, never cool slate)
  # Survivor-state semantics (consequence + outcome; NEVER identity; aligned to platform live tokens)
  cfb-survived: "#64DBA0"      # alive / survived — platform --live-green
  cfb-lost-life: "#E63946"     # one life spent  — platform --live-red (distinct from identity crimson; AA as text on canvas/surface ONLY)
  cfb-eliminated: "#6E625F"    # out of the pool — warm ash (NEVER as text; background/border only, white on top)
  cfb-pending: "#9A8F88"       # unresolved      — muted warm bone (quiet, not alarming)
# The root DESIGN.md's typography block, restated verbatim: `impeccable context
# --target games/cfb/…` loads this file INSTEAD of the root one, so without it the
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
  # The room's own voice (§6.8 "numbers carry the tension"), as style.css ships it.
  critical-number:                 # .cfb-status-num: lives, survivors, the week; always labelled
    fontFamily: "'Teko', sans-serif"
    fontSize: "1.6rem"
    fontWeight: 600
    lineHeight: 1
components:
  button-game:                     # .btn-game under body.game-cfb
    backgroundColor: "{colors.cfb-crimson}"
    textColor: "{colors.cfb-bone}"
    rounded: "0.5rem"
    padding: "0.5rem 1rem"
  button-game-hover:
    backgroundColor: "{colors.cfb-crimson-bright}"
    textColor: "{colors.cfb-bone}"
    rounded: "0.5rem"
  team-chip:                       # .cfb-team-chip, a held or spent team; hairline-strong edge
    backgroundColor: "{colors.cfb-raised}"
    textColor: "{colors.cfb-bone}"
    rounded: "0.3rem"
    padding: "0.3rem 0.6rem"
---

# Design System: CFB Survivor Pool

> Specialization of the platform design system. Top-level doctrine (palette framework, typography families, elevation, motion, design laws, cross-game components) lives in the repo root `DESIGN.md`; this file is the authority for everything CFB. When working any CFB surface, read this file alongside the top-level `DESIGN.md` (the CLAUDE.md hard rule).
>
> **Status.** The CFB room shipped (PRs #85–94: dark foundation, five player screens, eight admin screens, test locks). The room is a sanctioned dark-room exception under the top-level `DESIGN.md` §6 carve-out ("a game may establish a dark room as its entire body substrate when its `games/<slug>/DESIGN.md` documents the choice"). The CFB-era **lounge** design (C1 in the transition plan) is pending; §8 is its contract. Sections describing unshipped surfaces are marked **FUTURE**.
>
> **Provenance.** Merged 2026-07-20 from Brad's six doctrine documents (Design Doctrine, Identity System, Component Doctrine, Lounge Architecture, Room Architecture, Implementation Guidance) + the original dark-first foundation doc + the shipped-code audit (`docs/design-spine-audit-2026-07-20.md`). Token values and metrics verified against `static/css/style.css`.
>
> **How to read this document.** It is a design contract, not a collection of suggestions. When it distinguishes principles from examples, preserve the principle; examples may evolve. When a proposed feature conflicts with this doctrine, prefer the interpretation that best preserves: survival clarity, weekly decision urgency, progressive scarcity, strategic consequence, field awareness, and the emotional weight of becoming the final survivor. The interface must never become a generic sports dashboard, sportsbook, fantasy-statistics product, or an administrative table with a dark theme applied afterward. It should feel like a private Saturday-night competition whose pressure increases as choices disappear and the field grows quiet.

---

## 1. Product Philosophy

**Canonical product summary.** CFB Survivor is a season-long game of progressive scarcity. Every player begins with two lives. Every week, an active player selects one eligible college football team to win outright. A winning selection advances the player; a losing selection costs a life. A team used during the regular season cannot be used again during that regular season; eligibility resets at the CFP phase. The weekly outcome is binary; the season strategy is not. The competition is solitary at the moment of choice and social in the awareness surrounding it. The field visibly thins; the interface quiets as it does; the champion feels inevitable and deliberate rather than lucky.

### 1.1 The game is progressive scarcity

Every week reduces something: available lives, unused teams, future flexibility, surviving players, tolerance for mistakes, and eventually the number of possible champions. A correct pick keeps a player alive but permanently removes that team from the player's regular-season options. A wrong pick costs a life. A second wrong pick eliminates the player. The field does not advance by accumulating points — it contracts through survival.

Football is the mechanism that creates this scarcity. **Scarcity is the product's organizing principle.** Do not design CFB Survivor as a sequence of isolated weekly picks; design it as one continuous season-long decision under increasing constraint.

### 1.2 The central decision

Every weekly decision simultaneously answers two questions:

1. **How do I survive this week?** — immediate and binary; the team wins or loses.
2. **What future flexibility am I sacrificing?** — strategic and uncertain; using a strong team now weakens future options.

The interface makes both questions legible without pretending there is a mathematically perfect answer. It helps the player understand the consequence of a choice; it never instructs them to optimize one variable at the expense of all others.

### 1.3 Weekly outcomes are binary; season strategy is not

The interface may clearly state: whether a pick was submitted, whether the deadline has passed, whether a team won, whether a life was lost, whether the player is alive, and which teams remain available. It must **not** falsely imply: that one team is objectively the correct pick, that cumulative spread should dominate early decisions, that historical rank movement reveals meaningful strategy, or that the season can be optimized through a single score. The game is strategically rich because no one indicator fully captures the quality of a decision.

### 1.4 Survival comes before optimization

A player cannot benefit from a strong tiebreak position after being eliminated. Cumulative spread matters — it has decided real seasons — but it is not the weekly objective. **Spread is the tax on short-term thinking, not the purpose of the game.** It reminds players that repeatedly choosing the easiest favorite carries a long-term cost. Keep it visible enough to support strategy, subordinate to the immediate need to survive. Therefore: do not visually present the lowest spread as automatically best, do not reward dangerous picks with celebratory optimization language, and do not let tiebreak information overpower survival information.

### 1.5 Team availability is the player's strategic inventory

The most important season-long resource is not a score — it is the set of teams the player has not yet used. Selection is irreversible once the deadline passes, so the unused-team pool becomes more valuable as the season advances. Two players with the same lives are not strategically identical when their remaining pools differ. Show the facts — which teams are used, which remain, when a selection locks, when the CFP reset changes eligibility — and avoid false precision (no invented "inventory strength" metric). The used-team ledger is not historical trivia; it is the material record of the player's strategic sacrifices.

### 1.6 Lives are permission to continue, not points

Two lives means survived without error. One life means active with no margin for failure — vulnerable, never styled as nearly-irrelevant or half-eliminated. Zero lives means eliminated; elimination is the true boundary. Communicate these conditions immediately, without requiring calculation. Do not convert lives into decorative badges detached from game state.

### 1.7 The field is a living organism

The collective contraction of the field is one of the game's most important stories: some players retain two lives, some fall to one, some are eliminated, eventually one remains. Aggregate field state (two-life count, one-life count, eliminated count, recent eliminations, survivors remaining) is the season's central narrative — not artificial analytics.

**Aggregate survival progression is meaningful. Personal rank movement usually is not.** CFB rank is a step function on a three-value ladder tie-broken by a float; individual rank-history charts, movement sparklines, and week-over-week position graphics imply more significance than the data supports. Do not add rank-history surfaces to make the product resemble another fantasy game. (This is a deliberate deletion relative to the WC lounge dossier, not an omission.)

### 1.8 The competition is solitary, punctuated by social awareness

The core act is solitary: review the slate, weigh the risk, choose a team, accept the consequence. But field awareness intensifies naturally across the season — late-season players care which teams others still hold, who has one life, and what outcome produces a sole survivor. Early-season design prioritizes the player's own decision; late-season design may give greater emphasis to the remaining field. The product should feel like a private decision made inside a shared pressure chamber.

### 1.9 The season has distinct psychological phases

The rules are stable; the psychology evolves. The interface should respond:

| Phase | Danger | Design emphasis |
|---|---|---|
| **Early — abundance** | Complacency; treating a pick as disposable | Make the pick, understand the deadline, team use is permanent. No endgame-style opponent analysis. |
| **Midseason — resource management** | Earlier choices begin constraining options | Comparing available teams, prior usage, the changing field distribution. Scarcity becomes tangible. |
| **Late — opponent awareness** | Matching vs. differentiating from other survivors | Who's left, remaining lives, used-team patterns, consequences of same-vs-different picks. |
| **Endgame — inevitability** | Noise | Quieter, concentrated. Remove modules; let remaining names, lives, picks, and consequences carry the weight. |

### 1.10 League rules that bind design

These are Brad's binding rulings (pre-launch audit, closed 2026-06-24) plus shipped mechanics. Design and copy must match them exactly — never claim more than the rules support:

- **Two lives**; second loss eliminates. One pick per week, win outright.
- **A regular-season team is consumed on use.** Championship weekend (Week 14 in 2026) consumes a regular-season team — intended. **Army–Navy week (Week 15 in 2026) has no pick** (Brad, 2026-10-02): setup steps over it, so every pool week keeps its calendar week's number (ADR-071). The **CFP reset** activates at week 16: any of the 12 playoff teams is pickable even if used in the regular season.
- **Missed pick:** the deadline surrenders the choice. Post-deadline autopick assigns the largest available favorite (consuming that team and its spread). Autopick is the safety net, not a substitute for the penalty — result processing covers active enrollments, not just picks, so a no-pick week costs a life when no pick could be assigned.
- **Canceled/postponed games = "No Contest" push semantics:** no life loss, counts as survived, spread excluded from the tiebreaker, team stays consumed, the week can complete.
- **Spread locks at first fetch** (Tuesday lines); manual admin entries also lock. **16.5+-point favorites are ineligible** — the spread is a survivor rule, never a wagering line.
- **Cumulative-spread tiebreaker is lifetime** (no CFP reset): the sum of each pick's signed spread from the picked team's side (a favorite's minus counts against you, an underdog's plus counts for you); **higher is better** because the harder road ranks above the safe one; a week's picks enter the total only once that week's deadline passes (a Thursday kickoff locks the pick, it does not settle the spread, and the standings must not leak a hidden pick through its spread); No Contest excluded. Ruled 2026-09-01 after Week 1 shipped the legacy ASC order.
- **Revival** only on a whole-pool wipe with all games decided; >1 picked-and-lost players revived; no-pick eliminations never revived. A sole remaining player at week's end is champion immediately (never revived).
- A season may conclude by tiebreak rather than a single natural survivor. The language of the result must match the actual mechanism — never say "sole survivor" when a tiebreak decided it.

---

## 2. Design Invariants

Permanent product truths. Future redesigns may change layouts, components, typography, animation, or technology; they must preserve these. When an implementation choice conflicts with an invariant, the invariant wins.

### 2.1 Survival state is immediate

Every visit must immediately answer: *Am I alive? How many lives do I have left?* No table inspection, icon decoding, or memory of last week required. If eliminated, say so plainly. One life: make the vulnerability clear without treating the season as over. Two lives: communicate margin without implying safety.

### 2.2 Every unmade pick is visually urgent

While picks are open and an active player has no valid pick, that state must be unmistakable — not discoverable only after entering the room, not buried below standings, not a small badge. On the room's landing page, the player's card outranks the standings when a pick is missing. The hierarchy should resemble:

> YOUR CARD
> You have not made a pick.
> [ Choose Team ]

The exact copy and component may evolve. The urgency may not. An unmade pick is the most important unresolved action in the product.

### 2.3 Every pick becomes irreversible at the deadline

The design clearly distinguishes selected, submitted, changeable, held, locked, and resolved states. No casual edit affordances after lock; never visually imply a locked choice remains negotiable. The moment of commitment carries weight because it permanently affects both survival and future availability.

### 2.4 Every weekly choice expresses present risk and future cost

Do not collapse the tension into a recommendation score. Do not imply the largest favorite is always correct, or the smallest spread strategically superior. Present the evidence. Preserve the dilemma.

### 2.5 The field must visibly thin

Players should always be able to understand how many remain active, how many hold two lives, how many are down to one, how many are out. The product must feel different when thirty players remain than when three remain.

### 2.6 Team scarcity must become more valuable over time

Early presentation may keep team history compact; mid/late-season presentation makes availability easier to inspect and compare. Show the facts; avoid false precision.

### 2.7 Critical state may appear in more than one place

CFB has fewer independent data dimensions than most fantasy products, so important information may appear in both the lounge and the room. **This is intentional controlled redundancy.** Both surfaces may show pick status, deadline, survival state, lives, survivor counts, and compact standings context. The distinction is not exclusivity — it is depth, purpose, and next action. A missed pick is more damaging than duplicated information; a confused survival state is more damaging than architectural purity.

### 2.8 The interface should quiet as the field narrows

Visual intensity does not increase because stakes increase. The strongest endgame expression is **reduction**: fewer modules, less decorative density, more space around consequential information. The final week should feel sparse, tense, and ceremonial — not busy.

### 2.9 The champion must feel deliberate

The conclusion reveals the path that produced it: survived every stage, lives remaining, teams used, final pick, how the field narrowed, why no other active player remains. Celebration emerges from evidence, finality, and reduction first. Since ADR-076 (2026-10-29) the champion's moment may also move, one authored sequence that may use particles or confetti in the room's crimson and bone (never gold), but it plays over the evidence, never in place of it (§6.14).

---

## 3. The Room and the Lounge

### 3.1 The axiom and the surfaces

> **The room is where you play. The lounge is why you return.**

This describes dominant purpose, not an exclusive division of data. Concretely, on this platform:

- **The lounge** is the platform home (`/`) — the club lounge, CCC purple/gold substrate, dominated by whichever game is live. Its CFB-era design is C1 work, governed by §8.
- **The room** is the `/cfb/*` cluster — the midnight substrate, §6's identity system, the five player screens plus admin.
- **The room's landing** is `/cfb/` — the standings/home experience ("The Survivors"), the player's primary orientation surface *inside* the room.

The room is operational: act, compare, inspect, verify. The lounge is orienting and social: notice, understand, remember, return. Both surfaces preserve critical survival and pick state (invariant 2.7).

**Substrate boundary (load-bearing).** §6's midnight identity governs the room only — the dark doctrine stops at `body.game-cfb`. The lounge keeps the platform's CCC purple/gold identity; CFB enters the lounge through **content, copy, state, and its lounge accent signature** (survival counts, lives, the summons, the verdict; since ADR-049 also the crimson panel wash/CTA fill via the platform's `--lounge-cfb-*` tokens and `.hl-panel--cfb` mapping — never `--cfb-*` room tokens, never room classes), never through substrate. This is the platform's lounge-vs-room architecture (CLAUDE.md; root DESIGN.md §1.6): substrate distinction between the lounge and a game room is by-design separation, not whiplash.

### 3.2 The room's landing page

The canonical CFB landing page is the standings/home experience. It is not merely a leaderboard. It answers, in order: *Am I alive? How many lives do I have? Have I made this week's pick? When does the decision lock? What is happening to the field? Where do I go to act?* When the active player has not made a pick, their card outranks the standings. Returning must feel immediately useful even when no new pick is required.

The walk in from the lounge is The Door (root §4.5, ADR-077 as amended by ADR-079): two doors part from a seam down the middle of the Survivor panel and the room is behind them, already in its place, as the lounge dims and falls back. Nothing in the room moves, and the door is the page's entrance: the cards' own load-in does not play behind it. It plays into every player page that opens on the crimson `.page-hero` band, and Back plays it in reverse. Midnight opens out of the lounge's dark, so this room's door is the quietest of the three.

### 3.3 The lounge owns orientation

The lounge summarizes: survival status, lives, pick status, time until lock, aggregate field health, recent eliminations or verdicts, commissioner voice, and the route to the next meaningful action. It may include compact standings. It answers: *Does the club need me? Am I still alive? Have I done what this week requires? How is the field changing? What happened since I last looked? Where should I go next?* It makes the competition feel present even when no action is required. It does not attempt to become the complete evidence surface.

### 3.4 The room owns participation and inspection

The room contains the complete versions: choose a team, review the slate, inspect spreads, confirm eligibility, see used and unused teams, understand lock state, review detailed standings, inspect weekly results, verify season history, understand championship conditions. The room must repeat critical status where omission could confuse — a player should never enter the room and have to search for whether they still need to pick.

### 3.5 Primary ownership, not exclusive ownership

| Fact | Lounge (summarize + route) | Room (complete + act) |
|---|---|---|
| Pick status | no pick / submitted, deadline, route to choose or review | current selection, eligible alternatives, submission controls, changeability, lock state, result |
| Standings | compact field view, top survivors, current user, life counts, recent eliminations, route to full | complete standings, cumulative spread, detailed picks, tiebreak context, history |
| Field progression | survivor count, two-life vs one-life distribution, notable change | complete player-level state, elimination history, the evidence behind the summary |
| Deadline | prominent summons + countdown | exact lock state integrated with the pick controls |

This overlap is purposeful reinforcement at the depth appropriate to each surface — never remove essential state from one surface to preserve theoretical purity.

### 3.6 Depth determines placement

The question is not "which page owns this fact forever?" but **"what version of this fact does the player need here?"** If the player only needs to notice, orient, remember, or return — the lounge may suffice. If they need to act, compare, inspect, verify, sort, or investigate — the room provides the complete version. Critical to survival or participation — it may appear in both. **The lounge summarizes. The room completes.**

---

## 4. Product State Model

### 4.1 Weekly states

The weekly experience is a progression of four canonical states. These labels are the product's conceptual vocabulary — use them consistently in code, tests, and doctrine (shipped UI copy may render friendlier labels, e.g. "Locked In"):

- **OPEN** — the week is active (since ADR-062 that means its lines have landed: a week opens on the spreads run that posts its first line, never before), the deadline has not passed, and the player has **no valid pick**. Emphasize: available action, remaining time, eligible teams, and the consequence of not acting. This is the highest-urgency state.
- **HELD** — a valid pick exists and remains changeable under the rules. Emphasize: the current choice, confirmation that the obligation is presently satisfied, remaining time, and that the selection is not yet final. Never imply permanent commitment before the actual lock; never celebrate a held pick — the team still has to play.
- **LOCKED** — the deadline has passed; the pick is final and unresolved. Emphasize: irreversibility, the selected team, game status, the transition from decision to consequence. Remove or clearly disable edit affordances; locked must not read as "broken."
- **VERDICT** — the game resolved and the consequence is known. State clearly: win or loss, whether a life was lost, updated lives, whether the player remains active, and the effect on the field. Factual and final — never obscured behind decorative celebration. **VERDICT arrives per game, not per week** (ADR-061, ruled 2026-09-07): a pick grades and its life settles on the scores run that decides its game, so on a Monday-game week the field shows Saturday's verdicts beside Monday's LOCKED picks. Only the week-level consequences (no-pick penalties, revival, completion, the recap letter) wait for the last game. A verdict can still be corrected before the week completes: the admin's new ruling reverses the pick's grade (the charged life comes back) and re-grades it under the corrected result, so a wrong final never leaves a life and a verdict disagreeing.

**Which week the room is about (ruled 2026-09-08).** The room and the lounge lead with the **reveal week** — the latest week whose deadline has passed and that has games — while it is unfinished, and with its verdict while nothing newer is open; the **pick week** (the active week while its deadline is ahead; since ADR-062 a week is active only once its lines have landed) is the one thing that never follows it. One resolver, `games/cfb/services/week_state.py` (§10.5), names the state: `open` (the pick week leads), `locked` (the reveal week leads, unfinished, nothing open yet), **`overlap`** (the reveal week leads while the pick week is open — a Monday-night or midweek game still pending after Tuesday's open), `verdict` (the reveal week leads, complete, nothing open yet), `none`. `overlap` is the fifth word in this vocabulary: LOCKED for the week the room is about, OPEN/HELD for the call that rides below it. Half a split is worse than none (2026-09-07: the hero said Week 2 above a Week 1 table) — every surface that names a week reads the same resolver.

### 4.2 Season states

- **PRESEASON** — explain the core rules, establish the first deadline, show that everyone starts with two lives. Create anticipation without pretending standings exist.
- **ACTIVE** — prioritize weekly action, survival status, team availability, field progression.
- **ELIMINATED** — unambiguous, but not exiled: eliminated players still follow the field, review history, see the champion, participate socially. The interface changes from participation mode to **observation mode** — never keep pick controls actionable.
- **CHAMPION** — one player remains under the rules. Distinct through clarity, space, and finality; shows the path of survival rather than generic celebration. May carry the season's one authored motion sequence (§6.14, ADR-076).
- **COMPLETE WITHOUT SOLE SURVIVOR** — if the season concludes by tiebreak, explain the deciding mechanism plainly. The language must match the rules (§1.10).

### 4.3 Player states

- **Two lives** — active, no losses yet. Tone: stable, not invulnerable. Never describe as "safe."
- **One life** — active, one loss recorded, next loss eliminates. Tone: vulnerable, still fully alive. Never styled half-eliminated.
- **Eliminated** — no lives, no further picks, may observe. Tone: direct, final, respectful. Never hidden behind a crossed-out row alone.
- **Champion** — the terminal winner under the actual rules. Tone: singular, evidenced, deliberate.

### 4.4 The Summons

The lounge's most important weekly module: it tells the player whether the competition currently requires something from them. It is the direct voice of the game, not a notification card, and it **evolves with the state of the week** — commanding when unanswered, confirming when held, acknowledging when locked, reporting when the verdict is known. It never becomes a static promotional banner. Full spec: §8.9.

### 4.5 Who's Left

The lounge's primary field-awareness module: the shape of the surviving competition without reproducing the standings interface. Its emphasis shifts with the season — broad counts early, life-distribution and attrition midseason, names late, the whole remaining field at the end. It makes the field feel alive and diminishing; it never becomes a decorative chart disconnected from actual players. Full spec: §8.10.

---

## 5. Decision Priorities

When designing or modifying any CFB surface, use this priority order:

1. **Preserve survival clarity.** Can the player immediately tell whether they are alive, how many lives remain, and whether this week changed that? If not, fix this before refining anything else.
2. **Surface the unresolved obligation.** Whether a pick is required, whether one has been made, when it locks. A missing pick dominates the page hierarchy.
3. **Support the decision.** Which teams are eligible, which are used, the matchups and spreads, what future resource is being consumed. No decorative data before these are answered.
4. **Show the field.** How many remain, how lives are distributed, how the field changed. Context — never a distraction from an unresolved pick.
5. **Preserve the season story.** Prior decisions mattered; the path from opening week to now is reconstructable; the champion's season can be replayed. History supports consequence and narrative — it does not exist merely because data is available.

### Governing principles

- **Atmosphere must serve comprehension.** Tense, private, nocturnal, consequential — but never at the cost of status, deadlines, controls, eligibility, or outcomes. Pressure comes from the decision mattering, not from the interface being hard to read.
- **Restraint is more powerful than noise.** Contrast, scale, spacing, and reduction before extra borders, badges, charts, gradients, animation, or copy.
- **Evidence before recommendation.** The game supports judgment; it does not replace it.
- **Consequence before celebration.** Show what happened, what changed, what remains — then celebrate where appropriate.
- **Controlled redundancy is acceptable.** Repeat critical state with purpose, adjusting depth to the surface (invariant 2.7).
- **The product must age with the season.** Week 1 and the final week share an identity, not a density. The season is a state machine; the interface acknowledges it.

---

## 6. Identity System

### 6.1 Visual character

> **Warm midnight, restrained crimson, ceremonial reduction.**

The identity is a private, high-stakes Saturday-night competition — most at home late at night, after games have finished, when results are settling and the surviving field is smaller than it was that morning. It supports urgency without becoming frantic, intensity without aggression, football without mascots, turf textures, stadium clichés, metallic gradients, or broadcast ornament. The design should feel deliberate enough to hold tension even when very little is on screen.

- **Warm midnight** — dark-first; the darkness feels warm, inhabited, atmospheric: a room after the lights are lowered, a stadium long after the crowd has gone. Never sterile charcoal that reads as developer tooling or a financial terminal; never absolute black across large surfaces. Nocturnal, not empty.
- **Restrained crimson** — the product's identity color: authorship, focus, tradition, commitment. Never a generic error color (§6.5).
- **Ceremonial reduction** — important states get stronger through subtraction: fewer competing elements, more whitespace, simpler borders, stronger type hierarchy. A locked pick feels final because fewer actions remain; a champion feels important because the field and interface have been reduced to one. Greater importance never requires more decoration. (Composition only: a terminal state's authored motion is §6.14's, ADR-076.)

**Platform fiction.** In CCC's editorial fiction (the Commissioner's Club Tribune), CFB is the Tribune's **survival desk** — the same newsroom as WC's light editorial desk, pointed at gridiron Saturdays and the weekly cut. The two desks' visual identities diverge hard on purpose: the midnight ramp is tinted *warm, toward crimson*, so the CFB room reads as its own night and never as WC's cool navy — two dark-leaning games must not both read "blue-dark." The descent through chrome is continuous: council-purple navbar → near-black sub-nav → midnight-and-crimson hero → midnight body → purple footer cap.

### 6.2 Dark-first doctrine

Dark is not an alternate theme; it is the canonical visual environment, scoped to `body.game-cfb` and stopping there (never the lounge, WC, Golf, auth, or shared chrome). **Dark-first does not mean low-contrast.** The interface must remain clear in dim rooms, bright mobile environments, low-quality displays, and reduced-brightness settings. Never rely on barely-perceptible differences between adjacent dark surfaces. Use darkness for atmosphere; use contrast for comprehension. **The room is dark, not dim.**

### 6.3 The shipped palette

The palette is deliberately narrow: four independent layers that must never collapse into one another. Assign color by semantic role, never by preference.

1. **Environmental substrate — the warm midnight ramp.** The room itself. Elevation = stepping UP the ramp plus a bone hairline, not a drop shadow.

   | Role | Token | Value | Purpose |
   |---|---|---|---|
   | Canvas | `--cfb-canvas` | `#0E0A0C` | page background, room backdrop |
   | Surface | `--cfb-surface` | `#150F12` | standard cards, tables, structural surfaces |
   | Raised | `--cfb-raised` | `#1E1518` | elevated / active containers |
   | Lifted | `--cfb-lifted` | `#281D20` | highest non-ceremonial elevation (sticky bars, overlays) |
   | Hero origin | `--game-primary-dark` | `#1A0B0D` | the `.page-hero` gradient start |
   | Hairline | `--cfb-hairline` | bone @ 8% | resting edge |
   | Hairline strong | `--cfb-hairline-strong` | bone @ 14% | hover / lead-surface edge |

   Use elevation sparingly and architecturally, never dashboard-like. If every panel is raised, nothing is.

2. **Competitive identity — crimson.** `--cfb-crimson` `#C5050C` (`--game-primary`) and `--cfb-crimson-bright` `#E8282F` (`--game-primary-light`). Crimson earns its force by contrast against the dark, not by volume: action, commitment, selection, "this is the active CFB layer." It may tint localized surfaces but must not dominate layouts — no large crimson containers, crimson page regions, or multiple competing crimson focal points.

3. **Editorial reading — bone/white as text and contrast, never a body surface.** `--cfb-bone` for body text, `--cfb-white` for headlines and critical numbers, `--cfb-bone-muted` for secondary copy, `--cfb-bone-subtle` for tertiary metadata. Reserve the brightest values for what matters most. Do not build large bone/white panels on midnight — a light card on the dark room reads as a hole punched in the page (the dashboard-island failure).

4. **Survivor-state — consequence, never identity.** `--cfb-survived` (green), `--cfb-lost-life` (bright red), `--cfb-eliminated` (warm ash), `--cfb-pending` (muted bone). Deliberately separate from the identity layer; status is the heart of the game and must stay scannable in dark conditions — never by hue alone (§6.7).

**Token strategy (how the room goes dark).** CFB does not invent a parallel surface-token set — platform components read `--bg-card`, `--border`, `--bg-muted`, `--text-primary/-secondary/-muted`, and the shadow scale. The shipped doctrine **rebases those platform tokens onto the midnight ramp under `body.game-cfb`**, and goes further than the platform tokens alone:

- Structural: `--bg-page`, `--bg-card`, `--bg-muted`, `--border`, `--border-light` → ramp + hairlines; `--text-primary/-secondary/-muted` → bone ramp.
- **Bootstrap base tokens** are rebased too (`--bs-body-bg`, `--bs-body-color`, `--bs-primary`, `--bs-primary-rgb`, `--bs-emphasis-color`, `--bs-secondary-color`, `--bs-border-color`) so un-styled Bootstrap components (accordion, list-group, dropdown, modal) don't punch white holes in the dark room.
- **The shadow scale is neutralized** to warm near-black — purple-tinted platform shadows are wrong on midnight, and shadows are near-invisible on dark anyway. Elevation is expressed by the ramp + hairline instead (the Elevation-by-Midnight Rule).

This keeps platform inheritance intact while flipping the room dark. Locked by `tests/test_cfb_dark_foundation.py`.

### 6.4 Contrast constraints (verified)

Computed WCAG 2.x ratios of each foreground against the ramp. These are use-constraints, not trivia — every value below binds where a color may appear as text:

| Foreground | canvas | surface | raised | lifted | Text-use constraint |
|---|---|---|---|---|---|
| `--cfb-bone` `#F3EFE6` | 17.1 | 16.5 | 15.6 | 14.2 | unrestricted |
| `--cfb-white` `#FBF7F0` | 18.4 | 17.7 | 16.7 | 15.3 | unrestricted |
| `--cfb-bone-muted` `#B4AAA4` | 8.6 | 8.3 | 7.9 | 7.2 | unrestricted |
| `--cfb-bone-subtle` `#938980` | 5.7 | 5.5 | 5.2 | 4.8 | unrestricted (tuned to clear lifted) |
| `--cfb-survived` `#64DBA0` | 11.4 | 11.0 | 10.4 | 9.5 | unrestricted |
| `--cfb-lost-life` `#E63946` | 4.7 | 4.5 | **4.3 ✗** | **3.9 ✗** | **as text: canvas/surface only** — place lost-red text on `--cfb-surface` or deeper (the shipped `.spread-badge` and destructive admin buttons sit on surface for exactly this reason) |
| `--cfb-pending` `#9A8F88` | 6.2 | 6.0 | 5.7 | 5.2 | unrestricted |
| `--cfb-eliminated` `#6E625F` | **3.4 ✗** | **3.2 ✗** | **3.0 ✗** | **2.8 ✗** | **never as text** — background (with `--cfb-white` on top) or border only |
| `--cfb-crimson` `#C5050C` | **3.2 ✗** | **3.1 ✗** | **2.9 ✗** | **2.6 ✗** | **never as text** — fill, border, and rule only, with bone text on top |
| `--cfb-crimson-bright` `#E8282F` | **4.5 ✗** | **4.3 ✗** | **4.1 ✗** | **3.7 ✗** | **large/bold text only** (≥3:1 large-text threshold; clears nowhere at 4.5:1) |

Verify contrast on every new midnight surface, including raised/lifted and the worst-corner pixels of the midnight→crimson hero gradient. Muted bone is support, never decoration.

### 6.5 Crimson is identity, not danger

The most important rule in the visual system, and CFB's one real color risk: crimson and the survivor lost-red are both reds, and a survivor pool's dominant event is losing.

**Use crimson for:** selected navigation, brand accents, primary CFB actions, active focus, key dividers, high-value labels, selected teams — the visual language of the game itself. A crimson button means "this is the primary CFB action," not "this action is dangerous."

**Never automatically use crimson for:** errors, missed deadlines, losses, elimination, destructive actions, invalid input, or system failure. Loss is carried *only* by `--cfb-lost-life` (the brighter, distinct red) and *always* with a structural cue: the hollow life pip, the `L` / `LOST A LIFE` / `OUT` label. Interaction is only crimson; consequence is only survivor-state. Danger is made explicit through direct language — "Pick required," "Deadline passed," "You have been eliminated" — never a red-tinted surface alone.

### 6.6 Semantic color roles — no traffic-light design

Do not reduce the product to green = good, yellow = caution, red = bad. That pattern is too simplistic for CFB's strategic ambiguity: a large favorite may be safer this week but strategically expensive; a one-life player is vulnerable but active; a locked pick is final but not yet good or bad. Color clarifies state; language explains; hierarchy prioritizes. The visual system represents state — it does not issue judgment beyond what the game actually knows.

- **Active/available:** neutral contrast + warm light text. Being alive is the default state, not a transactional success message — no bright green required.
- **Confirmed (held):** calm — subdued positive accent, check icon, direct status copy. Never victory styling; the team still has to play.
- **Locked:** finality through structure — lock icon, direct copy, removed edit controls, stable high-contrast presentation. Not grey alone (grey reads disabled/broken).
- **Win:** restrained positive accent. Relief and continuation, not completion.
- **Loss:** direct and consequential — explicit language + the life-state update. No excessive alarm styling.
- **Eliminated:** a terminal state, not a red version of an active card — direct language, reduced controls, transition to observer mode.
- **Champion:** space, singularity, finality, evidence. Never reduced to a color token.

### 6.7 Survivor-state semantics

| State | Token | Value | Meaning · emotional read | Constraint |
|---|---|---|---|---|
| Survived | `--cfb-survived` | `#64DBA0` | alive · confidence, continuation | — |
| Lost a life | `--cfb-lost-life` | `#E63946` | one life spent · pressure, setback | text on canvas/surface only (§6.4) |
| Eliminated | `--cfb-eliminated` | `#6E625F` | out of the pool · absence, closure | never as text (§6.4) |
| Pending | `--cfb-pending` | `#9A8F88` | unresolved · anticipation | — |

Primary consumers: `.lives-indicator`, the result chips, the outcome badges, standings outcomes, `.elimination-alert`, `.spread-badge` states, the `.cfb-verdict` top rule. State must survive without color — shape, fill, label, and position carry it (color-blind requirement).

### 6.8 Typography

The platform families are canonical and unchanged: **Teko** (display, labels, data, navigation), **Newsreader** (editorial reading). CFB's specialization is a register change, not a font change. Because the room limits color volume, typography, spacing, contrast, and composition carry more of the hierarchy and emotional pacing than on a light, color-rich surface.

Three registers, each with a distinct job:

- **Ceremonial** — the most consequential moments: section openings, major week titles, lock, verdict, elimination, champion, the final remaining field. Composed, authoritative, spacious. Larger scale, tighter wording, generous spacing. No theatrical effects: no chrome, bevels, outlines, glow, distressed sports lettering, or broadcast compression. Ceremony comes from confidence and reduction. The one exception is a terminal state's authored motion (§6.14, ADR-076); chrome, glow and broadcast styling stay out even there.
- **Operational** — pick controls, deadlines, table data, team names, spreads, lives, labels, buttons, states. Speed, clarity, compactness, reliable scanning. Legible at mobile sizes. **Tabular figures** where numbers align for comparison: countdowns, spreads, standings, week numbers, cumulative values. All-caps only for short labels (YOUR CARD, LOCKED, VERDICT, WHO'S LEFT, WEEK 8) — never large bodies of information.
- **Supporting** — explanatory text, secondary status, commissioner notes, helper copy, rule reminders. Quieter than operational but readable: **muted does not mean faint.** Concise, direct sentences — never a wall of instructions.

**Numbers carry the tension.** Survivor gameplay is numeric — lives, the week, rank, cumulative spread, survivor count, the deadline. Critical numbers should feel emotionally heavier than the copy around them, taking Teko display treatment normally reserved for headings. Not all numbers deserve equal weight: lives may be large and immediate; spread sits adjacent to the matchup; cumulative spread stays in the table; internal identifiers never appear. Every number gets a visible label or unmistakable context — never a bare "1" the player must decode (one life? first place? one week? one survivor?). Avoid decorative counters, tickers, and casino-style emphasis; typography makes numbers feel earned.

**Hierarchy is state-dependent.** The typical priority order — unresolved survival/pick state, primary action, lives + deadline, selected team or result, field status, standings, supporting explanation, metadata — shifts with the weekly state (OPEN leads with "You have not made a pick" + the action; VERDICT leads with win/loss + lives). A section title such as "Standings" must never visually overpower an urgent unresolved pick.

### 6.9 The Survivor voice (H1s)

User-facing CFB routes treat their H1 as Survivor-register editorial voice, not a literal route label — the Tribune spine localized to gridiron-Saturday attrition. This register is distinct from WC's civic-ceremonial cadence (Decree/Council); the two share an editorial parent and must not converge. **Shipped copy:**

| Surface | Shipped H1 |
|---|---|
| Standings / hub | "The Survivors" |
| Weekly results | "Saturday's Verdict" / cut weeks: "The Cut" (conditional) |
| Picks | "Your Week N Card" (the week moved in from the retired eyebrow, ADR-066) |
| My Picks | "Your Card" |
| Join | "Take Your Two Lives" |
| Champion moment | The champion's name (no H1 element; the name is the heading, with no eyebrow above it, ADR-066, matching the Docket's verdict banner) |
| Rules | "House Rules" (shared club idiom) |

Platform dispensations carry over: (a) dynamic interpolated H1s read functionally because the value carries the voice; (b) logged-in utility auth surfaces keep functional H1s; (c) **admin keeps functional H1s** (§7's Commissioner's Desk). A flat functional H1 on a routine player-facing CFB tab is a regression — if a title could belong equally to a spreadsheet, a sportsbook, or an admin console, rewrite it.

### 6.10 `.cfb-eyebrow`

The CFB contextual-label primitive (analog to `.wc-eyebrow`): small uppercase Teko metadata that heads a value, list, paragraph or fold — week, deadline, survivor count, status — and **never sits above a heading** (below). **Shipped metrics: Teko 500, `.8rem`, letter-spacing `.15em`, uppercase, `--cfb-bone-muted` default** (calibrated for midnight). One variant:

- **`.cfb-eyebrow-crimson`** (`--cfb-crimson-bright`) — active/competitive signal. Sanctioned but currently unused in shipped templates, and deliberately narrow: crimson-bright clears AA only at large/bold sizes (§6.4), so reserve it for *sizeable* active labels — a current-leader callout, a deadline banner — never a small routine eyebrow, where bone-muted carries the metadata. CFB adds **no** gold eyebrow variant (the Crimson-Ceremony Rule).

**Never above a heading (ADR-066, Brad 2026-09-24; closes the open question the Field raised).** No hero carries an eyebrow, on any tab: the H1 speaks, and a fact the eyebrow carried moves into the heading, the lead or the hero field line ("Your Week 4 Card"; "Week 4." opening the results lead; the archive year in the history field line; a week in the admin H1s, "Mark the Week 4 Results"). Nor does one sit over an in-page headline: the week lead, the season-standing cards (the viewer's "You" tag rides the headline), The Pool and the champion's name lost theirs ("One Remains" on the live champion hero and "One Remained" on the 2025 archive; Brad 2026-09-25, to match the Docket's verdict banner. The subtitle "CFB Survivor Pool Champion" and the archive's "1 remained" field line keep the fact). What stays is a label over something that is not a heading: "Picks Lock" over the countdown, "Your Standing Pick" over the held team, "Your Verdict" over the result, "The Spent Board" over its note, the Field's fold heads. The platform rule is root `DESIGN.md` The Eyebrow Rule; it is restated here because impeccable's `--target games/cfb` loads this file instead of the root one. Locked by `tests/test_eyebrow_above_heading.py`.

### 6.11 Copy voice

Direct, calm, consequential — a confident commissioner, not a marketer. Brief, human, unambiguous, grounded in actual game state.

**Good:** "You have not made a pick." · "Your pick locks Saturday at 11:00 AM." · "Alabama is held. You may change your pick before the deadline." · "Your pick is locked." · "Ohio State lost. You have one life remaining." · "You have been eliminated." · "Three players remain."

**Never:** "Let's go!" · "Time to crush it!" · "Oops!" · "Better luck next time!" · "Your squad is on fire!" · "Make your epic pick now!" — the game already contains drama; the interface does not manufacture it.

**Survivor lexicon:** survive, the cut, rivalry week, under the lights, the slate, last standing, hold your lives, survive and advance, outlast, the verdict, still alive. **Avoid:** betting language, fantasy jargon, gaming slang, mascot humor, hype, and **tactical/military framing** — the war-room mood is an internal north star only; no deploy/mission/command/tactical ever reaches user copy. The spread is framed as a survivor rule, never wagering.

**Commissioner voice** may be warmer and personal — reminders, rulings, weekly notes, dry humor ("Miss it and the Commish picks for you"). It reinforces rules; it never replaces them: a commissioner message must never be the only place critical state appears. The system must still state pick status, deadline, and consequence directly.

**Em dashes and double hyphens are banned in UI copy** — error messages, button labels, and any prose generated for CCC surfaces (the platform Copy Discipline; doc prose like this file is exempt). **Pluralization must be correct:** 1 life / 2 lives; 1 player remains / 2 players remain.

### 6.12 Labels and naming

Canonical labels, used consistently: **YOUR CARD · THE SUMMONS · WHO'S LEFT · THE ROOM · THE LOUNGE · OPEN · HELD · LOCKED · VERDICT.** Do not create multiple names for one state (saved/pending/entered/tentative/submitted) unless the underlying states genuinely differ. State language maps to actual behavior: if HELD means "exists but changeable," it means that everywhere.

### 6.13 Material rules

- **Borders and edges:** quiet and purposeful — the hairline scale is the edge system. Do not outline every card, row, chip, and container; excess borders make dark interfaces feel technical and crowded. Prefer spacing, tonal contrast, alignment, selective rules. A crimson rule is an identity moment, used sparingly — never default decoration.
- **Corners:** platform radii (`--radius` .5rem, `--radius-lg` .875rem). No separate shape language per component type; tables and dense comparison surfaces may run tighter; terminal states may drop containers altogether.
- **Shadows:** neutralized on midnight (§6.3). Elevation through ramp + hairline. Real shadow only for genuine overlay layers (dialogs, dropdowns); the one sanctioned glow is the selected pick's localized crimson (§7). Cards do not float.
- **Texture and imagery:** identity must not depend on texture. Acceptable: extremely subtle tonal variation, soft vignette, faint light falloff. Banned: turf, chalkboard, carbon fiber, brushed metal, stadium floodlights, smoke, sparks, helmets, generic football photography behind UI. Atmosphere comes from composition, color, typography.
- **Iconography:** one coherent style (shipped: Bootstrap Icons). Icons support recognition, never replace language — critical state always includes text ("Locked," not merely a padlock). No emoji or decorative sports symbols in state communication.
- **Team identity:** teams appear inside the product's environment — the product owns the room. Team name, abbreviation, and limited supporting color; no full team-color advertisements per matchup card; no high-saturation team colors across large surfaces. The shipped room is typography-based (no logos) and must remain fully usable that way; if logos arrive later they get consistent sizing, clear space, no effects, and legibility against dark surfaces.

### 6.14 Motion and countdowns

Motion is restrained and functional: clarify a state change, a selection, a new lock, an updated verdict. No continuous animation, pulsing countdowns, flashing warnings, or celebratory motion on ordinary actions. An unmade pick is urgent through hierarchy and language, not movement. **Terminal moments may be authored** (ADR-076, Brad 2026-10-29, a full rollback of "a brief transition; ceremony never depends on spectacle"): the champion, the member's own elimination and the CFP reset may each carry one authored motion sequence sized to its consequence. The champion's may use particles or confetti, drawn in crimson and bone, never gold and never emoji; the elimination's stays direct and respectful, never celebratory, never punitive; the CFP reset's says the slate is new. One per surface, never looping, never replayed on every visit unless the member asks, and the still state is the complete state. Respect `prefers-reduced-motion` per the platform policy (root DESIGN.md §4.5): the movement stops, the confirming fade stays, and the product is fully understandable without animation.

**The Observer's Seat** (the member's own elimination; ADR-078, Brad's pick from the 2026-10-30 overdrive pass over "The Last Light" and "House Lights"). The `/* -- The Observer's Seat */` block in `style.css`, `static/js/cfb-moment.js` (shared with the Clean Sheet), `games/cfb/services/moments.py`.
- **Trigger.** The first room view after the member's elimination is final: the week's outcome snapshot records it, or another member is sure to stand when the week completes (two lives, a graded pick, or a No Contest), because the DQ-1 revival needs a whole-pool wipe. Per-game grading puts a member out the hour the game goes final, so the second test is what lets the moment play on Saturday night instead of after a Tuesday game completes the week. A revival never plays it.
- **Where.** The member's Your Verdict on `/cfb/results/<week>` (where the verdict letter lands), and the landing's lead card while it is the week the run ended and lives ride its aside (`LOCKED` or `VERDICT`, never the overlap, where the weekly call's eliminated note already speaks). One record covers both pages: whichever opens first plays it. The lounge holds still. On the landing it waits for The Door: `html:active-view-transition` pauses its parts, so the door lands, the headline reads, then the turn plays.
- **The still state** (every later visit, and the end of the sequence). `.is-ended` on the card: a step down the ramp (`--cfb-surface`, the resting hairline) under an ash top rule (`--cfb-eliminated`, a border, never text), the last pip hollow, the label "Eliminated", and the closing line "Your run ends at Week N. The pool plays on." (it opens with the elimination push's own title, `run_end_line`). On both cards the line is the last row, under a hairline (`.cfb-run-end`): the card ends on it even where a phone wraps the lead card's lives below its text, and on the lead card it takes the place of "Week N opens with its lines." Only the verdict steps down: while the week still has games (`LOCKED`) the lead card keeps the week's pending rule and ramp, and only the viewer's line closes.
- **The turn.** In order, pip, word, rule, line, from `--cfb-run-start` (.65s: the card's entrance, its stagger, a beat). The last pip goes out, its survived-green fill closing to its center as the ring cools to ash (`--cfb-run-out` 700ms on `--ease-moment`, the door's cubic ease-out under its own name; on `--ease-out` the fill was 95% gone at 250ms and read as a blink). The label "1 life left" fades out and "Eliminated" in, one after the other (120ms from +400ms, then 200ms from +520ms; overlapped, two words in one cell read as neither). At +700ms the lost-red rule the card arrived with is wiped away left to right, uncovering the ash, as the raised surface fades off the card (`--cfb-run-turn` 500ms on `--ease-moment`; two pseudo-elements tracing the card's border box, so each corner is the card's own curve). At +1200ms the closing line's words rise 4px into their row (`--cfb-run-land` 300ms); the row and its hairline are there from the first frame, so it reads as a ruled slot waiting, never a gap. About 2.2s from load. Nothing animates layout.
- **Once.** The script posts `/cfb/moment/elimination/seen` when the first part begins while the card is seen (`X-CSRFToken`, `keepalive`) to the URL on the card, which carries the week it showed (`?week=N`); the server writes `CfbEnrollment.elimination_seen_week` only while that is still the week due, so a page left open across a re-grade that moved the run's end never files the new end as seen. It is a week rather than a flag so a later elimination after a revived one plays again. Every member already out when it shipped was filed as seen by the migration. Seen is the visible share, never `isIntersecting` (true at a one-pixel sliver whatever the threshold): 60% of the card in view, or, for a card taller than the viewport can hold that much of, 60% of the viewport. The observer steps every 5% of the card, because it calls only on a step and a tall card's share stops moving once it fills the viewport; at 5% a step lands past the viewport floor for a card up to eight viewports tall. A card out of view before its first part begins (below the fold at load, scrolled past in the .65s beat, or after a turn ran unseen before the script looked) is rewound to the start and held, so the turn plays whole the next time it is seen and is recorded only then. The hold is the stylesheet's (`[data-moment-held]` pauses the parts, and the rewind is a seek): `play()` or `pause()` would take the parts from CSS for good, so a card released while The Door is still running would turn under it. The parts never wait on the script: without it (a failed load included) they still play to the still state and nothing is recorded, so the moment waits for a visit that has it.
- **Fallback, reduced motion, no JS.** The parts sit in `@media (scripting: enabled) and (prefers-reduced-motion: no-preference)`. Under reduced motion the card arrives in its still state and the new word and the closing line confirm with the opacity fade at `--motion-feedback` (`cfb-run-settle`, which also tells the script it played). Without script: the still state, nothing recorded. A browser without the Door simply plays it on load.
- Locked by `tests/test_cfb_elimination_moment.py`.

**The Clean Sheet** (the CFP reset; ADR-081, Brad's pick from the 2026-12-04 overdrive pass over "Struck Off" and "The Walk-In"). The `/* -- The Clean Sheet */` block in `style.css`, `games/cfb/templates/cfb/_cfp_reset.html`, `static/js/cfb-moment.js`, `games/cfb/services/moments.py`.
- **Trigger.** The first room view by a member still standing while the room is in the season's first playoff week (the week open for picks, else the week it leads with) and the field is entered (`CfbTeam.cfp_seed`). Never for a member who is out, never from the second round on (the reset is no longer news, and "none of the twelve is spent" stops being true).
- **Where.** The landing (where the Bootstrap playoff card stood, above the weekly call) and the pick page (above the first round's board). One record covers both: whichever opens first plays it. Your Card carries the same card still, never the moment. The lounge holds still. From the second round on, the landing and Your Card carry one line instead (`.cfb-reset-note`).
- **The still state** (every later visit, every other viewer, and the end of the sequence). `.cfb-reset`, the raised surface under a crimson top rule (the identity moment): "The board resets." (the h2; nothing above it), the count "12 open", one line that says what the reset means for this member ("None of the twelve is spent: the N you used in the regular season are yours again. A team picked in the Playoff is spent for the rounds after. K have a first-round bye."), and the field in seed order as a tile grid, each team this member spent marked "Spent Wk N" on its line (the mark drops under the name before the name breaks). A member who is out, or a visitor, reads the field with no marks and a general line. Restored by reset is its own reason (§9.9's lenses stay distinct): the mark is a fact, never a value grade.
- **The turn.** The member's regular-season card (`.cfb-reset-before`: "Your regular season", "N spent", one line, every spent team in ash on the field's own grid with its week) rides over the field, absolutely placed so the card is always the field's height and nothing shifts on any visit. From `--cfb-reset-start` (.65s) + 250ms, one crimson rule (the right edge of a card-wide `::after`, slid in by `transform`) crosses the card left to right in `--cfb-reset-wipe` (900ms) on `--ease-moment`; the sheet is clipped away behind it (`clip-path: inset(0 0 0 X%)`) and the field uncovered in front (`inset(0 X% 0 0)`), one duration on one curve from one start, so the rule is always the seam. The rule fades in its last 120ms. Then the restored names warm from ash to bone in seed order (`--cfb-reset-warm` 400ms on `--ease-out`, 90ms apart, `--i` on the tile), and the count rises 4px into place 450ms after the wipe (`--cfb-reset-land` 300ms). About 2.2s from load at three restored teams. Nothing animates layout.
- **Once.** `static/js/cfb-moment.js` (the Observer's Seat's script, generalized to every `[data-moment]` card by its part prefix) holds it offscreen, rewinds and plays it whole when 60% of it is seen, pauses it through The Door, and posts `/cfb/moment/cfp-reset/seen` (`X-CSRFToken`, `keepalive`) when the first part begins in view. The server writes `CfbEnrollment.cfp_reset_seen` only while the moment is due; a flag, because the enrollment is the season's and the reset comes once a season.
- **Fallback, reduced motion, no JS.** The sheet is `display: none` outside `@media (scripting: enabled) and (prefers-reduced-motion: no-preference)`, so without script, or under reduced motion, the card arrives in its still state; under reduced motion the count and the restored marks confirm with the opacity fade at `--motion-feedback` (`cfb-reset-settle`, which also tells the script it played). Without script nothing is recorded.
- Locked by `tests/test_cfb_reset_moment.py`.

Countdowns stay calm and precise: clear units, stable alignment (tabular figures), direct deadline copy. Pair relative time with the exact deadline where practical — "Locks in 3h 18m · Saturday, 11:00 AM." No ticking layout shift, oversized digital-clock styling, red flashing numerals, or second-level urgency hours before action is required. Urgency escalates through hierarchy as the deadline approaches (stronger placement, primary action adjacent, nothing competing above it). When the deadline passes, the component immediately becomes lock state — never a stopped "0m" timer.

### 6.15 Prohibited visual directions

Do not turn CFB Survivor into any of the following:

- **Sportsbook** — betting slips, odds-board density, neon price movements, market arrows, wagering language, ticket layouts. Spreads are strategic evidence, not betting products.
- **Broadcast package** — metallic gradients, 3D logos, lower-thirds, animated score bugs, stadium-light effects, TV clichés. A private competition, not a live broadcast.
- **Generic fantasy dashboard** — dense KPI rows, arbitrary charts, trend lines without meaning, metric cards for every number, equal-weight modules. CFB has a small number of meaningful states; give them room.
- **Ops-center / mission-control** — banks of readouts, glowing live panels, telemetry aesthetics. The trap a dark room invites most; refuse it.
- **Video game** — XP bars, level-up language, glowing achievements, arcade victory effects. (A terminal moment's authored sequence under §6.14 is not an arcade effect: it is the room's own crimson and bone, sized to a season, never a reward loop.)
- **Corporate admin tool** — sterile grey tables, generic blue actions, component-library defaults with no atmosphere.

### 6.16 Named rules

- **The Dark War Room Rule** — CFB is dark-first; midnight is the default body substrate; new CFB surfaces start dark and must justify moving lighter.
- **The Crimson-Is-Identity Rule** (the central CFB discipline) — crimson reads as school-color identity and interaction, never danger or loss. Loss is carried only by `--cfb-lost-life` with a structural cue; interaction only by crimson. State by structure + label, never color alone. (§6.5)
- **The Crimson-Pressure Rule** — crimson is pressure, not atmosphere. When several elements compete for crimson attention, *reduce* usage until emphasis is meaningful again. (The Field's shelf meters are the sanctioned many-crimson surface, §9.15: its conferences fold closed, so the crimson on screen stays one meter per conference until a reader opens one. The late field is the one exception: there the spent conferences open so the names show.)
- **The Elevation-by-Midnight Rule** — hierarchy through substrate depth before color: a deeper or raised midnight plus the hairline before any accent. Architectural, not dashboard.
- **The Crimson-Ceremony Rule (no gold in CFB)** — CFB does not adopt gold as a game-level ceremonial organizer; that is WC's move, and a dark room reaching for gold would read as WC. CFB's ceremony is crimson restraint on midnight. Platform gold stays where the platform owns it as *chrome* (the navbar CTA, platform focus rings outside the room, and the lounge's shared frame — the seam, the seal band, the eyebrow glyphs); CFB never introduces gold into its body or ceremonial surfaces — including the champion state, whose strongest signals are space, singularity, finality, and evidence, not color. **Since ADR-052 (2026-08-19) this extends to the CFB lounge panel buttons: "Enter the Room" and "Choose Team" are solid crimson `.hl-cta`, not the former metal-gold `.cta-seal`, so CFB now uses no gold button anywhere — the lounge seal was its last carve-out.** (Shipped and test-locked: the hero dot overlay, admin masthead, and focus rings all went crimson; the lounge CTAs by `tests/test_lounge_cta_parity.py`.)
- **The Ceremony-by-Composition Rule** (renamed from Ceremony-by-Reduction by ADR-076, 2026-10-29) — because the room is already dark, ceremony cannot mean "darker." Endgame *composition* escalates through reduction: more negative space, less density, concentrated contrast, fewer modules. Endgame *motion* is no longer held still: a terminal moment may carry one authored sequence (§6.14), and the composition it lands on stays reduced.
- **The Traffic-Light Ban** — never green=good / yellow=caution / red=bad as the product's semantic system. (§6.6)

---

## 7. Component Doctrine

### 7.1 Purpose and philosophy

Components express product meaning, not reusable boxes. Every component answers at least one of: *What state is the player in? What action is required? What decision is being made? What has already been sacrificed? What changed in the field? What is now final? What should the player inspect next?* A component that displays information without clarifying one of these is suspect — the product does not accumulate modules because data exists.

The default component is quiet. Visual strength is reserved for unresolved obligations, changing survival state, locked decisions, verdicts, elimination, and championship. **A page has one clear center of gravity** — never an equal-weight card grid, never every module independently branded. Prefer fewer components, stronger internal hierarchy, deliberate spacing, meaningful state transitions. The same component may appear in lounge and room; its depth, density, and actions reflect the surface.

### 7.2 Shipped primitives

Doctrine grounded in the classes that exist. (R1 ruling, 2026-07-20: lead emphasis in CFB verdict surfaces is carried by **outcome color, not identity crimson** — ratified from the shipped implementation; see `.cfb-verdict`.)

#### The weekly call — `.cfb-pick-cta`

The room's summons: the strongest routine CTA, answering *what is my decision this week?* Crimson 3px top rule over an elevated midnight surface, concise typography, visible deadline (`.cfb-deadline`), the status row (`.cfb-status-row/-item/-num/-label`: lives + rank + spread), and the primary action. On the room landing it sits above the standings and must never be buried beneath standings, history, or explanatory text while picks are open. Player-card states it must support: no pick (action dominates), held pick (team + spread chip + Change Pick), eliminated ("Your season ended. The pool plays on." — no action), locked, verdict. It follows the pick week only; in the `overlap` (§4.1) it is the room's second panel — the week lead (below) first, the call second, the standings after both — still never beneath standings while picks are open. When nothing is open it is absent, never a stale "Picks lock <past date>" call.

#### The pick surface — `.team-pick-card` + the pick control

The most important interaction primitive: selecting a team should feel like making a decision, states escalating with commitment:

- **Resting** — available: surface substrate, subtle hairline, calm, clear team hierarchy.
- **Hover/focus** — possibility: half-step elevation, restrained crimson border lift, visible keyboard focus.
- **Selected** — commitment: structural lock-in + crimson perimeter + a localized crimson glow (**the one sanctioned glow in the room**) + stronger team weight. Never a subtle tint alone.
- **`.ineligible`** — cold and procedural (used, game started, spread restriction, deadline passed): reduced contrast, suppressed interaction, an **explicit reason** — never a raw opacity collapse (test-locked), never punitive.

The pick control distinguishes **choosing → holding → submitting → changing → locked** unambiguously. Selection alone never implies submission; the confirm bar (`.cfb-confirm-pick`, "Your Call") names the object of the action ("Submit Georgia," never bare "Submit"). After lock, no edit affordance remains — a disabled control without explanation is a bug, not a state. Confirmation copy is factual: "Pick confirmed" yes; "Great choice" no.

**The board and the bar (impeccable critique 2026-09-01, live Week 1 at 375px).** Three contracts, all test-locked (`tests/test_cfb_pick_board.py`):

- **The board is the answer set.** A game shows by default iff at least one side is pickable, or it holds the member's existing pick; every other game sits in the DOM behind `.cfb-board-rest`, a native `<details>` whose 44px summary reads "Show all N games" / "Show open games only". Hidden cards keep their reason chips verbatim (collapsed, never omitted), and the absence is stated above the toggle ("28 games have no open team this week: opponents outside the pool, favorites of 16.5 or more."). The disclosure opens by default when nothing is pickable, so the exhausted state still shows the whole slate. Board state is computed once in `games/cfb/services/board.py` (one precedence per side, one label dict shared by chips, legend, and pool ledger, a legend that is a **census** of what rendered rather than a phase list) and the template renders it; the card body is a macro so both halves of the board stay byte-identical.
- **Open rows have a positive treatment.** A resting open row carries an inset strong hairline; open vs out was a 1.10:1 background step and "open" read only as the absence of a chip. Inside an open card the non-pickable side is the opponent, not a peer: `.team-option-out.is-opponent` demotes it to a compact line under the 44px floor. The legend's Open swatch mirrors the resting row (raised + hairline), never a crimson the board does not show at rest. Chips (`.cfb-out-reason`) sit at the `.75rem` caption floor and speak member language: "Favored 16.5+", "Not a Pool Team", "Already Used", "Kicked Off", "No Game This Week".
- **The commit bar is sticky and names the team.** `#pickConfirmBar` pins to the viewport bottom on `--cfb-lifted` (the ramp's sticky-bar step) the moment a row is tapped, so the control follows the thumb (it sat ~6,900px below the first card, and a tap looked like a submission). Eyebrow "Your Call · Not Locked Yet" until the POST; "Your Standing Pick" while it shows the held team. The button is "Lock In {Team}" / "Change To {Team}" / "Keep {Team}"; "Clear" is a real deselect (back to the held pick, or an empty card), never an exit. Above the board a status strip states lives, the clock as relative + absolute ("Picks Lock in 3d 2h · Saturday, Sep 5 · 11:00 AM CT"), and the unresolved obligation with its consequence ("You have not made a pick. Miss the deadline and you get the biggest available favorite."), followed by the one rules line and the caption that says what a minus sign means.

**JS hooks:** the pick flow is driven by `data-team-id` / `data-game-card` / `.team-option`, plus `#confirmBtnTeam`, `#confirmEyebrow`, `#clearSelection`. Audit every `querySelector`/`data-*` hook before renaming any class; add CSS classes alongside JS-critical ones rather than renaming (platform template-restyling rule).

#### The spread — `.spread-badge` (`.favorable` / `.unfavorable`)

The custom-game signature (PRODUCT.md "custom games earn custom layers"), presented with deliberate restraint: a compact typographic chip, subdued contrast, secondary hierarchy — informed strategy, not active wagering. Neutral default; `.favorable` lifts toward survived-green, `.unfavorable` toward lost-red; sits on `--cfb-surface` so lost-red clears AA (§6.4). Consistent signed formatting (`-7.5`, `+3`); no unsigned ambiguity. No large chips, directional betting arrows, odds-board styling, or dramatic color shifts — players notice the spread when *deciding*, not when scanning.

#### Lives — `.lives-indicator` / `.life` / `.life.lost`

Survival at a glance: an inline row of pips, one per life. Held = filled (survived-green), confident; lost = hollow/outlined (ash), reduced; an eliminated row reads drained and quiet. Clean and geometric — no hearts (casual/game-y), no health bars or percentage meters (lives are discrete states, not continuous health), no stitched-football/yard-marker skeuomorphism (platform ban). State survives without color: fill + outline + position carry it. Compact text labels stay available ("2 lives" / "1 life" / "Eliminated" — never a bare "0").

#### Result chips — `.badge-survived` / `.badge-lost-life` / `.badge-pending`

The weekly verdict at chip scale: `SURVIVED`/`W`, `LOST A LIFE`/`L`, `PENDING`/`TBD`. Compact, high-contrast, text-readable. **`.badge-pending` is hollow (outline) by doctrine** — distinct from the filled survived/lost chips *by structure, not hue* (the Crimson-Is-Identity Rule applied to chips). A chip records consequence; it does not throw a party.

#### Outcome badges — `IN` / `OUT` (`.badge-eliminated`, `.badge-xs`)

Season position; administrative, not emotional.

#### The verdict family — `.cfb-verdict` (+ `.is-survived` / `.is-lost` / `.is-pending`), `.cfb-week-summary`, `.cfb-season-lead`, `.cfb-week-lead`

The room's raised information surfaces: `--cfb-raised` substrate, strong hairline, and a 2px top rule **colored by outcome state** — survived-green, lost-red, or pending-bone, never crimson (the ratified R1 contract: outcome carries outcome; crimson stays identity). `.cfb-verdict` carries the weekly result (team, matchup, score, outcome chip, lives consequence); `.cfb-week-summary` + `.cfb-summary-*` carry week aggregates; `.cfb-season-lead` opens My Picks with the season line. `.cfb-week-lead` (ruled 2026-09-08) opens the room landing with the reveal week while it is unfinished — the games still to play with their kickoff, the viewer's pick with its own W/L/TBD chip — or just settled with nothing newer open: the verdict word ("Survived." / "Lost a life." / "Eliminated." / "No pick."), the derivation ("Florida State beat SMU, 24–17."), and what comes next ("Week 2 opens with its lines."). Its top rule is pending-bone while games remain and the viewer's outcome color once settled; lives ride its aside only when no weekly call follows; it carries no pick control, ever. The panel's headline leads with the week ("Week 1: SMU at Florida State", "Week 4: 6 games to go", "Week 1: Survived.") and its first line opens on the state word ("Locked. Kickoff Monday, Sep 7 · 6:30 PM CT.", "Final. Florida State beat SMU, 24–17."); the hero above it is the H1 and the field alone, with no eyebrow in any state (ADR-066). Internal shape: headline → primary value → supporting context → optional action. These are the room's information-density model: editorial readability with operational structure — surfaces designed for decisions, not telemetry widgets.

#### The Cut — `.elimination-alert` + `.cfb-cut-*`

Elimination rendered cold and final: a full-container treatment — full lost-red border over a restrained lost-red tint, bone-white title with a leading lost-red icon (the side-stripe was migrated off; the platform ban holds). Administrative consequence, not spectacle: the emotional target is "your season changed," never an emergency-red alarm, never shame. The Cold-Elimination Rule. (It governs the weekly cut, the list of who fell. The member's own elimination is the Observer's Seat, §6.14: their verdict card steps down to the observer's register, once.)

#### The ceremonial endpoint — `.championship-hero`

The last-one-standing declaration (analog to WC's `.wc-champion-banner`), single-purpose — never a reusable dark card, feature panel, or weekly-result hero. Its distinction is **ceremony through reduction**: the lights stay on, the room goes quiet, one survivor remains. Composition: expansive negative space, reduced density, strong vertical rhythm, concentrated contrast, minimal chrome; the midnight atmospheric field with crimson-tinted gradient + crimson dot overlay; `.champion-name` (Teko 700 uppercase, `--cfb-white`, clamp within the platform ≤6rem ceiling), final record, `.champion-subtitle` (Newsreader, retrospective), `.prize-badge` (crimson).

**Render gate (strict):** only when the pool has a single survivor and no week is mid-grading: `season_state.champion_decided`, which the standings route passes as `is_champion_page` and the player card reads for its champion standing. Per-game grading puts a loser out before the week's revival rule has run, so one member left on a Saturday night is not a champion until that week completes (§1.10; Brad 2026-12-06, after championship Saturday named one early). The lounge's 'post' state waits for the same settle check (`season_decided`). Never speculative, mid-season, or contested. If a tiebreak decided the title, the language must say so ("CHAMPION — wins on cumulative spread"), never "sole survivor." No trophy overload and no gold. Since ADR-076 (Brad 2026-10-29, the full rollback of the old "no confetti, particles, or animated spectacle" line) the declaration may carry one authored motion sequence, and it may use particles or confetti drawn in crimson and bone (never gold, never emoji), sized to the season it ends; under reduced motion it renders still and complete. Victory still feels earned, inevitable, slightly lonely: the motion lands on the evidence, then the room goes quiet.

#### The hero — platform `.page-hero` + the `.cfb-hero` content system

CFB uses the platform `.page-hero` directly: crimson is `--game-primary` and warm midnight `#1A0B0D` is `--game-primary-dark`, so the default 135° gradient already resolves to the midnight-and-crimson "under the lights" band. **Do not author a `.cfb-hero-grad`** (held in shipped code; the only grep hit is a comment affirming the ban). CFB-scoped details: the halftone dot overlay is **crimson**, not gold (`rgba(197,5,12,.10)`, test-locked), plus a crimson accent line, ambient `.hero-glow`, and a `.lead` contrast lift.

`.cfb-hero` is a *content* modifier, not a gradient override: it carries the survivor-count field (no eyebrow, ADR-066) — `.cfb-hero-field` with `.cfb-count` ("N still standing") and `.cfb-count-cut` ("M cut") — answering "who is left standing?" in the masthead itself. Used on all five player screens.

#### Sub-nav — `.subnav-cfb`

Platform `.game-subnav` shape: background `#0a080f`, `--subnav-accent: #C5050C`, `--subnav-accent-rgb: 197,5,12`. The active pill feels *selected*, not illuminated; rest pills stay quiet bone-on-midnight; navigation orients and then disappears behind content. No per-route navigation languages. Shipped pill order (`templates/base.html`): Pick (only while `cfb_pick_target` is set), or in its slot The Slate (§9.16, while a week is open and the viewer cannot pick: a visitor, a member out of the pool, a non-member; never both) · Standings (also active on `/cfb/player/<id>`) · Results · The Field · My Picks (signed-in only) · 2025.

#### Current-user identity — `.cfb-you-tag` + row tint

The standings row carries a structural "You" tag plus a crimson tint (`rgba(197,5,12,.12)`) — identity never rests on tint alone, and the tint-only convention (no side-stripe) is the settled platform pattern for current-user rows.

#### The player card — `/cfb/player/<id>` + `.cfb-name-link` (shipped 2026-09-23)

The §7.4 "Player detail" surface, built: one member's season read by anyone in the club (public, like standings and results; keyed on the enrollment id, a stale season 404s). A record, never a decision surface: the masthead names the member (the dynamic-H1 dispensation) with the standing sentence ("Out in Week N. The season played on." once eliminated) and the `.cfb-hero-field` line (ordinal rank of the active field, calls, spread; the eliminated variant keeps to calls and spread); the `.cfb-season-lead` lead (Still Standing / Final Life / Eliminated / Last One Standing, third-person derivation, pips); the `.cfb-week-summary` record line (Survived · Lost a life · Pending, the third only when non-zero, counted from the ledger's rows so a missed-pick penalty is a life lost and a No Contest a survived week); the card table in the Field's grammar (`.cfb-field-table.cfb-card-ledger`: Week · Pick · Spread · Result · Lives, the `_field_lives.html` cell, `.cfb-auto-tag`, `.cfb-row-nopick` for a no-pick week, `.cfb-now-tag` on the lead row; the week column never wraps, and on a phone the tag drops under the label); the spent grid; and the open board as flat conference groups (the landing's Pool grammar, never the owner's accordion). No payment card (the nudge is the viewer's), no pick controls, no coverage planner.

**Visibility is one rule** (§9.9): a week shows a pick only once its deadline has passed; the open pick week is a single "Hidden until deadline" row for an active player, the owner included, and the builder drops open-week picks before any count or pool is derived so nothing leaks through the spent grid, the board's complement or the record line. The owner's own open pick lives on Your Card, which the card offers ("Review Your Card", a plain underlined link inside the derivation sentence, never a button; the page has no primary action). Both pages read one builder, `games/cfb/services/card.py`. The way back is the platform `.back-link`, re-derived bone-mute with a white hover for the midnight ramp.

**The name is the door.** Every member-name render site links to the card: `.cfb-name-link` in the room and on the admin desk (bone text with a bone-subtle underline at rest, so a thumb knows a door without a hover; the underline brightens on hover/focus, the focus ring is crimson; `color: inherit` so it sits on the You row), and the platform's `.roll-name-link` inside the lounge panel (the accent firewall forbids room classes there). The anchor wraps the name only; avatars and the You / Auto tags stay outside it. Prose sentences (the lounge's cuts sentence) stay plain; the room's Cut list, the Already Out list, the eliminated chips and the champion hero all link. Locked by `tests/test_cfb_player_card.py`.

#### Settle the Tab — `.settle-tab` (platform partial `templates/_settle_tab.html`)

The how-to-pay card for an enrolled, unpaid member (gate: `games/cfb/services/payment.py`, ADR-056). A platform primitive wearing this room's `.card` skin: gold top rule (money = CCC gold, never crimson — a friendly ask, not an alarm), its heading "You're in. Now square up." with no eyebrow above it (ADR-066), `.btn-game` (crimson = the primary action, §6.5) for the Venmo link with the amount and memo pre-filled, and the copyable Zelle number. Bill layout — the ask left, the rails right, stacking on a phone. Placement follows §7.1's one center of gravity: under the weekly call on the index, at the foot of the pick page, under the season lead on Your Card — never above a pick. Payment stays admin-confirmed; the card carries no self-mark.

#### The Commissioner's Desk — admin cluster (`.cfb-admin-*` + the A3-admin block)

Eight admin screens with their own register, doctrine previously recorded only in CSS comments, now canonical:

- **Admin keeps a functional H1** — a deliberate exception to the Survivor voice; the desk is operational.
- **The Crimson-Ceremony Rule applies to admin:** the platform's gold masthead rule + gold eyebrow + purple H1 become a **crimson rule and a bone-white H1** here, with no eyebrow (ADR-066 retired "The Commissioner's Desk" label; a week the page works on is in its H1). No gold on the desk.
- **The focus ring is crimson** on CFB admin surfaces, replacing the platform gold ring (re-derived for the midnight substrate).
- **Destructive actions are a restrained lost-red *outline*, never a filled red shout** (Cold-Elimination register), placed on `--cfb-surface` so lost-red clears AA.
- **Inputs sit a step *deeper* than their card** (canvas, not surface) so fields read as inset wells.

Administrative components identify the affected player, show current state, explain the proposed change, require confirmation for consequential edits, and record an audit trail. Never unlabeled icons for irreversible actions. Player-facing surfaces must not leak administrative language or controls.

### 7.3 Shipped vocabulary inventory

201 distinct `.cfb-*` class selectors ship in `style.css` (counted in selector position with comments stripped, 2026-09-24; The Field added 38), organized by family. This table is the map — inspect the CSS block for exact rules before styling adjacent work:

| Family | Classes |
|---|---|
| Hero content | `.cfb-hero`, `.cfb-hero-field`, `.cfb-hero-field-sep`, `.cfb-count`, `.cfb-count-cut` |
| Weekly-call status | `.cfb-status-row/-item/-num/-label/-total`, `.cfb-deadline`, `.cfb-eliminated-note`, `.cfb-wire-note` (The Wire nudge under a held pick, ADR-074: the deadline line's Newsreader in bone-muted, "Get a push notification the hour {team} goes final.", the link in bone with the name-link underline; omitted by the server for a member already on The Wire on any device, `on_the_wire()`) |
| Current-user / member link | `.cfb-you-tag`, `.cfb-name-link` |
| Pick / slate | `.cfb-holding/-team/-note`, `.cfb-slate-head/-count`, `.cfb-matchup`, `.cfb-kickoff`, `.cfb-team-name/-id`, `.cfb-home-tag`, `.cfb-at`, `.cfb-out-reason`, `.cfb-confirm-pick/-line`, `.cfb-empty-slate` |
| Verdict | `.cfb-verdict` (+`.is-survived/.is-lost/.is-pending`), `-team`, `-nopick`, `-matchup`, `-score`, `-outcome`, `-chip`, `-lives`, `-lives-label` |
| The Observer's Seat (§6.14) | `.is-ended` (on `.cfb-verdict` / `.cfb-week-lead`), `.cfb-run-end` (+`-text`), `.cfb-run-pip`, `.cfb-run-label/-was/-now`, `[data-moment="elimination"]` |
| The Clean Sheet (§6.14) | `.cfb-reset` (+`-field`, `-before`, `-head`, `-title`, `-count`, `-num`, `-line`), `.cfb-reset-seeds`, `.cfb-reset-seed` (+`.is-restored`, `-no`, `-body`, `-name`, `-note`), `.cfb-reset-spent` (+`-team`, `-week`), `.cfb-reset-note`, `[data-moment="cfp-reset"]` |
| Week summary | `.cfb-week-summary`, `.cfb-summary-stat/-num/-label/-sep` |
| The Cut | `.cfb-cut-title/-list/-player` |
| Field ledger (Standings / Results / player card) | `.cfb-field-table/-head/-week/-note`, `.cfb-card-ledger`, `.cfb-avatar`, `.cfb-cell-pick`, `.cfb-col-center`, `.cfb-pick-meta/-score`, `.cfb-auto-tag`, `.cfb-row-nopick`, `.cfb-nopick-note`, `.cfb-result-none` |
| Pick distribution | `.cfb-distribution`, `.cfb-dist-list/-item/-team/-count` |
| The Field page (§9.15) | `.cfb-hero--field`, `.cfb-field-tally/-tally-line/-num/-num-label`, `.cfb-field-hero-split`, `.cfb-field-hero-note`, `.cfb-field-intro/-intro-head/-board-head`, `.cfb-field-toggle`, `.cfb-field-conf` (+`.has-spent`, a `<details>`) `/-conf-head/-conf-name` (an `<h3>`) `/-conf-fact/-conf-body`, `.cfb-field-lines/-line` (+`.is-spent/.is-gone/.is-you`), `.cfb-field-team`, `.cfb-field-team-head/-team-name`, `.cfb-field-meter` (+`--conf`) `/-meter-spent/-meter-hold`, `.cfb-field-count/-sep`, `.cfb-field-caret`, `.cfb-field-unspent/-unspent-list`, `.cfb-field-spenders/-when/-out-note`, `.cfb-field-fold/-fold-head/-fold-fact`, `.cfb-field-th-long/-th-short`, `.cfb-field-row-pending`, `.cfb-field-bar` (+`--hero/--mini`) `/-bar-head/-bar-cell/-bar-key`, `.cfb-field-seg` (+`.is-two/.is-one/.is-out`), `.cfb-field-backed-list`, `.cfb-field-record`, `.cfb-field-foot`, `.cfb-field-link`, `.cfb-field-empty/-empty-line` |
| The Slate page (§9.16) | `.cfb-slate-roll/-roll-row/-roll-name/-roll-count/-roll-note`, `.cfb-slate-game` (+`.is-started`), `.cfb-slate-side` (+`.is-open/.is-neutral/.is-out`) `/-side-head`, `.cfb-slate-holders` (+`.is-all/.is-none`), `.cfb-slate-spent`, `.cfb-slate-empty/-empty-line`, `.cfb-slate-routes`; shares `.cfb-slate-head/-title/-count`, `.cfb-board-rules`, `.cfb-board-rest/-rest-note/-toggle`, `_pick_legend.html` with the pick board |
| Season / My Picks | `.cfb-season-lead/-main/-aside`, `.cfb-season-headline/-derivation/-lives-label`, `.cfb-ledger-total` |
| Week lead | `.cfb-week-lead` (+`.is-pending/.is-survived/.is-lost`), `-main`, `-aside`, `-headline`, `-line`, `-next`, `-pick` |
| Team pool / used | `.cfb-conf-count`, `.cfb-team-pool`, `.cfb-team-chip/-note`, `.cfb-used-grid/-team/-week`, `.cfb-now-tag` |
| Coverage | `.cfb-coverage`, `.cfb-coverage-grid/-item/-mark/-note` |
| Notes | `.cfb-spread-note`, `.cfb-board-note` |
| Join | `.cfb-join-rules/-form/-stake/-stake-row/-stake-copy/-stake-lead/-lives/-rule/-entry/-optional` |
| Admin | `.cfb-admin-masthead/-title/-sub/-chip` |

Five classes appear in templates with no CSS rule (`cfb-cell-player`, `cfb-cut-avatar`, `cfb-cut-name`, `cfb-pay-status`, `cfb-verdict-main`) — **treat as functional hooks until traced**; do not delete on sight.

Retired name: `.cfb-stat-card` (+ a CFB `.is-lead`) was planning-era vocabulary that never shipped — the verdict family (§7.2) is the real lead-surface system. Do not reintroduce the name.

### 7.4 Components sanctioned but not yet shipped (FUTURE)

Doctrine for surfaces later room work will build. Marked so nobody reads them as existing code. Shipped since this list was written and removed from it: the used-team ledger (the player card's spent grid and card table, `/cfb/player/<id>`, 2026-09-23, §7.2), Who's Left (§8.10) and compact standings (§8.11) in the lounge panel (ADR-049), the player detail surface itself (§7.2 "The player card"), and the field attrition visualization (The Field's "The Cut, Week by Week" table with its lives-split bar, `/cfb/field`, 2026-09-24, §9.15).

- **The deadline component** — exact date/time + relative countdown ("Locks in 4h 12m · Saturday, 11:00 AM"), repeated intentionally across player card, summons, room header, pick controls, compact lounge summaries. Urgency escalates by hierarchy (§6.14). At expiry it *becomes* lock state.
- **The survival status block** — larger life-state expression for card/verdict/elimination/champion views: state label + lives + concise explanation + next action ("ALIVE · 1 life remaining · Your next loss eliminates you."). Direct language; no euphemisms (inactive / season complete / out of contention) when the state is elimination.
- **Weekly state badges** — compact OPEN/HELD/LOCKED/VERDICT chips where detailed copy would be excessive. Sparing; shape/text/placement carry meaning, not a badge-color rainbow.
- **The matchup row** — compact slate alternative for scan speed on large slates: selectable region generous, spreads/kickoffs/status aligned, predictable heights. Cards vs rows is a deliberate density choice (§9.5), consistent week to week.
- **The team availability panel** — remaining inventory: grouped Available / Used / Unavailable (reason) / Restored-by-reset; optional search + filters (available-only, ranked, playing-this-week) only where they support a real decision. Never reduced to a bare count ("112 teams available" is less useful than whether the strongest realistic options remain).
- **Recent change module** (§8.13) — lounge orientation.

### 7.5 Component behavior rules

- **Confirmation and commitment.** Confirm where it reduces real error: irreversible submissions, immediate deadlines, commissioner overrides, destructive admin actions. Before the deadline, changing a pick stays simple; at the deadline, the *system* creates finality, not a dialog.
- **Alerts.** Reserved for information requiring attention, with distinct treatments: action required ("Pick required — choose a team before Saturday at 11:00 AM."), rule change ("Deadline updated…"), system problem ("Your pick could not be submitted. Try again. Your previous pick remains unchanged."), informational ("Playoff reset active…"). Never the same crimson alert for every message; never stacked alerts atop every page — persistent state lives in primary components.
- **Empty states** explain why and what's next; absence carries product meaning. "No pick has been submitted. Choose a team before Saturday at 11:00 AM." · "The full field remains alive." · "Week 1 has not been resolved." Never "Nothing here" / "No data." Stoic register: clear next steps when action is possible, calm closure when not; no playful emptiness, jokes, or over-encouragement. The message is: *the season continues.*
- **Loading** preserves layout and hierarchy (skeletons/placeholders, not content-area spinners); known survival state is never hidden while secondary data loads; unknown state renders as loading, never guessed (§10.10).
- **Errors** preserve trust: what failed, whether prior state is intact, what to do, whether the deadline is affected. "Your new pick was not submitted. Alabama remains your current pick. Try again before Saturday at 11:00 AM." — never "Something went wrong." A player is never left uncertain whether a pick was recorded.
- **Navigation and routing labels** say what the destination allows: Choose Team, Review Pick, View Full Standings, Inspect Used Teams, Review My Season. Never Learn More / Explore / Continue. One stable name per route — no standings/home/dashboard/overview drift.
- **Tabs** only for genuine peer sections; never to hide urgent pick state; persistent player status survives tab switches.
- **Buttons:** one primary per component; verbs with objects ("Submit Alabama," "Change Pick"); destructive admin actions never borrow crimson (§7.2 Commissioner's Desk).
- **Badges/chips:** compact state only; plain text where plain text suffices — a badge earns its container. No chip-fragmentation of reading surfaces.
- **Tooltips** are supplementary, keyboard/touch-accessible, and never the sole home of essential rules (why a team is unavailable, when the deadline is, whether a pick is locked).
- **Modals** sparingly (irreversible admin, unusual overrides, focused mobile inspection); the pick workflow is native to the page. Clear title, named action, keyboard support, focus return, no nesting.
- **Toasts** may confirm routine actions but are never the only confirmation — the persistent card/summons updates immediately.
- **Scores** serve the pick consequence; the selected game's score may be prominent, other games stay secondary. The room is not a live-score application. No provisional life changes while a game is in progress ("IN PROGRESS — Alabama leads Auburn, 21–17," never "You are advancing").
- **Exceptional games** (postponed/canceled) interrupt clearly and reflect the actual ruling (§1.10 No Contest): what happened, whether the pick remains valid, whether a repick is allowed, what deadline applies. Players never infer policy from schedule status.

### 7.6 State completeness

Every interactive component is designed for all relevant states: default, hover, focus, active, selected, submitted, loading, disabled, error, locked, resolved, unavailable. CFB is highly state-dependent — a polished default with unclear locked or error behavior is incomplete.

### 7.7 Responsive behavior

Components adapt by preserving meaning, not merely shrinking. Player card: unresolved action first, lives + deadline visible, history collapses. Pick card/row: team, opponent, spread, kickoff visible; selection target large; no hover-dependence. Standings: player, lives, official order preserved; secondary columns behind expansion; text never miniaturized; current-user row never hidden. Ledger: stacked chronological entries, not a miniature table. Who's Left: counts and names before decoration.

### 7.8 Component prohibitions

No components whose primary purpose is imitating another game: rank sparklines, generic KPI cards, betting tickets, player power scores, AI pick grades, unexplained confidence percentages, arbitrary heat maps, trend surfaces without meaningful dimensions. No card for every statistic, badge for every label, chart for every sequence, modal for every detail. The product stays small enough to understand — its depth comes from consequence, not interface volume.

### 7.9 Composition heuristic

Before adding or modifying a component, ask: What player question does this answer? Is the information urgent, strategic, social, or historical? Does the lounge need a summary, the room the complete version, or both? What changes across OPEN/HELD/LOCKED/VERDICT? What happens at two lives, one life, zero? Does this reveal product meaning or merely display available data? Can anything be removed without reducing comprehension? If unanswerable, the component is not ready.

Canonical composition orders — room landing: player card/summons → deadline + weekly state → compact field summary → standings → commissioner note → history. Room pick flow: player status + obligation → pick controls → slate → availability → standings/ledger → rules. Never a generic page title followed by buried state — the first meaningful component answers the most urgent question.

---

## 8. Lounge Architecture (C1 contract — historical basis; amended by ADR-049)

The CFB-era lounge was designed (C1) then built (C2) per the transition plan §5; this section is that contract. **Since the 2026-08-18 multi-featured rework (ADR-049), CFB shares the lounge as a co-headliner**: the full-page `_home_<state>.html` composition described below now lives as CFB's *panel* (`games/cfb/templates/cfb/lounge/_panel_<state>.html` + `_conv_card.html`) inside the composite shell — the greet is platform-owned, the tiles/second-bill/commish note are shell-owned, and the interior beats (summons, decree, Who's Left, standings) survive unchanged inside the panel. §8's content, hierarchy, beat, and copy rules still govern those interiors. **Substrate note (binding):** everything here describes content, copy, hierarchy, and state; the lounge's visual identity remains the platform's CCC purple/gold lounge system — §6's midnight room identity does not apply at `/` (§3.1).

### 8.1 Purpose

The lounge is the CFB player's primary orientation surface — visitable without a decision in mind, understandable in seconds: alive? lives? pick required? when does it lock? how has the field changed? what does the Commish want known? where next? It is useful before, during, and after the weekly pick — not merely a gateway into the room, and not a second room: no full slate, no complete ledger, no complete standings table. It summarizes the competition and gives the player a reason to return.

### 8.2 Controlled redundancy

The lounge may repeat critical room state (pick status, selected team, deadline, lives, lock state, verdict, compact standings context, field counts) — intentionally. The lounge presents the shortest useful version; the room the complete operational version:

> **Lounge:** You have not made a pick. Locks Saturday at 11:00 AM. [ Choose Team ]
> **Room:** complete slate, eligible teams, spreads, used-team state, selection controls, exact lock behavior, evidence.

Never remove critical state from the lounge because it exists in the room.

### 8.3 The four-beat state machine

The lounge is designed around OPEN → HELD → LOCKED → VERDICT. State affects hierarchy, copy, actions, component visibility, and density — the lounge visibly evolves as the week progresses; it is never a static layout with one badge swapped.

### 8.4 OPEN — the summons dominates

The highest-urgency lounge state: the player is active with no valid pick.

> YOUR CARD
> You have not made a pick.
> 2 lives remaining
> Locks Saturday at 11:00 AM
> [ Choose Team ]

Then: compact field state, compact standings, commissioner note if relevant, secondary context. Standings never sit above the unresolved pick; no hero image, welcome message, or field chart competes with the action.

### 8.5 HELD — settled but not final

> YOUR CARD
> Alabama is held.
> You may change your pick before Saturday at 11:00 AM.
> [ Review Pick ]

Calmer than OPEN; field and standings may gain weight because the obligation is satisfied; current pick and lock timing stay visible. Never "locked in" / "final" language before the deadline; never celebrate a held pick.

### 8.6 LOCKED — decision mode becomes consequence mode

> LOCKED
> Alabama vs. Auburn
> Your pick is final.
> Kickoff Saturday at 3:30 PM. *(or: Alabama leads Auburn, 21–17.)*

No Choose Team / Change Pick / Submit affordances, no orphaned disabled buttons. The lounge quiets; field, remaining players, and game status may become more prominent. One exception, the `overlap` (§4.1, ruled 2026-09-08): while this week's game is still to play and the next week has opened, the LOCKED summons keeps its register and carries the next week's call as its one action (`.summons-next`: a ◇ eyebrow naming the week, its lock time, the solid `.hl-cta` Choose Team — or the HELD Review Pick outline once that pick exists), because a missed pick is more damaging than duplicated information (§8.2). The panel's court line, seal key and Who's Left stay on the week the room leads with; only the endgame reveal note names the open week, whose picks it explains.

### 8.7 VERDICT — explicit consequence

> WIN — Alabama defeated Auburn. You advance with two lives.
> LOSS — Alabama lost to Auburn. You have one life remaining.
> ELIMINATED — Alabama lost to Auburn. No lives remain.

Win tone: relief and continuation, never championship styling. Loss: the life change is prominent; the player remains active. Elimination: transition to observation. Hierarchy: verdict → updated lives → field impact → who's left → compact standings → route to full results. The verdict is never buried in a feed or carousel.

### 8.8 Outer states

- **Preseason:** "THE SEASON OPENS THIS WEEK — Everyone begins with two lives. Choose one winning team before Saturday at 11:00 AM. Once used, that team is unavailable for the rest of the regular season." Primary action: Enter the Room. Anticipation without fabricated standings; player list, commissioner note, rules summary, first deadline. No empty charts or placeholder trends.
- **Eliminated:** "ELIMINATED — No lives remain. Follow the remaining field and see how the season ends." Routes: View Who's Left, View Full Standings, Review My Season. No pick controls, no pick urgency — but never hidden from the competition; the social relationship continues.
- **Champion:** the terminal lounge owns the page — sparse, ordinary modules removed. "SOLE SURVIVOR — Jordan is the 2026 CFB Survivor champion." (or, accurately: "CHAMPION — Jordan wins on cumulative spread."). Evidence: final lives, final pick, season path, weeks survived, final field state.

### 8.9 The Summons (anchor spec)

Near the top, state-transformed, concise enough to scan immediately: **state chip → one decisive sentence, with its dateline (◈/◇ The Summons · Week N) under it → one supporting line → one primary action.** The dateline sits under the sentence because the sentence is the headline (ADR-076, no label above a heading); on the verdict beat the same label stays above the verdict word, a value. It tells the player what is required, what has been done, what is now final, or what the result means. It never reads as an advertisement, and it never becomes a container for every weekly detail. The commissioner's voice may reinforce it ("Miss it and the Commish picks for you") but the system states deadline, status, and consequence directly.

### 8.10 Who's Left (social anchor spec)

The changing shape of the field, adapting by phase: **early** — counts only (active, two-life, one-life, eliminated); **midseason** — distribution, recent eliminations, current-user context; **late** — remaining names, lives, compact strategic context, route to full standings; **endgame** — the complete remaining field, names carrying the module. It becomes more personal as the field shrinks. No decorative donuts, meaningless trend arrows, arbitrary percentages, or overbuilt analytics — the module reveals the actual field.

### 8.11 Compact standings

Orientation, not reproduction: top active players, current user (with a separated row if outside the visible group — never force opening the full table to find yourself), lives, spread where relevant, and a clear "View Full Standings" route. Never outranks the unresolved pick, survival state, deadline, or verdict. May omit most eliminated players (recent cuts belong to Who's Left).

### 8.12 Commissioner presence

The lounge is the natural home of the commissioner's voice: reminders, rulings, deadline changes, weekly notes, club commentary. Notes rise in hierarchy when they affect eligibility, deadlines, postponed games, or pick rules; ordinary commentary stays secondary to the player's obligation. Important rulings persist until irrelevant; casual notes recede. Personality reinforces rules; it never replaces them.

### 8.13 Recent change (FUTURE)

A compact "what changed" module for returning players: "3 players lost a life in Week 7. 2 players were eliminated. 11 remain." Meaningful consequences only — never a generic activity feed. Orientation, not audit history.

### 8.14 Field progression

Compact aggregate progression is welcome (Week 1: 32 active → Week 9: 7 active; or stacked two-life/one-life/eliminated). It never competes with an unresolved pick. Banned: personal rank sparklines, decorative trend arrows, smoothed analytics, percentage-without-counts, synthetic "field-health" scores.

### 8.15 Routing

Every module routes toward a meaningful next action with specific labels (Choose Team, Review Pick, View Full Standings, Inspect Used Teams, Review My Season, Follow Who's Left). Route priority follows state: OPEN → Choose Team dominates; HELD → Review/Change Pick; LOCKED → Follow Game (in the `overlap`, the next week's Choose Team / Review Pick); VERDICT → View Week Results / See Who's Left; ELIMINATED → Follow the Field / Review My Season.

### 8.16 Density by phase; hierarchy by state

Density follows §1.9's phases: early = more summary, less player detail; midseason = strategic context (used-team implications, life distribution, recent cuts); late = opponent awareness (names, lives, current-user context); endgame = module reduction, final players + picks + verdict. Hierarchy per state follows §§8.4–8.8: the unresolved obligation always leads; everything else follows in the state's order.

### 8.17 Mobile and desktop

**Mobile** preserves the narrative order: summons/verdict → lives + deadline → primary action → who's left → compact standings → commissioner note → recent change → routes. Never opens with a decorative header, oversized navigation, or a standings table; the unresolved pick is visible without extensive scrolling. A sticky Choose Team action is acceptable only while no pick exists and the deadline is open, and it must not obstruct content or accessibility.

**Desktop** uses width for hierarchy and breathing room, not a multi-column dashboard: a primary column (summons/verdict/player card, compact standings, recent change) and a secondary column (who's left, deadline, routes); the Commissioner's Note runs full-width below the pair (C1 ruling 2026-07-20 — the platform's S2.1.2 lesson: long-form Newsreader in a thin rail breaks the 65–75ch line-length register). The unresolved action stays visually dominant. A lounge is composed, not tiled.

### 8.18 Empty, loading, error

- Before the first pick window: "Picks have not opened yet. Week 1 opens Monday at 9:00 AM." No eliminations: "The full field remains alive." No commissioner note: remove the component (no empty card). No movement: show current state, never manufacture a trend.
- Loading priority: survival state → pick status → deadline → current selection → field counts → compact standings → commissioner content → progression. Known status renders immediately; stable placeholders prevent layout shift; the page never briefly implies *no pick* or wrong lives while resolving — unknown renders as loading, never guessed.
- Errors preserve trust: "We could not confirm your current pick. Open the room to verify before the deadline." (never "No pick" unless known true) · "Standings are temporarily unavailable. Your pick and life status are unaffected." · A missing deadline is critical — never guess a time. If lounge and room data conflict, fail visibly; the room's canonical source wins (§10.5).

### 8.19 Accessibility

Semantic reading order matches visual priority (a screen reader meets: player state → unresolved action → deadline → field context → standings → commissioner note); never summons-first visually but last in DOM. Pick-state changes update persistent content and are announced; countdowns don't spam live regions. Who's Left and compact standings never distinguish two-life/one-life/eliminated by color alone.

### 8.20 Prohibitions

The lounge must not become: a duplicate room, a generic dashboard, a news feed, a social timeline, a chart gallery. No full slate or ledger replication, no every-standings-column, no personal rank-history charts, no redundant KPI cards, no engagement modules, no promotional content above the player's obligation. No module exists because another game has one — CFB has its own information shape.

**Heuristic:** does this help the player re-enter the competition quickly, reveal an obligation, summarize survival, show the field's change, or create a reason to return — understandable without full inspection, with a clear route when depth is needed? Then lounge. If the player must sort, compare deeply, inspect history, verify rules, or choose among the slate — room. Critical state may be both.

---

## 9. Room Architecture

### 9.1 Purpose and shipped screens

The room is the operational center: make the pick, evaluate eligible teams, understand what's spent, compare the field, review history, verify state. It supports deliberate action; it maintains one clear center of gravity even at depth. When a pick is required, the pick workflow is the room's primary purpose; held → current decision + flexibility; locked → observation; verdict → consequence.

Shipped screens and their doctrine anchors:

| Route | Screen | H1 | Anchors |
|---|---|---|---|
| `/cfb/` | standings/home (landing) | The Survivors | `.cfb-pick-cta`, standings table, The Cut, `.championship-hero` gate |
| `/cfb/pick/<week>` | the weekly decision | Your Week N Card | `.team-pick-card`, The Board slate, `.cfb-confirm-pick` |
| `/cfb/my-picks` | season ledger | Your Card | `.cfb-season-lead`, verdict list, team pool, used grid |
| `/cfb/player/<id>` | the player card (public) | the member's name | `.cfb-season-lead`, `.cfb-week-summary`, the card table (`.cfb-field-table.cfb-card-ledger`), `.cfb-used-grid`, the Pool groups; reached by `.cfb-name-link` |
| `/cfb/field` | The Field (public) | The Field | the spent board (`.cfb-field-line` + meter), the two folds (`.cfb-field-fold`), §9.15 |
| `/cfb/results/<week>` | weekly verdict | Saturday's Verdict / The Cut | `.cfb-verdict`, `.cfb-week-summary`, The Field table, `.elimination-alert` |
| `/cfb/join` | enrollment | Take Your Two Lives | `.cfb-join-*` |
| `/cfb/admin/*` | Commissioner's Desk (8 screens) | functional | `.cfb-admin-*`, A3-admin block |

The sub-nav reads Pick (while a week is pickable) · Standings · Results · The Field · My Picks (signed-in) · 2025 (§7.2). The core pick flow stays coherent and continuous — never spread across disconnected pages. The sub-nav's sections are peers; urgent pick state is never hidden inside an inactive section; persistent context (week, lives, pick state, deadline) survives navigation.

### 9.2 State model at depth

Same four beats as everywhere, at operational depth, with no contradictory actions across them: OPEN shows selection + submission; HELD shows current pick + change controls; LOCKED shows no editable controls; VERDICT explains result + updated state. The room header orients (week, survival state, lives, pick state, deadline/lock, route back) — the lead panel names the reveal week's state while it is unfinished or just settled (§4.1) — it is not a decorative hero: no oversized imagery, slogans, or promotional copy.

### 9.3 Canonical hierarchy

Player state → current obligation → deadline/lock → current pick or selection → eligible slate → used-team inventory → standings and field context → season ledger → rules and commissioner guidance. The current decision stays above historical inspection; a complete standings table never precedes an unresolved pick; rules, charts, and notes never overpower the selection workflow.

### 9.4 The pick workspace

Combines player status, confirmed pick, local selection, submission action, deadline — and **never makes the player guess whether a team was merely selected or successfully submitted**:

- **No pick:** "PICK REQUIRED — Choose one eligible team for Week 8. Your pick locks Saturday at 11:00 AM." then the slate + submission flow.
- **Held:** "CURRENT PICK — Alabama. You may change this pick until Saturday at 11:00 AM." Alternatives inspectable without losing sight of the confirmed pick.
- **Local change in progress (essential distinction):** "NEW SELECTION — Georgia. Alabama remains your confirmed pick until this change is submitted." Primary: Submit Georgia. Secondary: Keep Alabama. A click on a different team never silently replaces the confirmed pick; a failed change restores Alabama visibly.
- **Locked:** "LOCKED — Alabama vs. Auburn. Your Week 8 pick is final."
- **Verdict:** result + life consequence directly beneath (§9.7).

### 9.5 The slate

The complete set of relevant games, organized for decision-making, not a sportsbook board. Each entry (where available): team, opponent, home/away, spread, kickoff, ranking, eligibility, prior-use state, selection state. Grouping by kickoff window helps temporal risk; use the fewest groups that preserve context. Default sort is documented and stable — never reordered while the player is selecting. Density is a deliberate choice: cards when the slate is small and identity matters; rows when large and comparison speed matters; consistent between weeks. Do not overload cards with statistics — the room supports judgment, not a simulated analytics platform.

### 9.6 Selection → submission → change

Flow: select an eligible team → visible selected state → persistent summary updates → submit → server confirms → state becomes HELD. The persistent selection summary (above/beside the slate, or a restrained sticky panel on mobile) shows selected team, confirmed pick if different, submission state, deadline; it disappears or changes after submission and never remains an active control after lock. Submission confirmation persists on the page ("PICK HELD — Alabama is your Week 8 pick. You may change it until Saturday at 11:00 AM."); a toast alone is insufficient; the slate updates so the confirmed team stays distinguished; a later return reconstructs HELD from canonical data.

### 9.7 Locked, in-progress, verdict

Locked removes decision controls and reorganizes around consequence: selected team, opponent, kickoff, the competition spread, lock time, game status, lives. The slate may remain for inspection with all selection affordances removed — final, not merely disabled. In progress: score serves the selected pick ("IN PROGRESS — Alabama leads Auburn, 21–17"); no provisional life changes; other games stay secondary. Verdict: result, score where useful, life consequence, survival state, updated standings, ledger entry — "WIN — Alabama defeated Auburn, 31–20. You advance with two lives." / "LOSS — … You have one life remaining." / "ELIMINATED — … No lives remain." The consequence sits directly beneath the verdict; the player never assembles it from modules.

### 9.8 Strategic inventory

- **Used-team ledger** (chronological: week, team, opponent, result, spread, life consequence) and **availability view** (Available / Used / Unavailable-with-reason / Restored-by-reset) are distinct lenses that must not be conflated — a team can be historically used and currently eligible after the reset.
- **Scarcity context** is factual: "Georgia was used in Week 3." "Michigan remains available after the playoff reset." No invented value grades, future-value percentages, or scarcity meters — the room reveals facts; the player judges.
- **Used teams stay visible** in the slate when their presence clarifies the decision: labeled ("USED — Week 4"), visibly unavailable, never opacity-only, never removed unless the slate becomes unmanageable. The server rejects invalid submissions regardless.
- **Game-start restrictions:** a started game's teams show "GAME STARTED" and stop being selectable. Preserve the *reason* taxonomy — game started ≠ team used ≠ deadline passed ≠ spread-restricted. Never a bare "Unavailable."
- **CFP reset (week 16):** the Clean Sheet card (§6.14) states it in the first round, with each restored team marked by the week it was spent; ledger intact; availability reflects the reset without rewriting history.

### 9.9 Standings (complete)

Official order, player, lives, active/eliminated state, the **reveal week's** pick state (the latest week whose deadline has passed, complete or not — never the active week before it locks: after Tuesday's spreads run opens the next week (ADR-062) a Monday-night or midweek game is still pending, and the field's picks stay on the board with their own LOCKED/VERDICT chips until the next week locks; one factual `.cfb-field-note` says so; ruled 2026-09-07, `tests/test_cfb_standings_reveal.py`), cumulative spread, tiebreak context. Current-user row easy to locate ("You" tag + tint — §7.2). Active players visually distinct from eliminated (separate section or controlled collapse; eliminated players remain inspectable — their history is part of the season story). Sorting only where it supports legitimate inspection, never implying an alternate sort is official; tied players don't get invented unique ranks unless the product convention supports them.

**Pick visibility follows the actual rules:** hidden before deadline ("Hidden until deadline" — never a blank cell that could imply no pick), revealed after. After reveal, distinguish player-submitted, autopick-assigned (`.cfb-auto-tag`), and missing picks where the distinction matters. Never reveal early because the data is available.

**Tiebreak evidence:** when cumulative spread matters, show the evidence for official order (cumulative value, weekly contribution, rule note). Don't overemphasize tiebreaks early; elevate them as the field narrows. Never imply tiebreak overrides survival.

### 9.10 Ledger, field history, player detail

The player season ledger is complete and verifiable: week, team, opponent, spread, result, life before/after, submission source (player vs. autopick vs. commissioner), exceptional ruling. Losing picks and interventions are never hidden. Field history (per-week counts table) complements standings without replacing them. Player detail respects pick-visibility rules and supports social awareness, not surveillance.

### 9.11 Exceptional states

- **Missed pick** (per §1.10, the actual rules): "DEADLINE MISSED — The Commish assigned Georgia under the missed-pick rule." (autopick = largest available favorite, `.cfb-auto-tag` in the ledger), or, when no pick could be assigned: "DEADLINE MISSED — No valid pick was submitted. One life has been lost." Never a normal locked state when no valid player pick exists; source and consequence stay clear; the ledger preserves assignment source, timestamp, reason. An assigned team is never presented as though the player chose it.
- **Postponed/canceled — No Contest:** "NO CONTEST — [Team]'s game was canceled. No life lost; the week counts as survived. [Team] stays used; the spread is excluded from your tiebreaker." The room reflects the ruling; players never infer policy from schedule status.
- **Corrected results:** "RESULT CORRECTED — The Week 6 ruling was updated. Your life total has been restored to two." The ledger preserves the correction; standings and field counts update from the same recalculation path. Never a silent rewrite.

### 9.12 Terminal and phase rooms

- **Eliminated room — observer mode:** removes pick controls, submission actions, deadline urgency; preserves ledger, used teams, standings, who's left, weekly outcomes, championship progression. "ELIMINATED — No lives remain. You can continue following the field." Never redirected away.
- **Champion room:** archival and conclusive — champion state, deciding rule, final lives, final pick, season ledger, complete used-team path, final standings, field attrition. Ordinary controls removed.
- **Preseason room:** rules, first deadline, starting lives, team-use rule, missed-pick rule, player list. "PICKS OPEN MONDAY — Week 1 selections begin at 9:00 AM." — never broken-looking inactive controls.
- **Late-season / endgame room:** elevate opponent awareness (remaining players, lives, revealed picks, spread); reduce broad summaries in favor of direct comparison; no speculative predictions. The endgame room simplifies — early-season density never persists into the final weeks.

### 9.13 Layout

**Desktop:** structured but never equal-weight — primary column (pick workspace, slate, verdict, or locked matchup) visibly dominant; secondary column (lives + deadline, selection summary, inventory, commissioner guidance) supports; full-width lower sections (standings, ledger, field history, rules). **Mobile:** the decision sequence in order — state, deadline, confirmed pick, selection summary, slate, submission, used teams, standings, history; no complete standings above the slate; no horizontal scrolling for core selection; targets large. **Sticky mobile submit** ("Georgia selected → [ Submit Georgia ]") appears only when relevant, respects safe areas and keyboard access, disappears after submission or lock, and never covers errors or the last slate items. Responsive standings and ledger per §7.7.

### 9.14 Prohibitions and heuristic

The room must not become a sportsbook, live-score center, generic fantasy dashboard, analytics terminal, or an admin console for ordinary players. Never hide deadline, current pick, lives, lock state, or submission confirmation. Never merge local selection, submitted pick, and locked pick into one visual state. Never remove used-team history after the reset. Never expose hidden picks early.

**Heuristic:** what decision or verification does this support? Primary workflow or secondary inspection? What changes across the four beats and the three life states? Does it rely on authoritative state? Does it preserve selected-vs-submitted? If a feature doesn't improve action, comparison, verification, or strategic understanding, it doesn't belong in the room.

### 9.15 The Field

`/cfb/field`, shipped 2026-09-24: the room's opponent-awareness surface (§1.8, §1.9's midseason and late phases): who among the still-standing has burned each pool team, how many still hold it, how the field was cut. Public, like standings and results. A record, never a decision surface: no pick controls, no countdowns, no recommendation. The reader leaves with opponent awareness, not advice. One builder, `games/cfb/services/field.py::build_field` (`attrition_rows`, `spent_board`, `most_backed`); `tests/test_cfb_field.py`.

**The composition: the Inventory Sheet** (Brad's pick on the decision page), **made bold and collapsible 2026-09-28** (Brad: "it's all black white and gray and boring… make it pop… make the conferences collapsible"; the critique scored the first build 26/40, its board 4.7 phone screens of gray bars). Order: the room hero; the board as closed conference folds; two native `<details>` folds, "The Cut, Week by Week" then "Most Backed", both closed by default; a closing `.cfb-field-foot` line routing this week's split to Results. Before any week's deadline has passed the board is one line instead ("Before the First Cut": "The full field remains alive. N players, two lives each. The sheet fills the moment a week locks.").

- **The hero** (H1 "The Field", no eyebrow, ADR-066). The tally is a sentence at display weight, never a KPI row: `.cfb-field-num` Teko numerals (clamp 3.75–5.5rem) with their words beside them, "**7** of 9 still standing" then "**2** cut" in the same register (the cut only when non-zero). Under it the field's current lives split (`.cfb-field-bar--hero`, read from the latest week on the record so it matches the cut table: two lives in `--cfb-survived`, one in survived @ .4, out in ash, on a dark track with 2px gaps and a bone @ .35 outline so the ash still reads at the gradient's crimson end) over its counted key ("4 with two lives · 3 with one · 2 out"). Then the Newsreader support line: "4 weeks on the record." ("4 weeks on the record; Week 4 still in play." while the latest week is unsettled). Hero text on the gradient is white or bone @ .92, the worst-corner floor.
- **The board head.** "The Spent Board" is an `<h2>` in the eyebrow's register (it is the heading, not a label over one), with an "Open all / Close all" control (`.cfb-field-toggle`) that ships `hidden` and appears only once its script runs; one note line: "Crimson is still on the shelf for the N still standing. Regular-season picks only; the playoff reset spends nothing here."
- **The conference folds.** Every conference is a `<details class="cfb-field-conf">`, **closed by default**, and its summary still informs: the name as an `<h3>` (Teko 1.5rem uppercase white, so a screen reader walks the board by conference), a `.cfb-you-tag` when the viewer spent a team there, the fact ("13 teams · **5** spent · **1** gone", "none spent"), the conference's shelf as one meter (held over capacity: every survivor holding every team here), and the caret. Open, the summary takes the room's 2px crimson bottom rule (the accordion precedent). Inside, the spent lines lead, **most burned first** then by name (`ConferenceBoard.spent_lines`, sorted in the builder, never in Jinja); beneath them the unspent fold into one wrapped row of the Pool's chips (`.cfb-field-unspent`, "Unspent"), each with a 2px crimson underline (a full shelf), and a team only the cut burned carries its note in the chip ("1 of the cut burned it").
- **A spent line.** `.cfb-field-line`: the chip · the meter · the count ("**3** spent · **4** hold", "none hold", Teko tabular, figures in white) · a caret. It is a `<details>`: tap it and the survivors who burned the team open beneath, each a `.cfb-name-link` door to their player card with the week each spent it (`.cfb-field-when`), week order. Eliminated burners are counted apart, never listed: "N of the cut burned it too." A team no survivor still holds is **gone** (`.is-gone`): its chip turns to an ash fill with white text and strikes through, and its meter is all track.
- **The shelf meter** (`.cfb-field-meter`, 8px): **crimson-bright is what the still-standing hold; the spent share is the empty track**, outlined in the strong hairline so its full length reads, so a team visibly drains as survivors burn it. Crimson here is identity, the game's own inventory (§1.5, §6.5 "selected teams"), never consequence: spending a team is not a loss, and nothing on the board is survivor-state. The meter is `aria-hidden`; the visible count is the one announcement (the first build read every fact twice).
- **You.** A signed-in survivor's own spent lines carry the sanctioned current-user crimson tint (`rgba(197,5,12,.12)`, bled past the rule's ends by a box-shadow so the line keeps the shared track) and the structural `.cfb-you-tag`, as do their conference summaries and their name in each spenders list (§7.2). An eliminated viewer, like a visitor, gets none: the board lists survivors only.
- **The late field** (`is-late`, §1.9, §2.8: the phase `build_field` derives). Conferences with any spend and every spent line render open, so the names show without a tap: the board reduces to who burned what (the Ceremony-by-Composition Rule).
- **The folds.** Each summary line states one headline fact beside its eyebrow, so a closed fold still informs. The Cut: "Week 3: 1 cut, 7 remain" (", still in play" while the latest week is unsettled; "nobody cut" when none). Most Backed, **tie-aware**: "Georgia and 4 others, backed 2 times each", or "Georgia, backed 9 times" when one team leads alone.
- **The Cut, Week by Week** is §7.4's field attrition visualization, built as the 2025 archive's table grammar (`.cfb-archive-table.cfb-field-table`): Week · Alive entering · Lost a life · Cut · Alive after · The field after. The last column is a lives-split bar (`.cfb-field-bar`: two lives in `--cfb-survived`, one life in survived @ .4, out in ash; the same split the lounge's Who's Left attrition bar draws) over a counted key ("7 two · 2 one · 0 out"), `role="img"` labeled. Survivor-state color is legitimate here because the bar states lives (§6.7). A week past deadline and unsettled reads "in play" in `--cfb-pending`.
- **Most Backed** reuses the pick-distribution list (`.cfb-dist-list`): every pick on the record by team, with the record when backed as the room's result badges (W / L / NC / TBD), ordered by count then name, **never by spread**.

**Visibility is §9.9's one rule.** Every count, name and complement reads only weeks whose deadline has passed, so nothing leaks an open pick. The spent board reads **regular-season weeks only**: the CFP reset makes every team pickable again (§1.10), so a playoff pick spends nothing here. The reveal week's split stays on Results.

**Phone (below 768px).** The Field and its hero take a 16px gutter. The tally wraps as two sentences; nothing clips. A conference summary keeps name, tag, fact and caret on one line over its full-width shelf meter. A spent line becomes a two-row grid: chip · count · caret, over a full-width meter, and the chip keeps its own width (stretched across the column it read as a text field). The cut table drops the bar column and swaps to short heads (Entering / Lost / Cut / After, the long heads kept for screen readers), five counts with no sideways scroll, and a small lives split (`.cfb-field-bar--mini`) rides under each After count so a phone keeps the field's lives. With every conference closed the board is under one phone screen.

**The lounge touch.** Who's Left (§8.10) carries one factual delta sentence after the cuts line in phases B and C: "One fewer than last week." (`field_delta_line`: survivors now against the survivors after the week before the latest one on the record, which may still be in play; nothing when unchanged or when fewer than two weeks are on the record). That is §8.14's sanctioned aggregate, never a trend arrow.

**Prohibitions.** No rank movement, sparklines, inventory strength, recommendation, pick controls or countdowns (§1.7, §10.13; Brad 2026-09-24: CFB's rank-movement ban stands). **Crimson marks inventory still on the shelf and the viewer's own lines, never consequence** (amended 2026-09-28 from "crimson marks nothing here but chrome"): loss, elimination and the cut stay survivor-state, and survived-green never marks a held team (it would turn the board into the Traffic-Light Ban's green = available). No charts beyond the shelf meter and the counted lives bar.

**Primitives** (the §7.3 "The Field page" row). The spenders list's gridline is an inset `box-shadow: inset 1px 0 0 var(--cfb-hairline-strong)`, not a `border-left`: the room's side-stripe locks forbid any `border-left` in CFB CSS, and this is a rule, not a stripe. Summaries are 44px targets (a conference's 56px) with the crimson-bright focus ring; the caret rotates on open (the platform transition, no other motion). The unspent chips' crimson underline and the open conference's rule are inset box-shadows, never a side border.


### 9.16 The Slate

`/cfb/slate`, shipped 2026-12-04 (ADR-080; Brad: "I want eliminated players to see a read only version of the week's slate"): the open week's board for everyone who cannot pick it, a visitor, a member out of the pool, a non-member. Public, like The Field. The pick page stays the active player's own board; the sub-nav offers one or the other, never both (§7.3 Sub-nav). An eliminated member who opens a pick URL lands here, and the eliminated note on the room's weekly call links it. One builder, `games/cfb/services/slate.py::build_slate`; `tests/test_cfb_slate.py`.

- **The board is the pick board's, read only.** Every game in kickoff order, open games first and the rest behind the board's own disclosure; each side's state from `board.side_state` with no used set, so Open is the pool's (a line under −16.5, not kicked off, not CFP-out), never one player's. The eligibility rule itself is `board.open_pool_teams`, which the pick page calls with the member's used teams: one rule, two readers. Rows carry no role, no `data-team-id`, no form, no hover; an open row is marked by its inset strong hairline, never by a control.
- **Under each open pool team, who still has it.** "Still open to Ann and Bob." with each name a `.cfb-name-link` door to the card, then a quiet line per survivor who spent it ("Bob spent it Week 6"). A team every survivor still holds reads "Open to everyone still standing." (the roll above already names them, so the difference is what the rows show). "No survivor still has it." when all have spent it. Above `SLATE_NAMES_MAX` (6) survivors the line is a count ("Open to 9 of 14 still standing") and the roll is omitted: early in a season a wall of names answers nothing (§1.9).
- **The roll.** Above the board, each survivor (avatar, name) with the count of this week's open teams they still hold. A count, never a grade: no inventory strength, no ranking, no recommendation (§1.5, §10.13).
- **Visibility is §9.9's one rule.** Holdings read weeks whose deadline has passed and never the open week, so a pending pick cannot surface through a holder list, a spent line or the roll; the page says so ("This week's picks stay hidden until …"). Holdings follow the week's phase as `get_used_team_ids` does: regular-season weeks before the playoff, playoff weeks inside it (the CFP reset, §1.10).
- **No countdown.** The lock time is a fact in the hero's lead (`format_deadline_short`), not a clock; the page has no primary action.
- **Empty state.** With no open week: "No slate is open right now." and the routes to Results and The Field. Never a 404.

---

## 10. Implementation Guidance

Translates doctrine into implementation behavior, for AI agents and developers. A change is not correct because the page renders — it must preserve the rules, the hierarchy, the state model, the data contract, the player's trust, and existing operational hooks. When uncertain, prefer explicit state, reversible changes, and faithful preservation of current behavior. Platform-level engineering rules (CSRF, POST-only mutations, Flask-Migrate, ORM conventions, the `CFB_FAKE_NOW` time seam, email) live in `CLAUDE.md` and are not restated here.

### 10.1 Priorities

Rule correctness → state correctness → pick/deadline integrity → survival clarity → accessibility → existing behavior and hook preservation → information hierarchy → responsive behavior → visual refinement → decorative enhancement. Never sacrifice a higher priority for a lower one: don't simplify markup if it breaks commissioner controls; don't hide state text to make a card cleaner; don't add animation before locked and error states are complete; don't ship a redesign that makes submission less trustworthy.

### 10.2 Read before editing; preserve functional hooks

Before changing a CFB surface, trace the implementation: routes, templates, server-rendered state, client behavior, style dependencies, JS selectors, form actions, data attributes, commissioner controls, deadline logic, shared components. **Treat current selectors, routes, form names, IDs, data attributes, and commissioner hooks as functional until traced** — a selector absent from the current file may be consumed by bundled JS, server code, tests, or admin tooling. If a hook must change: identify every consumer, update all in the same change, update tests, document the migration. Known untraced hooks: §7.3's five CSS-less template classes.

An AI agent must not: delete unfamiliar code because it appears unused; rename hooks without tracing; invent game rules; infer eligibility from visual state; treat crimson as generic danger; hide critical state for cleanliness; duplicate standings logic; use client time as deadline authority; show success before confirmation; remove eliminated players from history; erase used-team history after reset; add fake analytics; or claim visual verification that did not occur.

### 10.3 Rule semantics

The interface reflects the actual rules (§1.10) — never infer them from appearance, never claim more than the rule system supports: no "sole survivor" for a tiebreak title; no "final" before actual lock; no "available" the server may reject; no provisional result as official verdict; no "spread decides everything" framing.

### 10.4 Canonical state and precedence

Presentation derives from canonical state, not scattered booleans. Weekly: OPEN / HELD / LOCKED / VERDICT. Player: PRESEASON / ACTIVE_TWO_LIVES / ACTIVE_ONE_LIFE / ELIMINATED / CHAMPION. The UI must determine unambiguously: picks open? valid pick? changeable? locked? resolved? official? lives? may participate? Contradictions are bugs: `isLocked && canEdit`, `isEliminated && showPickForm`, a life change with no verdict, a confirmed team with `pickSubmitted == false`.

**State precedence** (implemented centrally, not per-component): Champion → Eliminated → Verdict → Locked → Held → Open-unanswered → Preseason. This keeps lower-priority controls out of terminal states: a champion never sees a summons; an eliminated player never sees a pick form; a verdict replaces in-progress lock.

### 10.5 Authoritative data; room/lounge consistency

Every critical fact has one documented authoritative source: current week, deadline, lives, elimination, submitted pick, lock status, eligibility, result, cumulative spread, standings order, champion status. Never derive critical state from presentation text; never calculate the same fact differently in lounge and room — they format differently but consume the same state (shared helpers / domain functions / serialized state). If room and lounge disagree, the product loses trust immediately; fail visibly, room-canonical. The week itself — the reveal week, the pick week, the lead and its state — comes from one resolver, `games/cfb/services/week_state.room_weeks()`, consumed by the room routes and `services/lounge.py` alike (ruled 2026-09-08); the deadline predicate on both sides is `deadline_has_passed` (strict), so they never disagree for an instant.

### 10.6 Deadline integrity

One authoritative deadline per pick window; server-enforced. Client countdowns are presentation, never authority — account for clock drift (server time where feasible; no confident second-level precision without it), stale tabs (revalidate at the boundary; a stale tab must not show editable state after server lock), and commissioner changes (all surfaces update from the same source; clear notice where it affects players). At expiry: stop accepting edits, transition to LOCKED, remove/disable controls, explain — never a "0m" countdown. Near-deadline submissions get the authoritative answer: accepted, rejected-as-late, or prior pick retained.

### 10.7 Submission integrity

A player is never uncertain whether a pick was recorded. Distinguish local selection / pending / success / failure / locked. During submission: prevent duplicates, show pending without erasing the prior confirmed pick. On success: update all persistent state (card, summons, slate, actions) — a toast is not confirmation. On failure: state that the new submission failed, that the prior pick remains, what to do, and the time remaining — never clear the visible prior pick unless the server confirms it's gone. Repeated identical submissions are safe (idempotent); a double-click or retry never creates conflicting records. Optimistic updates only where reversal is clean (visual selection, filters — yes; submitted picks, life changes, verdicts, lock state — no; pending beats false certainty).

### 10.8 Domain integrity

- **Eligibility** is computed from authoritative rules (prior use, week, game start, deadline, CFP reset, No Contest, commissioner rulings) and consumed as a canonical result with a *reason* — the UI never implements a parallel simplified model. Reasons stay distinct: available / used in Week 4 / game started / deadline passed / round-ineligible / restored by reset.
- **The used-team ledger is permanent.** Resets never overwrite history — they change future permission, not past fact. Corrections are auditable.
- **Spread conventions are league law:** locked at first fetch (manual entries also lock); signed display (`-7.5`, `+3`); cumulative = lifetime sum of the signed spread from the picked team's side (favorite negative, underdog positive), higher is better, counted only after the week deadline, No Contest excluded; historical cumulative spread never retroactively changes because an external line moved. Official ordering is implemented once, centrally — table sort logic must never become the de facto rules engine.
- **Results:** distinguish scheduled / in-progress / delayed / postponed / canceled / final / under-review / commissioner-resolved. No life change while provisional; no "win" because a team leads; postponed ≠ automatic anything (No Contest is the ruling). Corrections update lives, elimination, standings, field counts, ledger, and lounge verdict from one recalculation path.
- **Lives are idempotent:** central domain operations (resolve pick → apply consequence → recalculate state); invalid states are impossible (negative lives, eliminated-with-one-life, active-with-zero, champion-eliminated, double-processed losses). Running the same resolution twice never removes two lives.

### 10.9 Commissioner overrides and auditability

Consequential overrides record actor, timestamp, affected player, previous state, new state, reason, week. Admin interfaces show current authoritative state before confirmation; browser confirm() is never the sole gate for irreversible actions. Consequential state is reconstructable: who submitted, when, changes, lock time, result applied, interventions, life changes. Auditability protects player trust, dispute resolution, and championship legitimacy — it is not merely an administrative concern.

### 10.10 Degradation, caching, concurrency

Fail by module: standings down ≠ pick flow down; commissioner notes down ≠ survival status down. Each module distinguishes empty / unavailable / loading. **Never convert unknown into false state:** a failed pick-status request is not "no pick"; a failed standings request is not an empty league; a missing result is not a loss; a missing deadline is not an open window. Trust is preserved by admitting uncertainty. Cache with deadline sensitivity (pick status, deadline, lock, results, lives, standings = short/invalidated; completed history = longer); a stale lounge never shows "Choose Team" after lock; revalidate at action time. Multi-tab/device: revalidate on focus/route/submit; a conflicting pick submitted elsewhere shows the authoritative pick and explains; stale form state never silently overwrites newer confirmed state.

### 10.11 Semantics and accessibility

Semantic HTML first: headings reflect hierarchy (not size), `form`/`fieldset`/`legend` for grouped team selection (a radio-group model fits one-team selection), `button` for actions, `table` for true tabular standings, `time` for deadlines. Accessible names are complete ("Select Alabama over Auburn, spread minus seven and a half"); selection/disabled state is programmatic and agrees with the visual. Focus is managed intentionally (submission → confirmation; error → error summary; modal close → invoker; background updates never steal focus). Live regions announce consequential changes only (submitted, changed, failed, locked, verdict, life lost, elimination) — never countdown ticks or slate-wide score changes; persistent visible state still updates. Reduced motion is honored; no meaning depends on animation. Test the pick workflow with no mouse; test one-life/eliminated/locked without color.

### 10.12 CSS / JS / template architecture

Tokens by role, not value (the `--cfb-*` system); each token tested against its intended backgrounds; no hardcoded near-duplicates of ramp values scattered through the file. Component styles reflect documented states; behavioral hooks separated from styling hooks where possible. JS is modular and state-driven: explicit functions for select/submit/update/deadline-transition/announce; never button labels or displayed strings as the source of state; never parse rendered deadline text to enforce rules — use serialized canonical values. Templates receive presentation-ready state (view models over ten unrelated booleans) and never independently recalculate eligibility, lives, standings, or champion status. Serialized payloads include enough to render without re-implementing rules (week, status, deadline, server time, current pick, may-edit, lives, survival state, eligibility) with machine-readable timestamps; admin-only fields never reach player-facing state.

### 10.13 No false precision; no trend surfaces

No confidence scores, pick grades, inventory-strength percentages, survival probabilities, or predicted champions. No personal rank sparklines, movement badges, week-over-week arrows, or performance charts imitating other fantasy products. Before any chart: what variable, why does its history matter, what decision does it support, would direct counts be clearer? No answers → no chart. The player makes the decision; the product presents evidence.

### 10.14 AI change procedure

1. **Identify the player question** the change answers (make a pick, confirm submission, understand lives, inspect inventory, follow the field).
2. **Identify the surface** — lounge, room, both, rules, or admin ("the lounge summarizes; the room completes").
3. **Identify all states** — weekly beats, player states, loading, error, exceptional rules.
4. **Trace existing hooks** — selectors, routes, forms, data attributes, handlers, tests.
5. **Preserve rule authority** — which layer determines eligibility, deadline, lives, result, standings.
6. **Implement the smallest coherent change** — no drive-by abstractions or neighboring redesigns.
7. **Test behavior** — happy and failure paths.
8. **Verify visually** — desktop, mobile, state variations (§10.16).
9. **Check accessibility** — semantics, keyboard, focus, labels, contrast.
10. **Confirm no contradictions** — lounge vs. room; player-facing vs. commissioner-facing.

### 10.15 Definition of done

A CFB change is complete only when: the player question is answered; room/lounge responsibilities stay coherent; implementation matches actual rules with authoritative data; the four beats and four player states behave correctly; loading/failure creates no false state; submission is trustworthy and failure preserves prior state; locked cannot be changed; semantics/keyboard/focus/color-independence hold; mobile preserves urgent state without horizontal scrolling; existing hooks and commissioner behavior survive; historical data remains valid; relevant tests pass; critical states were rendered and inspected; lounge and room agree. A visually attractive page that fails any critical item is not done.

### 10.16 Verification cadence

The primary regression question is not "does this page look correct?" but:

> "Does this still feel like one season-long survivor room — dark, immersive, instantly readable — and not the WC room, a dashboard, or a dim mess?"

**Visual smoke workflow.** Run the dev server (platform port-5099 worktree pattern, `CLAUDE.md` § Commands) against a local sandbox DB seeded to the state under test, and use `CFB_FAKE_NOW` (with `ENVIRONMENT=development`) to walk the states that gate UI behavior. Seed via any convenient dev script or direct-DB manipulation — seeding tooling is disposable; the *states* are the contract. Smoke at desktop and true-mobile width (`emulate "375x812x2,mobile,touch"`, not `resize_page`); mobile gets extra scrutiny (survivor sessions skew to quick mobile check-ins). Walk at minimum:

- **Pick open (OPEN)** — CTA obvious in seconds? Deadline visible? Does the pick feel like a decision?
- **Held (HELD)** — confirmed team + changeability + deadline all legible?
- **Weekly verdict (VERDICT)** — outcome readability, survivor-state visibility, emotional restraint, season continuity.
- **Mid-season attrition** — mixed lives + eliminated tail + pending: standings hierarchy, current-user visibility, how much field remains.
- **Final life** — decision focus, urgency *without* panic styling (pressure from context, not red alarms).
- **Resolved season** — `.championship-hero` as escalation-by-composition: earned, the same room, no redesign, no gold; it may carry one authored motion sequence (§6.14, ADR-076).

**Cross-route continuity.** Pass across STANDINGS → PICK → RESULTS → MY PICKS → JOIN: substrate continuity, typography rhythm, decision hierarchy, component consistency, atmosphere persistence, interaction language, survivor-state consistency. The standard is **"one room, one season, one game"** — and the second standard is **"this is not the WC room."** No route feels imported from another product.

**Room testing matrix** (states to exercise for substantial changes): active player — no pick, local selection only, successful submission, held, change-in-progress, failed change, locked, in-progress game, win, first loss; terminal — eliminated, champion; eligibility — available, used, game-started, reset-restored, exceptional, none-eligible; deadline — far, near, boundary, passed, commissioner-changed, stale tab; exceptional — postponed, canceled, corrected result; responsive — desktop, tablet, narrow mobile, long team/player names, large zoom.

**Regression categories:**

- **Low-contrast dark mode** — washed hierarchy, muted states, text that takes effort. Dark, never dim.
- **Crimson saturation** — competing crimson regions, flattened hierarchy, crimson carrying unrelated meaning.
- **Accent collision** — crimson reading as danger, or survivor-red as interaction; the two reds bleeding together.
- **Dashboard / ops-center fragmentation** — excessive cards, unrelated panels, telemetry behavior, equal emphasis everywhere.
- **Generic fantasy / sportsbook drift** — roster-builder energy, betting-slip styling, broadcast overlays.
- **Consequence collapse** — picks feeling reversible, elimination invisible, deadlines disappearing, lives going decorative.
- **Atmosphere inflation** — excessive motion, cinematic effects, decorative glow, constant drama.
- **Voice convergence** — CFB H1s drifting into WC's civic-ceremonial cadence, flat functional labels on player routes, or tactical/military language reaching user copy.
- **State ambiguity** — selected vs. submitted vs. locked merging; unknown rendering as false state.

**Accessibility verification (priority order):** (1) contrast on every midnight surface incl. raised/lifted + the §6.4 constraints; (2) scan speed — alive status, current decision, remaining field within seconds; (3) motion comfort — `prefers-reduced-motion`, no motion-only meaning; (4) keyboard/focus — visible on midnight, pick cards operable, whole workflow mouse-free; (5) color blindness — survivor state survives without hue.

**Implementation verification idioms.** CFB inherits the platform's CSS-scan lock idioms (anchored `^...` + `re.MULTILINE`, property-anchored `(?<![-\w])` lookbehinds, rule-block `\{([^}]*)\}` extraction, forbidden-list `\s*[,{]` terminators). New regression locks land with the primitive or contract they protect: fail before, pass after. Existing locks: `tests/test_cfb_dark_foundation.py` (token rebase, no-gold, scope), `test_cfb_hub_a2.py`, `test_cfb_pick_a3.py`, `test_cfb_weekly_results_a4.py`, `test_cfb_my_picks_a5.py`, `test_cfb_join_a6.py`, `test_cfb_admin_a3.py`. All Python comments and docstrings in CFB phases remain ASCII-only.

**Final evaluation question.** Before approving any substantial CFB change:

> Does this increase consequence without increasing friction, keep the player's status / decision / field instantly legible on a dark substrate, and still feel like the same season-long survivor room under the lights — not the WC room, not a dashboard, not dim?

If the answer is no, revise before shipping.
