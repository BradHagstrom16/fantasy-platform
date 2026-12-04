#!/usr/bin/env bash
# PreToolUse guard for Bash. Blocks two commands that caused real incidents:
#   git add -A / --all / .   PR #140 swept a concurrent session's files into an unrelated PR.
#                            CLAUDE.md: stage by explicit path.
#   systemctl preset-all     its --dry-run is NOT a dry run; it enabled 15 timers on 2026-08-13.
#                            Caught locally and inside an ssh '...' command for the droplet.
# Reads the hook payload on stdin. Exit 2 blocks the call and shows the message to Claude.
# Test: tests/test_claude_guard_hook.py
cmd=$(jq -r '.tool_input.command // ""') || { echo 'BLOCKED: jq is required by .claude/hooks/guard-bash.sh.' >&2; exit 2; }

sep='(^|[;&|(]|\$\()[[:space:]]*'
gitpfx='git([[:space:]]+-C[[:space:]]+[^[:space:];&|]+)*[[:space:]]+add'
if printf '%s' "$cmd" | grep -Eq "${sep}${gitpfx}([[:space:]]+[^;&|]*)?[[:space:]](-A|--all|-[a-zA-Z]*A[a-zA-Z]*|\.)([[:space:];&|)]|$)"; then
    echo 'BLOCKED: stage by explicit path (CLAUDE.md, Code review). `git add -A`, `--all` and `.` sweep in files from other sessions.' >&2
    exit 2
fi

sudo_='(sudo([[:space:]]+-[^[:space:]]+)*[[:space:]]+)?'
if printf '%s' "$cmd" | grep -Eq "${sep}${sudo_}systemctl[[:space:]][^;&|]*preset-all" \
   || printf '%s' "$cmd" | grep -Eq "ssh[[:space:]].*['\"][[:space:]]*${sudo_}systemctl[[:space:]][^'\"]*preset-all"; then
    echo 'BLOCKED: never run `systemctl preset-all` (its --dry-run is NOT a dry run; deploy/CLAUDE.md). Enable or disable units by explicit name.' >&2
    exit 2
fi
exit 0
