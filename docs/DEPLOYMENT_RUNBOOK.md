# IonoraConnect — Deployment Runbook

Step-by-step guide to take a clean VPS (or Kubernetes cluster) from zero to running production.

---

## 0. Pre-flight checklist

- [ ] Domain & DNS records set: `app.your-domain.com` → frontend host, `api.your-domain.com` → backend host (can be the same machine).
- [ ] Server reachable over SSH; sudo access.
- [ ] PostgreSQL 16 available locally OR as a managed service.
- [ ] (Optional but recommended) Object storage bucket for `/storage/` (S3, R2, DO Spaces) if you expect non-trivial media volumes.
- [ ] Production secrets prepared (see "Secrets to set" below).
- [ ] Backup destination chosen (S3 bucket, second host, off-site).

### Secrets to set

| Where | Key | Notes |
|---|---|---|
| `backend/.env` | `JWT_SECRET` | 48+ char random — `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `backend/.env` | `DATABASE_URL` + `DATABASE_URL_SYNC` | The async + sync URLs must point at the same DB |
| `backend/.env` | `FRONTEND_URL` | Used in emails and Stripe redirects |
| `backend/.env` | `CORS_ALLOWED_ORIGINS` | Comma-separated; include `https://app.your-domain.com` only |
| `backend/.env` | `APP_ENV=production`, `APP_DEBUG=false` | Switches logging to JSON |
| `frontend/.env.local` | `NEXT_PUBLIC_API_URL` | Public URL of the backend, e.g. `https://api.your-domain.com` |
| `frontend/.env.local` | `NEXT_PUBLIC_SITE_URL` | Used in sitemap + canonical metadata |
| Admin → Settings (via UI, after first start) | Payment + SMTP + social-login keys | Stored in `configurations` table |
| Vendor → Settings (via UI) | WhatsApp Cloud API token, phone number id, WABA id, webhook verify token | Stored in `vendor_settings` table |

---

## 1. Choose a deployment shape

| Shape | When to use |
|---|---|
| **Docker Compose** (single host) | Easiest. Good for ≤ 50 vendors. |
| **systemd on a VPS** (single host) | More control, lower overhead. Same scale. |
| **Kubernetes** | When you need horizontal scale or multi-region. |

This runbook covers Docker Compose and systemd. Kubernetes manifests can be derived from the Dockerfiles + healthz/readyz probes.

---

## 2. Docker Compose deployment (recommended starter)

```bash
# 1. Clone the repo onto the server
git clone https://github.com/your-org/Whatsapp_New_Automation.git /opt/ionora
cd /opt/ionora

# 2. Configure secrets
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
# Edit both files: JWT_SECRET, DATABASE_URL, FRONTEND_URL, NEXT_PUBLIC_API_URL, CORS_ALLOWED_ORIGINS

# 3. Bring up the stack
docker compose up --build -d

# 4. Verify
docker compose ps
curl -s http://localhost:8000/readyz
curl -s http://localhost:3000/robots.txt
docker compose logs -f backend | head -50

# 5. Log in
# Visit http://<host>:3000/login
# Super Admin: admin@ionora.local / Password123!  (CHANGE IMMEDIATELY)
```

The backend container automatically runs `alembic upgrade head` + `python -m scripts.seed` on first boot.

---

## 3. systemd deployment (single host, bare metal)

### 3.1 System prep

```bash
sudo apt update
sudo apt install -y python3.13 python3.13-venv nodejs npm postgresql-16 nginx certbot python3-certbot-nginx
sudo adduser --system --group --home /opt/ionora ionora
```

### 3.2 Database

```bash
sudo -u postgres psql <<SQL
CREATE USER whatsapp_new_user WITH PASSWORD 'replace-me-strong-password';
CREATE DATABASE whatsapp_new_automation OWNER whatsapp_new_user;
SQL
```

### 3.3 Application

```bash
sudo -u ionora git clone https://github.com/your-org/Whatsapp_New_Automation.git /opt/ionora/Whatsapp_New_Automation
cd /opt/ionora/Whatsapp_New_Automation/backend
sudo -u ionora python3.13 -m venv .venv
sudo -u ionora .venv/bin/pip install -r requirements.txt
sudo -u ionora cp .env.example .env
# Edit .env: DATABASE_URL=...localhost:5432..., JWT_SECRET=..., APP_ENV=production
sudo -u ionora .venv/bin/alembic upgrade head
sudo -u ionora .venv/bin/python -m scripts.seed

cd ../frontend
sudo -u ionora npm ci --strict-ssl=false
sudo -u ionora cp .env.example .env.local
# Edit .env.local: NEXT_PUBLIC_API_URL=https://api.your-domain.com
sudo -u ionora npm run build
```

### 3.4 Install systemd units

```bash
sudo cp infra/systemd/ionora-backend.service /etc/systemd/system/
sudo cp infra/systemd/ionora-frontend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ionora-backend ionora-frontend
sudo systemctl status ionora-backend ionora-frontend
```

### 3.5 Nginx + TLS

```bash
sudo cp infra/nginx/ionora.conf /etc/nginx/sites-available/ionora
# Edit it: replace `app.your-domain.com` / `api.your-domain.com` with your real hostnames.
sudo ln -s /etc/nginx/sites-available/ionora /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d app.your-domain.com -d api.your-domain.com
```

Or use Caddy (auto-TLS):

```bash
sudo apt install -y caddy
sudo cp infra/caddy/Caddyfile /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

---

## 4. Webhook & gateway wiring

Once the app is up at `https://app.your-domain.com` and the API at `https://api.your-domain.com`:

### Meta Cloud API (WhatsApp)

1. Log in as the vendor admin.
2. Go to **Console → Settings → WhatsApp Cloud API**.
3. Enter `whatsapp_access_token`, `current_phone_number_id`, `whatsapp_business_account_id`, `webhook_verify_token` (or leave the last one blank — the legacy `sha1(vendor_id)` token is also accepted).
4. In your Meta App's WhatsApp → Configuration page:
   - Callback URL: `https://api.your-domain.com/whatsapp-webhook/<vendor_id>`
   - Verify token: whatever you set above (or the sha1 fallback)
   - Subscribe to: `messages`, `message_status`
5. Hit **Verify and save**. The backend stores `webhook_verified_at` automatically.

### Payment gateways

Log in as super admin and go to **Admin → Settings** for each tab:

- **Stripe** — set publishable + secret keys (testing or live). Create a webhook in Stripe pointing to `https://api.your-domain.com/api/v1/webhooks/stripe`, copy the signing secret, paste it back into `Admin → Settings → Stripe`.
- **Razorpay / Paystack / PayPal / YooMoney / PhonePe** — same pattern. Webhook URLs are `/api/v1/webhooks/<gateway>`.

### Email / SMTP

**Admin → Settings → Email** — host, port, username, password, from-address, from-name. The mailer is `aiosmtplib`-based and uses STARTTLS by default.

---

## 5. Day-2 operations

### Health & readiness

- `GET /health` and `GET /healthz` — liveness, always returns 200 if the process is up.
- `GET /readyz` — readiness, checks DB connectivity, returns 503 if the DB is unreachable.

Configure your orchestrator / load balancer health check on `/readyz`.

### Logs

In production (`APP_ENV=production`), the backend emits one JSON object per log line to stdout, with `request_id`, `method`, `path`, `status_code`, `duration_ms` on every request line. Pipe stdout into your logging stack (journald → Loki, CloudWatch, Datadog, etc.).

### Rate limiting

The middleware rate-limits login / register / password-reset / 2FA to **30 requests per 60 seconds per IP**. Tune in `app/core/middleware.py` (`RateLimitMiddleware`) for stricter or looser limits.

For multi-worker uvicorn, replace the in-memory `_hits` dict with a Redis-backed sliding window — the protected path list stays the same.

### Backups

```bash
sudo cp infra/scripts/backup-db.sh /opt/ionora/Whatsapp_New_Automation/infra/scripts/
sudo chmod +x infra/scripts/backup-db.sh
sudo crontab -u ionora -e
# 0 3 * * * /opt/ionora/Whatsapp_New_Automation/infra/scripts/backup-db.sh
```

Restoring:

```bash
infra/scripts/restore-db.sh /var/backups/ionora/ionora-20260601T030001Z.sql.gz
```

### Upgrades

```bash
cd /opt/ionora/Whatsapp_New_Automation
git pull
cd backend
sudo -u ionora .venv/bin/pip install -r requirements.txt
sudo -u ionora .venv/bin/alembic upgrade head
sudo systemctl restart ionora-backend

cd ../frontend
sudo -u ionora npm ci --strict-ssl=false
sudo -u ionora npm run build
sudo systemctl restart ionora-frontend
```

(With Docker Compose: `docker compose pull && docker compose up -d --build`.)

### Scaling out

- **Backend**: increase `--workers` in the systemd unit (or `Dockerfile` CMD). For more than one host, put a load balancer in front of N backend instances and pin background workers to a single instance via `ENABLE_CAMPAIGN_WORKER=true` on one host and `false` on the rest.
- **Frontend**: Next.js is stateless. Run multiple instances behind a load balancer; the WebSocket only flows through the backend, not the frontend, so sticky sessions are not needed for the frontend.
- **Database**: enable connection pooling (pgbouncer) and consider read replicas for `/dashboard/*` reads.

---

## 6. Security checklist (before going live)

- [ ] `JWT_SECRET` is a freshly generated 48-byte secret. Never reuse across environments.
- [ ] `APP_DEBUG=false`, `APP_ENV=production` in `backend/.env`.
- [ ] `CORS_ALLOWED_ORIGINS` is your real frontend origin only — not `*`.
- [ ] TLS terminated at the proxy. HSTS header confirmed in `curl -I` output.
- [ ] Seed `admin@ionora.local` password changed (or the user deleted) and replaced with your operator account.
- [ ] Seed `vendor@ionora.local` password changed.
- [ ] `dev-vendor-api-token` rotated via vendor settings (`api_access.token`).
- [ ] Stripe webhook secret stored in `Admin → Settings → Stripe` (not in env files).
- [ ] DB password rotated; not committed to source control.
- [ ] Reverse proxy serves `/storage/` with explicit `Content-Type` and no directory listing (FastAPI's `StaticFiles` does this; double-check after switching to S3).
- [ ] Database backups verified by performing a test restore into a scratch DB.
- [ ] Cron set up for `backup-db.sh`.
- [ ] WhatsApp webhook URL configured and `webhook_verified_at` populated after Meta dashboard verification.

---

## 7. URLs at a glance

| Purpose | URL |
|---|---|
| Public landing | `https://app.your-domain.com/` |
| Contact form | `https://app.your-domain.com/contact` |
| Login | `https://app.your-domain.com/login` |
| Console | `https://app.your-domain.com/console` |
| Admin | `https://app.your-domain.com/admin` |
| API root | `https://api.your-domain.com/` |
| Swagger | `https://api.your-domain.com/docs` |
| ReDoc | `https://api.your-domain.com/redoc` |
| Liveness | `https://api.your-domain.com/healthz` |
| Readiness | `https://api.your-domain.com/readyz` |
| Vendor WebSocket | `wss://api.your-domain.com/ws/vendor/{vendor_id}?token=<jwt>` |
| Meta webhook (legacy alias) | `https://api.your-domain.com/whatsapp-webhook/{vendor_id}` |
| Stripe webhook | `https://api.your-domain.com/api/v1/webhooks/stripe` |
| Razorpay webhook | `https://api.your-domain.com/api/v1/webhooks/razorpay` |
| Paystack webhook | `https://api.your-domain.com/api/v1/webhooks/paystack` |
| YooMoney webhook | `https://api.your-domain.com/api/v1/webhooks/yoomoney` |
| PayPal webhook | `https://api.your-domain.com/api/v1/webhooks/paypal` |
| PhonePe webhook | `https://api.your-domain.com/api/v1/webhooks/phonepe` |
| robots.txt | `https://app.your-domain.com/robots.txt` |
| sitemap.xml | `https://app.your-domain.com/sitemap.xml` |

---

## 8. Smoke tests after go-live

```bash
# 1. Public site loads
curl -sI https://app.your-domain.com/ | head -5
# 2. Backend is alive and ready
curl -s https://api.your-domain.com/readyz | jq
# 3. CORS header present for the frontend
curl -sI -H "Origin: https://app.your-domain.com" https://api.your-domain.com/api/v1/auth/me \
  | grep -i access-control
# 4. Login as super admin (then immediately change password via Profile)
curl -s -X POST https://api.your-domain.com/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@ionora.local","password":"Password123!"}'
# 5. Verify rate limiter
for i in $(seq 1 35); do
  curl -s -o /dev/null -w "%{http_code} " -X POST https://api.your-domain.com/api/v1/auth/login \
    -H "Content-Type: application/json" -d '{"email":"x@y.z","password":"x"}'
done; echo
# Should see the last 5 codes flip to 429.
```

---

## 9. Known limitations / things blocked only by credentials

| Feature | What it needs |
|---|---|
| Real WhatsApp send/receive | Meta Cloud API permanent system-user token (24h temp tokens work in dev) |
| Stripe live billing | Stripe API key + webhook secret |
| Razorpay / Paystack / PayPal / YooMoney / PhonePe live | Each gateway's API key + webhook secret |
| Microsoft auto-translate | `integrations.microsoft_translator_api_key` |
| OpenAI / Flowise bot reply execution | OpenAI key / Flowise URL (settings UI exposed; execution path is a thin layer over `httpx`) |
| Email delivery | SMTP host/port/user/password in `Admin → Settings → Email` |
| Object storage for media | S3 / R2 / Spaces bucket; swap the `StaticFiles` mount for a presigned-URL flow |
