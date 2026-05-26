# Phase Plan

## Phase A — Foundation

Status: complete.

- Inventory old Laravel routes, models, views, jobs, settings, and payment/chat surfaces.
- Create isolated PostgreSQL cluster and schema.
- Build FastAPI auth/dashboard/settings/stub backend.
- Build Next.js login/admin/vendor shell.
- Verify build and smoke pages.

## Phase B — Core WhatsApp + Contacts + Chat

- Meta Cloud API client: text, media, template, interactive messages.
- WhatsApp webhook verify/ingest/queue/drain.
- Contacts list, add/edit/delete, filters, labels, groups, custom fields.
- Chat inbox, unread counts, notes, labels, assignment, block/unblock.
- WebSocket events wired into chat and dashboards.
- Media upload and local storage.

## Phase C — Campaigns + Automation

- Template and non-template campaigns.
- Audience selection, schedule, archive/unarchive/delete/abort.
- Queue workers and message logs.
- Bot replies and quick reply.
- Visual bot flow builder data model and UI.
- AI bot foundations.

## Phase D — Admin Commercial Features

- Subscription plans and limits.
- Manual/prepaid subscriptions.
- Stripe, PayPal, Razorpay, Paystack, YooMoney, PhonePe.
- CMS pages, translations, app configuration pages.
- Email templates and notification workflows.

## Phase E — Production Hardening

- Full test suite.
- Role/permission matrix.
- Audit logs.
- Security review.
- Deployment docs.
- Migration/import tooling from old app data when a real DB dump is available.
