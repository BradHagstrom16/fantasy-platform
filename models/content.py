"""
Fantasy Sports Platform - Editorial Content
=============================================
Admin-editable editorial copy for platform surfaces. Currently the
home-page "From the Commish" note, which previously lived as hardcoded
prose in `core/main/templates/main/_commish_note.html`.

The note is keyed by home-page state (`pre` / `live` / `post`, plus `golf` for
golf on its own) so the Commish can speak to the moment. A *missing* row falls
back to ``COMMISH_NOTE_DEFAULTS`` until an admin edits it. A *stored* row is
authoritative — including a blank one, which an admin saves to intentionally
suppress that state's note.
"""
from datetime import UTC, datetime

from sqlalchemy import select

from extensions import db

# Valid home-page states that carry a Commish note (the logged-out 'out'
# state has no narrative band). The post body may contain a ``{champion}``
# placeholder, substituted at render time with the champion's display name.
#
# 'golf' is a game's own note (a registry slug): it takes the live note's place
# while golf is the only game on the viewer's page, so the change from football
# to golf on Feb 2 2027 needs nobody at a keyboard
# (core/main/home_context.commish_note_key, ADR-090).
COMMISH_NOTE_STATES = ('pre', 'live', 'golf', 'post')

# Written for January to August 2027. The live note has to stay true from
# New Year's to Feb 1, past the Docket's last week and golf's first lock.
COMMISH_NOTE_DEFAULTS = {
    'pre': (
        "The ink is dry and the sheet is blank. Every line reads zero, so for "
        "now you are tied for first. Enjoy it.\n\n"
        "The field posts the week of the first event, and picks lock at the "
        "first tee time. Have a golfer and a backup ready. No pick is no check."
    ),
    'live': (
        "Football is nearly out of road. The Docket closes its book in January "
        "and the playoff pool settles on the 25th. If you are behind, patience "
        "is no longer a strategy.\n\n"
        "The Pay Sheet is open for ink. Golf starts January 21: one golfer a "
        "week, and his check is deposited on your line. You can sign late, but "
        "nobody backdates the money."
    ),
    'golf': (
        "Football has gone home and the Club has moved to the golf course. One "
        "golfer a week. Spend him before the first tee time, watch him all "
        "weekend, and deposit whatever he earns.\n\n"
        "You get each name once. Burn a great one on a small purse and the "
        "sheet will still remember in August. The Commish does not reissue "
        "checks."
    ),
    'post': (
        "{champion} finished first. It is on the record, and the record does "
        "not take appeals.\n\n"
        "Settle your tab, shake a hand, and start working on how close you "
        "were. The Commish will write when the next one opens."
    ),
}


class CommishNote(db.Model):
    """One editable "From the Commish" note body, keyed by home-page state."""
    __tablename__ = 'commish_notes'

    id = db.Column(db.Integer, primary_key=True)
    # One row per key in COMMISH_NOTE_STATES.
    state = db.Column(db.String(16), unique=True, nullable=False, index=True)
    # Plain text; blank lines separate paragraphs at render time.
    body = db.Column(db.Text, nullable=False, default='')
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    def __repr__(self):
        return f'<CommishNote state={self.state!r}>'


def commish_note_body(state: str) -> str:
    """Return the raw note body for ``state``.

    A stored row is authoritative, even when blank — that's how an admin
    intentionally suppresses the note for a state (a blank body yields no
    paragraphs in ``commish_note_paragraphs``). Only a *missing* row falls
    back to ``COMMISH_NOTE_DEFAULTS``.
    """
    row = db.session.execute(
        select(CommishNote).filter_by(state=state)
    ).scalars().first()
    if row is not None:
        return row.body or ''
    return COMMISH_NOTE_DEFAULTS.get(state, '')


def commish_note_paragraphs(state: str, champion_team=None) -> list[str]:
    """Render the note for ``state`` into a list of paragraph strings.

    Splits on blank lines; collapses internal whitespace so each paragraph is
    a clean single string the template can autoescape into a ``<p>``. Returns
    ``[]`` when the body is empty (the template then suppresses the whole
    note). For the post state, substitutes the ``{champion}`` placeholder with
    the champion's display name (or a neutral phrase when none is set).
    """
    import re

    body = commish_note_body(state)
    if state == 'post':
        champion = champion_team.display_name if champion_team else 'The champion'
        body = body.replace('{champion}', champion)
    return [
        re.sub(r'\s+', ' ', block).strip()
        for block in re.split(r'\n\s*\n', body)
        if block.strip()
    ]


# Where an announcement's one button points (core/admin/announce.py builds
# the URL). Club business, so every choice wears the club gold.
ANNOUNCEMENT_CTAS = ('lounge', 'survivor', 'docket', 'none')


class Announcement(db.Model):
    """One Commish announcement: a draft until it is sent, then the record
    of what went out (the sent archive). Status is derived from
    ``sent_at``, never stored: a row with ``sent_at`` set is immutable, and
    the send claims it with a conditional UPDATE so it can go out once.
    """
    __tablename__ = 'announcements'

    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(200), nullable=False, default='')
    # The letter's H1; None means the subject is the headline.
    headline = db.Column(db.String(200), nullable=True)
    # The inbox preview line (Letter.preheader); None means none.
    preheader = db.Column(db.String(200), nullable=True)
    cta = db.Column(db.String(16), nullable=False, default='lounge')
    # Audience keys (core/audiences.py: a registry slug or golf:<league>), comma-joined
    # in catalogue order; the desk refuses a set that overflows the column.
    audiences = db.Column(db.String(64), nullable=False, default='')
    recipient_filter = db.Column(db.String(8), nullable=False, default='all')
    # The announcement markup (utils/letter_markup.py).
    body = db.Column(db.Text, nullable=False, default='')
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'),
                              nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(UTC))
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(UTC),
                           onupdate=lambda: datetime.now(UTC))
    sent_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    recipient_count = db.Column(db.Integer, nullable=True)
    sent_count = db.Column(db.Integer, nullable=True)
    # The letter exactly as it went out: live boards re-read the database
    # on every render, so the archive keeps the sent copy, not a re-render.
    sent_html = db.Column(db.Text, nullable=True)
    sent_plain = db.Column(db.Text, nullable=True)
    # The same letter rendered as page content for The Tribune
    # (core/tribune): stored at send for the same reason ``sent_html`` is.
    # NULL on rows sent before the column existed until ``flask tribune
    # backfill`` fills it (the issue page shows ``sent_plain`` meanwhile,
    # never a live re-render).
    sent_page_html = db.Column(db.Text, nullable=True)
    # The season week the letter files under in The Tribune (the "Week N"
    # its subject or headline names, else the club week it was sent in;
    # NULL out of season). Set at send, backfilled with the page copy.
    week_number = db.Column(db.Integer, nullable=True)

    created_by = db.relationship('User')

    @property
    def is_sent(self) -> bool:
        return self.sent_at is not None

    @property
    def audience_list(self) -> list[str]:
        return [slug for slug in self.audiences.split(',') if slug]

    def __repr__(self):
        state = 'sent' if self.is_sent else 'draft'
        return f'<Announcement {self.id} {state} {self.subject!r}>'


def sent_issues():
    """Every sent announcement, newest first: The Tribune's issues."""
    return db.session.scalars(
        select(Announcement).where(Announcement.sent_at.is_not(None))
        .order_by(Announcement.sent_at.desc(), Announcement.id.desc())
    ).all()


def latest_issue():
    """The most recently sent announcement, or None. Read by the lounge
    (core/main/home_context) through this module so the shell never
    imports a blueprint."""
    return db.session.scalars(
        select(Announcement).where(Announcement.sent_at.is_not(None))
        .order_by(Announcement.sent_at.desc(), Announcement.id.desc())
        .limit(1)
    ).first()
