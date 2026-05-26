# IonoraConnect — Next.js + FastAPI

Modern Next.js 16 + FastAPI + PostgreSQL 16 port of the legacy Laravel WhatsApp marketing SaaS.

## Stack

- **Frontend**: Next.js 16 (App Router) · React 19 · Tailwind · TanStack Query · react-hook-form · zod · sonner
- **Backend**: FastAPI · SQLAlchemy 2 (async) · Alembic · APScheduler · httpx · argon2 · python-jose JWT
- **Database**: PostgreSQL 16 (separate cluster on port 5434 so the system service is untouched)
- **Realtime**: FastAPI WebSocket (replaces Pusher)
- **Payments**: Stripe · Razorpay · Paystack · PayPal · YooMoney · PhonePe (all via REST clients in `app/services/payments/`)

## Local URLs

- Frontend: http://127.0.0.1:3000
- Backend API: http://127.0.0.1:8000
- API Swagger docs: http://127.0.0.1:8000/docs
- API ReDoc: http://127.0.0.1:8000/redoc
- Health: http://127.0.0.1:8000/health
- WebSocket: `ws://127.0.0.1:8000/ws/vendor/{vendor_id}?token=<jwt>`

## Seed accounts

After running `python -m scripts.seed`:
- Super Admin — `admin@ionora.local` / `Password123!`
- Vendor Admin — `vendor@ionora.local` / `Password123!`
- Vendor API token — `dev-vendor-api-token`

## Local development (Windows / PowerShell)

### 1. PostgreSQL

The repo ships with a local Postgres data directory at `infra/pgdata/`. Start it with:

```powershell
.\infra\scripts\start-postgres.ps1
```

It listens on port `5434`, database `whatsapp_new_automation`, user `whatsapp_new_user`, password `whatsapp_new_password`.

### 2. Backend

```powershell
cd C:\IONORA\Whatsapp_New_Automation\backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m scripts.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend

```powershell
cd C:\IONORA\Whatsapp_New_Automation\frontend
npm install --strict-ssl=false
npm run typecheck
npm run build
npm run dev
```

## Production deployment

### Option A — Docker Compose (recommended)

```bash
cp backend/.env.example backend/.env       # edit secrets and URLs
cp frontend/.env.example frontend/.env.local
docker compose up --build -d
```

Compose starts three services: `postgres`, `backend`, `frontend`. The backend container automatically runs `alembic upgrade head` and `python -m scripts.seed` on first boot.

### Option B — Bare-metal / VPS

1. Provision PostgreSQL 16 and create the `whatsapp_new_automation` database.
2. Run backend:
   ```bash
   cd backend
   python -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env  # configure DATABASE_URL, JWT_SECRET, FRONTEND_URL, etc.
   alembic upgrade head
   python -m scripts.seed
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
   ```
3. Run frontend:
   ```bash
   cd frontend
   npm install
   NEXT_PUBLIC_API_URL=https://api.your-domain.com npm run build
   npm run start -- -p 3000
   ```
4. Front with nginx/Caddy for TLS. Forward `/api/`, `/ws/`, `/whatsapp-webhook/`, `/storage/`, `/docs`, `/redoc` to backend; everything else to the Next.js process.

### Option C — Process supervisor (systemd / pm2)

`infra/systemd/` will be the recommended location for production unit files; sample uvicorn unit:

```ini
[Unit]
Description=IonoraConnect FastAPI
After=network.target postgresql.service

[Service]
WorkingDirectory=/opt/ionora/backend
EnvironmentFile=/opt/ionora/backend/.env
ExecStart=/opt/ionora/backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=on-failure
User=www-data

[Install]
WantedBy=multi-user.target
```

## Webhooks

Meta WhatsApp Cloud API webhooks:
- Verification URL: `https://api.your-domain.com/whatsapp-webhook/{vendor_id}`
- Verify token: stored per vendor in `vendor_settings.whatsapp_cloud_api_setup.webhook_verify_token`; if blank, the legacy `sha1(vendor_id)` token is accepted (matches the old project).
- Subscribe to `messages` and `message_status` fields.

Payment-gateway webhooks (configure in each gateway's dashboard):
- Stripe: `POST https://api.your-domain.com/api/v1/webhooks/stripe`
- Razorpay: `POST .../api/v1/webhooks/razorpay`
- Paystack: `POST .../api/v1/webhooks/paystack`
- PayPal: `POST .../api/v1/webhooks/paypal`
- YooMoney: `POST .../api/v1/webhooks/yoomoney`
- PhonePe: `POST .../api/v1/webhooks/phonepe`

## Background workers

APScheduler runs four background jobs from the same FastAPI process:

| Job ID | Interval | Purpose |
|---|---|---|
| `campaign_queue_drain` | every `CAMPAIGN_DRAIN_INTERVAL_SEC` (default 5s) | Send messages from `whatsapp_message_queue` |
| `webhook_queue_drain` | every `max(WEBHOOK_DRAIN_INTERVAL_SEC, 60s)` | Mark stale unprocessed webhook rows as abandoned |
| `cleanup_vendor_temp_media` | daily 03:00 | Delete vendor `temp/` files older than 24h |
| `cleanup_old_messages` | daily 03:30 | Nullify `data` on message logs older than N days when `misc_settings.enable_automatic_message_deletion=1` |

When running multiple uvicorn workers, pin background workers to a dedicated instance using `ENABLE_CAMPAIGN_WORKER=true` on one process and `false` on the others.

## Documentation

- [`docs/DEPLOYMENT_RUNBOOK.md`](docs/DEPLOYMENT_RUNBOOK.md) — step-by-step go-live playbook with security checklist
- [`docs/LINE_BY_LINE_PARITY_AUDIT.md`](docs/LINE_BY_LINE_PARITY_AUDIT.md) — full old-vs-new feature audit
- [`docs/FUNCTIONALITY_PARITY_CHECKLIST.md`](docs/FUNCTIONALITY_PARITY_CHECKLIST.md) — high-level checklist
- [`docs/migration-inventory.md`](docs/migration-inventory.md) — original migration inventory
- [`docs/PHASE_PLAN.md`](docs/PHASE_PLAN.md) — phasing notes

## Health & observability

- Liveness: `GET /health` and `GET /healthz` (200 if the process is up)
- Readiness: `GET /readyz` (503 if PostgreSQL is unreachable)
- Every response carries `x-request-id`, `x-content-type-options`, `x-frame-options`, `referrer-policy`, `permissions-policy`, `strict-transport-security`.
- Auth endpoints (`/login`, `/register`, `/forgot-password`, `/reset-password`, `/2fa/*`) are rate-limited to 30 req/60 s per IP.
- Logs are structured JSON when `APP_ENV` is `production` / `staging`; human-readable in dev.

## Reverse proxy / systemd templates

- nginx:   `infra/nginx/ionora.conf`
- Caddy:   `infra/caddy/Caddyfile`
- systemd: `infra/systemd/ionora-backend.service`, `infra/systemd/ionora-frontend.service`
- Backup:  `infra/scripts/backup-db.sh` / `infra/scripts/restore-db.sh`
- CI:      `.github/workflows/ci.yml`

## Tests

Backend:
```bash
cd backend
pytest
```

Frontend:
```bash
cd frontend
npm run typecheck
npm run build
```

## Known limitations / things blocked by credentials

- WhatsApp Cloud API sends — need a permanent system-user access token to test end-to-end (temporary 24h token works in dev).
- Stripe / PayPal / Razorpay / Paystack / YooMoney / PhonePe — code paths exist; verifying live requires production API keys.
- Microsoft Translator auto-translate — needs `integrations.microsoft_translator_api_key`.
- OpenAI / Flowise AI bot replies — settings UI exposed; execution wiring is a follow-up polish task.
