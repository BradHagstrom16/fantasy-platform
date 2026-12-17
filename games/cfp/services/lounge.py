"""The pool's panel on the club's home page (the registry's lounge seam).

Read-only, and safe against empty tables: before the first round is posted
the state is 'pre'. 'post' is the title game kicked off and settled;
everything between is 'live'.
"""
from typing import Any, Literal

from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services.enrollment import get_enrollment
from games.cfp.services.rounds import JOIN_CLOSES_AT, ROUNDS, SEASON_YEAR, current_round
from games.cfp.services.sheet import has_sheet, sheet_rows
from games.cfp.services.standings import member_count, result_for, standings
from games.cfp.utils import now_naive

CfpLoungeState = Literal['pre', 'live', 'post']

# The club's one display floor (equality-locked across the lounge services).
ROSTER_COUNT_FLOOR = 6
LEADERBOARD_TOP = 3
RESULT_LETTERS = {'win': 'W', 'loss': 'L', 'push': 'P', 'no_contest': 'NC', 'missed': 'X'}


def cfp_lounge_state() -> CfpLoungeState:
    rnd = current_round()
    if rnd is None:
        return 'pre'
    if rnd.number == max(ROUNDS):
        final = db.session.scalar(select(CfpGame).filter_by(
            season_year=SEASON_YEAR, round_number=rnd.number))
        # An early No Contest ruling settles nothing until the kickoff.
        if final.is_settled and now_naive() >= final.kickoff:
            return 'post'
    return 'live'


def build_lounge_context(user: Any, state: CfpLoungeState | None) -> dict:
    """Per-state panel data. state=None is the logged-out surface."""
    total = member_count()
    if state is None:
        return {
            'total_enrolled': total,
            'roster_count': total if total >= ROSTER_COUNT_FLOOR else 0,
            'join_closes_at': JOIN_CLOSES_AT,
        }
    enrollment = get_enrollment(user.id)
    rnd = current_round()
    ctx = {
        'enrollment': enrollment,
        'is_enrolled': enrollment is not None,
        'total_enrolled': total,
        'archived_tiles': [],
        'join_closes_at': JOIN_CLOSES_AT,
        'court_line': rnd.name if rnd else 'Starts Friday, December 18',
        'game_tile_label': rnd.name.upper() if rnd else 'OPENS DEC 18',
        'rnd': rnd,
        'first_round': ROUNDS[1],
    }
    if state == 'live' and enrollment is not None:
        ctx['sheet'] = _sheet_summary(user.id, rnd)
    if state != 'pre' and enrollment is not None:
        ctx['leaderboard'] = _leaderboard(user.id)
    if state == 'post':
        ctx['court_line'] = 'Final'
    return ctx


def _sheet_summary(user_id: int, rnd) -> dict:
    """The viewer's own ladder, highest number first. The owner always sees
    their own picks, so nothing here needs the reveal rule."""
    now = now_naive()
    rows = sheet_rows(user_id, rnd.number, now)
    open_rows = [r for r in rows if not r.locked]
    tiles = []
    for row in rows:
        result = result_for(row.game, row.market.value, row.side, now)
        tiles.append({
            'rank': row.rank, 'result': result,
            'letter': RESULT_LETTERS.get(result),
            'picked': row.side is not None,
            'in_play': row.locked and result is None,
        })
    picked = sum(1 for t in tiles if t['picked'])
    settled = [t for t in tiles if t['result']]
    label = f'{picked} of {len(tiles)} picks made'
    if settled:
        label += f', {sum(1 for t in settled if t["result"] == "win")} won of {len(settled)} decided'
    return {
        'tiles': tiles, 'label': label,
        'saved': has_sheet(user_id, rnd.number),
        'unpicked': sum(1 for r in open_rows if r.side is None),
        'next_lock': min((r.game.kickoff for r in open_rows), default=None),
    }


def _leaderboard(user_id: int) -> list[dict] | None:
    """Top three plus the viewer, or None until a pick has settled."""
    rows = standings()
    if not any(row.by_round for row in rows):
        return None
    entries = [{
        'rank': row.rank, 'name': row.enrollment.get_display_name(),
        'avatar': row.enrollment.user.get_avatar(), 'points': row.points,
        'correct': row.correct, 'is_you': row.enrollment.user_id == user_id,
        'separator_above': False,
    } for row in rows]
    top = entries[:LEADERBOARD_TOP]
    if not any(e['is_you'] for e in top):
        top += [{**e, 'separator_above': True} for e in entries if e['is_you']]
    return top
