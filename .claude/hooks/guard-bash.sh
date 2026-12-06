#!/usr/bin/env bash
# PreToolUse guard for Claude's Bash tool (it guards nothing typed in a human's shell). Blocks two
# commands that caused real incidents:
#   git add -A / --all / .   PR #140 swept a concurrent session's files into an unrelated PR.
#                            CLAUDE.md: stage by explicit path.
#   systemctl preset-all     its --dry-run is NOT a dry run; it enabled 15 timers on 2026-08-13.
# A command counts where one starts: line start, after ; & | ( or $(, and from there through an
# optional `sudo`, a `bash -c` / `sh -c` / `zsh -c` argument, or an `ssh` remote command (quoted or
# not). The executable may carry an absolute path. Quoted text elsewhere (a grep pattern, a commit
# message) passes, and so does a local command that follows an ssh call.
# This is a regex guard, not a shell parser: a ; inside quotes still reads as a boundary, which is
# what catches `ssh host 'uptime; systemctl preset-all'`. Other launchers (env, command, xargs,
# eval), variables and aliases are not read.
# Reads the hook payload on stdin. Exit 2 blocks the call and shows the message to Claude.
# Test: tests/test_claude_guard_hook.py
cmd=$(jq -r '.tool_input.command // ""') || { echo 'BLOCKED: jq is required by .claude/hooks/guard-bash.sh.' >&2; exit 2; }

sudo_='(sudo([[:space:]]+-[^[:space:]]+)*[[:space:]]+)?'
wrap="((ba|z)?sh[[:space:]]+(-[a-zA-Z]+[[:space:]]+)*-[a-zA-Z]*c[[:space:]]+[\"']?[[:space:]]*)?"
# ssh's own arguments: unquoted text and whole quoted strings, never an unquoted separator, so the
# remote command is the only thing read as one and a local command after the call is not.
sshargs="([^;&|'\"]|'[^']*'|\"[^\"]*\")*"
ssh_="(${sudo_}ssh[[:space:]]${sshargs}[[:space:]][\"']?[[:space:]]*)?"
sep="(^|[;&|(]|\\\$\\()[[:space:]]*${ssh_}${sudo_}${wrap}${sudo_}"
bin='(/[^[:space:];&|]*/)?'

gitopt='(-[Cc][[:space:]]+[^[:space:];&|]+|--?[a-zA-Z][^[:space:];&|]*)'
gitpfx="${bin}git([[:space:]]+${gitopt})*[[:space:]]+add"
if printf '%s' "$cmd" | grep -Eq "${sep}${gitpfx}([[:space:]]+[^;&|]*)?[[:space:]](-A|--all|-[a-zA-Z]*A[a-zA-Z]*|\.)([[:space:];&|)\"']|$)"; then
    echo 'BLOCKED: stage by explicit path (CLAUDE.md, Code review). `git add -A`, `--all` and `.` sweep in files from other sessions.' >&2
    exit 2
fi

if printf '%s' "$cmd" | grep -Eq "${sep}${bin}systemctl[[:space:]][^;&|]*preset-all"; then
    echo 'BLOCKED: never run `systemctl preset-all` (its --dry-run is NOT a dry run; deploy/CLAUDE.md). Enable or disable units by explicit name.' >&2
    exit 2
fi
exit 0
