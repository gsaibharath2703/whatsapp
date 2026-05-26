# Raw Inventory: Views & UI Surface

_Auto-generated reference for Next.js port. Every Blade screen, modal, datatable, form._

## Layouts
- `layouts/app.blade.php` — master layout. License banner, theme persistence, sidebar+navbar, plan-expiry alerts, QR-code modal (`lwScanMeDialog`), Pusher listeners, notification audio. Slots: `@yield('content')`, `@stack('head')`, `@stack('js')`, `@stack('globalViewsStack')`, `@stack('vendorLibs')`, `@stack('footer')`, `@stack('appScripts')`.
- `layouts/navbars/sidebar.blade.php` — left sidebar w/ theme-aware logo, collapse toggle, user dropdown, theme switcher, locale menu, profile, logout/back-to-account.
- `layouts/navbars/navbar.blade.php` — top bar (auth vs guest includes).
- `layouts/navbars/navs/auth.blade.php`, `navs/guest.blade.php` — role-specific menus.
- `layouts/navbars/app-theme.blade.php`, `locale-menu.blade.php`.
- `layouts/partials/header.blade.php` — page title/desc card.
- `layouts/footers/auth.blade.php`, `footers/guest.blade.php`, `footers/nav.blade.php`.
- `layouts/headers/cards.blade.php`, `headers/guest.blade.php`.

## Public / Outer-home
- `outer-home.blade.php`, `outer-home-2.blade.php`, `outer-home-3.blade.php` — landing variants (Features, Pricing, Contact menus, hero, features, pricing, CTAs, footer).
- `page/list.blade.php` — CMS page list (admin). DT cols: title, slug, status, created, actions.
- `page/page.blade.php`, `page/preview.blade.php` — CMS CRUD + preview.
- `payment-success.blade.php` — subscription/payment confirmation.
- `welcome.blade.php` — default Laravel welcome.
- `terms-policies.blade.php` — T&C / privacy.

## Auth Pages
- `auth/login.blade.php` — title "Account Access". Fields: email/username/mobile, password, remember-me. Buttons: Login, demo logins (if enabled), forgot password, register link, Google OAuth, Facebook OAuth.
- `auth/register.blade.php` — vendor + admin signup. Sections: vendor (name), admin (username, first/last name, mobile, email, password+confirm), legal (accept T&C). Buttons: Create Account, Google, Facebook, Login.
- `auth/forgot-password.blade.php`, `auth/reset-password.blade.php`.
- `auth/two-factor-challenge.blade.php`, `two-factor-recovery.blade.php`.
- `auth/verify-email.blade.php`, `auth/verify.blade.php`.

## Central / Super Admin
- `dashboard.blade.php` — New Vendor Registrations 12-month chart, Recent Vendors table (title, registered on, status), see-all link. Setup alerts: queue worker/cron, Pusher.
- `vendors/list.blade.php` — DT cols: title, email, mobile, status, created, actions. Row actions: View, Edit, Delete, Login As, View Subscription. Top buttons: Add New Vendor (modal), filters/search. Modals: Add Vendor, Edit Vendor, Quick View.
- `vendors/quick-view-modal.blade.php` — vendor details popup.
- `vendors/demo-instructions.blade.php`.
- `subscription/list.blade.php` — Stripe subs admin DT cols: vendor (linked), plan, stripe_id, stripe_status, stripe_price, created_at, ends_at.
- `subscription-plan/plan-list.blade.php` — plans CRUD: add/edit/delete/toggle active.
- `configuration/*.blade.php` — settings pages: general, email, payment, currency, social-login, user, licence-information, misc, other, mobile-app, whatsapp-onboarding, addons, subscription-plans.
- `configuration/settings.blade.php` — wrapper.

## Vendor Console
- `vendors/vendor-dashboard.blade.php` — breadcrumbs (if super admin viewing), WhatsApp setup alerts, 5-step Quick Start, chat metrics, recent messages, campaign status, template sync.
- `whatsapp/chat.blade.php` — 2-col chat. Left: tabs (All/Mine/Unassigned/team members), label filters, search, paginated contact list, unread badges. Right: contact header, message history (paginated), typing indicator, quick replies, rich input w/ emoji + file, send. Modals: recording, quick-reply, contact-assign. Realtime via Pusher.
- `contact/list.blade.php` — Buttons: Create, Download (CSV), Upload (CSV import w/ progress), Back to Groups. Bulk actions: Delete, Assign Groups, Assign Team Member. DT cols: select, first/last name, mobile, language, created, country, email, marketing opt-out, groups, AI bot, actions. Row: Details, Edit, Delete, Send Template, Chat, Assign Team, Block/Unblock. Modals: Add/Edit/Details, Import (progress), Export, Filter (advanced), Assign Groups, Assign Team. Custom fields per vendor.
- `contact/contact-group/group-list.blade.php` — groups CRUD + archive.
- `campaign/list.blade.php` — tabs Active/Archive. Buttons: Create Template / Non-Template Campaign. DT cols: title, template/preset, contact count, created, scheduled, status, actions. Row: Dashboard, Archive/Unarchive, Delete, Abort.
- `campaign/add.blade.php`, `campaign/edit.blade.php` — title, template select, message editor, contact selection (groups/individual), schedule, send-now toggle, personalization variables.
- `campaign/non-template-list.blade.php` — preset messages (no Meta approval needed).
- `whatsapp/campaign-status.blade.php` — campaign dashboard: details card, status badges, message counts (total/sent/failed/pending), timeline, paginated queue log, execution log, expiration log.
- `whatsapp-service/templates-list.blade.php` — buttons: Create Template, Sync from Meta, Manage on Meta (external), Create Campaign. Tabs: Templates / Preset Messages. DT cols: name, language, category, status, updated, actions. Row: Create Campaign (if approved), Preview, Edit, Delete, Duplicate. Modals: preview, create/edit.
- `whatsapp-service/templates/new-template.blade.php`, `update-template.blade.php` — name/category/language, content builder, media upload, interactive buttons, parameter fields, live preview.
- `whatsapp-service/templates/template-analytics.blade.php` — send count, failure rate, engagement.
- `bot-reply/list.blade.php` — auto-reply rules. DT cols: name, trigger, response, status, actions.
- `bot-reply/bot-flow/list.blade.php` — Add New Bot Flow. DT cols: title, start trigger subject, status, actions. Row: Edit, Delete, Flow Builder.
- `bot-reply/bot-flow/builder.blade.php` — visual flowchart editor (drag-drop nodes, connections, property panels).
- `vendors/vendor-subscription.blade.php` — current plan, trial status, grace period alerts, plan cards, billing history, payment methods. Buttons: Subscribe, Upgrade, Downgrade, Cancel, Manage (Stripe portal), View Invoice. Alerts for invalid Stripe keys.
- `vendors/vendor-subscription-manual.blade.php` — admin manual override.
- `configuration/settings.blade.php` (vendor) — page types: general (Pusher, vendor name, timezone, lang), whatsapp-cloud-api-setup, display-name, register-phone-number, business-profile-partial, marketing-message-help, ai-chat-bot-setup, api-access, user.
- `user/list.blade.php` — team members. DT cols: name, email, role, phone, status, created, actions. Buttons: Add. Modals: Add/Edit Team Member.
- `user/profile-edit.blade.php` — first/last name, email, mobile, profile pic, theme, language, password section.
- `translation/list.blade.php` — translations DT (lang, key, original, translated, actions). Edit translation + view untranslated.
- `files-media/list.blade.php` — media library, grid/list, drag-drop FilePond upload.

## Shared Components / Partials
- `components/lw/modal.blade.php` — props: id, header, size, hasForm, hasConfirmButton.
- `components/lw/datatable.blade.php` — server-side pagination/sort/search, underscore.js column templates, row actions, responsive.
- `components/lw/form.blade.php` — CSRF, AJAX, validation, success/error callbacks, progress bar.
- `components/lw/input-field.blade.php` — types: text/email/number/password/select/selectize/checkbox/radio/textarea/file/date/time. Help text, validation, required indicator.
- `components/lw/button.blade.php`, `checkbox.blade.php` (Switchery), `input.blade.php`, `label.blade.php`, `help-modal.blade.php`.
- `contact/contact-edit-modal-partial.blade.php`, `contact/contact-filter.blade.php`.
- `whatsapp/quick-reply-modal.blade.php`, `recording-modal.blade.php`, `template-send-message.blade.php`, `from-phone-number.blade.php`, `message-log-list.blade.php`.
- `whatsapp/campaign-queue-log-partial.blade.php`, `campaign-executed-log-partial.blade.php`, `campaign-expired-log-partial.blade.php`.
- `vendors/settings/register-phone-number.blade.php`, `business-profile-partial.blade.php`, `display-name.blade.php`, `marketing-message-help.blade.php`.

## resources/js
- `app.js` — Alpine.js init, globals, listeners.
- `bootstrap.js` — Laravel Echo + Pusher setup. Private vendor channels for chat + campaign.
- `jsware.js` (compiled in dist/js) — core utility lib (API requests, data model mgmt, DOM, dates).
- `services/__jsware/datatable-service.js` — DataTables init/AJAX/rendering.
- `services/__jsware/common-services.js` — HTTP, form submission, validation, notifications.
- `services/__jsware/notification-service.js` — toasts (success/error/warn/info).
- `services/__jsware/plugin-services.js` — Selectize, Switchery, FilePond, Chart.js, DataTables, emoji picker.
- `services/__jsware/security/input-security-services.js` — XSS prevention, sanitization, RSA encryption.
- `whatsapp-template.js` — template preview + validation.
- `dashboard.js` — Chart.js init (vendor regs, message stats, campaign perf).
- `argon.js` — Argon theme behaviors (sidebar collapse, dropdowns, modals).
- `libs/jquery.textcomplete/jquery.textcomplete.min.js` — chat @mentions.
- `libs/switchery-0.8.2/switchery.js`.

## resources/css
- `app.css`, `dark-theme.css`, `whatsapp-chat.css`, `dashboard.css`, `datatables-responsive.css`, `tailwind.css`, `vendorlibs.css`, `common-vendorlibs.css`, `front-vendorlibs.css`, `app-public.css`, `app-home.css`, `app-theme.css`.

## Compiled bundles
- `public/dist/js/`: common-vendorlibs.js, vendorlibs.js, app.js, jsware.js, bootstrap.js, alpinejs.min.js, dashboard.js, whatsapp-template.js, front-vendorlibs.js, push.min.js.
- `public/dist/css/`: matching CSS bundles.
- `public/static-assets/`: packages (FontAwesome, Bootstrap Icons), audio/whatsapp-notification-tone.mp3, push-js/service worker, emojionearea.

## Error Pages
- `errors/{401,402,403,404,419,429,500,503}.blade.php`.
- `errors/no-active-plan.blade.php`.
- `errors/layout.blade.php`, `errors/minimal.blade.php`.

## Email Templates
- `emails/contact.blade.php` — contact form submission.
- `emails/index.blade.php` — base layout.
- `emails/manual-subscription-request.blade.php`.
- `emails/user/account/password-reminder.blade.php`, `welcome.blade.php`, `activation.blade.php`, `new-email-activation.blade.php`, `forgot-password-for-app.blade.php`.

## UI Patterns Summary
- Modals: form, confirmation, view-details, status/progress, template-preview.
- Datatables: server-side, custom column templates (underscore.js), row actions, bulk selection, advanced filter modals.
- Forms: AJAX, client validation, toast feedback, hidden IDs, dynamic custom-field rendering, FilePond uploads.
- Navigation: sidebar (collapsible), top navbar, breadcrumbs, tabs.
- Realtime: Pusher Echo, unread counts, typing indicator, online presence.
- Theme: light/dark/system; CSS media-query fallback; separate logos per theme.
