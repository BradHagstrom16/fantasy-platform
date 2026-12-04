# tests/ — fixtures, Postgres markers, patterns

Commands are in the root CLAUDE.md. New test files take `app`/`client` from `tests/conftest.py`; a file that genuinely needs a module-local fixture gets an allowlist entry with its reason in `tests/test_conftest_lock.py` in the same PR (pytest silently prefers a module-local fixture, so duplicates regrow unnoticed without the lock).

## SQLite and Postgres (ADR-064)

- CI runs the suite on in-memory SQLite (`pytest`) and on Postgres 18 (`pytest-postgres`). On Postgres each xdist worker creates and owns `ccc_test_gwN`; the DB name must end in `_test`.
- A test that needs a real Postgres (a row lock, a second connection, the timestamptz cast) carries `@pytest.mark.postgres` and runs only there; one that builds a state Postgres refuses to hold (a float in an Integer column, a dangling key) carries `@pytest.mark.sqlite_only`.
- **Test data must fit its column** — Postgres enforces `String(n)`, types and foreign keys, SQLite none of them.
- The fixtures build tables with `create_all()`, so the Alembic chain is covered separately: the Postgres job first runs `flask db upgrade` on an empty database, then `flask db check`. Locally: `createdb ccc_migrations_test`, then `TEST_DATABASE_URL=postgresql:///ccc_migrations_test ENVIRONMENT=testing FLASK_APP=app.py venv/bin/flask db upgrade && TEST_DATABASE_URL=postgresql:///ccc_migrations_test ENVIRONMENT=testing FLASK_APP=app.py venv/bin/flask db check`.

## Mocking the time seam

Patch the "now" reader / deadline constant at the **read-site module** (the service that owns it, e.g. `games.worldcup.services.state` — not a route module that re-imported it; a wrong-module patch is a silent no-op). Every `patch.dict(os.environ, {...})` setting a `*_FAKE_NOW` must also set `'ENVIRONMENT': 'testing'` in the same dict.

## Admin route testing

Auth-gated admin routes use this pattern (see `tests/test_worldcup_admin.py`):

```python
admin_auth_id = _make_admin_user(app)  # creates is_admin=True; returns User.auth_id
with client.session_transaction() as sess:
    sess['_user_id'] = admin_auth_id   # session identity is auth_id, NOT str(user.id)
    sess['_fresh'] = True
resp = client.post('/worldcup/admin/...', data={...})
```

**`sess['_user_id']` must be the user's `auth_id` (= `user.get_id()`), never `str(user.id)`** — seeding `str(user.id)` silently fails to authenticate (302 to login). When only an int id is in scope: `db.session.get(User, uid).auth_id`. Testing config sets `WTF_CSRF_ENABLED=False`, so form data may include a placeholder `csrf_token`.

## Smoke test standard

Smoke-test snippets that use `ENVIRONMENT=testing` with in-memory SQLite must include `db.create_all()`:

```python
from app import create_app
app = create_app('testing')
with app.app_context():
    from extensions import db
    db.create_all()
    print('Smoke test OK')
```
