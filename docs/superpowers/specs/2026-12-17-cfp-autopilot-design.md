# CFP Confidence Pool: the morning run

Approved by Brad 2026-12-17. Amends step 2 of `2026-12-17-cfp-confidence-design.md`.

**Why:** Brad wants the pool to run the way the Docket does, with nothing to run by hand to post a round, announce it or score it. Finals and reminders already ran on shared timers. Posting rounds 2 to 4, announcing them, and catching a final the game-day pass missed did not.

**What:** `flask cfp sync`, fired daily at 7:30 AM CT by its own unit, `cfp-sync`. Three steps, each isolated from the others' failures:

1. **Finals.** Fetch scores if a game that could have ended is still open (the game-day pass gives up 12 hours after kickoff). A game still open 8 hours after kickoff is a failure, so it emails Brad.
2. **The next round.** Once every game of the posted round has kicked off, try `import_round` for the next one. The line rulings don't change. A refusal waits for the next morning, and becomes a failure from Dec 29 (round 2), Jan 5 (round 3) and Jan 19 (round 4).
3. **The announcement.** Email and push to every member once per round, with the payment strip for anyone unpaid. Latched on the round's games with the first accepted email, so a mail outage retries and nobody is mailed twice.

**Stays by hand:** the first round of a season, No Contest rulings, moved kickoffs, `records close`.

**Not doing:** previews before posting, joining the Tuesday Paper, announcing a round whose games have all started.

## Approaches

1. **Its own timer (chosen).** One `systemctl enable`, and its own alert, dead-man check and dashboard row, as every other job has.
2. **Ride `club-remind`.** No setup step, but an odds feed failure would mark the reminder desk failed and could delay reminders.
3. **Ride `scores-gameday`.** It runs in the afternoon and evening, after the members should already have the board.

7:30 is after the Docket's 7:00 AM line run, whose locked lines the quarterfinals copy.
