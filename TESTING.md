# Testing

From `backend/`:

```bash
pytest                      # coverage threshold 70%
ruff check . && mypy app && bandit -r app
```

Covered: authentication, token rotation and revocation, admin authorization, product creation,
publication policy, brand authorization and expiry, filters and currency conversion, pricing,
credential encryption, migration/model equivalence, MySQL DDL generation.

Tests run on SQLite by default. To run the API tests against a disposable MySQL database (it is
**wiped**):

```bash
TEST_DATABASE_URL=mysql+pymysql://user:password@127.0.0.1:3306/haircare_test pytest
```

**Not yet verified on a real MySQL server.** This must be done before relying on the schema.

Not written yet (features absent): supplier synchronization and routing, multi-supplier orders,
payment webhooks, idempotent submission, failed supplier orders, tracking, refunds, and
frontend unit tests. No test contacts a real supplier or payment provider.

## End to end

With both demo servers running: `python -I scripts/e2e_smoke.py` (from `backend/`) submits the
storefront's real forms over HTTP. Run it on a freshly started demo database.

## Browser check

`python -m playwright install chromium` once, then, with both demo servers running,
`python -I scripts/ui_check.py` (from `backend/`). It screenshots every screen at six widths into
`data/ui-screens/`, reports horizontal overflow and console errors, and clicks through the menu,
filters, cart stepper and confirmation dialog. There are no frontend unit tests.
