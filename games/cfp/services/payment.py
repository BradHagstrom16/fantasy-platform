"""The entry fee: the "Settle the Tab" gate and the pot."""
from flask import current_app

from games.cfp.services.rounds import SEASON_YEAR
from games.docket.services.purse import PODIUM_LABELS, podium_dollars
from utils.payment import payment_rails

GAME_LABEL = 'CFP Confidence'


def payment_nudge_for(enrollment, is_platform_admin):
    """The how-to-pay payload for an enrolled, unpaid member, else None.
    ``has_paid`` stays admin-confirmed; the Commish never sees his own bill."""
    if is_platform_admin or enrollment is None or enrollment.has_paid:
        return None
    memo = f'CCC {GAME_LABEL} {SEASON_YEAR} - {enrollment.get_display_name()}'
    return payment_rails(current_app.config['CFP_ENTRY_FEE'], memo)


def pot(member_count: int) -> dict:
    """The pot for this many entries, and each place's share in whole dollars."""
    fee = current_app.config['CFP_ENTRY_FEE']
    split = current_app.config['CFP_PODIUM_SPLIT']
    gross = member_count * fee
    return {
        'entry_fee': fee,
        'gross': gross,
        'podium': [
            {'label': label, 'percent': percent, 'dollars': dollars}
            for label, percent, dollars in zip(
                PODIUM_LABELS, split, podium_dollars(gross, split), strict=True)
        ],
    }
