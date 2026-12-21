# CFP Confidence Pool: design and build plan

## Context

Survivor was decided in Week 14, so the club has no college football game for the playoff. Brad wants a $10 confidence pool: pick every CFP spread and total, rank the picks, and let the points grow each round. It takes Survivor's panel in the lounge. First kickoff is **Fri Dec 18, 7:00 PM CT** (Indiana at BYU), so the target is live **tonight, Thu Dec 17**, to give members time to rank.

**Fallback:** if it isn't live by Friday noon CT, don't rush it. Start at the quarterfinals (Dec 30), which still leaves 136 of the 172 points.

## Decided by Brad

- $10 buy-in, replacing Survivor in the lounge.
- Points double each round (x1, x2, x4, x8).
- Its own room at `/cfp` with its own tables.

## The rules (published on `/cfp/rules`)

| Round | Dates | Picks | Multiplier | Top pick | Round total |
|---|---|---|---|---|---|
| First round | Dec 18-19 | 8 | x1 | 8 | 36 |
| Quarterfinals | Dec 30, Jan 1 | 8 | x2 | 16 | 72 |
| Semifinals | Jan 14-15 | 4 | x4 | 16 | 40 |
| Final | Jan 25 | 2 | x8 | 16 | 24 |

My calls, open to correction:

- **Locks:** a game's two picks and their numbers freeze at its kickoff. The rest can still be changed. Other members' picks on a game appear at its kickoff.
- **Missed pick:** 0 points, and the number it sat on is gone. For a late joiner, games already kicked off sit on the lowest numbers. *(Changed from what I said earlier: an unpicked game burns the number you left it on, not always your lowest. Otherwise other picks would change value after kickoff.)*
- **Push or No Contest:** half the points. A game played to the finish grades on the field score, whatever is declared later (the Docket's 2026-12-17 forfeit ruling).
- **Lines:** round 1 posts the market's lines at import, and they never move. *(Changed by Brad, 2026-12-17, before anything was posted: it was the Docket's locked numbers. The two games may differ in round 1 and can share lines after that. Where the sections below say round 1 copies the Docket, `games/cfp/CLAUDE.md` is current.)*
- **Joining:** closes at the last round 1 kickoff, Sat Dec 19, 6:30 PM CT.
- **Payout:** 65/25/10 of the pot. Ties go to most correct picks, then split the money.
- **Name:** "CFP Confidence Pool", short name "CFP". Say so before merge if you want something with more personality, because `short_name` is locked afterwards.

## Approaches considered

1. **Own room (chosen).** The most new code, but a bug can't reach the Docket's live season, and Survivor-only members can join.
2. **Tab in the Docket.** Its grading assumes 8 slots, a headliner, a reserve and autopicks, and its season ends Jan 12, before the semifinals.
3. **Reuse Survivor's room.** Rejected: it would cover the champion page, and Survivor's jobs have stood down.

## Step 1: ship tonight

Work on branch `cfp-confidence` in a worktree. First save this design as `docs/superpowers/specs/2026-12-17-cfp-confidence-design.md` and commit it.

### New package `games/cfp/`

- **`models.py`**, all datetimes naive UTC:
  - `CfpEnrollment`: the same shape as `DocketEnrollment`.
  - `CfpGame`: season, round 1-4, unique `api_event_id`, teams, kickoff, spread, total, their books, scores, `is_final`, `no_contest`, `nc_reason`.
  - `CfpPick`: user, season, round, game, market, nullable side, rank. Unique on (user, game, market) and on (user, season, round, rank).
- **`services/rounds.py`:** round names, multipliers, the four round 1 matchups and the join cutoff.
- **`services/sheet.py`:** the only pick writer.
  - Saves the whole round at once. It locks the enrollment row, leaves kicked-off rows alone, and requires the submitted numbers to be exactly the open ones.
  - If a game kicks off between page load and save, the other picks still save and the member is told.
- **`services/standings.py`:** pure reads with no results table and no grading job. Points are rank x multiplier x (1, 0.5 or 0), through `grade_pick_outcome` in `games/docket/services/grading/engine.py`. Uses competition rank.
- **`services/importer.py`:** round 1 copies the four `DocketGame` rows by team pair and date. It refuses unless all four are found with both lines locked.
- **`services/gameday.py`:** a `GameDayConsumer` added to `_consumers()` in `games/gameday.py`, so Friday's and Saturday's finals land the same evening on a fetch the Docket already pays for. Scores are read by stored team name (`same_matchup`, `_event_scores`). **A final score is never overwritten by the feed**; a mismatch is logged.
- **`services/enrollment.py`, `payment.py`, `lounge.py`**, plus `utils.py` with the `CFP_FAKE_NOW` clock seam.
- **`cli.py`:** `flask cfp import-round 1 [--dry-run]` and `flask cfp scores`.

### Pages

Run `impeccable` for all of these, and write a short `games/cfp/DESIGN.md` with its own accent, distinct from Survivor, the Docket and golf.

- **My Sheet:** one row per pick, sorted by number, with side buttons, a number select and up/down buttons. It works without JavaScript; the script only swaps numbers. One "Lock It In" button saves.
- **Standings:** total, correct picks and points still available, plus everyone's picks on games that have kicked off.
- **Join, Rules, and Admin:** admin covers paid toggles, a No Contest ruling and a hand-entered final score.

### Platform wiring

- `games/registry.py`: add `cfp` (open, featured) ahead of `cfb`, and set `cfb` to `is_featured=False`. Survivor stays `open`, so its room and nav link remain.
- `second_bill_games()`: skip a game whose join window has closed for anyone not in it. Without this, the strip would tell visitors to join the finished Survivor pool.
- Also: `app.py`, `models/__init__.py`, `config.py` (`CFP_ENTRY_FEE=10`, `CFP_PODIUM_SPLIT`), `.env.example`, `templates/base.html` sub-nav, `tokens.css` and `style.css` accents, `core/admin/routes.py` dashboard row, and `_RESOLVERS` in `core/admin/announce.py`.
- One additive migration (three new tables, nothing altered). Run the `migration-reviewer` agent on it before any upgrade.
- Docs: an ADR amending ADR-049, `games/cfp/CLAUDE.md`, and the root `CLAUDE.md` games list.

### Not in step 1

Reminder emails, receipts, push alerts and The Record. Members hear about the game through `/admin/announce`; I'll draft that letter for Brad to send. (Since built: reminders and The Record in step 2, the round announcement on the morning run, and on 2026-12-20 the sheet receipt and the per-round record letter, ADR-083.)

## Step 2: before the quarterfinals (target Dec 22, hard stop Dec 30)

Settled 2026-12-17; `games/cfp/CLAUDE.md` holds the rules as built.

- `import-round 2` copies the Docket's locked lines on Tue Dec 29, about 36 hours before the first quarterfinal (Brad, over posting live lines earlier). Rounds 3 and 4 come straight from The Odds API, because they fall outside the Docket's calendar. The bracket picks each round's games.
- A reminder through the Club Desk, 24 hours and 2 hours before each game day's first kickoff, to members with an open pick that day.
- `season_finishes`, so the champion goes on The Record after Jan 25.
- Rescheduled games: the admin moves the kickoff by hand, before the posted time passes. Following the feed automatically was rejected, because it would shift a lock and a reveal with nobody deciding to.

## Tests

- **New `tests/test_cfp_*.py`:**
  - Scoring: every multiplier, pushes, No Contest, and a perfect sheet totalling 172.
  - Sheet: duplicate or missing numbers refused, kicked-off rows unchanged, late joiner's numbers, a kickoff between load and save.
  - Privacy: no pick visible to others before its kickoff.
  - Import refusal, flipped home/away labels, a final score that won't overwrite, the join cutoff, and admin access.
- **Existing lounge tests** assume Survivor and the Docket share the bill (`test_lounge_multi_featured`, `_order`, `_door`, `_trio`, `test_docket_lounge_strip`, `test_registry_seam` and others). Add a `pin_fall_bill` helper to `tests/_registry_helpers.py` for those that test the two-game layout, and update the ones that assert today's real lineup. Extend the accent firewall and eyebrow tests to cover `cfp`.

## Verification

1. `ruff check .`, then the full suite on SQLite and on Postgres, plus `flask db upgrade` and `flask db check` on an empty Postgres database.
2. Local run on `ccc_local` with `CFP_FAKE_NOW`, using `/browse` at phone and desktop widths: join, rank, save, pass Friday's kickoff, confirm the lock and reveal, enter scores, check standings. Check the lounge as a visitor, a Docket member and a Survivor-only member.
3. PR with green checks and a clean latest CodeRabbit review. Brad merges.

## Going live (Brad, on the droplet)

1. `./deploy.sh`
2. `ENVIRONMENT=production FLASK_APP=app.py venv/bin/flask cfp import-round 1 --dry-run`, and compare the four games and eight lines with the Docket.
3. The same command without `--dry-run`.
4. Join, save a sheet on a phone, then send the announcement.

**Check Friday night:** Indiana at BYU should be final after the 11:30 PM or 12:30 AM CT scores run. If not, run `flask cfp scores`.

## Risks

- **Texas Tech forfeit:** covered by the rules above, the No Contest ruling and the no-overwrite rule. The Docket still has its own overwrite exposure this week, which this doesn't change.
- **Not yet checked:** that all four games sit on prod's Docket with both lines locked. The dry run proves it, and import refuses otherwise.
- **Time:** the code is about an hour of my work. Recent PRs took 16 to 34 minutes from open to merge, and this one is larger. If time gets short, cut the standings pick grid first, never the locks, privacy or scoring tests.
