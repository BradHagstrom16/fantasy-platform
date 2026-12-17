"""
Fantasy Sports Platform - Configuration
=========================================
Environment-based configuration classes.
"""
import os
from datetime import timedelta
from typing import ClassVar

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# The development fallback key. Production refuses to boot on it (or on a
# blank key): app.py::refuse_default_secret_key. A key anyone can read in this
# public repo would let them sign a session cookie for any member.
DEV_SECRET_KEY = 'dev-secret-key-change-in-production'


class Config:
    """Base configuration."""
    SECRET_KEY = os.environ.get('SECRET_KEY', DEV_SECRET_KEY)

    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'fantasy_platform.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    PLATFORM_TIMEZONE = os.environ.get('PLATFORM_TIMEZONE', 'America/Chicago')

    # Email
    EMAIL_ADDRESS = os.environ.get('EMAIL_ADDRESS', '')
    EMAIL_PASSWORD = os.environ.get('EMAIL_PASSWORD', '')
    # Visible From-address, decoupled from the SMTP auth user (EMAIL_ADDRESS). Empty
    # default → utils/email.send_platform_email falls back to EMAIL_ADDRESS. Required so
    # production sends from the DKIM-authenticated commish@cccfantasy.com rather than the
    # SMTP-login address, which Gmail drops as unauthenticated.
    MAIL_FROM_ADDRESS = os.environ.get('MAIL_FROM_ADDRESS', '')
    # Where game-admin alert emails (score-sync results, setup failures) are
    # delivered. In prod EMAIL_ADDRESS is the Brevo SMTP *login*, not an inbox,
    # so alerts must not default to it there — set ADMIN_EMAIL to a real
    # mailbox. Empty default → senders fall back to EMAIL_ADDRESS (fine in dev,
    # where EMAIL_ADDRESS is a real account).
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', '')
    SMTP_SERVER = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', '587'))
    SITE_URL = os.environ.get('SITE_URL', 'http://localhost:5000')

    # The Pay Sheet Settings
    SEASON_YEAR = int(os.environ.get('SEASON_YEAR', '2026'))
    SYNC_MODE = os.environ.get('SYNC_MODE', 'standard').lower()
    FIXED_DEADLINE_HOUR_CT = int(os.environ.get('FIXED_DEADLINE_HOUR_CT', '7'))
    # SlashGolf (RapidAPI) key for the The Pay Sheet sync. Plumbed through
    # config so app-context callers read current_app.config['SLASHGOLF_API_KEY']
    # rather than os.environ directly — the MAIL_FROM_ADDRESS gotcha: a key read
    # via current_app.config.get() that has no os.environ.get() line here is
    # silently None in prod. Empty default → the CLI refuses to run a sync.
    SLASHGOLF_API_KEY = os.environ.get('SLASHGOLF_API_KEY', '')
    SLASHGOLF_API_HOST = 'live-golf-data.p.rapidapi.com'
    STATUS_REFRESH_INTERVAL_SECONDS = int(os.environ.get('STATUS_REFRESH_INTERVAL_SECONDS', '300'))
    PICKS_VISIBLE_AFTER_DEADLINE = True

    # CFB Survivor Pool Settings
    ODDS_API_KEY = os.environ.get('ODDS_API_KEY', '')
    CFB_ENTRY_FEE = int(os.environ.get('CFB_ENTRY_FEE', '25'))
    CFB_SEASON_YEAR = int(os.environ.get('CFB_SEASON_YEAR', '2026'))

    # The Docket Settings (season year lives in games/docket/services/weeks.py,
    # the week-math SSoT — deliberately not a config knob)
    DOCKET_ENTRY_FEE = int(os.environ.get('DOCKET_ENTRY_FEE', '60'))
    # `flask docket edge` only: a separate Odds API key so the commissioner's
    # own line scans never spend the club key the scores passes run on. Blank
    # falls back to ODDS_API_KEY.
    DOCKET_EDGE_ODDS_API_KEY = os.environ.get('DOCKET_EDGE_ODDS_API_KEY', '')
    # The purse (rulings doc Amendments, 2026-09-03): a fixed prize to each
    # week's top sheet across TOTAL_WEEKS, then a percent split of what is
    # left into first / second / third (games/docket/services/purse.py).
    DOCKET_WEEKLY_PRIZE = int(os.environ.get('DOCKET_WEEKLY_PRIZE', '20'))
    DOCKET_PODIUM_SPLIT = tuple(
        int(x) for x in os.environ.get('DOCKET_PODIUM_SPLIT', '65,25,10').split(','))

    # CFP Confidence Pool: the entry, and the pot's split into first / second /
    # third (percent, sums to 100; games/cfp/services/payment.py).
    CFP_ENTRY_FEE = int(os.environ.get('CFP_ENTRY_FEE', '10'))
    CFP_PODIUM_SPLIT = tuple(
        int(x) for x in os.environ.get('CFP_PODIUM_SPLIT', '65,25,10').split(','))

    # World Cup Fantasy Pool — football-data.org sync
    FOOTBALL_DATA_API_KEY = os.environ.get('FOOTBALL_DATA_API_KEY', '')

    # Member payment rails (utils/payment.py::payment_rails) — where the
    # "Settle the Tab" nudge + the picks-open emails send a member's buy-in.
    # Defaults ARE the live values (already public in
    # games/worldcup/constants.py) so launch needs no .env edit; blank either
    # one to hide every nudge. The frozen World Cup keeps its own constants.
    PAYMENT_VENMO_HANDLE = os.environ.get('PAYMENT_VENMO_HANDLE', 'Bradley-Hagstrom')
    PAYMENT_ZELLE_PHONE = os.environ.get('PAYMENT_ZELLE_PHONE', '(630) 408-3424')

    # Web Push (installable-app "The Wire" — utils/push.py). VAPID keypair signs
    # every push; the private key is a secret on the same footing as SECRET_KEY
    # (rotating it orphans every subscription). All three read via os.environ so
    # current_app.config.get() sees them — the MAIL_FROM_ADDRESS gotcha above.
    # Blank private key OR subject → send_push is a no-op (feature off), the
    # blank-config-hides-feature convention (utils/payment.py). Generate the
    # keypair locally with `vapid --gen`; store the single-line base64url forms
    # in .env (never the multi-line PEM), the private key at Brad's TTY only.
    VAPID_PRIVATE_KEY = os.environ.get('VAPID_PRIVATE_KEY', '')
    VAPID_PUBLIC_KEY = os.environ.get('VAPID_PUBLIC_KEY', '')
    VAPID_SUBJECT = os.environ.get('VAPID_SUBJECT', '')

    # Error tracking (utils/observability.py). Blank = Sentry is never
    # initialized, the blank-config-hides-feature convention.
    SENTRY_DSN = os.environ.get('SENTRY_DSN', '')

    # Dead-man pings for the scheduled jobs (utils/job_alert.py, fired by the
    # deploy/job-ping@ and job-alert@ templates). A healthchecks.io project
    # ping key; blank = no pings, and the failure email still goes out.
    HEALTHCHECKS_PING_KEY = os.environ.get('HEALTHCHECKS_PING_KEY', '')

    # Rate limiting (Flask-Limiter reads this at init_app; extensions.py
    # deliberately passes no storage_uri so this key stays authoritative).
    # memory:// is correct for single-process dev; production overrides below.
    RATELIMIT_STORAGE_URI = os.environ.get('RATELIMIT_STORAGE_URI', 'memory://')

    # CSRF
    WTF_CSRF_ENABLED = True


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    # Flask-Login's remember cookie lives 365 days and carries the member's
    # auth_id, so it gets the session cookie's flags: never over plain HTTP,
    # never readable by page script, never sent on a cross-site POST.
    REMEMBER_COOKIE_SECURE = True
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = 'Lax'
    # Managed Postgres closes idle connections; long-lived Gunicorn workers
    # must re-check before use and recycle before the provider's idle timeout.
    SQLALCHEMY_ENGINE_OPTIONS: ClassVar[dict] = {
        'pool_pre_ping': True,
        'pool_recycle': 280,
    }
    # Rate-limit counters must be shared across the 3 Gunicorn workers.
    # memory:// keeps per-worker buckets, so a "10 per minute" guard on
    # /login and /forgot-password was effectively ~30/minute (engineering
    # backlog 2.1). Defaults to the droplet's localhost Redis; a
    # RATELIMIT_STORAGE_URI in .env overrides. If Redis is down, fall back
    # to per-worker in-memory limiting — degraded protection, never a 500.
    RATELIMIT_STORAGE_URI = os.environ.get(
        'RATELIMIT_STORAGE_URI', 'redis://localhost:6379/0'
    )
    RATELIMIT_IN_MEMORY_FALLBACK_ENABLED = True
    # Disable Flask-WTF's SSL-strict *referrer* sub-check. On any HTTPS POST,
    # flask_wtf.csrf.CSRFProtect.protect() runs AFTER the token check and
    # additionally rejects the request unless the browser's Referer origin
    # matches https://<request.host>/ — its same_origin() compares the parsed
    # scheme, hostname, and port. Behind Cloudflare that comparison is
    # unreliable: request.host is proxy-driven (ProxyFix x_host=1) and
    # www-vs-apex, translated pages (*.translate.goog), and privacy/proxy
    # referrers all differ from it, producing "Bad Request — The referrer does
    # not match the host." on login and password reset (reported by a real user
    # 2026-08-21). This flag disables ONLY that referrer sub-check; the signed
    # CSRF token check — the submitted token validated against the value stored
    # in the session, the actual CSRF protection — stays fully active.
    WTF_CSRF_SSL_STRICT = False


# The suite's Postgres seam. A dedicated name, never DATABASE_URL: load_dotenv()
# fills that one with the dev database (the droplet's .env, with production) and
# the fixtures truncate and drop tables. tests/conftest.py refuses any database
# whose name does not end in `_test`.
_TEST_DATABASE_URL = os.environ.get('TEST_DATABASE_URL')


class TestingConfig(Config):
    TESTING = True
    # In-memory SQLite is the fast default; TEST_DATABASE_URL runs the same
    # suite on Postgres (CI's `pytest-postgres` job).
    SQLALCHEMY_DATABASE_URI = _TEST_DATABASE_URL or 'sqlite:///:memory:'
    if _TEST_DATABASE_URL:
        # timezone=UTC is production's session zone (DO Managed Postgres runs
        # GMT) — the zone the 2026-09-07 aware-datetime cast depended on, which
        # a laptop's local-zone session would hide. lock_timeout turns a leaked
        # transaction blocking TRUNCATE into a loud failure, not a hung run.
        SQLALCHEMY_ENGINE_OPTIONS: ClassVar[dict] = {
            'connect_args': {
                'options': '-c timezone=UTC -c lock_timeout=15000'},
        }
    WTF_CSRF_ENABLED = False
    # Pinned, not env-derived: the suite must never need a rate-limit service,
    # even on a machine whose .env points production at Redis.
    RATELIMIT_STORAGE_URI = 'memory://'


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
}
