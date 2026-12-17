"""
The Pay Sheet — Constants
============================
League-specific constants for tournament filtering, purse estimates,
and season configuration.
"""
from datetime import UTC, datetime

# The Pay Sheet's leagues (ADR-075): (slug, name, ordinal, entry fee).
# Ordinal 1 is the house league. Production's rows were written by migration
# 32cd68a3e8ea from its own literals, so a league added here reaches prod only
# with a new migration; services/leagues.py::seed_leagues builds these rows
# (penalty models.PENALTY_PER_INCIDENT) for a create_all database, the tests.
# After the seed `flask golf league set` changes a league's name, fee or penalty.
LEAGUE_SEED = (
    ('handicap', 'Handicap Pay Sheet', 1, 25),
    ('pollyanna', 'Pollyanna Pay Sheet', 2, 25),
)

# Who each sheet is for, one line each on the join page (placeholders Brad
# replaces; keyed by slug like LEAGUE_SEED).
LEAGUE_BLURBS = {
    'handicap': 'The Thursday crowd that came over from the old site.',
    'pollyanna': 'The group that moved over from Splash.',
}

# Tournaments to EXCLUDE from the league
# (opposite-field events, playoffs finale, special events)
EXCLUDED_TOURNAMENTS = {
    'Puerto Rico Open',
    'ONEflight Myrtle Beach Classic',
    'ISCO Championship',
    'Corales Puntacana Championship',
    'TOUR Championship',
    'Presidents Cup',
}

# The SlashGolf free tier (RapidAPI): calls per month. The golf-* timer cadence
# is the budget (tests/test_golf_timers.py); the admin meter only reports
# against this (services/api_usage.py).
API_MONTHLY_LIMIT = 250

# PGA Tour purse amounts (in dollars), shown until the API posts the real one.
# Names must match exactly what API returns or what's in database. These are
# the 2026 figures; an event new or renamed in 2027 carries the purse of the
# event it replaced, since most 2027 purses were not yet published.
PURSE_ESTIMATES = {
    'Sony Open in Hawaii': 9_100_000,
    'The American Express': 9_200_000,
    'Farmers Insurance Open': 9_600_000,
    'WM Phoenix Open': 9_600_000,
    'AT&T Pebble Beach Pro-Am': 20_000_000,
    'The Genesis Invitational': 20_000_000,
    'Cognizant Classic': 9_600_000,
    'Arnold Palmer Invitational presented by Mastercard': 20_000_000,
    'THE PLAYERS Championship': 25_000_000,
    'Valspar Championship': 9_100_000,
    "Texas Children's Houston Open": 9_900_000,
    'Valero Texas Open': 9_800_000,
    'Masters Tournament': 22_500_000,
    'RBC Heritage': 20_000_000,
    'Zurich Classic of New Orleans': 9_500_000,
    'Cadillac Championship': 20_000_000,
    'Truist Championship': 20_000_000,
    'PGA Championship': 19_000_000,
    'THE CJ CUP Byron Nelson': 10_300_000,
    'Charles Schwab Challenge': 9_900_000,
    'the Memorial Tournament presented by Workday': 20_000_000,
    'RBC Canadian Open': 9_800_000,
    'U.S. Open': 21_500_000,
    'Travelers Championship': 20_000_000,
    'John Deere Classic': 8_800_000,
    'Genesis Scottish Open': 9_000_000,
    'The Open Championship': 17_000_000,
    '3M Open': 8_800_000,
    'Rocket Classic': 10_000_000,
    'Wyndham Championship': 8_500_000,
    'FedEx St. Jude Championship': 20_000_000,
    'BMW Championship': 20_000_000,
    # 2027 names
    'The Sentry': 9_600_000,                              # was Farmers Insurance Open
    'Cognizant Classic in The Palm Beaches': 9_600_000,   # was Cognizant Classic
    'The Players Championship': 25_000_000,               # was THE PLAYERS Championship
    'Sompo Championship': 10_000_000,                     # Rocket Classic's week
    'GO by Raymond James': 8_500_000,                     # was Wyndham Championship
}
DEFAULT_PURSE = 10_000_000  # Fallback for tournaments not in PURSE_ESTIMATES

# Minimum field size for "picks open" notification
MIN_FIELD_SIZE = 50

# ============================================================================
# Locked season schedules — seeded by `flask golf seed-schedule`
# ============================================================================
# The league's season is fixed before it starts. 2026 mirrors the standalone
# `import_tournaments.py` (start dates, team-event flag) and additionally
# carries the major flag so the x1.5 multiplier + penalty apply from seed.
# Format: (start_date "M/D/YYYY", name, is_team_event, is_major).
# Purses come from PURSE_ESTIMATES (real major purses live above).
TOURNAMENTS_2026 = [
    ("1/15/2026", "Sony Open in Hawaii", False, False),
    ("1/22/2026", "The American Express", False, False),
    ("1/29/2026", "Farmers Insurance Open", False, False),
    ("2/5/2026", "WM Phoenix Open", False, False),
    ("2/12/2026", "AT&T Pebble Beach Pro-Am", False, False),
    ("2/19/2026", "The Genesis Invitational", False, False),
    ("2/26/2026", "Cognizant Classic", False, False),
    ("3/5/2026", "Arnold Palmer Invitational presented by Mastercard", False, False),
    ("3/12/2026", "THE PLAYERS Championship", False, False),
    ("3/19/2026", "Valspar Championship", False, False),
    ("3/26/2026", "Texas Children's Houston Open", False, False),
    ("4/2/2026", "Valero Texas Open", False, False),
    ("4/9/2026", "Masters Tournament", False, True),
    ("4/16/2026", "RBC Heritage", False, False),
    ("4/23/2026", "Zurich Classic of New Orleans", True, False),
    ("4/30/2026", "Cadillac Championship", False, False),
    ("5/7/2026", "Truist Championship", False, False),
    ("5/14/2026", "PGA Championship", False, True),
    ("5/21/2026", "THE CJ CUP Byron Nelson", False, False),
    ("5/28/2026", "Charles Schwab Challenge", False, False),
    ("6/4/2026", "the Memorial Tournament presented by Workday", False, False),
    ("6/11/2026", "RBC Canadian Open", False, False),
    ("6/18/2026", "U.S. Open", False, True),
    ("6/25/2026", "Travelers Championship", False, False),
    ("7/2/2026", "John Deere Classic", False, False),
    ("7/9/2026", "Genesis Scottish Open", False, False),
    ("7/16/2026", "The Open Championship", False, True),
    ("7/23/2026", "3M Open", False, False),
    ("7/30/2026", "Rocket Classic", False, False),
    ("8/6/2026", "Wyndham Championship", False, False),
    ("8/13/2026", "FedEx St. Jude Championship", False, False),
    ("8/20/2026", "BMW Championship", False, False),
]

# 2027: 31 events. Names and dates are the SlashGolf feed's own (its 2027
# schedule, read 2026-12-17), so every row links to its real id by name.
# Left out, as in 2026: opposite-field events and the Tour Championship.
TOURNAMENTS_2027 = [
    ("1/21/2027", "The American Express", False, False),
    ("1/27/2027", "The Sentry", False, False),  # Wednesday to Saturday
    ("2/4/2027", "AT&T Pebble Beach Pro-Am", False, False),
    ("2/11/2027", "WM Phoenix Open", False, False),
    ("2/18/2027", "The Genesis Invitational", False, False),
    ("2/25/2027", "Cognizant Classic in The Palm Beaches", False, False),
    ("3/4/2027", "Cadillac Championship", False, False),
    ("3/11/2027", "The Players Championship", False, False),
    ("3/18/2027", "Arnold Palmer Invitational presented by Mastercard", False, False),
    ("3/25/2027", "Texas Children's Houston Open", False, False),
    ("4/1/2027", "Valero Texas Open", False, False),
    ("4/8/2027", "Masters Tournament", False, True),
    ("4/15/2027", "RBC Heritage", False, False),
    ("4/22/2027", "Zurich Classic of New Orleans", True, False),
    ("4/29/2027", "THE CJ CUP Byron Nelson", False, False),
    ("5/6/2027", "Valspar Championship", False, False),
    ("5/13/2027", "Truist Championship", False, False),
    ("5/20/2027", "PGA Championship", False, True),
    ("5/27/2027", "Charles Schwab Challenge", False, False),
    ("6/3/2027", "the Memorial Tournament presented by Workday", False, False),
    ("6/10/2027", "RBC Canadian Open", False, False),
    ("6/17/2027", "U.S. Open", False, True),
    ("6/24/2027", "Travelers Championship", False, False),
    ("7/1/2027", "John Deere Classic", False, False),
    ("7/8/2027", "Genesis Scottish Open", False, False),
    ("7/15/2027", "The Open Championship", False, True),
    ("7/22/2027", "3M Open", False, False),
    ("7/29/2027", "Sompo Championship", False, False),
    ("8/5/2027", "GO by Raymond James", False, False),
    ("8/12/2027", "FedEx St. Jude Championship", False, False),
    ("8/19/2027", "BMW Championship", False, False),
]

# A new season adds a row to both. A missing year raises, never borrows
# another season's dates.
SEASON_SCHEDULES = {2026: TOURNAMENTS_2026, 2027: TOURNAMENTS_2027}

# Ignore any API event starting on or after this date (the Tour Championship
# and the fall events).
SEASON_CUTOFFS = {
    2026: datetime(2026, 8, 24, tzinfo=UTC),
    2027: datetime(2027, 8, 24, tzinfo=UTC),
}
