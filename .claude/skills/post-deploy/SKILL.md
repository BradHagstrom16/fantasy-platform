---
name: post-deploy
description: Mandatory post-deploy verification (ADR-040) after Brad runs ./deploy.sh on the droplet. Hands Brad one copy-paste block, reads the output he pastes back, and reports one verdict.
disable-model-invocation: true
---

# /post-deploy

Brad has run `./deploy.sh` on the droplet (`sudo` is his; ADR-040 says a deploy is not done until it is verified). Verify the box serves what `origin/main` says it should. Rules: `deploy/CLAUDE.md`. Don't ssh to the droplet yourself: the auto-mode classifier refuses it, and the journal needs his sudo anyway.

## 1. Know what should be live

```bash
git fetch -q origin && git log --oneline -1 origin/main
git log --oneline -5 origin/main -- migrations/versions deploy/   # recent commits that touched a migration or a unit
```

Note the short SHA, and whether a commit since the last deploy carried a migration or a unit change.

## 2. Hand Brad this block

Tell him: in his droplet ssh session, from `~/fantasy-platform`, paste this and paste the whole output back. It writes nothing.

```bash
cd ~/fantasy-platform; echo "HEAD $(git rev-parse --short HEAD) dirty=$(git status --porcelain | wc -l)"
ps -o lstart=,args= -C gunicorn | head -2
systemctl is-active fantasy-platform; systemctl show fantasy-platform -p ActiveEnterTimestamp -p NRestarts
for f in deploy/*.service deploy/*.timer; do diff -q "$f" "/etc/systemd/system/$(basename "$f")" >/dev/null 2>&1 || echo "DRIFT $(basename "$f")"; done; echo "drift check done"
systemctl list-unit-files 'cfb-*.timer' 'cfp-*.timer' 'docket-*.timer' 'scores-*.timer' 'club-*.timer' 'golf-*.timer' 'worldcup-*.timer' --no-pager | grep -E 'enabled|disabled'
ls -t ~/backups | head -1
echo "db heads: $(ENVIRONMENT=production FLASK_APP=app.py venv/bin/flask db heads 2>/dev/null | tail -1)"; echo "db current: $(ENVIRONMENT=production FLASK_APP=app.py venv/bin/flask db current 2>/dev/null | tail -1)"
since=$(systemctl show fantasy-platform -p ActiveEnterTimestamp --value); echo "journal since: $since"
j=$(sudo journalctl -u fantasy-platform --since "$since" --no-pager) && { m=$(printf '%s\n' "$j" | grep -iE "error|traceback|exception|critical"); echo "journal: $(printf '%s' "$m" | grep -ci traceback) tracebacks, $(printf '%s' "$m" | grep -c .) matching lines (last 20 below)"; [ -n "$m" ] && printf '%s\n' "$m" | tail -20; echo "journal scan done"; } || echo "JOURNAL READ FAILED"
sudo systemctl --failed --no-pager
curl -sI https://cccfantasy.com/ | head -1
```

## 3. Read it against these expectations

- `HEAD` == the `origin/main` SHA, `dirty=0`.
- gunicorn's start time is AFTER the deploy (an older one means systemd still serves the old code, the load-bearing check) and its args match `deploy/fantasy-platform.service`'s `ExecStart`.
- `active`; `NRestarts` 0 or unchanged.
- No `DRIFT` line (a drifted unit means `deploy.sh`'s sync did not land).
- Timer states match `deploy/CLAUDE.md` → Scheduled jobs: club, cfb, docket and scores timers enabled in season; every `golf-*` disabled until Phase L; every `worldcup-*` disabled. Re-check that section before quoting it.
- A backup from today (ADR-067), unless he deployed with `SKIP_DB_BACKUP=1`.
- `db current` equals `db heads`, both read on the box. With `HEAD` == `origin/main`, the box's heads are `origin/main`'s. A blank value means the command failed: NOT VERIFIED.
- `journal: 0 tracebacks` and `journal scan done`, since the restart time it prints. The two counts are taken over the whole scan before the list is cut to 20 lines, so a traceback that scrolled off still counts: a traceback count above 0 is NOT VERIFIED, and more than 20 matching lines means the list is cut (ask for the scan without `| tail -20` before calling it). `JOURNAL READ FAILED`, or a blank `journal since`, is NOT VERIFIED.
- No failed `fantasy-platform`, `cfb-*`, `cfp-*`, `docket-*`, `club-*` or `scores-*` unit. A `failed` unit from a deadline catch-up clears with `sudo systemctl reset-failed <unit>`.
- The site answers `HTTP/2 200`.

## 4. Report

One line first: **VERIFIED** or **NOT VERIFIED: <the failing check>**. Then only what needs Brad's attention, each with the exact command that fixes it. No per-check table unless something failed.
