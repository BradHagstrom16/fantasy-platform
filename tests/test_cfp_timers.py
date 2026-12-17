"""The CFP pool's systemd units (deploy/cfp-sync.*).

Same rationale as tests/test_docket_timers.py: `systemd-analyze verify` checks
syntax, not whether the unit runs a real command at an hour it can use.
tests/test_job_alerts.py and tests/test_sync_runs.py cover every unit's alert
lines and run recording.
"""
import re
from pathlib import Path

DEPLOY = Path(__file__).parent.parent / 'deploy'
TIMER = DEPLOY / 'cfp-sync.timer'
SERVICE = DEPLOY / 'cfp-sync.service'


def _directives(path):
    return [line for line in path.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith('#')]


def _rules(path):
    return re.findall(r'^OnCalendar=(.+)$', path.read_text(), re.MULTILINE)


def test_the_service_runs_the_morning_run_in_production():
    directives = _directives(SERVICE)
    assert [d for d in directives if d.startswith('ExecStart=')] == [
        'ExecStart=/home/deploy/fantasy-platform/venv/bin/flask cfp sync']
    assert 'Environment=ENVIRONMENT=production' in directives
    assert 'Environment=FLASK_APP=app.py' in directives
    assert 'Type=oneshot' in directives


def test_it_runs_after_the_docket_has_locked_tuesdays_lines():
    """The quarterfinals copy them, on the one morning between the Docket's
    open and the first quarterfinal's eve."""
    assert _rules(TIMER) == ['*-*-* 07:30:00 America/Chicago']
    for earlier in ('club-paper.timer', 'docket-lines.timer'):
        assert all(rule.split()[-2] < '07:30:00' for rule in _rules(DEPLOY / earlier))
    after = ' '.join(d for d in _directives(SERVICE) if d.startswith('After='))
    assert 'club-paper.service' in after and 'docket-lines.service' in after


def test_the_timer_can_be_enabled_and_replays_a_missed_morning():
    directives = _directives(TIMER)
    assert 'Persistent=true' in directives
    assert 'WantedBy=timers.target' in directives


def test_preset_all_leaves_it_alone():
    rules = [tuple(line.split()) for line in
             _directives(DEPLOY / '10-fantasy-platform.preset')]
    assert ('ignore', 'cfp-*.timer') in rules
