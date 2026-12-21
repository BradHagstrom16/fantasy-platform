# games/ — cross-game jobs

Rules for code shared across games: the Club Desk (member mail), the Tuesday Paper, and the game-day scores pass. Each game's own rules are in `games/<slug>/CLAUDE.md`; the registry and enrollment rules are in the root CLAUDE.md, and the blueprint checklist for a new game is at the end of this file.

## Club Desk (ADR-065)

Cross-game member mail. Logic `games/club_desk.py` + one consumer per game in `games/<slug>/services/desk.py`; CLI group `games/club_desk_cli.py`; design `docs/designs/unified-email.md`.

```bash
FLASK_APP=app.py venv/bin/flask club desk --dry-run [--now ISO] [--anchor cfb,docket,cfp] [--ride F,S]
# One firing of the reminder desk. --dry-run SENDS NOTHING, WRITES NOTHING; --now is the ONE clock the run reads (naive = CT);
# ride slots F=cfb/warning, S=cfb/final, D=docket/2h. THE reminder pass for every game: unit deploy/club-remind.* (hourly :00 CT;
# the D24 tiers are 48h/24h/2h ±35m, sent-flag de-duped, no API credits). The same firing drains the Docket's and the CFP pool's sheet receipts (ADR-070, ADR-083).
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

Logic `games/gameday.py`, CLI group `games/gameday_cli.py`, unit `deploy/scores-gameday.*` (at :30 from 13:30 to 00:30 CT: every hour January to November, every two hours in December).

```bash
FLASK_APP=app.py venv/bin/flask scores game-day [--scheduled]
```

ONE `/scores` call per sport (2 credits) only when a tracked unsettled game kicked off 3-12 h ago, fanned to CFB, the Docket and the CFP pool. Idle or floor exit 0; any fetch or game error exits 1 after every game ran. Stands down below 100 remaining credits. Sends NO mail; the daily units keep the admin summary, STUCK and the ADR-062 open retry. CFB never wants a game before its week deadline (`tests/test_gameday_pass.py`, `tests/test_scores_timers.py`).

## Blueprint Pattern (required for all games)

- Blueprint in `games/<game>/` with `<game>_` table prefix on all models
- `<Game>Enrollment` model for game-specific user data, FK to shared `User`
- `@<game>_admin_required` decorator — two-tier: platform admin override first, then enrollment-scoped admin
- Templates extend `templates/base.html`, rendered under `<game>/` prefix
- Body class: game blueprints inject `body_class` via context processor (e.g. `'game-golf'`); chrome templates override via `{% block body_class %}` (e.g. `auth-page`); `base.html` resolves both via `<body class="{% block body_class %}{{ body_class|default('') }}{% endblock %}">`.
- Add a game switcher `<li class="nav-item">` to the navbar in `base.html`, plus a `{% elif request.blueprint == '<game>' %}` branch in the game sub-nav block with `.game-subnav .subnav-<game>` div, game label, and pill links
- CLI commands under `flask <game> *` namespace using `AppGroup`
- Context processor on the blueprint for game-specific template variables
- `before_request` hook for auto-refresh logic
- `games/<game>/services/enrollment.py` exposing `get_enrollment(user_id)` + `admin_enroll(user_id)` (idempotent), wired into `games/registry.py` as a new `GameRegistryEntry`
- `/<game>/join` route + `games/<game>/templates/<game>/join.html` following the established join-page shape (`page-hero` + how-it-works card + form + `btn-game`; `games/cfb/templates/cfb/join.html` is the newest reference). The form collects **no name** — it states `current_user.get_display_name()` under `id="join-current-name"` and links `/profile` (ADR-057). Decorated with `@game_must_be_open('<game>')`
- `@enrollment_required('<game>')` on every interior pick/mutation route (not on leaderboards or public standings)
- A `games/<game>/CLAUDE.md` for the game's CLI, invariants and locks
