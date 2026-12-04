# games/worldcup/ — World Cup Fantasy Pool (archived)

The 2026 tournament concluded 2026-07-19; permanent post-state; registry `'completed'`. **WC surfaces are frozen — read `docs/worldcup-archive-invariants.md` before touching anything here.** The WC test suite is the regression net under the lounge. Archival page mode (`lounge_mode='page'`) is worldcup-only. Its `deploy/worldcup-*` units stay off for good, and stay in the repo as the revival recipe.

```bash
FLASK_APP=app.py venv/bin/flask worldcup status   # or: worldcup recalc  (full surface in games/worldcup/cli.py)
```

- **Time seam:** `games/worldcup/services/state.now_utc()` honors `WC_FAKE_NOW`.
- The one platform-wide invariant that came from here — competition rank, never dense rank — is in the root CLAUDE.md.
