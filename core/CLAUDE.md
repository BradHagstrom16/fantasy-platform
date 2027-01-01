# core/ — letters, announce, Tribune, The Wire, The Record

The cross-game rules (Club Letter, display names, avatars, payment, phone) are in the root CLAUDE.md. This file holds the platform features under `core/`.

```bash
FLASK_APP=app.py venv/bin/flask push test --user <username|email>   # Send the fixed test dispatch to every device that member subscribed (core/push/cli.py); prints the delivered count
FLASK_APP=app.py venv/bin/flask tribune backfill   # One-shot, idempotent, sends nothing: files the pre-desk letters and stores page copies on letters sent before those columns existed (core/tribune/cli.py)
FLASK_APP=app.py venv/bin/flask records close GAME YEAR [--force]   # Put a finished season on the record (ADR-068). Hand-run at season end, never a timer. Refuses while the game says the season runs, an invalid or empty board, and a season already on record without --force. Prints the names still without an account (Survivor 2025: extend games/cfb/data/season_2025_links.json, re-run with --force). A Docket season needs its `SEASON_CALENDARS` entry; golf closes once every event of that year is banked and writes one board per league with an enrollee (ADR-075)
FLASK_APP=app.py venv/bin/flask records show [GAME YEAR]           # Read the record: every season on it, or one board
```

## Email

- **Prod sends via Brevo SMTP relay** (DO blocks 25/465/587); `MAIL_FROM_ADDRESS` is the DKIM-authenticated sender (**Gmail silently drops mail From the bare SMTP-login address**).
- **Receipts:** CFB mails one for every pick made or changed, from the route; the Docket mails one per sitting through the hourly desk firing (`games/docket/CLAUDE.md`, ADR-070).

## Admin announcements (`/admin/announce`)

- **Audiences are registry slugs plus golf's leagues (ADR-075):** `core/audiences.py::audience_choices()` is the one catalogue (`golf` = every league, `golf:handicap`, `golf:pollyanna`, labelled by the league's name), read by `core/admin/announce.py` (the resolver, the validator, the stored comma-joined keys, the picker, the labels) and by `core/tribune/routes.py` (the audience line, built once per request) (`tests/test_admin_announce.py`, `tests/test_tribune.py`).
- **Markup, never HTML:** `utils/letter_markup.py` parses the body into Club Letter blocks (every helper in `utils/email_layout.py`); every mistake is a line-numbered error, never a silent drop. Live boards (`[[survivor-board]]`, `[[docket-week week=3]]`, …) live in `games/<slug>/services/announce_blocks.py` and show a COMPLETE Survivor / GRADED Docket week only (the reveal guard). Drafts and the sent archive are `models.content.Announcement`: a sent row is immutable, keeps the mailed copy (`sent_html`/`sent_plain`), and `claim_for_send` sends it once (`tests/test_letter_markup.py`, `tests/test_announce_blocks.py`, `tests/test_announce_drafts.py`).

## The Tribune (`core/tribune/`, `/tribune`)

The members-only archive of every sent announcement, filed under the season week it speaks to (the "Week N" in its headline or subject, else the Docket week math's club week of the send; `services.filed_week`). The send stores TWO more things beside the mailed copy: `sent_page_html` (the same `Letter` through `utils.email_layout.render_letter_page` and `templates/letters/page.j2`, the letter's blocks with no shell, so a live board is frozen as of the send) and `week_number`. **Never re-render a sent issue from `body` on read** (a row without the page copy prints its `sent_plain`); `flask tribune backfill` is the one-shot for rows sent before those columns existed (idempotent, boards as of the backfill date; a body that no longer parses is skipped and named, the rest commit). The lounge's "Latest letter" line reads `models.content.latest_issue()` only, never the blueprint (hijack lock). `templates/email/` must hold only `letter.j2` (`tests/test_email_letter.py`), which is why the page shell lives under `templates/letters/`. `tests/test_tribune.py`.

## The Wire (`core/push/`, live 2026-09-14)

Blueprint `core/push/` (`/app`, `/sw.js` rendered from `sw.js.j2`, `/manifest.webmanifest`, `/push/subscribe|unsubscribe|test`), sender `utils/push.py::send_push`, model `models/push.py::PushSubscription`, client `static/js/push.js`. No timers of its own.

- **Distribution (ADR-074):** the lounge strip, The Wire in the account menu (every member, since `/app` is also where a member turns it off), the `/profile` link, and a nudge after a pick in each room. **Every one of those but the menu item is omitted by the server for a member who holds any live `PushSubscription` row, on any device** (`core/context.py::member_on_the_wire`, the `on_the_wire()` template callable; "this member, not this device", Brad 2026-10-08). push.js never hides a nudge.
- **`/app`'s preview** reads the `wire_preview` registry callable only through `games.registry.wire_preview_for` (`core/push` imports nothing under `games.` but the registry); each game's `services/wire_preview.py` builds it from the sender's own pure copy functions, so preview and sender share one source (`tests/test_wire_preview.py`). `/app` never strands on "Checking": a failed registration falls to the `nopush` panel (`tests/test_wire_distribution.py`).
- **`/sw.js` must reach the browser `no-cache`** — Cloudflare caches by `.js` extension, so a CF Cache Rule ("Bypass service worker") backs the origin header; any new root-served asset needing origin cache headers needs its own rule.

## The Record (ADR-068)

`models/records.py::SeasonFinish` (`season_finishes`) holds one row per member per finished season, written only by `flask records close` (`core/records/cli.py`) through the registry seam `GameRegistryEntry.season_finishes(season_year)` (each game's `services/records.py`; raises `SeasonNotClosed` while the season runs). `record_season` is the one validation boundary (`InvalidBoard`).

- **A board has a `division` (ADR-075):** the league slug with its name frozen beside it, `''` for Survivor, the Docket and the World Cup; `finishes_for(game, year, division=None)` reads every division or one, and the reigning-champion derivation crowns every division's place 1 (`tests/test_records.py`, `tests/test_records_migration.py`).
- The reigning champion is the linked place-1 rows of each game's latest closed season; cached on `g`, cleared before every request and by the writer; a model test needs the `app` fixture.
- `core/records/` and `models/records.py` import nothing under `games.` but `games.registry` (`tests/test_records_cli.py`).
- **`/records` ("The Record") is the public page over it** (`core/records/routes.py`, the Tribune's light register, `.records-*` classes only; archive links through `SEASON_ARCHIVES`; `tests/test_records_page.py`, `tests/test_navbar_club_links.py`).
- Survivor 2025 links archive names to accounts through `games/cfb/data/season_2025_links.json` (name -> username), never inside the frozen `season_2025.json`. Pollyanna's golf 2026 has the same pair in `games/golf/data/`; both read the map through `models.records.link_accounts`.
