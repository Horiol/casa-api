# casa-api

API for my personal projects. It runs on a Raspberry Pi at home (`casa-pi`) with FastAPI and is published to the internet through Tailscale Funnel.

Each project is a router under `/api`. **Everything is read-only.**

| Route | Returns |
|---|---|
| `GET /api/healthz` | `{"status": "ok", "version": …}` |
| `GET /api/basket/summary` | Grocery basket total per day |
| `GET /api/basket/products` | Basket products with their latest price (`?history=true` for every price, `&since=YYYY-MM-DD`) |
| `GET /api/basket/products/{key}` | One product with its price history (`?since=…`) |
| `/api/docs` | Interactive documentation (Swagger UI) |

## Basket

A daily job on the Pi (not in this repo) reads the prices of a list of products from bonÀrea's public website and stores them in SQLite. The API only **reads** that database (`mode=ro`).

Prices are in euros. `price` is what you pay for the unit of sale; `unit_price` is the price per `unit` (kg, l or unit), which is what you should compare. Products sold by weight have `approximate: true`.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
CASA_API_BASKET_DB=/path/to/super.db .venv/bin/uvicorn casa_api.main:app --reload
```

Configuration is through environment variables (see `casa_api/config.py` and `deploy/casa-api.env.example`).

## Security

- `GET` only, no cookies or credentials. CORS is open so any static website can call it.
- Per-IP rate limit (60 requests/min by default).
- On the Pi:
  - It listens on `127.0.0.1` only. From outside it can only be reached through Tailscale Funnel, which exposes nothing but `/api`.
  - It runs as a dedicated unprivileged user with the systemd sandboxing in `deploy/casa-api.service`: it cannot write to disk or gain privileges.
- No secrets in the repo. If a project needs any, they go in `/etc/casa-api.env` on the Pi.

## Deployment on the Pi

First install: `casa-api` system user, clone in `/opt/casa-api`, a venv and the `deploy/casa-api.service` unit.

To update:

```bash
/opt/casa-api/deploy/update.sh
```
