# deploy/ — timers, deploy, production ops

The app-level production invariants (`ENVIRONMENT` in three places, `ProxyFix`, the host pin, Postgres pool hygiene) are in the root CLAUDE.md.

Runbooks: job alerts + pre-migrate backups + Sentry + restore `docs/superpowers/plans/2026-09-28-ops-hardening.md` (ADR-067); origin cloak `docs/superpowers/plans/2026-07-30-origin-cloak-do-firewall.md`; first-time deploy `docs/superpowers/plans/2026-04-21-production-deployment.md`; prod re-verification template `docs/archive/production-launch-test-script.md` (WC-era); dependency refresh recipe in `constraints.txt`'s header.

## Architecture

DO Droplet (Ubuntu 24.04) running Nginx → Gunicorn (unix socket) → Flask; DO Managed Postgres over private VPC; Cloudflare proxy + Origin Certificate for TLS. Scheduled jobs run on the Droplet via systemd timers from `deploy/`.

- `deploy/nginx.conf` — site config (HTTPS, HTTP/2, gzip, HSTS, security headers, realip, the X-Forwarded-Host pin). **Manual install via its header comment — NOT synced by `deploy.sh`.**
- `deploy/fantasy-platform.service` — systemd unit for Gunicorn (3 workers, `RuntimeDirectory=fantasy-platform`, socket at `/run/fantasy-platform/gunicorn.sock`).
- `deploy.sh` — one-command deploy: `git pull` → `pip install` → **`pg_dump` to `~/backups`** (newest 10 kept; a failed dump stops the deploy before migrating, `SKIP_DB_BACKUP=1` skips it as a warning; ADR-067) → `flask db upgrade` → **sync all `deploy/*.service` + `*.timer` + `*.preset`** → `daemon-reload` → restart → verify. Unit sync (ADR-040/041) means **editing a unit file in the repo IS the deploy** — never `sudo cp`. Installing is not enabling; `systemctl enable` stays deliberate. Exits non-zero if any step warned or the service fails. Run `bash tests/test-deploy-guards.sh` after ANY `deploy.sh` edit.
- **Preset policy (ADR-044):** `deploy/10-fantasy-platform.preset`; the `10-` prefix is load-bearing (first-match wins over `90-systemd.preset`). `deploy.sh` syncs + lints it; `tests/test_systemd_preset.py` fails CI on unruled prefixes. **🚨 Never run `systemctl preset-all` — its `--dry-run` IS NOT A DRY RUN** (it really enabled 15 game timers on 2026-08-13; a PreToolUse hook now blocks it). Inspect: `systemctl list-unit-files '*.timer'` — read BOTH `STATE` and `PRESET` columns.

To ship an update (Brad runs the server side; `sudo` is his):
```bash
git push origin main                     # local
ssh deploy@<droplet-ip>                  # server
./deploy.sh                              # runs inside /home/deploy/fantasy-platform
```

**Post-deploy verification is mandatory** (ADR-040: a fix sat unshipped for five weeks). After every deploy: `systemctl status`, journal scan, unit diff, and `ps -o args= -C gunicorn` (the load-bearing check — a unit can be in sync on disk while systemd still serves an older in-memory definition). The `/post-deploy` skill prints the exact commands; full checklist `docs/archive/production-launch-test-script.md`.

## Scheduled jobs

- Every `deploy/*.timer` is installed by every deploy (ADR-041) and stays `disabled` until enabled by name. Query the truth: `systemctl list-unit-files 'worldcup-*.timer' 'cfb-*.timer' 'cfp-*.timer' 'docket-*.timer' 'golf-*.timer' 'scores-*.timer' 'club-*.timer' --no-pager` (no sudo).
- **Off for good:** `worldcup-*`. **Held until Phase L (~Jan 2027):** all six `golf-*` (free-tier cadence, ~115 API calls/mo — never widen without re-doing that arithmetic).
- **`club-paper.timer` opens BOTH games on Tuesday** (ADR-065 step 5; replaced `docket-setup.timer` and the Tuesday half of `cfb-spreads.timer`) **and `club-remind.timer` sends every reminder tier of both games** (step 9; replaced `cfb-remind.timer` + `docket-remind.timer`). The three retired units are gone from the repo; `deploy.sh` never removes a unit from the box, so they were `rm`'d by hand at the step-9 cutover, and it warns if a retired remind timer is enabled beside `club-remind.timer`. **Both club timers must stay enabled until Survivor's last CFP week in late January**, which is after the Docket's season ends on Jan 12 — never disable them when the Docket goes quiet. (2026: Survivor was decided in Week 14, so `club-paper` is done when the Docket ends on Jan 12. **`club-remind` and `scores-gameday` must stay enabled through Jan 25 2027**: the CFP pool's reminders and finals ride them through the title game.)
- **`cfp-sync.timer` (daily 7:30 AM CT) posts, announces and finishes scoring each CFP round.** It must be enabled before Tue Dec 29 2026. After `flask records close cfp 2026` (Jan 26 2027), disable it and pause its healthchecks check. `games/cfp/CLAUDE.md`.
- **Every unit a timer fires carries `OnFailure=job-alert@%N.service` + `OnSuccess=job-ping@%N.service`** (ADR-067: failure mails `ADMIN_EMAIL` the journal tail and pings healthchecks.io `/fail`; success pings the dead-man; `utils/job_alert.py`). A new timer's service needs both lines (`tests/test_job_alerts.py`); disabling a timer means pausing its healthchecks check in the same sitting.
- **Every scheduled command records its run** (open-items §H): its body runs inside `utils/sync_runs.record_run('<unit name>')` and says a stand-down or idle hour through `mark_run` (a `--scheduled` stand-down and real work both exit 0). The rows (`sync_runs`) feed the admin dashboard's Scheduled Jobs list and the Odds API balance: `utils/odds_api.py` hands each response's `x-requests-remaining` to the run in progress, so the page makes no outside call. A new timer's command must record under its unit's name and appear in `JOBS` (`tests/test_sync_runs.py` invokes every unit's real ExecStart). Read-only modes (`status`, `--dry-run`, `docket edge`) record nothing.
- Hand-firing on the droplet: `sudo systemctl start <unit>.service`, never the bare command (`games/CLAUDE.md` explains the merge guarantee). A hand-run CLI that is not a timer's job is always `ENVIRONMENT=production FLASK_APP=app.py venv/bin/flask …` from `~/fantasy-platform`.
- **Prod errors:** read them through the Sentry MCP first (set up per machine at local scope, never in a committed `.mcp.json`; errors only, no PII). The `deploy` user cannot read the system journal without sudo, so an empty non-sudo `journalctl` proves nothing.

## Network

- **Origin cloaked (ADR-043):** DO Cloud Firewall `fantasy-platform-fw`; `ufw status` showing `Nginx Full ALLOW Anywhere` is expected. UptimeRobot red while the droplet looks healthy = suspect a stale CF allowlist; rollback = detach the firewall in the DO dashboard.
- The CF range list is CI-locked across `nginx.conf`, `tests/test_client_ip_keying.py`, and the runbook marker block — update all three + the live firewall together.
- **Static asset cache debug:** `curl -sI …/static/css/style.css | grep -iE 'cf-cache-status|age'`.
