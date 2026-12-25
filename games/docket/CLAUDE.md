# games/docket/ — The Docket (NFL+CFB weekly pick'em)

Doctrine: `games/docket/DESIGN.md` (light court-paper room). **The Docket's binding rulings: `docs/2026-08-11-docket-binding-rulings.md`** (concept brief `docs/2026-08-11-nfl-cfb-pickem-office-hours-kickoff.md`). Two D-namespaces from two sittings collide at D5–D11 with different content — **always cite the suffixed form** (`D5-session` = the autopick package, `D5-eng` = the shared odds client). Everything binding is in-repo.

- Week 1 is CFB-only (NFL opens Sep 10 = Week 2). Joining closes at the shared Sep 5 deadline (ADR-050). The tiebreaker is rule-derived (ADR-054).

## CLI (timers ship as `deploy/docket-*`; the units pass `--scheduled`)

```bash
FLASK_APP=app.py venv/bin/flask docket sync --mode setup     # Create week + import slates + lock first-posted lines + rule-derived tiebreaker (Tue). Against an existing week, gap-fills only — locked lines are NEVER overwritten (runbook in games/docket/cli.py). Since ADR-065 step 5 the Tuesday run is club-paper.timer's (same setup, announced inside the Paper); the docket-setup unit was retired at step 9, so this mode is hand-run only.
FLASK_APP=app.py venv/bin/flask docket sync --mode lines     # Gap-fill empty markets + D19-eng kickoff refresh + the tiebreaker rule (fill-only; waits for the total); warns on a bad designation (Tue-Fri)
FLASK_APP=app.py venv/bin/flask docket sync --mode deadline  # Freeze kickoff_at_deadline + deal the D5-session autopick package (Sun 12:00 PM CT deadline)
FLASK_APP=app.py venv/bin/flask docket sync --mode scores    # Fetch scores (2 credits/sport), then grade the week if complete
FLASK_APP=app.py venv/bin/flask docket sync --mode status    # Print season summary
FLASK_APP=app.py venv/bin/flask docket recalc [WEEK]         # Idempotent re-grade; no arg = every past-deadline week
FLASK_APP=app.py venv/bin/flask docket set-tiebreaker 1 "SMU @ Florida State"   # hand OVERRIDE of the rule-derived default (pre-deadline); fallback for /docket/admin/week/1/tiebreaker
FLASK_APP=app.py venv/bin/flask docket repair-deadline [WEEK]   # Re-derive deadline_at from the current week math (the 2026-09-09 Sat 11 AM -> Sun 12 PM move); idempotent, refuses to move a deadline already passed. No arg = every not-yet-closed week
FLASK_APP=app.py venv/bin/flask docket edge [--week N] [--user NAME|EMAIL] [--projections FILE|-]   # READ-ONLY: rank the week's frozen lines against the market (games/docket/services/edge.py; model and flags in --help). 2 credits/sport from DOCKET_EDGE_ODDS_API_KEY when set, else ODDS_API_KEY. --projections takes Brad's private Subvertadown capture on stdin so it never lands on the box. Needs the DB that holds the frozen lines (prod). --snapshot adds one `EDGE_SNAPSHOT {json}` line (every book, all frozen lines, both probabilities, the sheet) for the caller to save; nothing is written on the box
```

- All modes take `--week N` (default: the week containing now). Three more `sync` flags: `--force` (deadline mode before the deadline, development only), `--force-odds` (setup/lines fetch `/odds` even when every market is locked), `--days-from N` (scores lookback, default and API cap 3). **`--scheduled` is the TIMER-ONLY flag:** exactly two states — out of season, and week-not-imported-yet — become a logged exit 0; nothing else is softened (a missing designation at the deadline still exits 1). Every unit's ExecStart carries it (`tests/test_docket_timers.py`).
- `--mode scores` costs 2 credits/sport (logged at INFO on `utils.odds_api`); `/events` is free; the score-WRITE path is still unexercised live. **Don't probe with `--mode setup`** — it also fires `/odds` (4 more credits).
- **Record handoff:** the standalone Docket record pass (`docket sync --mode scores`) is eligible only from 60 min past the NEXT week's boundary (`games/docket/services/record.py` `RECORD_HANDOFF`): Tue 05:15 grades and stands down, the 06:15 Paper carries the record and latches it, Wed 08:00 sends whatever the Paper did not deliver (`tests/test_docket_record.py`).
- **Receipts (ADR-070):** one per sitting through the hourly `club-remind` firing — every member mutation route stamps `docket_sheet_receipt`, the firing mails each owed FILED sheet after a 10-minute quiet period, the Sunday noon firing waives it and reads as closed, a reminder in the same firing satisfies it (Brad 2026-10-02). **Nothing mails from a Docket route.**

## Engineering invariants

Engineering contracts (grading shapes, pick provenance, admin ops, tiebreaker rule, reminder de-dup, second-bill strip) live in `games/docket/DESIGN.md` §9 Engineering Invariants — **read before modifying grading or admin code.** All test-locked. Key ADRs: 045 (WeekRollup not WeekGrade), 046 (is_dropped derived), 047 (default_error_tenths), 048 (roster snapshot at deadline), 054 (tiebreaker rule), 059 (the purse is derived from the roster — `services/purse.py`, `DOCKET_WEEKLY_PRIZE`/`DOCKET_PODIUM_SPLIT`, DESIGN.md §8.8).

- **The ledger's movement (§8.12) is derived, never stored:** `season_pass.season_movement` runs the same pure `season_standings` over every graded week but the last. No snapshot table, no writer (`tests/test_docket_movement.py`).
- **The Brief (`/docket/brief`, §8.13) reads graded weeks only** (`services/brief.py::build_brief`). No market data, no API call, no projection; counts carry their denominators (`tests/test_docket_brief.py`).
- **Season scoping (ADR-069):** `DocketWeek.season_year` (unique with `week_number`); every read of weeks by number or over the season goes through `games/docket/services/week_reads.py` (default `SEASON_YEAR`), never `DocketWeek.query` / `select(DocketWeek)` / `filter_by(week_number=)`; picks, games, predictions and results are scoped by their week (`week_rollups_from_db(season_year)`). The calendar is `games/docket/services/weeks.py::SEASON_CALENDARS` beside the `SEASON_YEAR` module constant (`WEEK_1_BOUNDARY_LOCAL` / `TOTAL_WEEKS` / `FIRST_NFL_WEEK` alias the current season; every boundary function takes `season_year`) (`tests/test_season_scoping.py`).
- **A feed's home/away label is never trusted (Army-Navy 2026):** at a neutral site the Odds API can flip which team it calls home after the import. Every read of a feed event keyed on a team (scores, the spread lock, edge's consensus) uses the STORED `home_team`/`away_team` names; an id-matched event naming a different pair is refused and reported (`importer.same_matchup`; `tests/test_docket_scores_sync.py`, `tests/test_docket_import.py`, `tests/test_docket_edge.py`).
- **Time seam:** `games/docket/utils.now_utc()` honors `DOCKET_FAKE_NOW`, whose naive ISO value is **UTC**, not CT.
