# Functionality Parity Checklist

Tracks the old Laravel WhatsApp automation SaaS against the new Next.js + FastAPI port.

Legend: implemented, partial, planned, blocked on external credentials.

## Foundation

| Feature | Status | Notes |
|---|---|---|
| PostgreSQL 16 local cluster | implemented | `infra/pgdata`, port `5434` |
| Alembic schema for core tables | implemented | Current revision `a6490c5e4253` |
| Seed roles/users/vendor/settings/pages | implemented | `python -m scripts.seed` |
| JWT auth login/register/me/logout/refresh | implemented | Email/username/mobile login supported |
| Admin dashboard and vendor dashboard APIs | implemented | Stats return live DB counts |
| Admin/vendor layouts and sidebars | implemented | Next.js app router |
| Realtime vendor channel | implemented | WebSocket `/ws/vendor/{vendor_id}?token=` |
| Central/vendor settings key-value APIs | implemented | Token redaction included |

## Contacts

| Feature | Status | Notes |
|---|---|---|
| Contacts list/search/create/update/delete | implemented | `/api/v1/contacts` |
| CSV import/export | partial | CSV implemented; XLSX and abort-import pending |
| Block/unblock | implemented | Stored in contact `__data.blocked` |
| Toggle AI bot per contact | implemented | `disable_ai_bot` flag |
| Groups CRUD and assign contact groups | implemented | Archive/bulk actions pending |
| Labels CRUD and assign labels | implemented | Edit label UI pending |
| Custom fields CRUD and values | implemented | Basic backend implemented |
| Frontend contacts screen | implemented | Add/search/delete/import/export/toggle AI |
| Bulk delete/assign/import abort | planned | |

## Chat

| Feature | Status | Notes |
|---|---|---|
| Contact chat list | implemented | `/api/v1/chat/contacts` |
| Message history | implemented | `/api/v1/chat/{contact_id}/messages` |
| Send text message | partial | Real Meta call path exists; logs `not_configured` without credentials |
| Mark read | implemented | |
| Update notes | implemented | Stored in contact JSON |
| Assign user | implemented | Backend endpoint |
| Clear history | implemented | Backend endpoint |
| Quick replies / active bots | partial | Active bots endpoint exists |
| Media/template/interactive chat sends | planned | |
| Frontend chat screen | implemented | Contact list + threaded text send |

## WhatsApp Cloud API

| Feature | Status | Notes |
|---|---|---|
| Vendor settings for access token, phone number ID, WABA ID, verify token | implemented | `/console/settings` |
| Graph API client | partial | Text send and template list implemented |
| Webhook verification | implemented | `/api/v1/whatsapp/webhook/{vendor_id}` and legacy `/whatsapp-webhook/{vendor_id}` |
| Webhook ingest | partial | Incoming messages and statuses are stored; deeper media/buttons pending |
| Template sync from Meta | partial | Sync/list implemented; create/update/delete on Meta pending |
| Health/status UI | implemented | Shows missing credentials |
| Business profile/display name/register phone/2FA | planned | |

## Templates

| Feature | Status | Notes |
|---|---|---|
| Local template list/create/update/delete | implemented | |
| Meta template sync | partial | Requires credentials |
| Analytics endpoint | partial | Local placeholder |
| Carousel/template builder UI | planned | |
| Frontend templates screen | implemented | Create local template + sync button |

## Campaigns

| Feature | Status | Notes |
|---|---|---|
| Campaign create | partial | All contacts, selected contacts, and group targeting supported in API |
| Queue creation | implemented | Writes `whatsapp_message_queue` |
| Queue processing | partial | Text processing implemented; template/media pending |
| Archive/unarchive/abort | implemented | Backend |
| Campaign status counts | implemented | Backend |
| Frontend campaigns screen | partial | All-contacts text campaign + process queue |
| Reports/requeue failed/expired logs | planned | |

## Automation

| Feature | Status | Notes |
|---|---|---|
| Bot replies CRUD | implemented | Text/media/template data can be stored in JSON |
| Duplicate bot reply | implemented | |
| Active bots for chat | implemented | |
| Bot flows CRUD | implemented | Flow builder JSON stored |
| Frontend automation screen | partial | CRUD foundation; visual flow canvas pending |
| Timing restrictions/OpenAI/Flowise execution | planned | Settings foundation exists |

## Media

| Feature | Status | Notes |
|---|---|---|
| Local file upload/list/delete | implemented | `/api/v1/media`, files served under `/storage` |
| Meta media upload/download | planned | |
| Admin global media library | planned | |

## Payments / Admin Commercial Features

| Feature | Status | Notes |
|---|---|---|
| Subscriptions DB schema | implemented | Tables exist |
| Stripe/PayPal/Razorpay/Paystack/YooMoney/PhonePe | blocked | Requires real gateway credentials and multi-flow implementation |
| Manual subscription UI/API | planned | |
| CMS pages | partial | Admin list/create/delete API and UI implemented; public preview routing pending |
| Translations | planned | Inventory done |
| Addons/license/product registration | planned | |

## External APIs / Mobile APIs

| Feature | Status | Notes |
|---|---|---|
| Vendor bearer API equivalents | partial | Legacy-style `/api/{vendor_id}/...` contact send/list/create/template-list/campaign schedule/status implemented |
| Mobile app API equivalents | planned | |
| Scheduler commands | partial | Campaign APScheduler loop exists; webhook/media cleanup commands pending |
