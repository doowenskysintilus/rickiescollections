# Haircare Commerce Platform

Multi-brand dropshipping e-commerce for hair products and jewelry (Canada and USA).

**Status: in progress.** Working: accounts and roles, catalog, brand authorization, pricing, carts,
sales, sellers, jewelry quality review, supplier dashboard, splitting a paid order between
suppliers, tracking and return requests. **No checkout or payment yet: a customer cannot place an
order, and no supplier is connected.** See [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) and
[the suppliers](SUPPLIER_INTEGRATIONS.md).

## Preview locally (no Docker)

```powershell
cd backend;  .venv\Scripts\python.exe -m scripts.dev_demo          # API on :5077, demo data
cd frontend; npm install; $env:API_URL="http://127.0.0.1:5077/api/v1"; npm run dev
```

Open <http://127.0.0.1:3000>. Demo logins are written to `backend/data/demo_credentials.txt`.

## Run with Docker

```bash
cp .env.example .env          # then replace every CHANGE_ME value
docker compose up --build     # applies migrations, then starts API, worker and scheduler
docker compose exec backend flask --app app.main:create_app seed-rbac
docker compose exec backend flask --app app.main:create_app create-admin
docker compose exec backend flask --app app.main:create_app seed-jewelry   # categories, suppliers
docker compose exec backend flask --app app.main:create_app seed-makeup    # makeup categories, suppliers
docker compose exec backend flask --app app.main:create_app seed-fragrance # perfume categories, suppliers
docker compose exec backend flask --app app.main:create_app seed-fashion   # fashion categories
docker compose exec backend flask --app app.main:create_app seed-packaging # advertised supplier packaging
docker compose exec backend flask --app app.main:create_app index-photos   # search by photo
```

API: <http://localhost:5000/api/v1> (`/openapi.json`, `/health/ready`).

## Develop and test without Docker

```powershell
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements\dev.txt
.venv\Scripts\python.exe -m pytest
```

Tests use in-memory SQLite and need no running service.

## Documentation

[Architecture](ARCHITECTURE.md) · [Database](DATABASE.md) · [API](API_DOCUMENTATION.md) ·
[Suppliers](SUPPLIER_INTEGRATIONS.md) · [Security](SECURITY.md) · [Testing](TESTING.md) ·
[Deployment](DEPLOYMENT.md) · [Roadmap](DEVELOPMENT_ROADMAP.md) · [Changelog](CHANGELOG.md)
