"""The Bash guard hook (.claude/hooks/guard-bash.sh) blocks what CLAUDE.md forbids.

`git add -A` / `--all` / `.` (PR #140 swept a co-tenant's files) and `systemctl preset-all`
(its --dry-run enabled 15 timers on 2026-08-13), and nothing else: ordinary staging,
greps for the phrase and explicit-name systemctl calls must pass.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / '.claude' / 'hooks' / 'guard-bash.sh'
SETTINGS = Path(__file__).resolve().parent.parent / '.claude' / 'settings.json'

pytestmark = pytest.mark.skipif(shutil.which('jq') is None, reason='the hook needs jq')


def _run(command):
    payload = json.dumps({'tool_name': 'Bash', 'tool_input': {'command': command}})
    return subprocess.run(['bash', str(HOOK)], input=payload, capture_output=True, text=True)


@pytest.mark.parametrize('command', [
    'git add -A',
    'git add .',
    'git add --all',
    'git add -Av',
    'git -C .claude/worktrees/x add -A',
    'cd /repo && git add . && git commit -m x',
    'git add -u . ',
    'systemctl preset-all',
    'sudo systemctl preset-all --dry-run',
    'ssh deploy@host "sudo systemctl preset-all"',
    "ssh deploy@host 'cd app && sudo systemctl preset-all'",
    'ssh deploy@host sudo systemctl preset-all',
    'ssh -t deploy@host sudo systemctl preset-all --dry-run',
    '/usr/bin/systemctl preset-all',
    'sudo /bin/systemctl preset-all',
    'git -c core.quotePath=false add -A',
    'git --no-pager -C x add .',
    'bash -c "git add -A"',
    "sh -c 'sudo systemctl preset-all'",
    '/usr/bin/git add -A',
    '/opt/homebrew/bin/git -C x add .',
    'sudo git add -A',
    'sudo bash -c "systemctl preset-all"',
    "ssh deploy@host 'uptime; systemctl preset-all'",
    'ssh deploy@host sudo /usr/bin/systemctl preset-all',
    'ssh -o "StrictHostKeyChecking=no" deploy@host \'sudo systemctl preset-all\'',
    'ssh deploy@host "sudo bash -c \'systemctl preset-all\'"',
    # Inside an ssh remote command the check fails closed: any launcher, any quoting depth.
    'ssh deploy@host "sudo bash -c \\"systemctl preset-all\\""',
    "ssh deploy@host 'sudo -u root systemctl preset-all'",
    'ssh deploy@host sudo -u root systemctl preset-all',
    "ssh deploy@host 'env SYSTEMD_PAGER= systemctl preset-all'",
    'ssh deploy@host "if true; then systemctl preset-all; fi"',
    'ssh deploy@host \\"sudo systemctl preset-all\\"',
    'sudo -u root systemctl preset-all',
    'sudo -u deploy git add -A',
    'sudo -n systemctl preset-all',
    'sudo -nu root systemctl preset-all',
    'sudo --user root systemctl preset-all',
    'sudo -E -u deploy git add -A',
])
def test_blocks(command):
    result = _run(command)
    assert result.returncode == 2, command
    assert 'BLOCKED' in result.stderr


@pytest.mark.parametrize('command', [
    'git add CLAUDE.md games/cfb/CLAUDE.md',
    'git add .claude/settings.json',
    'git add ./tests/test_x.py',
    'git status --short',
    'grep -n "systemctl preset-all" CLAUDE.md',
    'git commit -m "never git add -A"',
    'sudo systemctl enable --now club-remind.timer',
    "ssh deploy@host 'systemctl list-unit-files \"*.timer\"'",
    'ssh deploy@host sudo systemctl status club-remind.timer',
    "grep -n \"ssh deploy@host 'sudo systemctl preset-all'\" CLAUDE.md",
    'git -c core.quotePath=false add games/cfb/CLAUDE.md',
    'bash -c "git add tests/test_x.py"',
    '/usr/bin/git add tests/test_x.py',
    'sudo git add tests/test_x.py',
    # The ssh arm reads only the remote command: a pipe or a local command after it is not one.
    "ssh deploy@host 'systemctl list-unit-files | grep preset-all'",
    "ssh deploy@host 'uptime'; echo systemctl preset-all",
    'ssh deploy@host uptime | grep preset-all',
    'ssh deploy@host \'grep -n "systemctl preset-all" CLAUDE.md\'',
    "ssh deploy@host 'sudo -u root systemctl status club-remind.timer'",
    'sudo -u deploy git add tests/test_x.py',
    # -n takes no value, so `echo` is the command and the phrase is only printed.
    'sudo -n echo systemctl preset-all',
])
def test_allows(command):
    assert _run(command).returncode == 0, command


def test_wired_into_project_settings():
    hooks = json.loads(SETTINGS.read_text())['hooks']['PreToolUse']
    commands = [h['command'] for entry in hooks if entry['matcher'] == 'Bash' for h in entry['hooks']]
    assert any('guard-bash.sh' in c for c in commands)
