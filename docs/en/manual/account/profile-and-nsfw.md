---
title: "Account Preferences & NSFW View Boundaries"
description: "Change your password, switch interface language (语言 / Language), customize home and bookshelf pagination preferences, hide personal visible libraries in MangaAlpha Account Settings (/account), and understand dual-gate NSFW permission control and cache boundaries."
---

# Account Preferences & NSFW View Boundaries

<PageMetaBar role="All signed-in users" entry="/account" since="v2.0+ (enhanced in v3.7.0)" />

Click the top-right avatar or **Account Settings** in the web navigation bar to open your personal center (`/account`). This page consolidates password management, interface preferences, low-bandwidth settings, personal API Keys, Bangumi tracking, and the unified **My Devices & Connections** card at the bottom (managing active login sessions, registered devices, connected API Key / OPDS clients with their key name and prefix, and Kobo wireless sync devices). The global Admin Panel (`/admin`) is visible only to the primary admin.

<ThemedShot id="web-account" alt="Account Settings page and user identity controls" caption="Account Settings (/account): manage your account permissions, change password (revoking other active sessions automatically), configure personal library visibility, and adjust web display preferences." />

---

## 1. Account Security & Password Changes

- **No Self-Registration or Self-Renaming**: MangaAlpha follows a strict 1 Primary Admin + N Regular Users authentication model with no public self-registration. Regular user creation, deletion, and usernames are managed centrally by the primary admin in [Users & Permissions](/en/manual/admin/users); regular users cannot rename their own username.
- **Password Change & Session Management**: when you change your password in `/account`, the server re-hashes it with `argon2id` and **automatically revokes all other active browser sessions and legacy personal API Keys** for that account. At any time, you can inspect browser sessions, API Key clients (rename, remove records, or revoke keys with one click), and OPDS clients under **My Devices & Connections** at the bottom of the page, and force-sign-out other devices.

---

## 2. Display Preferences & Personal Library Hiding

### 1. Bookshelf & Home Item Count Preferences

In `/account`, you can customize the following view preferences per account (persisted independently per user and synced across devices; browsers read local cache on cold start and reconcile in the background with the server):
- **Items per bookshelf page** and **item count for each home section**;
- **Pagination Mode / Infinite Scroll Mode** and quick access to global web reader preferences (including double-page offset and layout defaults).

### 2. Personal Visible Library Hide List

- **Admin Authorization Ceiling (Fail-Closed)**: the primary admin assigns each regular user a **Visible Library Allowlist** (if empty, the server strictly follows fail-closed semantics and exposes zero libraries).
- **Personal Hide Filter**: within the libraries granted by the admin, each user can hide rarely browsed libraries directly in `/account` to keep the home page and **All Libraries** view focused. This affects only your personal frontend view and never alters admin grants or other users' visibility.

### 3. Interface Language (`语言 / Language`)

- **Explicit Bilingual Modes with Self-Named Labels (`v4.10.0+`)**: the web interface supports explicit **`简体中文`** (default) and **`English`** switching with self-named autonym labels, immune to browser or OS locale drift.
- **Zero-Reload Switching Everywhere (Including Unauthenticated Pages)**: the web top bar, `/login`, and first-run `/setup` pages place a compact language toggle (**`EN`** in Chinese mode / **`中`** in English mode) right next to the day/night theme button, letting you switch to English before signing in with a **`0ms` in-place redraw** that preserves the active route and query parameters. The first row of the Display & Interface Preferences card in `/account` provides the full **`语言 / Language`** selector synchronized with the top-bar button.
- **Cross-Tab & Android Standard Edition Bidirectional Sync**: your language preference persists in browser `localStorage` (`fk115_ui_lang`) and syncs automatically across same-origin tabs (including the built-in web reader `/reader/*`). Inside the **Android Standard Edition** embedded WebView, it also syncs bidirectionally in real time with native Mobile Settings and the background local-server notification.
- **Canonical Error-Code Mapping & Zero Overflow at `360px`**: in English mode, API errors automatically map from canonical machine error codes to concise, friendly English messages (while keeping machine error codes intact); the `360px` mobile bottom 5-tab bar (`Home | Libraries | Lists | History | Admin`, or `Account` for regular users) enforces compact labels with zero horizontal overflow.

---

## 3. NSFW View Toggle & Permission Boundaries

MangaAlpha enforces **dual-gate control (Admin Grant + Personal Display Toggle)** for adult / mature (NSFW) content, keeping NSFW hidden globally by default:

| Account `allow_nsfw` (Admin Grant) | Personal `show_nsfw` (`/account` Toggle) | Effective State (`EffectiveShowNSFW`) | Behavior |
| --- | --- | --- | --- |
| `0` (Not granted) | Cannot be enabled | **Hidden** | Bookshelf, search, detail pages, recommendations, history, and APIs completely filter out NSFW works |
| `1` (Granted) | `0` (Off) | **Hidden** | NSFW content stays hidden by default, safe for public browsing |
| `1` (Granted) | `1` (On) | **Visible** | Displays NSFW works and covers within authorized libraries |

<ThemedShot id="web-account-nsfw" alt="Personal NSFW content visibility toggle in Account Settings" caption="The personal NSFW view toggle becomes available only after the primary admin grants allow_nsfw permission to the account." />

- **① Personal NSFW Visibility Toggle**: checking **Show NSFW works in Bookshelf, Komga clients, and OPDS** applies strictly to your own account's views and never affects other users.
- **Per-Page Temporary Rating Filter (added in `v4.7.1`)**: for accounts with NSFW display enabled, the web bookshelf's Advanced Filters adds an independent per-page **Rating: All / Exclude NSFW / NSFW Only** dropdown so you can switch browsing views temporarily without changing your global `show_nsfw` switch in Account Settings.

### Permission & Cache Coupling Mechanisms

1. **Cover Cache Anti-Leakage**: when an account has NSFW visibility enabled, real series and volume cover endpoints return `Cache-Control: private, no-cache` + `ETag` (instead of `private, max-age=300, must-revalidate` or longer caching), ensuring that disabling `show_nsfw` or having `allow_nsfw` revoked by an admin never leaks restricted covers from local or browser caches.
2. **Bangumi NSFW Authorized Search Coupling**: only when the user has bound a Bangumi OAuth / PAT credential (or is configured to borrow the primary admin's credential as fallback) AND `EffectiveShowNSFW()` evaluates to true will live searches on `api.bgm.tv` from series detail pages include authorization to query NSFW subjects and covers. This enforces 5 anti-leakage safeguards: credentials are sent exclusively to `https://api.bgm.tv`, authorization headers are stripped on redirects, `UserScope` is verified before image fetch, OAuth refresh stays isolated to the primary admin, and responses always carry `private, no-store`.
3. **AI Agent Exception Boundary**: the admin-only `/api/agent/v1` API operates from an administrative auditing perspective (`nsfw=all`) by default, allowing the primary admin to inspect or correct NSFW flags via AI Agents even while their personal storefront `show_nsfw` toggle is `false`. Only primary admin API Keys can invoke this endpoint.
