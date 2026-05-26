# WhatsJet / IonoraConnect → Next.js + FastAPI Migration Inventory

**Source:** `C:\IONORA\Whatsapp_Automation` (Laravel 12 / PHP 8.3 / MariaDB)
**Target:** `C:\IONORA\Whatsapp_New_Automation` (Next.js + FastAPI + PostgreSQL 16)
**Generated:** 2026-05-11

This document is the canonical Phase-1 inventory required before any implementation. Detailed raw findings are in companion files:
- [`_raw_inventory_routes_controllers.md`](./_raw_inventory_routes_controllers.md) — every route, controller method, job, middleware, command.
- [`_raw_inventory_yantrana_components.md`](./_raw_inventory_yantrana_components.md) — every component's models/repositories/engines/services with method lists.
- [`_raw_inventory_views_ui.md`](./_raw_inventory_views_ui.md) — every Blade view, modal, datatable, form, JS/CSS asset.
- [`_raw_inventory_db_configs.md`](./_raw_inventory_db_configs.md) — every table column, model, helper, config group, env key.

---

## 1. Scope at a glance

| Surface | Count |
|---|---|
| HTTP routes (web + api + auth) | **402** (287 + 91 + 24) |
| Controllers | 22 |
| Public controller methods | 180+ |
| Middleware | 13 (8 custom) |
| Background jobs | 2 |
| Scheduled commands | 2 (1s webhook drain, 5s campaign drain when QUEUE_CONNECTION=sync) |
| Console commands | 4 |
| Events / broadcast channels | 2 / 1 (Pusher private `vendor-channel.{vendorUid}`) |
| DB tables (inferred) | 32 |
| Eloquent models | 28 |
| Yantrana Components | 14 (Auth, Vendor, User, Dashboard, Contact, Campaign, WhatsAppService, BotReply/BotFlow, Media, Page, Subscription, Translation, Configuration, Home, UserDevice) |
| Blade views (rough) | 159+ |
| Payment integrations | 6 (Stripe, Razorpay, Paystack, YooMoney, PhonePe, PayPal) |
| External APIs | Meta WhatsApp Cloud API v25.0, OpenAI, Flowise, Pusher, Microsoft Translator, Google/Facebook OAuth, Mailgun/Postmark/SES/Resend |

## 2. Critical design facts to preserve

1. **Multi-tenant** — `vendors__id` foreign key on nearly every table. All vendor-scoped queries must check it.
2. **`_id` / `_uid` pattern** — primary key is a string UID stored in `_id`. External APIs accept either numeric id or UID. Keep this in the FastAPI port to avoid breaking the external vendor API contract.
3. **`__data` JSON columns** — extensible storage on contacts, campaigns, message_logs, message_queue, templates, bot_replies, bot_flows, vendor_users. Use **JSONB** in PostgreSQL.
4. **Per-vendor settings in `vendor_settings`** (not env). All WhatsApp Cloud API credentials, OpenAI keys, Flowise URLs, webhook flags live here — read via `getVendorSettings(key)`.
5. **Webhook verify token = `sha1($vendorUid)`** — Meta sends this to `ANY /whatsapp-webhook/{vendorUid}`. Must match in our FastAPI port.
6. **DB-mode webhook & campaign queues** — when `QUEUE_CONNECTION=sync`, two scheduled commands drain `whatsapp_webhook_queue` (every 1s) and `whatsapp_message_queue` (every 5s). Otherwise, two queue jobs do the same work. FastAPI port can use APScheduler/loops to drain.
7. **Soft delete via status** — `status=5` means deleted. No `deleted_at`.
8. **Permissions** — vendor user permissions stored as JSON array in `vendor_users.__data['permissions']`.
9. **Pusher private channel** — `vendor-channel.{vendorUid}` carries chat updates, unread counts, campaign status. Port to FastAPI WebSocket scoped per vendor.
10. **`runAt` cron endpoint** — `GET /run-cron-schedule/{token?}` is a public endpoint that can trigger campaign processing (token guards it).

## 3. Component coverage matrix

| Component | Models | Engines / Services | Routes (approx) | Key risk |
|---|---|---|---|---|
| Auth | AuthModel, AuthRoleModel, LoginLogModel | AuthEngine | 24 auth + api | Fortify 2FA replication, social login (Google/Facebook) |
| Vendor | VendorModel, VendorSettingsModel, VendorUserModel | VendorEngine, VendorSettingsEngine | ~25 central | login-as-vendor + return; permanent delete cascades |
| User | AuthModel, ActivityLogModel, UserDeviceModel | UserEngine | ~15 vendor | mobile-app token registry; impersonation |
| Dashboard | — | DashboardEngine | 4 | Charts + filters by date |
| Contact | ContactModel, ContactGroupModel, GroupContactModel, ContactCustomFieldModel, ContactCustomFieldValueModel, ContactLabelModel, LabelModel | ContactEngine, ContactGroupEngine, ContactCustomFieldEngine | ~50 web + ~30 api | CSV/XLSX import with abort, advanced filter persistence, custom fields, per-vendor labels |
| Campaign | CampaignModel, CampaignGroupModel | CampaignEngine | ~25 + 4 api | Queue/executed/expired/requeue workflow; status broadcasts; report generation (CSV/XLSX) |
| WhatsAppService | WhatsAppTemplateModel, WhatsAppMessageLogModel, WhatsAppMessageQueueModel, WhatsAppWebhookModel | WhatsAppServiceEngine, WhatsAppApiService, WhatsAppConnectApiService | ~50 + many api | Cloud API v25.0 surface; embedded signup; webhook ingest; template create/sync/analytics; media upload (incl. resumable); marketing-message-onboarding |
| BotReply / BotFlow | BotReplyModel, BotFlowModel | BotReplyEngine, BotFlowEngine | ~20 + 3 api | Bot replies (text/media/template/interactive) + Bot flow visual builder (JSON `flow_builder_data`) |
| Media | — | MediaEngine (uses YesFileStorage) | ~15 | Vendor temp media cleanup; logo/favicon/dark variants; profile picture; addon zip |
| Page | PageModel | PageEngine | 7 | Public preview route `/page/{uid}/{slug}` |
| Subscription | SubscriptionModel (Cashier `id` int), ManualSubscriptionModel | SubscriptionEngine, ManualSubscriptionEngine, Paypal/Paystack/PhonePe/Razorpay/Yoomoney engines | ~25 | Cashier surface (billing portal, invoices, change plan, cancel/resume); 6 payment gateways; UPI QR; webhook verification per gateway |
| Translation | — | TranslationEngine | ~15 | PO file scan/import/export/auto-translate via Microsoft Translator |
| Configuration | ConfigurationModel | ConfigurationEngine | ~25 | Many pageType settings (general, email, payment, currency, social, pusher, integrations, misc, styles light/dark, license, addons, subscription plans, mobile app, WhatsApp onboarding) |
| Home | — | HomeEngine | ~10 | Landing variants, contact form, terms/pages, QR generation, UPI URL, custom CSS, server-compiled JS |

## 4. PostgreSQL schema (target)

32 tables to create — see `_raw_inventory_db_configs.md` for full column lists. Highlights:

**Tenancy spine:** users, user_roles, vendors, vendor_users, vendor_settings.
**Contacts:** contacts, contact_groups, group_contacts, labels, contact_labels, contact_custom_fields, contact_custom_field_values, countries.
**Messaging:** whatsapp_templates, whatsapp_message_logs, whatsapp_message_queue, whatsapp_webhook_queue.
**Campaigns:** campaigns, campaign_groups.
**Bots:** bot_flows, bot_replies.
**Subscriptions:** subscriptions (Cashier compatible — note `id` int PK), manual_subscriptions.
**System:** activity_logs, login_logs, user_devices, configurations, pages, password_resets, token_registry, job_batches, failed_jobs.

**Conversions:**
- `_id` (CHAR(36)/TEXT) — stays as string UID.
- All `__data` / JSON columns → **JSONB** with appropriate GIN indexes.
- All timestamps → `TIMESTAMPTZ`.
- Foreign keys named `<table>__id` — preserve naming for compatibility.

## 5. Configuration surface to port

Two key-value stores (per `_raw_inventory_db_configs.md`):
- `configurations` table — global admin (groups: general, user, currency, payment, paystack/razorpay/paypal/yoomoney/phonepe payment, pusher, social-login, integrations, misc_settings, email, application_styles_and_colors, application_dark_theme_styles_and_colors, internals).
- `vendor_settings` table — per-vendor (groups: general, bot_timing_settings, ai_bot_settings, flowise_ai_bot_setup, open_ai_bot_setup, whatsapp_cloud_api_setup, vendor_webhook, internals).

Plan tiers in `config/lw-plans.php`:
- Free: contacts 2, campaigns 10/mo, bot_replies 10, bot_flows 5, custom_fields 2, system_users 0, ai_chat_bot 1, api_access 1.
- Standard / Premium / Ultimate paid tiers with monthly/yearly Stripe price IDs.

## 6. Realtime / background workers

### Background drains (FastAPI port)
- Webhook drain — read up to 100 rows from `whatsapp_webhook_queue` every ~1s, process, delete on success or after 25 min.
- Campaign drain — read pending rows from `whatsapp_message_queue` every ~5s, batch by `cron_process_messages_per_lot` (default 35), send via Meta Cloud API, update logs.
- Vendor temp media cleanup — daily.
- Old message data nullification — when `enable_automatic_message_deletion=true`, every X days clear `whatsapp_message_logs.__data` older than `delete_whatsapp_message_days` (default 90).

### Realtime
- Replace Pusher with **FastAPI WebSocket** at `/ws/vendor/{vendorUid}` (JWT-authenticated). Same events emitted by old Laravel broadcasts.
- Browser notification audio + push on new message.

## 7. External API surface to keep stable

External API consumers (third-party integrations) talk to `/api/{vendorUid}/...`. We **must** keep paths + payload shape compatible — many customers already coded against them.

Mobile-app API at `/api/vendor/*` (YesTokenAuth bearer) — internal mobile addon; can refactor more freely but must mirror functionality.

## 8. Frontend port priorities

Old Blade pages map to new Next.js routes roughly:
- `/` — landing (3 variants → 1 polished page, settings-driven).
- `/login`, `/register`, `/forgot-password`, `/reset-password/[token]`, `/verify-email`, `/2fa`, `/confirm-password`.
- `/admin` — central console (dashboard, vendors, subscriptions, manual subs, settings/*, translations, pages, addons, license, files-media).
- `/console` — vendor console (dashboard, chat, contacts, contacts/groups, contacts/custom-fields, campaigns, campaigns/[id]/status, templates, templates/[id], automation/bot-replies, automation/bot-flows, automation/bot-flows/builder/[id], users, subscription, settings/*, message-log).

Component library (TanStack Table, React Hook Form + Zod, Headless UI / shadcn, Tiptap or similar for rich editor, FilePond replacement, Chart.js or Recharts) — see `_raw_inventory_views_ui.md` for the exact set of modals/buttons/datatables needed.

## 9. Open dependencies / blockers

1. **Postgres superuser password unknown** — need either the `postgres` user password OR permission to initialize a separate cluster on port 5433.
2. **Meta Cloud API credentials** — already obtained per memory (Phone +91 90000 16465, PNID 1124860700710892, WABA 2029101874346699). Temporary token is 24h; permanent system-user token still pending.
3. **Payment gateway test keys** — Stripe/Razorpay/Paystack/PayPal/YooMoney/PhonePe test creds will be needed for end-to-end testing. Not needed for v1 if we mark these "not configured" gracefully.
4. **Pusher / realtime substitute** — we will use FastAPI WebSocket instead of Pusher (zero external dependency).
5. **OpenAI / Flowise / Microsoft Translator keys** — optional; only needed for AI bot and auto-translate features.

## 10. Realistic phased plan (proposal)

Given scope (402 routes, ~30 tables, 6 payment gateways, visual flow builder), a faithful 1:1 port is **multi-week senior-engineering work**. Recommend phasing:

### Phase A — Foundation (this session if you approve)
- PostgreSQL DB + user + schema (Alembic).
- FastAPI skeleton (auth, vendors, users, contacts, base middleware, settings, dashboard, health).
- Next.js skeleton (login, register, central dashboard, vendor dashboard, sidebar/topbar, theme).
- Seed Super Admin + Vendor Admin.
- End-to-end working: login → dashboard. Documented in `MIGRATION_REPORT.md`.

### Phase B — Core WhatsApp (next session)
- WhatsApp Cloud API client + per-vendor settings UI.
- Webhook ingest endpoint + background drain.
- Contacts CRUD + groups + labels + custom fields + import/export.
- Chat screen (WebSocket).
- Templates list + sync.

### Phase C — Campaigns + Bots (next session)
- Campaign create + schedule + status pages.
- Campaign queue drain worker.
- Bot replies + bot flow builder.

### Phase D — Payments + Admin polish (next session)
- Subscriptions (Stripe first, others "not configured" until keys).
- Central admin: vendors CRUD, login-as, configurations UI, pages, translations, files-media.

### Phase E — External APIs + parity sweep (next session)
- Re-implement all `/api/{vendorUid}/*` external endpoints with identical payload shapes.
- Mobile app API.
- `FUNCTIONALITY_PARITY_CHECKLIST.md` final pass.

This is the honest path. A single-session "do everything" attempt would produce stubs at best and silently miss features at worst.

---

**Phase 1 status:** ✅ Inventory complete (raw files written, this doc consolidates).
**Next decision needed from user:** see "Open dependencies / blockers" §9 and approve phasing in §10.
