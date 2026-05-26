# Raw Inventory: Routes, Controllers, Jobs, Middleware

_Total HTTP surface: ~402 routes (287 web + 91 api + 24 auth). 22 controllers, 180+ methods._

## Summary
- **Web Routes:** 287
- **API Routes:** 91 (external vendor API + mobile app API)
- **Auth Routes:** 24
- **Controllers:** 22 component controllers
- **Middleware:** 13 (8 custom + 5 Laravel)
- **Jobs:** 2 (ProcessCampaignMessagesJob, ProcessMessageWebhookJob)
- **Scheduled Commands:** 2 (`whatsapp:webhooks:process` every 1s, `whatsapp:campaign:process` every 5s — only when QUEUE_CONNECTION=sync)
- **Console Commands:** 4 (campaign, webhooks, delete-vendor-temp-media, delete-old-whatsapp-messages)
- **Events:** VendorChannelBroadcast (Pusher), WhatsappWebhookReceived
- **Broadcast Channels:** `vendor-channel.{vendorUid}` (private, Pusher)
- **Payment Integrations:** Stripe, Razorpay, Paystack, YooMoney, PhonePe, PayPal

## Middleware (custom)
| Class | Purpose |
|---|---|
| `Authenticate` | Auth + account-active check; blocks demo-mode POST |
| `CentralAccessCheckpost` | SuperAdmin / central access |
| `VendorAccessCheckpost` | Active vendor + vendor-user access |
| `ApiVendorAccessCheckpost` | Bearer token / `?token=` for external vendor API; logs in vendor admin |
| `AppApiAuthenticateMiddleware` | YesTokenAuth bearer for mobile-app API; checks mobile addon + token expiry/refresh |
| `CommonEntranceMiddleware` | No-op placeholder |
| `VendorFrontend` | Blocks access if vendor has no active plan |
| `VerifyCsrfToken` | CSRF except `stripe/*`, `razorpay/*`, `whatsapp-webhook/*`, `paystack/*`, `yoomoney/*` |

## Routes — web.php (highlights)
### Public
- `GET /` → HomeController@homePageView (landing)
- `GET /console` → redirect to central/vendor
- `GET /contact`, `POST /contact-process` → HomeController contact form
- `GET /terms-and-policies/{contentName?}`, `GET /page/{pageUId}/{slug}` (preview)
- `GET /change-language/{localeID}`, `GET /change-theme/{themeID}`
- `GET /custom-styles.css` (vendor styles), `GET /server-compiled.js` (compiled translations)
- `GET /whatsapp-qr/{vendorUid}/{phoneNumber}` (QR code)
- **`ANY /whatsapp-webhook/{vendorUid}` → WhatsAppServiceController@webhook** (no CSRF; verify token = sha1(vendorUid))
- `GET /run-cron-schedule/{token?}` → campaign scheduler cron endpoint
- Webhooks: `POST /stripe/webhook`, `POST /razorpay/order-payment-razorpay-webhook`, `POST /paystack/paystack-webhook-order-payment`, `POST /yoomoney/yoomoney-webhook-order-payment`

### Auth (auth.php)
- Login (`GET/POST /auth/login`), forgot/reset password, 2FA challenge/recovery
- Vendor registration `/auth/register/vendor` (and activation variant)
- Account activation `/auth/{userUid}/account-activation`
- Google OAuth (`/auth/login-google/redirect` + callback), Facebook OAuth equivalent
- Confirm password, logout, verify-email (notice/verify/resend), update-password

### Central console (`/central-console`) — Super Admin
- Dashboard, dashboard stats filter
- Media uploads: logo, dark-theme logo, small logo, favicon, dark variants; files-media list/datatable/delete/bulk-delete
- Subscription plans CRUD + Stripe webhook create
- Vendors: list, add, update, password change, login-as-vendor-admin, delete, permanent-delete, dashboard view, quick view
- Subscriptions: Stripe list, manual subscriptions CRUD + cancel-and-discard + selected-plan-details
- Translations: languages CRUD, list, scan, update, export, import, auto-translate (per file + all)
- Configuration: get/store per pageType, operations (optimize/clear/optimize-table), license info + remove (local + remote), addons list/upload/install, mobile-app config
- Pages CRUD

### Vendor console (`/vendor-console`)
- Dashboard + stats filter, ping-pong, register demo numbers
- Users (team members): list, add, update, delete, login-as user, logout-as
- WhatsApp:
  - Health status, sync phone numbers, enable template analytics
  - Process template change
  - Send template message (form + process)
  - Message log (view + datatable + message data)
  - Campaigns: new (template/non-template), schedule, targeted-contact-count, status view + data, queue/executed/expired logs, requeue failed, campaign reports (executed/queue/expired)
  - Templates: list, sync, delete, create (view+process), update (view+process), analytics
  - Chat: contact chat view, unread count, send (text), send media (prepare uploader + send), get chat data (append/prepend), contacts data, clear history, assign user, team-member-list, assign labels, update notes, get labels, create/update/delete label
  - Bot replies + bot flows + bot flow builder (full CRUD + duplicate + quick-reply + all-active-bots + bot-preview + builder data update)
  - Settings: index (per pageType), update, basic update, disconnect/connect webhook, disconnect account, business profile get/update, display name get/update, register phone number, two-step verification, embedded signup
- Subscriptions: show, cancel, resume, billing-portal (Stripe), download-invoice, create, change-plan
  - Manual pay: proceed-to-pay, delete-request, enter-payment-details, UPI QR
  - PayPal capture, Razorpay checkout, Paystack verify, YooMoney checkout/capture, PhonePe capture, payment success page
- Contacts: list (per group), datatable, filter support data + store filter, delete/bulk delete/delete-all, remove from group, assign groups (bulk), add, update, get update data, toggle AI bot, export, import, abort import, block, unblock
  - Groups: list, datatable per status, CRUD, archive/unarchive (single + selected), delete-selected
  - Custom fields: list, datatable, CRUD
- Vendor uploads: `POST /vendor-console/upload/{uploadItem}`
- `GET /vendor-console/disable-sound-notifications-for-message`

## Routes — api.php (external vendor API + mobile app API)
### External vendor API (auth: `api.vendor.authenticate` middleware — bearer token / `?token=`)
- `GET /api` (base)
- `POST /api/{vendorUid}/contact/send-message` (text)
- `GET /api/{vendorUid}/contact/message-status`
- `POST /api/{vendorUid}/contact/send-media-message`
- `GET /api/{vendorUid}/contact/template-list`
- `POST /api/{vendorUid}/contact/send-template-message`
- `POST /api/{vendorUid}/contact/send-carousel-template-message`
- `POST /api/{vendorUid}/contact/send-interactive-message`
- `POST /api/{vendorUid}/contact/create` + `POST /api/{vendorUid}/contact/update/{phoneNumber}`
- `POST /api/{vendorUid}/contact/assign-team-member`
- `GET /api/{vendorUid}/contacts` + `GET /api/{vendorUid}/contact`
- `GET /api/{vendorUid}/contact/groups`, `GET /api/{vendorUid}/contact/labels-tags`
- Assign/unassign groups/labels
- `POST /api/{vendorUid}/campaign/schedule`
- `GET /api/{vendorUid}/campaign`, `GET /api/{vendorUid}/campaign-status/{campaignUid}`

### Mobile app API (auth: `app_api.vendor.authenticate` — YesTokenAuth)
- Register/login/2FA/signup/profile update
- Device token storage
- Chat: unread count, contacts data, chat view, chat-data, send (text+media), chat box data, contact edit data, update notes, assign user, assign labels, clear history, labels CRUD, block/unblock
- Contacts: list, add support data, create, edit-support-data, update, delete, delete selected, assign groups selected, filter support data, filter store
- Bot replies: all-active-bots, bot-preview, quick-reply
- Campaigns: list, non-template-message-presets list, dashboard status
- Account activation
- Logout, update password, profile update
- Public (guest): register vendor (regular + activation), login process, prepare sign-up, process sign-up, 2FA challenge

## Routes — channels.php
- `vendor-channel.{vendorUid}` private channel; authorized when `auth()->user()->vendorUid == route('vendorUid')` (Pusher).

## Routes — console.php
- `inspire` (built-in)

## Scheduled Commands (`app/Console/Kernel.php`)
- `whatsapp:webhooks:process` — every second when QUEUE_CONNECTION=sync (DB-mode webhook drain)
- `whatsapp:campaign:process` — every 5 seconds when QUEUE_CONNECTION=sync

When queue jobs are enabled, the dispatched jobs are:
- `ProcessMessageWebhookJob` → calls the artisan command for 10 webhooks per run.
- `ProcessCampaignMessagesJob` → calls `WhatsAppServiceEngine::processCampaignSchedule()`.

## Console Commands
- `ProcessWhatsappCampaign {--slot=0}` — drain campaign queue.
- `ProcessWhatsAppWebhooks {--webhooksCount=100}` — drain webhook queue, retry failed, delete old (>25min) or successful.
- `ProcessDeleteVendorTempMedia` — nightly clean of vendor temp media.
- `ProcessDeleteWhatsappMessages` — nullify message data older than `delete_whatsapp_message_days` (default 90).

## Events
- `VendorChannelBroadcast` → ShouldBroadcastNow → private `vendor-channel.{vendorUid}`.
- `WhatsappWebhookReceived` (non-broadcast; carries webhookData + vendorUid).

## Controllers (per component)
- **AuthController** — login/register/forgot/reset/2FA/social/verify-email/update-password/account-activation.
- **ApiUserController** — login/signup/logout/storeUserDeviceToken (mobile app).
- **WhatsAppServiceController** — chat (view/send text+media/clear/data), templates send/preview, campaigns (new/schedule/status/requeue), webhooks (incoming + run-cron-schedule), business profile/display name/register phone/2-step verification/embedded signup, health/phone sync.
- **WhatsAppTemplateController** — templates CRUD + sync + analytics.
- **ContactController** — contacts CRUD/import/export/block/assign-user/notes; groups; labels; api endpoints; team-member-list.
- **ContactGroupController** — groups CRUD + archive/unarchive + bulk.
- **ContactCustomFieldController** — custom fields CRUD.
- **CampaignController** — list/status/logs/reports (executed/queue/expired), api endpoints.
- **BotReplyController** — bot replies CRUD/duplicate/quick-reply/preview/active-bots.
- **BotFlowController** — bot flows CRUD + flow builder (view + data update).
- **DashboardController** — dashboards (central + vendor) + stats filter + vendor quick view.
- **VendorController** — vendors CRUD + login-as-vendor-admin + logout-as + change password (super admin) + dashboard.
- **VendorSettingsController** — vendor settings pages (index per pageType, update, basic update, disable sound notifications).
- **UserController** — profile update + 2FA confirm + team members CRUD + login-as user + change locale/theme.
- **SubscriptionController** — Stripe sub (show/cancel/resume/billing-portal/download-invoice/create/change), central sub list + delete entries.
- **ManualSubscriptionController** — central manual subs CRUD + cancel-and-discard + vendor manual-pay flows + PayPal/Razorpay/Paystack/YooMoney/PhonePe handlers + UPI + payment-success.
- **ConfigurationController** — config get/store per pageType, optimize operations, license, addons, subscription plans, stripe webhook create, mobile-app config.
- **MediaController** — logo/favicon/dark-theme/small-logo/temp-media uploads (central + vendor) + addon upload + files-media datatable/delete/bulk-delete.
- **PageController** — pages CRUD.
- **TranslationController** — language CRUD + scan/update/export/import + auto-translate (single + all).
- **HomeController** — landing/contact/terms/page-preview/QR/UPI/custom-styles/compiled-js/ping-pong/demo-numbers.
- **StripeWebhookController** — Stripe webhook (invoice payment, subscription deleted).

## Auth & API token flow
- `vendor_api_access_token` stored in `vendor_settings` (per vendor) — accepts Authorization Bearer or `?token=` for external API.
- Mobile app: YesTokenAuth service issues tokens, stored in `token_registry` table, with refresh/expiry; AppApiAuthenticateMiddleware checks mobile-app addon registration.
- Web: Laravel Fortify (Sanctum-less) sessions; 2FA via Fortify `Features::twoFactorAuthentication`.
