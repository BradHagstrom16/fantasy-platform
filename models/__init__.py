"""
Fantasy Sports Platform - Models
==================================
Import all models here so Alembic can discover them.
When adding a new game, import its models here too.
"""
# Import order is load-bearing: models.user must bind User before the
# game-model imports below, because game modules circularly do
# `from models import User` against this half-initialized package.
# isort: skip_file
from models.user import User

# Platform editorial content (admin-editable copy)
from models.content import Announcement, CommishNote

# Web push subscriptions (installable-app The Wire — platform-level, no game import)
from models.push import PushSubscription

# One row per scheduled job run (the admin dashboard's Jobs list)
from models.sync_run import SyncRun

# The club's permanent record: every finished season's board (ADR-068)
from models.records import SeasonFinish

# The Pay Sheet models
from games.golf.models import (
    GolfLeague,
    GolfEnrollment,
    GolfPlayer,
    GolfTournament,
    GolfTournamentField,
    GolfSeasonPlayerUsage,
    GolfTournamentResult,
    GolfPick,
)

# CFB Survivor Pool models
from games.cfb.models import (
    CfbEnrollment,
    CfbTeam,
    CfbWeek,
    CfbGame,
    CfbPick,
    CfbWeekOutcome,
)

# World Cup Fantasy Pool models
from games.worldcup.models import (
    WorldCupEnrollment,
    WorldCupTeam,
    WorldCupMatch,
    WorldCupPick,
    WorldCupRankSnapshot,
)

# The Docket (NFL + CFB pick'em) models
from games.docket.models import (
    DocketEnrollment,
    DocketWeek,
    DocketGame,
    DocketPick,
    DocketTiebreakerPrediction,
    DocketSheetReceipt,
    DocketWeekResult,
    DocketLineCorrection,
)

# CFP Confidence Pool models
from games.cfp.models import (
    CfpDraftPick,
    CfpEnrollment,
    CfpGame,
    CfpPick,
    CfpPreviewLine,
    CfpSheetReceipt,
)

__all__ = [
    'CfpDraftPick',
    'CfpEnrollment',
    'CfpGame',
    'CfpPick',
    'CfpPreviewLine',
    'CfpSheetReceipt',
    'User',
    'Announcement',
    'CommishNote',
    'PushSubscription',
    'SyncRun',
    'SeasonFinish',
    'GolfLeague',
    'GolfEnrollment',
    'GolfPlayer',
    'GolfTournament',
    'GolfTournamentField',
    'GolfSeasonPlayerUsage',
    'GolfTournamentResult',
    'GolfPick',
    'CfbEnrollment',
    'CfbTeam',
    'CfbWeek',
    'CfbGame',
    'CfbPick',
    'CfbWeekOutcome',
    'WorldCupEnrollment',
    'WorldCupTeam',
    'WorldCupMatch',
    'WorldCupPick',
    'WorldCupRankSnapshot',
    'DocketEnrollment',
    'DocketWeek',
    'DocketGame',
    'DocketPick',
    'DocketTiebreakerPrediction',
    'DocketSheetReceipt',
    'DocketWeekResult',
    'DocketLineCorrection',
]
