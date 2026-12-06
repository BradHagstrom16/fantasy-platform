# games/ — cross-game jobs

Rules for code shared across games: the Club Desk (member mail), the Tuesday Paper, and the game-day scores pass. Each game's own rules are in `games/<slug>/CLAUDE.md`; the registry, enrollment and blueprint rules are in the root CLAUDE.md.

## Club Desk (ADR-065)

Cross-game member mail. Logic `games/club_desk.py` + one consumer per game in `games/<slug>/services/desk.py`; CLI group `games/club_desk_cli.py`; design `docs/designs/unified-email.md`.

```bash
FLASK_APP=app.py venv/bin/flask club desk --dry-run [--now ISO] [--anchor cfb,docket] [--ride F,S]
# One firing of the reminder desk. --dry-run SENDS NOTHING, WRITES NOTHING; --now is the ONE clock the run reads (naive = CT);
# ride slots F=cfb/warning, S=cfb/final, D=docket/2h. THE reminder pass for every game: unit deploy/club-remind.* (hourly :00 CT;
# the D24 tiers are 48h/24h/2h ±35m, sent-flag de-duped, no API credits). The same firing drains the Docket's sheet receipts (ADR-070).
FLASK_APP=app.py venv/bin/flask club paper --dry-run [--now ISO]
# The Tuesday Paper. --dry-run composes from whatever is open now (the openers are NOT called), sends nothing, writes nothing.
# Without it: opens the Docket first, then Survivor, sends, latches picks_open_notified per game + record_notified on the
# Docket's previous week. Unit deploy/club-paper.* (Tue 06:15 CT).
```

- Both take `--scheduled` (timer-only: out-of-season / week-not-imported exit 0). **Rollout state lives on the unit `ExecStart` line (`--anchor`/`--ride`), never `.env`.** `tests/test_club_timers.py` locks the exact flags; `tests/test_club_desk_matrix.py` is the spec. `deploy.sh` warns if a retired remind timer is still enabled beside `club-remind.timer`.
- **Hand-fire ON THE DROPLET with `sudo systemctl start club-remind.service` / `club-paper.service`** (golf: `golf-remind.service`), never the bare `flask club desk` / `flask golf … --mode remind` in a shell — systemd merges a manual start with an in-flight timer firing of the same oneshot unit, which is what makes the sent-flag race impossible; there is deliberately no lock in code (PR #169).
- Never run `flask club desk` LIVE against a local sandbox: a worktree's `.env` carries real SMTP creds. Use `--dry-run`.
- The Docket's record handoff to the Paper (`RECORD_HANDOFF`): `games/docket/CLAUDE.md`.

## Game-day scores pass (ADR-063)

Logic `games/gameday.py`, CLI group `games/gameday_cli.py`, unit `deploy/scores-gameday.*` (hourly :30 through game hours).

```bash
FLASK_APP=app.py venv/bin/flask scores game-day [--scheduled]
```

ONE `/scores` call per sport (2 credits) only when a tracked unsettled game kicked off 3-12 h ago, fanned to CFB and the Docket. Idle or floor exit 0; any fetch or game error exits 1 after both games ran. Stands down below 100 remaining credits. Sends NO mail; the daily units keep the admin summary, STUCK and the ADR-062 open retry. CFB never wants a game before its week deadline (`tests/test_gameday_pass.py`, `tests/test_scores_timers.py`).
