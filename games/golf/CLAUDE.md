# games/golf/ — The Pay Sheet (Golf One & Done)

Renamed from Golf Pick 'Em 2026-10-06 (ADR-072); **`short_name='Golf'` is string-locked.** Registry `open` for 2027 sign-ups since 2027-01-01 (`tests/test_golf_signups.py`) and seated in the lounge: third headliner (a wide card beside the football pair, ADR-090) until the Docket's seat ends Jan 19, alone from Feb 2 (ADR-089). **A member signs the sheet and holds a line; golf's copy never says "seat"** (`tests/test_golf_signups.py`). First event Thu Jan 21 2027. UI Phase U is complete: pages and their service modules are in `games/golf/DESIGN.md`, status in `docs/golf-pickem-launch-prep-roadmap-2026-06-30.md`. Joining stays open all season while the game is open (no `join_open`, Brad 2026-10-06).

## Two leagues inside the one game (ADR-075, 2026-10-19)

- `GolfLeague` rows `handicap` (Handicap Pay Sheet, the house league) and `pollyanna` (Pollyanna Pay Sheet); `league_id` on enrollments, picks and usage (**the usage key is per league**).
- The league is in the URL (`/golf/<league>/...`); `/golf/` is the door to the viewer's league; `/golf/schedule` and `/golf/join` are shared; an unknown slug is the club 404; a league endpoint built bare outside the room raises `BuildError`.
- **One sheet to a member; only the platform admin signs both** (Brad, 2027-01-01; `routes._may_sign_another`, enforced in the join POST, not only in the copy). A wrong sheet is fixed by The Roster's move, before the first pick.
- Fee, penalty and the join-page line (`blurb`) live on the `golf_league` row, not in env: the platform admin changes fee and blurb on The Tab (`/golf/<league>/admin/payments`, "The terms"; `tests/test_golf_league_terms.py`), name, fee and penalty by `flask golf league list|set`.
- The commissioner is the league enrollment's `is_admin` (appointed from The Roster, league pages only); Settle the Book and the API meter are platform admin's. `/admin/enrollments` seats the house league; the record closes one board per league; `/admin/announce` offers `golf:<slug>` audiences.
- **Pollyanna's 2026 is a file, not lines:** it was played on Splash Sports, so `records close golf 2026` reads `games/golf/data/pollyanna_2026.json` (frozen) and `pollyanna_2026_links.json` (entry name -> username). When one of the 17 joins, add them to the link map and close again with `--force`; a re-close keeps the names already on record. Both files are public: never an email address (`tests/test_golf_pollyanna_2026.py`).
- **Payment:** golf's gate takes the league's line (`payment_nudge_for(line, is_platform_admin)`: that league's fee, hidden for that league's commissioner too), the card is the room's own `.golf-leaf.golf-settle`, and the Zelle memo names the league (ADR-075 D4; `tests/test_golf_payment_nudge.py`).
- `tests/test_golf_leagues.py`.

## Budget

**SlashGolf runs on the FREE RapidAPI tier (250 calls/mo, prod `SYNC_MODE=free`) — the `golf-*` timer cadence IS the budget gate** (`tests/test_golf_timers.py`; ~115 calls/mo). All six `golf-*` timers are on since 2027-01-01; never widen the cadence without re-doing that arithmetic.

## CLI (full surface in `games/golf/cli.py`)

Commands: `seed-schedule`, `force-schedule-sync`, `sync-run --mode {schedule,field,live,live-with-wd,withdrawals,results,earnings,remind,all}`, `refresh-live-penalties`, `import-legacy PATH [--league handicap] --dry-run [--link L=P] [--rename L=N] [--force]`, `verify-legacy [PATH] [--league handicap]`, `league list`, `league set SLUG [--name N] [--entry-fee N] [--penalty N]` (the prod 2026 import runs with `--league handicap`). `import-legacy` and `verify-legacy` also take `--season` (default 2026), and `import-legacy` takes `--no-verify`. The single-step commands `sync-schedule`, `sync-field`, `sync-results`, `sync-earnings`, `check-wd` and `remind` still exist beside `sync-run`.

- **`history list`, `history park NAMES... [--season 2026] [--dry-run]`, `history link "OLD NAME=USERNAME"... [--dry-run]` (ADR-088):** the 2026 players who had no account are history-only records. Each signs up fresh, then `link` moves their season, picks and place on the record over and deletes the record. All or nothing; nothing ever links by itself (`tests/test_golf_history.py`).

- **Never `seed-schedule` AFTER `import-legacy`:** 3 name mismatches → duplicate tournaments. Seed BEFORE or not at all.
- Hand-firing reminders on the droplet: `sudo systemctl start golf-remind.service`, never `flask golf … --mode remind` or the bare `flask golf remind` (see `games/CLAUDE.md`).

## Invariants

- **Time seam:** `games/golf/utils.get_current_time()` honors `GOLF_FAKE_NOW`, read by the room's pages, the tournament clock (lock passed, status from time) and every job: sync, CLI, reminders (`tests/test_golf_time_seam.py`).
- **Tournament dates are naive league wall clock.** A query compares them with `league_wall_clock()`, never an aware "now": production's UTC session casts that by 5 to 6 hours, which hid events from the results runs. An event may start on a Wednesday (The Sentry 2027) or a Thursday, the two starts the field timer's evening-before alert covers; a season with any other start day needs another `golf-field` run and its budget (`tests/test_golf_sync.py` locks 2027's). A passed lock is never rewritten, and an unsettled event is retried for 10 days without silencing the next one's reminders (`tests/test_golf_week_clock.py`).
- **Relationships:** plain many-to-one declared on the child, no `backref=` and no collections — query the child model directly (`tests/test_golf_model_relationships.py`).
- `SEASON_YEAR` (bare env name) is golf's season; golf owns the unprefixed keys.
