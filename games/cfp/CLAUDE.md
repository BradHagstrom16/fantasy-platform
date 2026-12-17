# games/cfp/ — CFP Confidence Pool

$10 pool on the College Football Playoff: pick every spread and total, put a different number on each, points double each round (ADR-082). Doctrine `games/cfp/DESIGN.md`; the approved design and the rules' reasons are in `docs/superpowers/specs/2026-12-17-cfp-confidence-design.md`.

## CLI (hand-run only, no timer of its own)

```bash
FLASK_APP=app.py venv/bin/flask cfp import-round N [--dry-run]   # Post round N (1-4). Every game of the round with both lines and none kicked off, or nothing. Refuses a second run
FLASK_APP=app.py venv/bin/flask cfp scores                       # Fetch finals now (2 credits): the fallback if the game-day pass missed one (the feed looks back 3 days)
```

**Where a round's lines come from (Brad, 2026-12-17):**

- **Round 2 copies the Docket's locked lines**, so run it Tue Dec 29 after the 6:15 AM CT Paper opens the Docket week (after the 7:00 AM `docket-lines` run if a line was late). No credits.
- **Rounds 1, 3 and 4 take the current lines from The Odds API**, 2 credits a run, dry runs included. They can move between a dry run and the real one: the real run prints what it posted. The Docket's season ends Jan 12, before the semifinals.

Finals arrive on the shared `scores-gameday` pass (`services/gameday.py`); the reminders go out on `club-remind` (below). Members hear that a round is posted from `/admin/announce`, by hand. After the title game: `flask records close cfp 2026`.

## Invariants

- **`services/sheet.py::save_sheet` is the only pick writer.** It saves a whole round. A kicked-off game's two rows are never touched, and a saved sheet always holds 1 to N exactly once. It deletes and re-inserts the open rows because two rows trading numbers would collide on `uq_cfp_pick_user_round_rank` (`tests/test_cfp_sheet.py`).
- **A pick left open at kickoff scores 0 and spends its number.** On a first save after a kickoff, the games already gone take the lowest numbers.
- **Nobody sees a pick before its game's kickoff.** `revealed_board` tests the kickoff in the query. Nothing settles before kickoff either, not even an early No Contest, or the standings would show a sealed pick (`tests/test_cfp_routes.py`, `tests/test_cfp_scoring.py`).
- **Standings are derived on every read.** No results table and no grading job, so an admin ruling shows on the next load. Win, loss and push come from the Docket's `grade_pick_outcome`.
- **Lines never change once posted, and the feed never rewrites a final.** A forfeit declared later needs no action. Corrections are the admin's, at `/cfp/admin/` (`tests/test_cfp_feed.py`).
- **A kickoff moves only by hand, at `/cfp/admin/`, and only before the posted time passes.** The feed never moves one. The lock, the reveal, the reminder and the automatic final all read `CfpGame.kickoff`, so they follow. Once the posted time has passed the picks are public, so the game stays locked whatever happens on the field: a delay past 12 hours needs `flask cfp scores` or the score entered by hand (`tests/test_cfp_routes.py`).
- **A round's games come from `rounds.BRACKET`, never from our own finals.** A forfeit can send the other team through; the board being imported already names the right one (`tests/test_cfp_feed.py`). Next season needs a new bracket and new `importer.WINDOWS`.
- **Reminders are per game day, not per round** (`services/reminders.py`, `services/desk.py`): 24h and 2h before the day's first kickoff, only to a member with an open pick on that day's games. The sent flag is `last_reminder_tier` on the day's first game (`tests/test_cfp_reminders.py`).
- **The feed's home/away labels are never trusted**: scores are read by stored team name, and a different pair under a known id is refused (the Docket's rule and its helpers).
- **Time:** `games/cfp/utils.now_naive()` honors `CFP_FAKE_NOW`, naive ISO = **UTC**. Every `cfp_*` datetime is naive UTC.
- Round names, multipliers, the join cutoff and the bracket live in `services/rounds.py`; pages print them from there. The pot is `services/payment.py::pot` (`CFP_ENTRY_FEE`, `CFP_PODIUM_SPLIT`).
