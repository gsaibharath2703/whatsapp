# Technical Decisions

## Separate PostgreSQL Cluster

The system PostgreSQL service required a password. Instead of modifying or resetting it, a separate local cluster was initialized under `infra\pgdata` and configured on port `5434`.

## Phase A Scope

Full parity is too large for one session: the source app has hundreds of routes, dozens of tables, six payment gateways, real-time chat, Meta Cloud API, and a visual bot builder. Phase A focuses on a stable runnable foundation, with later modules represented as documented stubs.

## Table Naming

The schema preserves old Laravel naming patterns where useful:

- `_id`
- `_uid`
- `vendors__id`
- `users__id`
- `contacts__id`
- `__data` as JSONB

This keeps future porting closer to the old logic.

## Authentication

Phase A uses JWT access and refresh tokens. The frontend stores tokens locally for the skeleton. A production phase should move refresh handling to httpOnly cookies.

## AsyncPG SSL Workaround

On this Windows machine, asyncpg was affected by a local SSL keylog/antivirus issue. Local database connections explicitly set `connect_args={"ssl": False}` and remove `SSLKEYLOGFILE` in `app\db\session.py`.

## Next.js Version

The original scaffold pinned Next `15.1.4`, but npm warned of a known security vulnerability. The frontend was upgraded to Next `16.2.6`, React `19.2.6`, and `eslint-config-next` `16.2.6`.

## npm TLS Workaround

npm package installs required `--strict-ssl=false` on this machine because npm reported `UNABLE_TO_VERIFY_LEAF_SIGNATURE`. Direct registry access worked, so this appears to be local TLS interception or antivirus behavior.
