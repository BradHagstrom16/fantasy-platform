# Pollyanna's 2026 season on The Record: design

Approved by Brad 2027-01-01. A small change, so this is the short form.

**Why.** The Pollyanna group played its 2026 One & Done on Splash Sports and moves to the Club for
2027. Their season deserves the same place on The Record as Handicap's. Brad has the final
standings (17 entries) and nothing finer: no picks, no weeks.

**What.** `flask records close golf 2026 --force` writes a 17-name Pollyanna board beside
Handicap's. Each row prints place, name and money, as Handicap's do.

**Approaches**

1. *A frozen standings file plus a link map* (picked): what Survivor 2025 does. No schema change,
   and the one writer of the record stays `flask records close`.
2. *Import as 2026 lines in the golf tables*: rejected. It needs accounts for people who have
   none, and the room would show a season with no picks, no race and no used golfers.
3. *A page of its own, or a note in a letter*: rejected. The Record is where closed seasons live.

**The parts**

- `games/golf/data/pollyanna_2026.json`: every column Splash gave (place, name, winnings, to par,
  FedEx points, cuts made, starts, dollars back). Frozen.
- `games/golf/data/pollyanna_2026_links.json`: entry name -> Club username, 9 of 17, each checked
  against production on 2027-01-01. Hand-kept; it grows as members join.
- `games/golf/services/records.py`: a league and year in `ARCHIVED_BOARDS` takes its board from
  the files; every other league and year still reads the live lines.
- `models/records.py::link_accounts`: the name -> account rule Survivor 2025 already had, shared.
  A name the archive doesn't hold, or a username nobody has, refuses the close.

**Privacy.** The 15th entry's name on Splash was an email address. The Record and this repo are
public, so it is recorded as `CTIERNEY312` and the address is written nowhere (Brad, 2027-01-01).

**Trophy.** The winner, STATEVILLE, has no account, so nobody wears Pollyanna's 2026 trophy until
they join and are linked. Handicap's champion keeps theirs.

**Not in scope.** 2027 still starts blank: $0 and no used golfers. No archive link on the board,
because the room has no page for that season. The Splash figures never mix with Handicap's.

**Going live.** Deploy, then Brad runs the close with `--force` once. When more of the 17 have
joined, add them to the link map, deploy and run it again. Each forced close rewrites Handicap's
board too: same results, but with its members' display names as of that day.
