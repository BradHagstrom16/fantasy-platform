#!/usr/bin/env bash
# PreToolUse guard for Claude's Bash tool (it guards nothing typed in a human's shell). Blocks two
# commands that caused real incidents:
#   git add -A / --all / .   PR #140 swept a concurrent session's files into an unrelated PR.
#                            CLAUDE.md: stage by explicit path.
#   systemctl preset-all     its --dry-run is NOT a dry run; it enabled 15 timers on 2026-08-13.
# A command counts where one starts: line start, after ; & | ( or $(, and from there through an
# optional `sudo` (with its options) and a `bash -c` / `sh -c` / `zsh -c` argument. The executable
# may carry an absolute path. Quoted text elsewhere (a grep pattern, a commit message) passes.
# An `ssh` call is read differently, because the droplet is where preset-all does its damage: any
# word of its remote command (quoted or not, whatever launches it) counts as a command start, so
# the check fails closed there. What follows the ssh call locally, after an unquoted ; & or |, is
# not part of it.
# This is a regex guard, not a shell parser: a ; inside quotes still reads as a boundary, and
# locally other launchers (env, command, xargs, eval), variables and aliases are not read.
# Reads the hook payload on stdin. Exit 2 blocks the call and shows the message to Claude.
# Test: tests/test_claude_guard_hook.py
cmd=$(jq -r '.tool_input.command // ""') || { echo 'BLOCKED: jq is required by .claude/hooks/guard-bash.sh.' >&2; exit 2; }

q="'"
word='[^[:space:];&|]'
# sudo and its options. One that takes a value (`-u root`, `--user root`) takes the next word; a
# flag-only one (`-n`) does not, so `sudo -n echo …` is read as running echo.
sudoval="(-[a-zA-Z]*[CDRTUghprtu]|--(chdir|chroot|close-from|command-timeout|group|host|other-user|prompt|role|type|user))[[:space:]]+${word}+"
sudo_="(sudo([[:space:]]+(${sudoval}|-${word}*))*[[:space:]]+)?"
# A shell -c argument; its opening quote may be escaped (nested inside another quoted string).
wrap="((ba|z)?sh[[:space:]]+(-[a-zA-Z]+[[:space:]]+)*-[a-zA-Z]*c[[:space:]]+(\\\\*[\"${q}])?[[:space:]]*)?"
# ssh: its arguments are unquoted text and whole quoted strings, never an unquoted separator. The
# remote command may then sit inside one open quote, where anything up to a word start is skipped.
sq="[^${q}]*"
dq='([^"\\]|\\.)*'
sshargs="([^;&|${q}\"]|${q}${sq}${q}|\"${dq}\")*"
remote="(\\\\*(${q}(${sq}[[:space:]])?|\"(${dq}[[:space:]])?))?"
ssh_="(${sudo_}ssh[[:space:]]+(${sshargs}[[:space:]])?${remote})?"
sep="(^|[;&|(]|\\\$\\()[[:space:]]*${ssh_}${sudo_}${wrap}${sudo_}"
bin="(/${word}*/)?"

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
