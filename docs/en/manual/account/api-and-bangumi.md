---
title: "API Keys, Bangumi Tracking & Userscript"
description: "Manage personal API Keys in MangaAlpha Account Settings (/account), configure one-way Bangumi OAuth 2.0 progress tracking (with completion threshold and dual progress), and install the permanent keyless Bangumi userscript."
---

# API Keys, Bangumi Tracking & Userscript

<PageMetaBar role="All signed-in users" entry="/account · /bgm/{subjectID}" since="v3.0+ (enhanced in v3.6.0)" />

Inside `/account`, every user can independently manage their API credentials, Bangumi progress tracker authorization, and browser userscript integration for `bgm.tv`.

---

## 1. Personal API Key Management

### 1. Creating, Using & Revoking Keys

- **Creation & One-Time Display**: create personal keys with custom notes in the API Key section of `/account` (the primary admin can also manage keys centrally in `/admin?tab=security` or issue them via the [AI Agent One-Click Auth Flow](/en/reference/agent-api) at `/agent-auth/<requestId>`). The plaintext key is shown **only once** at creation time; the database stores exclusively its **`SHA-256(key)`** digest.
- **Authentication Headers**: when calling Komga-compatible APIs or third-party integrations, pass the key using either standard header:

```http
Authorization: Bearer fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

or:

```http
X-API-Key: fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

- **Permission Boundary & Automatic Revocation**: personal API Keys strictly inherit their account's `UserScope` (library allowlist and NSFW authorization). Regular user keys calling `/admin/api/*` or `/api/agent/v1/*` are blocked by `requireAdmin` with `403`. Changing or resetting your login password automatically revokes all existing personal API Keys; you can also revoke individual keys with one click at any time in `/account`.

<ThemedShot id="web-account-api" alt="API Key section and Bangumi tracker in Account Settings" caption="Account Settings (/account) brings together client endpoint URLs, Bangumi userscript pairing, personal API Key management, and the Bangumi progress tracker." />

---

## 2. Bangumi OAuth 2.0 One-Way Progress Tracker

After linking your personal Bangumi account in `/account` (supporting OAuth 2.0 with automatic token refresh as well as Personal Access Tokens / PAT), MangaAlpha automatically updates your Bangumi reading progress as you finish volumes. All tracker settings, tokens, and sync states are completely isolated per account.

### Sync Triggers & Dual-Progress Dimensions

| Rule | Behavior |
| --- | --- |
| **Completion Threshold** | Syncing triggers only after **at least one volume or chapter** of a series is marked completed (`completed = true`); merely skimming pages without completing a volume will never push unintended progress |
| **Dual Progress (`vol_status` / `ep_status`)** | Based on volume numbers or episode/chapter numbers detected on completed items, the tracker updates both volume progress (`vol_status`) and episode/chapter progress (`ep_status`) on Bangumi **independently** |
| **Forward-Only Updates** | Before submitting, local progress is compared separately against Bangumi's existing `vol_status` and `ep_status`; updates are pushed only when local progress is strictly higher, never rolling back higher Bangumi records |
| **Live Status Visibility** | Synced volume and chapter status can be inspected in real time on both series detail pages and `/account` |

Additionally, when triggering live Bangumi search from a series detail page, if your account has a linked Bangumi OAuth / PAT credential and `EffectiveShowNSFW()` is active, your personal authorization is attached to retrieve NSFW subjects and covers.

---

## 3. Permanent Keyless Bangumi Userscript Pairing

MangaAlpha includes a built-in Tampermonkey / Violentmonkey userscript generator for browsing `bgm.tv`:

1. Locate the **Bangumi Userscript** card in `/account` and click **One-Click Install Userscript**.
2. The server dynamically generates the script using your current request scheme, host, and port (relying on reverse-proxy `Host` and `X-Forwarded-Proto` headers on public deployments), pre-filling your server address and the `// @connect <domain>` allowlist.
3. **Zero High-Privilege Credential Exposure**: the generated script embeds a dedicated permanent pairing identifier rather than hardcoding your account password or a general-purpose API Key inside a browser extension.
4. **In Action**: once installed, opening any manga or book page on `bgm.tv` displays live ownership and reading progress from your MangaAlpha library, with a one-click jump directly into your server's series detail page via **`/bgm/{subjectID}`**.

::: tip Seeing "No matching subject found in database" on certain `bgm.tv` pages?
That message comes from Bangumi's guest access restrictions on specific entries rather than a broken link. Sign in to your `bgm.tv` account in the same browser and reload the link to view the subject normally.
:::
