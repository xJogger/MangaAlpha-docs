---
title: "Multi-User Management & Permissions"
description: "MangaAlpha's 1 Primary Admin + N Regular Users role model, fail-closed library allowlists, dual-gate NSFW access control, and strict per-account data and credential isolation."
---

# Multi-User Management & Permissions

<PageMetaBar role="Primary Admin" entry="/admin" since="v2.0.0" />

MangaAlpha implements a strict **1 Primary Admin + N Regular Users** authentication and authorization model, ideal for family sharing or small private reader groups sharing one server with isolated permissions, shelves, and client devices.

## Role Model & Permission Boundaries

| Capability | Primary Admin | Regular User |
| --- | --- | --- |
| Initial account bootstrap | Created via `/setup` or `FK115_ADMIN_*` env vars, then locked | No public self-registration; created and enabled solely by the primary admin |
| Change username | — | Regular users cannot rename their own username |
| Admin Panel (`/admin` & `/admin/api/*`) | Full access | Blocked strictly by `requireAdmin` with HTTP `403` |
| Storage sources, libraries, scraping, jobs & diagnostics | Full management | Forbidden |
| View / clear plaintext encrypted archive password vault | Primary admin only | Forbidden (can still unlock in reader with same-folder reuse) |
| System settings & Kobo conversion queue (`/admin/api/kobo/queue`) | Full read/write & monitoring | Forbidden |
| AI Agent API (`/api/agent/v1/*`) | Callable only via admin-issued API Keys | Forbidden |
| Personal settings & devices (`/account`, `/admin/api/me/*`, `/admin/api/kobo-send/*`) | Supported (isolated to own account) | Supported (strictly isolated to own data via `UserScope`) |

<ThemedShot id="admin-users" alt="List of primary admin and regular reader accounts in Admin Panel" caption="The Users tab displays the primary admin and regular reader accounts along with library access scopes, NSFW grants, active session/key counts, and quick actions." />

## Per-User Library Allowlist

In **Admin Panel → Users**, the primary admin assigns each regular user an explicit allowlist of top-level libraries:

- **Strict Fail-Closed Semantics**: if a regular user's library allowlist is empty, every bookshelf, search, detail, cover, and client API call returns empty lists or `404`/`403`—**never exposing any library by default**.
- **Layered Hidden-Library Isolation**: libraries hidden in **Libraries** (`enabled = 0`) return `404` across the web bookshelf, Komga API, OPDS, and reader permalinks even if included in a user's allowlist.
- **Union Sub-Library Isolation**: physical sub-libraries participating in a union library are hidden from direct storefront access by default; users interact only with the merged logical union library (reading progress recorded there automatically writes back to the underlying physical replicas).
- **Three-Tier Upstream Remote Mount Authorization (added in `v4.10.0`)**: when this server acts as an upstream source for another MangaAlpha instance (`remote_ma`), the primary admin must first enable the global master switch in **System Settings** (disabled by default, returning `403 REMOTE_MOUNT_DISABLED` on `/api/v1/mount/*`; enabling it notes that authorized downstream servers will sync full directory metadata for permitted physical libraries, and allows the upstream primary admin to export physical libraries). Regular upstream accounts default to **`can_mount = 0` (fail-closed)** and can only export mount snapshots for a library after the admin checks both **Browse** and **Allow Remote Mount (`can_mount`)** in **Users** (inheriting exact library scope and NSFW boundaries). Physical library cards display a read-only reverse summary badge showing authorized viewers and mounters while keeping actual management centralized in **Users** without duplicate conflicting switches.
- **Downstream Sub-Account Redistribution Boundaries (added in `v4.10.0`)**: on a downstream instance, same-family **`remote_ma` libraries are strictly Primary Admin only** (hidden/disabled in user allowlist modals and enforced across `all_libraries`, search, OPDS, and Kobo to prevent unauthorized secondary redistribution); self-hosted **`suwayomi` libraries** can be granted to regular sub-accounts via the user allowlist as usual.

<ThemedShot id="admin-user-create" alt="Create Regular User modal with library allowlist and NSFW toggle" caption="Clicking + New User opens a modal to set username, initial password, library access (All Visible Libraries or Selected Libraries Only), and NSFW permission." />

## Dual-Gate NSFW Access Control

MangaAlpha governs NSFW visibility through **Admin Grant + User Personal Toggle** (`EffectiveShowNSFW()`):

1. **Admin Grant (`allow_nsfw`)**: the primary admin controls whether a regular user is eligible to view NSFW content at all; without `allow_nsfw`, the user cannot enable or see NSFW items on any page, search, or client.
2. **Personal Display Toggle (`show_nsfw`)**: even eligible users (including the primary admin) start with NSFW hidden by default and must explicitly toggle **Show NSFW content** in `/account` before NSFW items appear in web views, OPDS, Komga, and native clients (requiring both `allow_nsfw = 1 && show_nsfw = 1`).
3. **Cross-Layer Security Isolation**:
   - Bangumi NSFW authorized search and cover fetching enforce 5 anti-leakage safeguards, verifying `UserScope` prior to contacting upstream and always forcing `Cache-Control: private, no-store` on fetched covers;
   - Requests for real covers without a verified `?u=<userId>&v=<coverVer>` scope, or from accounts with NSFW display enabled, return `private, no-cache` + `ETag` so revoking permission immediately prevents browser disk cache leakage.

## Per-User Data, Device & Credential Isolation

All business logic enforces hard per-`user_id` isolation through `database.UserScope` so accounts never interfere with one another:

- **Reading & List Data**: book reading progress, 90-day progress reset tombstones (`book_read_progress_tombstones`), reading history timeline (`/history`), collections (`/collections`), and read lists (`/readlists`) are stored strictly per account.
- **Client Preferences & Low-Bandwidth Settings**: web reader preferences, official Android native reader profiles (both regular `android.reader.*` and E-Ink `android.reader.eink.*` namespaces), and personal low-bandwidth toggles (`users.low_bandwidth_mode`) are isolated per account.
- **Devices & Kobo Quotas**: registered devices (`user_devices`), Kobo sync devices and tokens (`kobo_devices`), and `/kobo-send` uploads with their default `5 GiB` quota (`kobo_uploads`) belong strictly to each user.
- **Bangumi Tracking & Userscripts**: each user links their own Bangumi OAuth / PAT account for one-way volume/chapter progress tracking and generates their own keyless userscript pairing credential (with strict isolation boundaries on OAuth refresh and credential borrowing).
- **Anti-Cross-Account Write Guard**: state-mutating requests from the SPA and built-in reader attach `X-FK115-User-Id`, preventing progress or preference writes from landing on the wrong account after switching accounts in the same browser (mismatches return `409`).

## Credential, API Key & Session Security

- **Password Hashing & Brute-Force Defense**: passwords are hashed with `argon2id` (bounded by a concurrency semaphore to prevent OOM DoS, with constant-work checks for unknown usernames to thwart account enumeration). Login and HTTP Basic Auth enforce dual-layer (Per-IP + Per-Account) rate limiting and progressive backoff.
- **Zero Plaintext Token Storage**: browser session cookies (`fk115_session` / `KOMGA-SESSION`, `HttpOnly` + `SameSite=Lax`, auto-enabling `Secure` behind trusted HTTPS reverse proxies), `X-API-Key` / `Authorization: Bearer` tokens, and Kobo device sync tokens (`/kobo/{token}/...`) are stored solely as `SHA-256` digests in SQLite.
- **Password Reset & Account Disable Coupling**: resetting a user's password in Admin Panel automatically revokes all other active sessions and legacy API Keys for that account; disabling an account immediately blocks all associated `/kobo/{token}/...` sync endpoints and API calls.

## Related Pages

- [Account Preferences & NSFW View Boundaries](/en/manual/account/profile-and-nsfw)
- [API Keys, Bangumi Tracking & Userscript](/en/manual/account/api-and-bangumi)
- [Security & Privacy Boundaries](/en/reference/security)
- [Third-Party Komga Clients](/en/clients/third-party)
- [Admin Panel Overview](/en/manual/admin/overview)
