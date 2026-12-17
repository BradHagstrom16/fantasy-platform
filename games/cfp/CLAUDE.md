# games/cfp/ — CFP Confidence Pool

$10 pool on the College Football Playoff: pick every spread and total, put a different number on each, points double each round (ADR-082). Doctrine `games/cfp/DESIGN.md`; the approved design and the rules' reasons are in `docs/superpowers/specs/2026-12-17-cfp-confidence-design.md`.

## CLI (hand-run only, no timer of its own)

```bash
FLASK_APP=app.py venv/bin/flask cfp import-round 1 [--dry-run]   # Post the first round at the CURRENT lines from The Odds API, not the Docket's (Brad, 2026-12-17). 2 credits a run, dry runs included. All four games with both lines and none kicked off, or nothing. Refuses a second run. The lines can move between a dry run and the real one: the real run prints what it posted
FLASK_APP=app.py venv/bin/flask cfp scores                       # Fetch finals now (2 credits): the fallback if the game-day pass missed one (the feed looks back 3 days)
```

Finals normally arrive on the shared `scores-gameday` pass (`services/gameday.py`). **Not built yet, needed before the quarterfinals (Dec 30):** `import-round` 2 to 4 (Brad: from the quarterfinals on, the pool and the Docket can share lines; the Docket's season ends Jan 12, so the semifinals and final come from The Odds API), a reminder through the Club Desk, and `season_finishes` for The Record.

## Invariants

- **`services/sheet.py::save_sheet` is the only pick writer.** It saves a whole round. A kicked-off game's two rows are never touched, and a saved sheet always holds 1 to N exactly once. It deletes and re-inserts the open rows because two rows trading numbers would collide on `uq_cfp_pick_user_round_rank` (`tests/test_cfp_sheet.py`).
- **A pick left open at kickoff scores 0 and spends its number.** On a first save after a kickoff, the games already gone take the lowest numbers.
- **Nobody sees a pick before its game's kickoff.** `revealed_board` tests the kickoff in the query. Nothing settles before kickoff either, not even an early No Contest, or the standings would show a sealed pick (`tests/test_cfp_routes.py`, `tests/test_cfp_scoring.py`).
- **Standings are derived on every read.** No results table and no grading job, so an admin ruling shows on the next load. Win, loss and push come from the Docket's `grade_pick_outcome`.
- **Lines never change once posted, and the feed never rewrites a final.** A forfeit declared later needs no action. Corrections are the admin's, at `/cfp/admin/` (`tests/test_cfp_feed.py`).
- **A posted kickoff doesn't move either.** If a game is rescheduled, its picks still lock and show at the imported time, and the automatic final stops looking 12 hours after it: run `flask cfp scores`, or enter the score at `/cfp/admin/`. Following a move would shift the lock and the reveal, so it is Brad's call, to settle with `import-round` 2 to 4.
- **The feed's home/away labels are never trusted**: scores are read by stored team name, and a different pair under a known id is refused (the Docket's rule and its helpers).
- **Time:** `games/cfp/utils.now_naive()` honors `CFP_FAKE_NOW`, naive ISO = **UTC**. Every `cfp_*` datetime is naive UTC.
- Round names, multipliers, the join cutoff and the first-round matchups live in `services/rounds.py`; pages print them from there. The pot is `services/payment.py::pot` (`CFP_ENTRY_FEE`, `CFP_PODIUM_SPLIT`).
