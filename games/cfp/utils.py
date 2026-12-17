"""
CFP Confidence Pool — the clock
===============================
The room's one "now" reader. Honors CFP_FAKE_NOW only when ENVIRONMENT is
development/testing; a naive ISO value is UTC (the Docket's contract, not
Survivor's). Every cfp_* datetime column stores naive UTC, so the reader
every service compares against is ``now_naive()``.
"""
import logging
import os
from datetime import UTC, datetime

from games.docket.utils import to_naive_utc

logger = logging.getLogger(__name__)


def now_utc():
    """Current time as an aware-UTC datetime. Honors the CFP_FAKE_NOW seam."""
    fake = os.environ.get('CFP_FAKE_NOW')
    if fake and os.environ.get('ENVIRONMENT') in ('development', 'testing'):
        try:
            dt = datetime.fromisoformat(fake.replace('Z', '+00:00'))
        except ValueError:
            logger.warning('CFP_FAKE_NOW is not a valid ISO 8601 datetime: %r; '
                           'falling back to real time', fake)
        else:
            return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
    return datetime.now(UTC)


def now_naive():
    """``now_utc()`` in the naive-UTC form the cfp_* columns store."""
    return to_naive_utc(now_utc())
