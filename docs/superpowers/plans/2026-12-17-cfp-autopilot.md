# CFP Morning Run Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Post, announce and finish scoring each CFP round with no hand-run command.

**Architecture:** `services/autopilot.py` runs three isolated steps over the existing importer and finals writer. `services/notifications.py` owns the letter, the push and the latch. A new systemd unit pair fires `flask cfp sync` daily.

**Tech Stack:** Flask CLI, SQLAlchemy 2, Alembic, systemd.

**Spec:** `docs/superpowers/specs/2026-12-17-cfp-autopilot-design.md`

## Global Constraints

- Time comes from `now_naive()` only; every `cfp_*` datetime is naive UTC.
- The letter is a `Letter` through `render_letter`: no eyebrow, em dash or greeting; subject `Picks are open: CFP, <round>`, 45 characters or fewer.
- Commit the import before any mail. Latch only after an accepted letter.
- The command records under `cfp-sync`; the unit carries `OnFailure`/`OnSuccess`.

## Review Focus

- Round 1 was announced by hand: the first firing must not announce it again (the migration latches existing rows).
- A line or matchup missing before the due date is a wait, not an alert.
- One step failing must not stop the others.
- Every send refused: no latch, exit 1, retried next morning.
- A round Brad imports by hand is still announced once.

### Task 1: The announcement

**Files:** Create `games/cfp/services/notifications.py`, a migration; modify `games/cfp/models.py`; test `tests/test_cfp_autopilot.py`, `tests/test_email_letter.py`.

**Produces:** `CfpGame.announced_at`; `announce_round(rnd: Round, now: datetime) -> int | None` (letters accepted, None when there is nothing to announce).

- [ ] Failing tests: content, payment strip, latch, refused sends
- [ ] Column, backfill migration, letter, push
- [ ] Tests pass; `flask db upgrade` and `db check` on an empty Postgres database

### Task 2: The run

**Files:** Create `games/cfp/services/autopilot.py`; modify `importer.py` (`DUE`), `cli.py`, `utils/sync_runs.py`; test `tests/test_cfp_autopilot.py`.

**Produces:** `run(now) -> Report` with `done`, `waiting`, `problems`, `season_over`; `flask cfp sync`.

- [ ] Failing tests: post and announce, wait, overdue, late final, stuck game, isolation, season over
- [ ] Implement, tests pass

### Task 3: The unit and the docs

**Files:** Create `deploy/cfp-sync.{service,timer}`, `tests/test_cfp_timers.py`; modify the preset, the CLAUDE.md files, the ADR log, the ops runbook.

- [ ] Failing unit tests, then the units and preset line
- [ ] Docs
- [ ] Full suite on SQLite and Postgres, `ruff check .`, `tests/test-deploy-guards.sh`
