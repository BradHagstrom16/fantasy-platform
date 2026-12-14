# games/cfb/ — CFB Survivor Pool

Doctrine: `games/cfb/DESIGN.md`. WC→CFB transition + CFB launch runbook (read before transition-adjacent work): `docs/superpowers/plans/2026-07-20-cfb-era-transition-plan.md`. Mechanics: ADR-061/062/071.

- Season starts Thu Sep 3. **The lounge flips pre→live at `season_live_utc()`** (Tue Sep 1 06:00 CT, from the season calendar `games/cfb/constants.py::SEASON_SCHEDULES`, read in `games/cfb/services/lounge.py`) — equality-locked to the Docket's Week-1 boundary; an activated week alone never means live. Self-serve joining closes Sat Sep 5 11:00 AM CT (ADR-050).
- **2026 is decided:** a sole survivor in Week 14 (championship weekend), on the record since 2026-12-06. Setup stands down, so there is no CFP field, no Week 16 and no Clean Sheet this season; the CFP path has still never run in prod. **Before the 2027 setup runs:** Survivor still reads a feed's home/away label (`services/score_fetcher.py` scores, `services/automation.py` spread lock), the flaw that graded the Docket's 2026 Army-Navy backwards when the feed flipped the neutral-site home team. Key both on the stored team names, as the Docket does (`games/docket/CLAUDE.md`).

## CLI

```bash
FLASK_APP=app.py venv/bin/flask cfb sync --mode setup       # Create next week + import games; NEVER activates (ADR-062). cfb-setup.timer runs Mon 09:00 CT; retries the lowest 0-game week first
FLASK_APP=app.py venv/bin/flask cfb sync --mode spreads     # OPENS the week (ADR-062): works on the lowest unlocked week with games, locks spreads at first fetch (Tuesday, DQ-6), and the first line flips is_active + sends the picks-open letter in the same run; later runs fill gaps only and make no odds call when every line is locked; API errors email the admin. Since ADR-065 step 5 the Tuesday open runs INSIDE the Paper (club-paper.timer Tue 06:15 CT, same opener with announce=False, announced in the club letter); cfb-spreads.timer is Friday-only (tests/test_cfb_timers.py)
FLASK_APP=app.py venv/bin/flask cfb sync --mode scores      # Fetch scores (daysFrom=3, 2 credits), grade decided picks per game, complete the week when every game settles, then RETRY THE OPEN for a week with games that is not active or not yet announced (cfb-scores.timer: Sun-Thu 08:00 CT in the regular season, and daily 08:00 CT Dec 15–Jan 25 for bowls and the CFP — a Mon/Tue/Wed game must be scored inside the 3-day window; unit ordered After=cfb-spreads.service; tests/test_cfb_timers.py). A week whose games never got a line is never graded (alerted instead)
FLASK_APP=app.py venv/bin/flask cfb sync --mode autopick    # Process auto-picks for past-deadline weeks
FLASK_APP=app.py venv/bin/flask cfb sync --mode status      # Print season summary
FLASK_APP=app.py venv/bin/flask cfb recalc-spreads          # Recompute every cumulative spread under the current rule (idempotent; a pick counts only after its week deadline, higher is better)
FLASK_APP=app.py venv/bin/flask cfb populate-teams          # One-shot seed of the configured season's 49-team CfbTeam pool; refuses a season that already has teams (later corrections go through the admin desk)
FLASK_APP=app.py venv/bin/flask cfb repair-week-dates --week N   # Re-derive a regular-season week's start_date/deadline from the season calendar (the 2026-09-07 GMT-cast repair; refuses playoff/named/complete weeks)
FLASK_APP=app.py venv/bin/flask cfb cfp-field [--dry-run] [--force] "Seed1" … "Seed12"   # Enter the CFP field (CfbTeam.cfp_seed), --dry-run first (it writes nothing); setup refuses a playoff week until it exists. No names prints the field as it stands. Once a playoff week has imported its games a write needs --force, which changes the seeds (adding any missing pool row) and nothing else: that week's stored games keep the old field, the import is not redone
```

- **Pick reminders are the Club Desk's** (`games/CLAUDE.md`): windows T-26h35m..24h25m (day-before) and T-2h35m..25m (final) each span two hourly firings, the second an outage retry; de-duped on `CfbWeek.last_reminder_type`; the final's copy says the time actually left (`tests/test_cfb_reminders.py`). There is no `--mode remind` since ADR-065 step 9.
- A decided season (one survivor left, and no week mid-grading) stands every Survivor job down (`services/season_state.season_decided`). **Every champion surface waits for the same settle check:** the lounge's 'post' state reads `season_decided`, the room's championship page and the player card read `champion_decided`. Never gate one on the live `is_eliminated` count alone: per-game grading puts a loser out before the week's revival rule has run (`tests/test_cfb_champion_settle.py`).

## Invariants

- **Wall-clock columns:** `CfbWeek.start_date`/`deadline` and `CfbGame.game_time` are naive pool-tz, read via `make_aware`; `created_at`/`spread_locked_at` are UTC, read via `to_pool_time`. **The MODEL strips an aware value on assignment** (`games/cfb/models.py::_pool_wall_clock`) — Postgres casts an aware bind in its GMT session (Week 2 2026: 11:00 → 16:00), SQLite keeps the digits, so only CI's Postgres job sees it (`tests/test_cfb_week_datetime_contract.py`). Never bypass the model with a Core insert/update on those columns.
- **Time seam:** `games/cfb/utils.get_current_time()` honors `CFB_FAKE_NOW` (`tests/test_cfb_time_seam.py`).
- **Season scoping (ADR-069):** `CfbWeek` and `CfbTeam` carry `season_year` (unique with `week_number` / `name`); every Survivor week and team read goes through `games/cfb/services/weeks.py` (None = the configured `CFB_SEASON_YEAR`), never `CfbWeek.query` / `CfbTeam.query` / `filter_by(week_number=)`, and a read of picks or outcomes across weeks joins `CfbWeek` and filters the season. The calendar is per season: `games/cfb/constants.py::season_schedule(year)`; add next season's entry before its setup runs (`tests/test_season_scoping.py`).

## Pages

- **The Field — `/cfb/field`** (public, `games/cfb/services/field.py`, DESIGN.md §9.15) **reads picks only from weeks past their deadline** (`deadline_has_passed`, the §9.9 rule the player card shares). No rank movement, no sparklines, no inventory strength (§1.7, §10.13; Brad 2026-09-24: CFB's ban stands). `tests/test_cfb_field.py`.
- **The Slate — `/cfb/slate`** (public, `games/cfb/services/slate.py`, DESIGN.md §9.16, ADR-080) is the open week's board, read only, for anyone who cannot pick it; an eliminated pick URL redirects there. Pool eligibility is `games/cfb/services/board.py::open_pool_teams`, the one rule the pick page also calls; holdings read locked weeks only, in the week's phase. No picker hooks, no countdown. `tests/test_cfb_slate.py`.

## Terminal moments (ADR-078)

**A terminal moment plays once per member, recorded on the server.** The first is the Observer's Seat (DESIGN.md §6.14): `games/cfb/services/moments.py` is the one rule, and `POST /cfb/moment/elimination/seen` is the only writer (never a GET, never browser storage; the server records a week only while it is the one due). The still state is the end of the sequence; the parts run only under `@media (scripting: enabled) and (prefers-reduced-motion: no-preference)` and pause through The Door. `tests/test_cfb_elimination_moment.py`. The second is the Clean Sheet, the CFP reset (ADR-081): same shape, its own flag `CfbEnrollment.cfp_reset_seen` and writer `POST /cfb/moment/cfp-reset/seen`, due only in the season's first playoff week for a member still standing; both moments share `static/js/cfb-moment.js`, keyed by `data-moment` (`tests/test_cfb_reset_moment.py`). The champion reuses this shape with its own column.
