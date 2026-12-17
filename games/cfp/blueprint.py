"""The CFP Confidence Pool blueprint object."""
from flask import Blueprint

cfp_bp = Blueprint(
    'cfp',
    __name__,
    template_folder='templates',
    url_prefix='/cfp'
)

# Routes imported at bottom to avoid circular imports (blueprint pattern).
from games.cfp import (  # noqa: E402
    admin_routes,  # noqa: F401
    routes,  # noqa: F401
)
