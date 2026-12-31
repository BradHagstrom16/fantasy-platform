# games/cfp/ — CFP Confidence Pool

$10 pool on the College Football Playoff: pick every spread and total, put different points on each, and score the points on every pick that wins; the multiplier doubles each round (ADR-082). Doctrine `games/cfp/DESIGN.md`; the approved design and the rules' reasons are in `docs/superpowers/specs/2026-12-17-cfp-confidence-design.md`.

## CLI

```bash
FLASK_APP=app.py venv/bin/flask cfp sync                         # The morning run (unit deploy/cfp-sync.*, daily 7:30 AM CT). MAILS THE MEMBERS: never run it live against a local sandbox
FLASK_APP=app.py venv/bin/flask cfp import-round N [--dry-run]   # Post round N (1-4) by hand. Every game of the round with both lines and none kicked off, or nothing. Refuses a second run
FLASK_APP=app.py venv/bin/flask cfp scores                       # Fetch finals now (2 credits; the feed looks back 3 days)
```

**The pool runs itself after the first round (Brad, 2026-12-17).** `cfp sync` (`services/autopilot.py`; hand-fire on the droplet with `sudo systemctl start cfp-sync.service`) does five things, each whatever happened to the one before (`tests/test_cfp_autopilot.py`, `tests/test_cfp_timers.py`):

- **Finals** the `scores-gameday` pass missed. A game with no final 8 hours after kickoff fails the run, which emails Brad, every morning until it has a score or a No Contest.
- **The record letter**, one per member, for a round whose every game is settled (`services/record.py`, ADR-083). The latch is `CfpGame.record_sent_at`, set with the first accepted letter. After the title game it is the final standings.
- **The next round**, once every game of the posted one has kicked off. A missing matchup or line waits for the next morning; from its `importer.DUE` date it fails the run.
- **The announcement**, email and push to every member, once per round (`services/notifications.py`). The latch is `CfpGame.announced_at`, set after the first accepted letter. A round posted by hand is announced by the next run, so don't also send one from `/admin/announce`.
- **The quarterfinals preview** (ADR-084, `services/preview.py`): early lines on the sheet page from the last first-round kickoff until the round posts, 2 credits a morning. Nobody picks on it, only drafts (below), and it has its own table (`cfp_preview_line`): a preview row in `cfp_game` would open the sheets, mail everyone, and refuse the real import. A dead feed never fails the run (`tests/test_cfp_preview.py`).

By hand: the first round of a season, rulings and moved kickoffs (`/cfp/admin/`), and `flask records close cfp 2026` after the title game (then disable `cfp-sync.timer`).

**Where a round's lines come from (Brad, 2026-12-17):**

- **Round 2 copies the Docket's locked lines**, which exist from Tue Dec 29, 7:00 AM CT. No credits (the preview before it reads the market).
- **Rounds 1, 3 and 4 take the current lines from The Odds API**, 2 credits a try, dry runs included. The Docket's season ends Jan 12, before the semifinals.

Finals arrive on the shared `scores-gameday` pass (`services/gameday.py`); the reminders go out on `club-remind` (below).

## Invariants

- **The rung is storage; members see points (ADR-087).** `CfpPick.rank` and the posted `num_*` values are 1 to N, N the surest. Every member surface (page, flash, letter) shows rung × multiplier with its unit, says which end is the pick you trust most, and never says "rank" for a pick or that the points double. The explanation is in `_ladder.html`, so the sheet and the draft can't drift apart; `services/sheet.py::ends_text` reads both ends back after a save (`tests/test_cfp_routes.py`, `tests/test_cfp_draft.py`, `tests/test_cfp_receipts.py`).
- **`services/sheet.py::save_sheet` is the only pick writer.** It saves a whole round. A kicked-off game's two rows are never touched, and a saved sheet always holds 1 to N exactly once. It deletes and re-inserts the open rows because two rows trading numbers would collide on `uq_cfp_pick_user_round_rank` (`tests/test_cfp_sheet.py`).
- **A draft never counts (Brad, 2026-12-23, ADR-085).** `services/draft.py` is the only writer of `cfp_draft_pick` and never touches `cfp_pick`. `/cfp/draft` opens only while the preview has every game with both lines. Once the round posts, `carried` lays the draft on an unsaved sheet and marks the lines that moved; only Save Sheet makes a pick. No receipt for a draft, and the reminders still go out. A side is stored by team name, never home or away (`tests/test_cfp_draft.py`).
- **A pick left open at kickoff scores 0 and spends its rung.** On a first save after a kickoff, the games already gone take the lowest rungs.
- **Nobody sees a pick before its game's kickoff.** `revealed_board` tests the kickoff in the query. Nothing settles before kickoff either, not even an early No Contest, or the standings would show a sealed pick (`tests/test_cfp_routes.py`, `tests/test_cfp_scoring.py`).
- **Standings are derived on every read.** No results table and no grading job, so an admin ruling shows on the next load. Win, loss and push come from the Docket's `grade_pick_outcome`.
- **Lines never change once posted, and the feed never rewrites a final.** A forfeit declared later needs no action. Corrections are the admin's, at `/cfp/admin/` (`tests/test_cfp_feed.py`).
- **A kickoff moves only by hand, at `/cfp/admin/`, and only before the posted time passes.** The feed never moves one. The lock, the reveal, the reminder and the automatic final all read `CfpGame.kickoff`, so they follow. Once the posted time has passed the picks are public, so the game stays locked whatever happens on the field: a delay past the feed's 3 days needs the score entered by hand (`tests/test_cfp_routes.py`).
- **A round's games come from `rounds.BRACKET`, never from our own finals.** A forfeit can send the other team through; the board being imported already names the right one (`tests/test_cfp_feed.py`). Next season needs a new bracket and new `importer.WINDOWS` and `importer.DUE`.
- **Reminders are per game day, not per round** (`services/reminders.py`, `services/desk.py`): 24h and 2h before the day's first kickoff, only to a member with an open pick on that day's games. The sent flag is `last_reminder_tier` on the day's first game (`tests/test_cfp_reminders.py`).
- **The admin page lists who still owes picks** (`reminders.round_owed`), by the reminders' own test of an open pick, over every game of the round still to kick off. A draft counts as no sheet, and a kicked-off game drops off the list (`tests/test_cfp_routes.py`).
- **Nothing mails from a route.** A sheet save stamps `cfp_sheet_receipt` (`services/receipts.py::touch`); the receipt goes out on a `club-remind` firing, once per sitting, after ten quiet minutes, and only for a filed sheet (ADR-083, the Docket's ADR-070). Once every game day of the round has begun, the desk's week is the round's last day (`reminders.last_game_day`), which drains receipts and never anchors a reminder (`tests/test_cfp_receipts.py`).
- **The record letter counts through its own round only** and never re-sends after a ruling: the standings page is the truth (`tests/test_cfp_record.py`). A tied podium place names no dollars (no tie split has been ruled).
- **The feed's home/away labels are never trusted**: scores are read by stored team name, and a different pair under a known id is refused (the Docket's rule and its helpers).
- **Time:** `games/cfp/utils.now_naive()` honors `CFP_FAKE_NOW`, naive ISO = **UTC**. Every `cfp_*` datetime is naive UTC.
- Round names, multipliers, the join cutoff and the bracket live in `services/rounds.py`; pages print them from there. The pot is `services/payment.py::pot` (`CFP_ENTRY_FEE`, `CFP_PODIUM_SPLIT`).
