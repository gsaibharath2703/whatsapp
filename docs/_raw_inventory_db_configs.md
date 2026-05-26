# Raw Inventory: DB Schema, Models, Configs

_Auto-generated reference for PostgreSQL port._

## Migrations
No Laravel migrations in `database/migrations/` — schema was manually reconstructed locally. Inferred below.

## Tables (inferred from models + repositories)

### Auth & Vendor
1. **users** — _id (string PK), first_name, last_name, email, password, email_verified_at, remember_token, vendors__id (FK), user_roles__id (FK), two_factor_secret (encrypted), two_factor_recovery_codes (JSON), created_at, updated_at.
2. **user_roles** — _id, name, slug, timestamps.
3. **vendors** — _id, name, slug, trial_ends_at, ends_at, stripe_id, pm_type, pm_last_four, timestamps. Uses Billable trait (Cashier).
4. **vendor_users** — _id, vendors__id, users__id, __data (JSON: permissions array), timestamps.
5. **vendor_settings** — _id, vendors__id, setting_key, setting_value (longtext/JSON), timestamps.

### Contacts
6. **contacts** — _id, vendors__id, first_name, last_name, email, phone, wa_id, countries__id, assigned_users__id, messaged_at, unread_messages_count (int), disable_ai_bot (int), __data (JSON: contact_notes, contact_metadata, is_blocked, past_ai_summary), timestamps.
7. **contact_groups** — _id, vendors__id, name, timestamps.
8. **group_contacts** — _id, contact_groups__id, contacts__id, timestamps.
9. **labels** — _id, vendors__id, name, timestamps.
10. **contact_labels** — _id, contacts__id, labels__id, timestamps.
11. **contact_custom_fields** — _id, vendors__id, field_name, field_type, timestamps.
12. **contact_custom_field_values** — _id, contacts__id, contact_custom_fields__id, field_value, timestamps.

### Campaign & Messaging
13. **campaigns** — _id, vendors__id, name, status, scheduled_at, __data (JSON), timestamps.
14. **campaign_groups** — _id, campaigns__id, contact_groups__id, timestamps.
15. **whatsapp_message_logs** — _id, vendors__id, contacts__id, campaigns__id, wab_phone_number_id, wab_message_id, is_incoming_message (int), status (pending/sent/delivered/read/failed/received), timestamp, messaged_at, message_type, message_body (longtext), __data (JSON), timestamps.
16. **whatsapp_message_queue** — _id, vendors__id, contacts__id, campaigns__id, message_body, scheduled_at, status (1=queued, 2=failed, 3=processing), retries, __data, timestamps.
17. **whatsapp_templates** — _id, vendors__id, template_name, status (approved/rejected/pending), language, __data (full template JSON), timestamps.
18. **whatsapp_webhook_queue** — _id, vendors__id, webhook_payload (JSON), processed (bool), timestamps.

### Bot
19. **bot_flows** — _id, vendors__id, name, status (int), __data (JSON: flow_builder_data), timestamps.
20. **bot_replies** — _id, vendors__id, bot_flows__id, trigger_keyword, status, __data (JSON: interaction_message, media_message, template_message, bot_actions), timestamps.

### Subscriptions
21. **subscriptions** — id (int PK), billable_type, billable_id (FK→vendors), type, stripe_id (unique), stripe_status, stripe_price, quantity, currency, trial_ends_at, ends_at, timestamps. (Laravel Cashier standard.)
22. **manual_subscriptions** — _id, vendors__id, plan_id, status, timestamps.

### System
23. **activity_logs** — _id, vendors__id, users__id, action, entity_type, entity_id, description, ip_address, timestamps.
24. **login_logs** — _id, users__id, vendors__id, ip_address, user_agent, login_at, timestamps.
25. **user_devices** — _id, users__id, device_identifier, device_name, timestamps.
26. **configurations** — id (int PK, no UID), config_key (unique), config_value (longtext/JSON), timestamps.
27. **pages** — _id, vendors__id, page_slug, page_title, page_content (longtext), timestamps.
28. **password_resets** — email, token, created_at.
29. **job_batches**, **failed_jobs** — Laravel queue tables.
30. **token_registry** — _id, users__id, token_key, token_value, expires_at, timestamps.
31. **countries** — _id, country_name, country_code, phone_code (int), currency_code, timestamps.

## Seeders
- **DatabaseSeeder** — creates one user via UserFactory (test@example.com / Test User). Sparse.

## Factories
- **UserFactory** — name, unique email, email_verified_at, hashed password, remember_token. States: unverified().

## Global Helpers
- `redirectViaPost($routeData, $postData, $tempRedirectData)`
- `stateViaRoute($routeData, $stateData)`
- `__dd(...)`, `__pr(...)`, `__logDebug(...)`, `__clog(...)`
- `__nestedKeyValues($array, $joiner, $prepend, $allStages)`
- `__secureApiResponse($data, $reactionCode, $httpCode)`
- `__apiResponse($data, $reactionCode, $httpCode)`
- `__response($data, $reactionCode)`
- `__($key)` / `__tr($key)` — translation
- `__yesset($assetName)` — public asset URL
- `__secureProcessResponse(...)`, `__processResponse(...)`
- `__ifIsset($key, $array)`, `__isEmpty($value)`
- `__isValidReactionCode($code)`
- `__reIndexArray($array)`
- `__canAccess($permission, $user)`, `__canPublicAccess()`
- `changeAppLocale($localeId, $localeConfig)` (app-boot-helper)

## Config: __settings.php (central admin)
Data types: 1=string, 2=bool, 3=int, 4=json.

Groups:
- **general** — logo_name, name, description, contact_email, timezone, …
- **user** — enable_vendor_registration, send_welcome_email, user_terms, vendor_terms, privacy_policy
- **currency** — currency, currency_symbol, round_zero_decimal_currency
- **payment** — enable_stripe, stripe_testing_secret_key, stripe_live_secret_key, stripe_testing_webhook_secret
- **paystack_payment** — enable_paystack, paystack_checkout_testing_publishable_key, paystack_checkout_live_secret_key
- **razorpay_payment** — enable_razorpay, razorpay_testing_publishable_key, razorpay_live_secret_key, razorpay_live_webhook_secret
- **paypal_payment**, **yoomoney_payment**, **phonepe_payment**
- **pusher** — pusher_app_id, pusher_app_key, pusher_app_secret, pusher_app_cluster, pusher_app_host (default 127.0.0.1), pusher_app_port (6001), pusher_app_scheme (https), pusher_app_use_tls (true)
- **social-login** — allow_facebook_login, facebook_client_id/secret, allow_google_login, google_client_id/secret
- **integrations** — microsoft_translator_api_key/region, recaptcha_site/secret_key, api_documentation_url, page_footer_code_all, page_footer_code_logged_user_only
- **misc_settings** — current_home_page_view (default 'outer-home-3'), cron_process_messages_per_lot (35), enable_queue_jobs_for_campaigns (false), contacts_import_limit_per_request (5000), current_app_theme (light), allow_to_change_theme (true), enable_automatic_message_deletion (0), delete_whatsapp_message_days (90)
- **email** — use_env_default_email_settings (true), mail_driver (smtp), mail_from_address, mail_from_name, smtp_mail_host, smtp_mail_port, smtp_mail_username, smtp_mail_password_or_apikey
- **application_styles_and_colors** — app_bg_color (#f8f6f3), app_sidebar_bg_color (#ffffff), app_bs_color_primary (#09bb9c), app_bs_color_danger (#f5365c), app_bs_color_success (#2dce89), …
- **application_dark_theme_styles_and_colors** — dark_theme_app_bg_color (#1E1E25), …
- **internals** — cron_setup_done_at, queue_setup_done_at, payment_gateway_info (json)

## Config: __vendor-settings.php (per-vendor)

Groups:
- **general** — name, vendor_slug, contact_email, contact_phone, address, postal_code, city, state, country (int), timezone (UTC)
- **bot_timing_settings** — enable_bot_timing_restrictions, bot_start_timing/end_timing (H:i), bot_timing_timezone (UTC)
- **ai_bot_settings** — default_enable_flowise_ai_bot_for_users, flowise_failed_message
- **flowise_ai_bot_setup** — enable_flowise_ai_bot, flowise_url (hide_value), flowise_access_token (hide_value)
- **open_ai_bot_setup** — enable_open_ai_bot, open_ai_access_key (hide_value, required), open_ai_organization_id (hide_value, required), open_ai_model_key (gpt-4o-mini), open_ai_max_token (300), open_ai_input_training_data, open_ai_embedded_training_data
- **whatsapp_cloud_api_setup** — facebook_app_id, facebook_app_secret, whatsapp_access_token, whatsapp_business_account_id, whatsapp_phone_numbers (JSON []), current_phone_number_number, current_phone_number_id, webhook_verified_at, webhook_messages_field_verified_at, test_recipient_contact, enable_whatsapp_calling (false)
- **vendor_webhook** — enable_vendor_webhook (false), vendor_webhook_endpoint (url validation)
- **internals** — whatsapp_access_token_expired, whatsapp_health_status_data (JSON), vendor_api_access_token (hide_value)

## Config: lw-plans.php (subscription plans)

Free plan: enabled, trial_days 0, features → contacts limit 2, campaigns limit 10 monthly, bot_replies limit 10, bot_flows limit 5, contact_custom_fields limit 2, system_users limit 0, ai_chat_bot switch limit 1, api_access switch limit 1.

Paid plans:
- **plan_1 (Standard)** popular, disabled by default. contacts 5, campaigns 10, bot_replies 10, contact_custom_fields 5, system_users 5. monthly $10, yearly $100.
- **plan_2 (Premium)** monthly $20, yearly $199.
- **plan_3 (Ultimate)** unlimited (limit -1). monthly $30, yearly $299.

Limits: 0 disabled, -1 unlimited, N count.

## Config: openai.php
- api_key (OPENAI_API_KEY)
- organization (OPENAI_ORGANIZATION)
- request_timeout (default 30)

## Config: paystack.php
- publicKey (PAYSTACK_PUBLIC_KEY)
- secretKey (PAYSTACK_SECRET_KEY)
- paymentUrl (PAYSTACK_PAYMENT_URL)
- merchantEmail (MERCHANT_EMAIL)

## Config: services.php
- mailgun (domain, secret, endpoint)
- postmark (token)
- ses (key, secret, region)
- translation.microsoft (enabled, name, subscription_key)
- resend (key)
- slack.notifications (bot_user_oauth_token, channel)

## Config: auth.php
- defaults.guard = web, passwords = users
- guards: web (session), api (token)
- providers.users: eloquent, model = AuthModel
- passwords.users: table `password_resets`, expire 60min

## Config: cashier.php
- key, secret (STRIPE_KEY/STRIPE_SECRET)
- path (stripe)
- webhook.secret, webhook.tolerance (300)
- model = VendorModel
- currency (usd), currency_locale (en)
- paper (letter)

## Config: fortify.php
- guard = web, passwords = users, username = email, lowercase_usernames = true, home = /console
- features: twoFactorAuthentication(window: 0)

## Config: broadcasting.php
- default = env BROADCAST_DRIVER (null)
- connections: pusher (key/secret/app_id, cluster, useTLS), redis, log, null

## Config: queue.php
- default = sync (env QUEUE_CONNECTION)
- connections: sync, database (table=jobs), redis
- batching: table=job_batches
- failed: driver=database-uuids, table=failed_jobs

## Config: filesystems.php
- default = public-media-storage (env FILESYSTEM_DRIVER)
- disks: public-media-storage (local→public), local, public, s3, do_s3_space

## .env keys present
DB: DB_CONNECTION, DB_HOST, DB_PORT, DB_DATABASE, DB_USERNAME, DB_PASSWORD
Mail: MAIL_MAILER/HOST/PORT/USERNAME/PASSWORD/ENCRYPTION/FROM_ADDRESS/FROM_NAME
App: APP_NAME (IonoraConnect), APP_ENV, APP_DEBUG, APP_KEY

Referenced (not necessarily set):
OPENAI_API_KEY, OPENAI_ORGANIZATION, OPENAI_REQUEST_TIMEOUT
PAYSTACK_PUBLIC_KEY, PAYSTACK_SECRET_KEY, PAYSTACK_PAYMENT_URL, MERCHANT_EMAIL
STRIPE_KEY, STRIPE_SECRET, STRIPE_WEBHOOK_SECRET
CASHIER_*
PUSHER_APP_*
BROADCAST_DRIVER, QUEUE_CONNECTION, DB_QUEUE_*, REDIS_*
AWS_*, DO_SPACES_*
MAILGUN_*, POSTMARK_TOKEN, RESEND_KEY
MICROSOFT_TRANSLATE_API_KEY
SLACK_BOT_USER_OAUTH_TOKEN, SLACK_BOT_USER_DEFAULT_CHANNEL
APP_URL, APP_TIMEZONE, APP_LOCALE, APP_MAINTENANCE_*
AUTH_GUARD, AUTH_PASSWORD_BROKER, AUTH_PASSWORD_RESET_TOKEN_TABLE, AUTH_PASSWORD_TIMEOUT

## PostgreSQL Port Notes
- Convert `_id` (string UID) — keep as TEXT/VARCHAR(36) for compatibility with `_uid` external exposure.
- Convert all JSON columns to JSONB.
- Add NOT NULL + check constraints.
- Establish FKs with appropriate ON DELETE.
- Indexes on FKs: vendors__id, contacts__id, users__id, wa_id, email, slug.
- Cashier `subscriptions.id` stays integer PK.
