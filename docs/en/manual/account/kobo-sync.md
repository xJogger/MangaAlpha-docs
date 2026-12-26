---
title: "Kobo Wireless Sync & /kobo-send Delivery"
description: "Configure Kobo wireless library sync in MangaAlpha Account Settings (/account#kobo) with 19 KCC device presets, x-kobo-devicemodel auto-detection, pure Go KePub conversion, split-page progress mapping, and /kobo-send EPUB delivery."
---

# Kobo Wireless Sync & `/kobo-send` Delivery

<PageMetaBar role="All signed-in users" entry="/account#kobo · /kobo-send" since="v3.7.0" />

MangaAlpha `v3.7.0+` ships with built-in pure Go Kobo wireless library sync and personal ebook push delivery: browse and download library manga directly inside Kobo's stock OS (ZIP / RAR / PDF automatically converted to KePub, while `.epub` / `.kepub.epub` files inside libraries stream through untouched by default), push personal ebooks via `/kobo-send`, and keep reading progress and unread resets synchronized bidirectionally between Kobo, web, and Android clients.

::: tip Standard Kobo Sync Only Needs a Single Line Change
For most devices already activated and signed in with an official Kobo account, **you only need to update `api_endpoint` in `Kobo eReader.conf`** to sync normally—no firmware patching required. Only if you specifically need to block official Kobo network checks in an offline environment should you consult [Experimental: Kobo Offline Compatibility & `kobopatch`](/en/manual/account/kobo-offline-patch), which carries strict risk warnings.
:::

---

## 1. Native Kobo Wireless Library Sync (`/account#kobo`)

### 1. Creating Devices & Sync URL Security

1. Open **Account Settings → My Devices & Connections → Kobo Wireless Library Sync Devices (`/account#kobo`)** (backed by personal API `/admin/api/me/kobo/*`), expand the collapsed **Add Kobo Device** section, and create a device entry (one account can manage multiple Kobo devices).
2. The server generates a dedicated sync endpoint such as `https://<your-domain>/kobo/<token>`.
   - **Security Isolation**: `kobo_devices.token_hash` stores only the `SHA-256` digest in SQLite. If a URL leaks or you replace hardware, click **Regenerate Sync URL** on the device card to rotate the token immediately, or disable/delete the device. Disabling a user account immediately rejects sync requests.
   - **Header Protection**: every `/kobo/{token}/*` response enforces `Cache-Control: private, no-store` and `Referrer-Policy: no-referrer`.

### 2. 19 Built-In KCC Presets & Auto-Detection

To tailor comic pages precisely to each Kobo generation's resolution, orientation, and grayscale/color E-Ink panel:
- When creating or editing a device, choose from **19 built-in monochrome and color KCC (Kindle Comic Converter) device presets**, or enter custom width/height dimensions and conversion options (margin cropping, wide spread split/rotate/keep, gamma, color E-Ink anti-rainbow filtering, optional anti-moiré descreening, and 16-level dithering).
- Once the Kobo initiates its first sync request, the server automatically parses the **`x-kobo-devicemodel`** header to identify the exact hardware model and offers a one-click **Apply Recommended Preset** button on the device card.

<ThemedShot id="web-account-kobo" alt="Kobo sync devices and KCC model settings in Account Settings" caption="Configure multiple Kobo devices under /account#kobo (lower half of My Devices & Connections), including KCC presets, reading direction, wide-spread splitting, and sync filters." />

- **① Kobo Wireless Sync Devices Section**: located inside the unified **My Devices & Connections** card to manage all Kobo devices under your account, rotate sync URLs, or expand **Add Kobo Device**; the top-right corner also links directly to **Send to Kobo** (`/kobo-send`).
- **② Conversion & Sync Settings Accordion**: expand an individual device to pick from 19 built-in KCC presets (such as `Kobo Libra Colour (1264 × 1680)`), adjust reading direction, spread handling, gamma, margin cropping, color anti-rainbow, and **Unread / In-Progress Only (auto-remove when completed)**.

### 3. Configuring `api_endpoint` on Your Kobo

1. Make sure your Kobo has connected to official Kobo servers for **initial activation and official account sign-in**.
2. Connect the Kobo to your computer over USB and locate the hidden configuration file:
   ```text
   .kobo/Kobo/Kobo eReader.conf
   ```
3. Under `[OneStoreServices]`, edit or add `api_endpoint` (leave existing account fields intact):
   ```ini
   [OneStoreServices]
   api_endpoint=https://manga.example.com/kobo/<your-device-token>
   ```
4. Safely eject USB and tap **Sync** on your Kobo.

::: warning Mandatory Public Reverse Proxy Checks
- The sync URL prefix automatically follows `Host` and `X-Forwarded-Proto` forwarded by your reverse proxy (if headers are not forwarded cleanly, the primary admin can explicitly set `kobo_base_url` in Admin Settings).
- The first download of a large manga volume triggers on-demand KePub conversion—ensure reverse proxy read/write timeouts for `/kobo/` are at least `300s`, and disable or redact `/kobo/` paths in access logs so device tokens are never leaked. See [Public Reverse Proxy & HTTPS](/en/guide/reverse-proxy).
:::

### 4. Selecting Sync Scope & Unread-Only Mode

- **Choose What to Sync & Remote-Traffic Confirmation (added in `v4.10.0`)**: open your personal [Collections](/en/manual/bookshelf/collections-and-history) (`/collections`) or **Read Lists (`/readlists`)** and check **Sync to Kobo (`koboSync`)** on any collection or read list you want pushed to Kobo. Whenever enabling sync or adding titles involves non-local/SMB remote libraries (`115`, `webdav`, `gdrive`, `remote_ma`, `suwayomi`, or union libraries with remote layers), the UI displays a remote-traffic confirmation dialog (with a "Don't ask again" checkbox); pure local/SMB libraries never trigger this prompt.
- **Unread / In-Progress Only (`unreadOnly`)**: when enabled on a Kobo device profile, once a volume is marked completed it is automatically removed from the Kobo on the next sync, reclaiming device storage automatically.
- **Cursor Pagination & Replay**: `/kobo/{token}/v1/library/sync` supports cursor pagination of **`100` items per batch** (`x-kobo-synctoken` / `x-kobo-sync: continue`), automatically performing a full replay when no cursor is supplied.
- **Device-Side "Remove from My Books", Anti-Resurrection & One-Click Restore (added in `v4.5.0`)**: long-pressing a synced book on Kobo and removing it calls `DELETE /v1/library/{RevisionId}` (idempotent `204` so sync queues never jam) and persists a per-device dismissal record in `kobo_device_dismissed_items`. Future conversion setting tweaks or full resyncs will never re-push dismissed titles. Re-adding a series to a `koboSync`-enabled collection or read list automatically un-dismisses only the newly added items without touching previously dismissed volumes, and you can inspect dismissal counts or restore single/all books anytime from the device card in `/account#kobo`.
- **13-Character Short-ID Lightweight Sync (`v4.7.1`)**: newly imported books sync natively using 13-character short IDs while existing books keep their legacy sync aliases intact—giving bound Kobo hardware **zero re-downloads** across upgrades.

### 5. Pure Go KePub Conversion Engine & Split-Page Bidirectional Progress Mapping

- **Zero Implicit Unpacking & Sliding-Window Pre-Conversion (upgraded in `v4.4.0`)**: browsing lists and read-only syncs never unpack archives. When you add books to a Kobo-synced collection/read list, when Kobo reports finishing a volume (with `kobo_auto_preconvert_enabled` enabled by default, pre-converting the next **`10` unread volumes** strictly within `50%` of the cache budget while guaranteeing the first volume), or when you manually click **Pre-convert** / download a volume on Kobo, `internal/kobo` processes ZIP / RAR or PDF (via batch `RenderPDFPages`) in pure Go using the device profile and packages an **EPUB3 Fixed-Layout (EPUB3FL / `pre-paginated`)** KePub for full-bleed reading—complete with Series and volume number metadata on Kobo's shelf.
- **Queue & Cache**: background pre-conversions default to **`1 QPS`** (`kobo_convert_qps=1`); live device downloads **immediately preempt the queue** with top priority. Converted files are cached in `<DataDir>/kobo-cache/` with LRU eviction capped at **`10 GiB`** (`kobo_cache_max_gib=10`).
- **Bidirectional Split-Page Progress Mapping (`kobo_comic_page_maps`)**: when wide double-page spreads are split into left and right KePub pages, the converter persists the mapping between original page indices and split KePub pages inside `kobo_comic_page_maps`, accurately translating reading percentages, chapter positions, and `book_read_progress_tombstones` unread resets across Kobo, web reader, and Android clients.

---

## 2. Send to Kobo (`/kobo-send`) EPUB Delivery & Quotas

Because the main comic library scanner focuses on manga and fixed-layout volumes, MangaAlpha provides a dedicated personal **`/kobo-send`** upload channel (backed by `/admin/api/kobo-send`):

1. **Entry Point**: open `/kobo-send` from the `/account` header or the **Kobo Library Sync** card.
2. **Upload & Conversion**: upload **`.epub`** or **`.kepub.epub`** files and target either **all of your Kobo devices** or **specific devices**. The server parses HTML in pure Go, injects `koboSpan` tags, extracts title/author metadata and cover art, and packages a compliant KePub. Original uploads are stored per user in `<DataDir>/kobo-uploads/` (new entries use relative paths for seamless cross-drive and container migrations).
3. **Default Quotas & Cleanup**:
   - Default single-book upload limit: **`200 MiB`** (`kobo_upload_max_book_mib=200`; behind Nginx or Caddy, set the request body limit on `/admin/api/kobo-send/upload` to at least `210m`);
   - Default per-user total quota: **`5 GiB`** (`kobo_upload_user_quota_gib=5`);
   - Deleting an uploaded ebook in `/kobo-send` removes it from Kobo devices automatically on the next sync and immediately frees the user's quota.

---

## 3. Related System Parameters (Admin Panel)

| Parameter Key | Default | Scope & Description |
| --- | --- | --- |
| `kobo_convert_qps` | `1` | Background pre-conversion queue rate limit per second (live device downloads preempt immediately) |
| `kobo_cache_max_gib` | `10` (`GiB`) | LRU cache size limit for finalized KePubs in `<DataDir>/kobo-cache/` |
| `kobo_auto_preconvert_enabled` | `true` | Enabled by default since `v4.4.0`: automatically pre-converts the next `10` unread volumes when books are added or completed (capped at `50%` cache budget with first-volume guarantee; toggleable anytime) |
| `kobo_upload_max_book_mib` | `200` (`MiB`) | Maximum single EPUB upload size for `/kobo-send` |
| `kobo_upload_user_quota_gib` | `5` (`GiB`) | Cumulative `/kobo-send` upload storage quota per user |
| `kobo_base_url` | Empty (auto-inferred from headers) | Explicit external HTTPS root URL override for Kobo sync links, covers, and download URLs |
| `kobo_offline_compat_enabled` | `true` | Kobo offline compatibility mode switch (default `true` since `v4.1.0`; can be disabled anytime in Admin Settings) |
| `kobo_compat_host` | Empty (built-in local stub) | Optional external compatibility host when offline compatibility is enabled (e.g., `https://kb.malpha.cc`) |

For additional Kobo tips and troubleshooting, see the [Kobo Sync Guide](/en/clients/kobo).
