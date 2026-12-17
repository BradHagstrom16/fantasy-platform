"""
Shared platform client for The Odds API
=======================================
One resilient, sport-parameterized entry point for every platform call to The
Odds API (scores, events, odds). Lifted from games/cfb/services/odds_api.py
(D5, Docket eng review 2026-08-11) so CFB Survivor and The Docket share a
single client instead of growing per-game copies; each game supplies its own
sport via sport_base_url() — the client layer hardcodes no sport.

Retries transient failures (network errors, 429, 5xx) with capped exponential
backoff + jitter so a momentary blip on the droplet (a DNS hiccup or ephemeral
source-address "address unavailable"/EADDRNOTAVAIL failure) doesn't skip a
weekly run and fire a false admin alert — the next attempt self-heals within
seconds. Only a *sustained* outage raises OddsApiError.

Credit logging lives here, in the wrapper: every response handed back to a
caller logs the API's x-requests-remaining / x-requests-used headers, so burn
is reported on every call from every caller with no per-call-site discipline.
The same number goes to the recorded job run in progress (utils/sync_runs.py),
which is where the admin dashboard reads the balance.

Mirrors the Golf sync's _make_request (games/golf/services/sync.py) and the
World Cup _api_get (games/worldcup/services/sync.py, PR #82).
"""
import logging
import random
import re
import time

import requests

from utils.sync_runs import note_credits

logger = logging.getLogger(__name__)

ODDS_API_ROOT = 'https://api.the-odds-api.com/v4'

# 4 attempts with capped exponential backoff worst-cases well under the
# sync timers' run budgets.
ODDS_API_MAX_RETRIES = 4
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


# Matches the parameter, not the key's value: requests percent-encodes the
# value, so replacing the raw key would miss it.
_KEY_PARAM = re.compile(r'(apiKey=)[^&\s\'")]+')


class OddsApiError(Exception):
    """Raised when The Odds API is unreachable after exhausting retries."""


def sport_base_url(sport_key):
    """Build the v4 base URL for one sport (e.g. 'americanfootball_ncaaf')."""
    return f'{ODDS_API_ROOT}/sports/{sport_key}'


def _log_credits(resp, url):
    remaining = resp.headers.get('x-requests-remaining', 'unknown')
    used = resp.headers.get('x-requests-used', 'unknown')
    logger.info('Odds API credits: %s remaining, %s used (GET %s)',
                remaining, used, url)
    # The admin dashboard's balance: the run in progress keeps the lowest.
    if remaining.isdigit():
        note_credits(int(remaining))


def odds_api_get(url, params=None, timeout=30, retries=ODDS_API_MAX_RETRIES):
    """GET an Odds API endpoint with retry on transient failures.

    Returns the requests.Response so callers keep inspecting
    .status_code / .json() / .headers exactly as before. Network errors and
    429/5xx are retried; a permanent 4xx response is returned immediately for
    the caller's existing ``if status != 200`` branch to handle. Raises
    OddsApiError only when a transient failure persists across every attempt.
    Every returned response logs the account's remaining credits.
    """
    backoff = 1.5
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
        except requests.RequestException as exc:  # transient network error: retry
            # The exception's text holds the full URL, key included. Never use
            # exc itself below: this string is logged, mailed and stored.
            last_error = _KEY_PARAM.sub(r'\1[redacted]', str(exc))
            logger.warning('Odds API network error on %s (attempt %s/%s): %s',
                           url, attempt, retries, last_error)
        else:
            # 200, or a permanent (non-retryable) status — hand back to caller.
            if resp.status_code == 200 or resp.status_code not in _RETRYABLE_STATUS:
                _log_credits(resp, url)
                return resp
            last_error = f'HTTP {resp.status_code}'
            logger.warning('Odds API returned HTTP %s on %s (attempt %s/%s)',
                           resp.status_code, url, attempt, retries)
        if attempt < retries:
            sleep_for = min(60, backoff * (2 ** (attempt - 1)))
            sleep_for *= (1 + random.uniform(-0.25, 0.25))
            time.sleep(max(0.5, sleep_for))
    raise OddsApiError(last_error or f'request to {url} failed after {retries} attempts')


def odds_credits_remaining(api_key, timeout=30):
    """The account's remaining monthly credits, read off a FREE call.

    ``/sports`` costs nothing and still carries ``x-requests-remaining``, so
    a caller can decide whether to spend before spending (the game-day
    pass's credit floor, ADR-063). Returns ``None`` on any failure — a
    probe that cannot answer must never block the caller by itself.
    """
    try:
        resp = odds_api_get(f'{ODDS_API_ROOT}/sports',
                            params={'apiKey': api_key}, timeout=timeout)
    except OddsApiError:
        return None
    if resp.status_code != 200:
        return None
    try:
        return int(resp.headers.get('x-requests-remaining'))
    except (TypeError, ValueError):
        return None
