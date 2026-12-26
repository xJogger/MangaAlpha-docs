---
title: Kobo Sync & /kobo-send Guide
description: MangaAlpha v3.7.0 native Kobo Store Sync protocol, pure Go KePub comic/PDF converter, 19 KCC device presets with auto-detection, /kobo-send EPUB wireless push, and cache quotas.
---

# Kobo Sync & `/kobo-send` Guide

<PageMetaBar role="All Users" entry="/account#kobo · /kobo-send" since="v3.7.0" />

Since `v3.7.0`, MangaAlpha includes a built-in native Kobo Store Sync service and a pure Go KePub conversion engine (`internal/kobo`). Without external transcode scripts or standalone KCC processes, you can wirelessly push manga/PDFs from Collections and Readlists — plus personally uploaded EPUBs — directly to Kobo devices with bidirectional page-level progress sync.

## 1. Device Binding & Store Sync Protocol

### Per-Account Kobo Device Management

Create and manage multiple Kobo devices under [Account Settings → Kobo Library Sync](/en/manual/account/kobo-sync) (`/account#kobo`):

- **Hashed Token Storage**: Each device receives a dedicated sync endpoint `/kobo/{token}`. The `kobo_devices` table stores only the `SHA-256` digest of the sync token — never plaintext. Regenerate the URL anytime to rotate the token; disabling an account revokes associated tokens immediately.
- **Privacy & Cache-Safe Headers**: Every `/kobo/{token}/...` response sets `Cache-Control: private, no-store` and `Referrer-Policy: no-referrer`, and server request/error logs automatically redact the secret path segment to `/kobo/{token}`.
- **External Base URL & Reverse Proxy Setup**: Behind a public HTTPS reverse proxy, forward `Host` and `X-Forwarded-Proto` properly — or explicitly configure `kobo_base_url` in Admin System Settings (default `""`, auto-derived) so cover and download URLs handed to the device resolve to valid `https://...` addresses. Because on-demand conversion of large volumes takes time, configure at least `300s` read/write timeouts on `/kobo/` and disable access logging for token-bearing URLs (see [Reverse Proxy & HTTPS](/en/guide/reverse-proxy)).

### Sync Scope & Cursor Pagination Protocol

- **Collection & Readlist Toggle (`koboSync`) & Remote-Traffic Prompt (added in `v4.10.0`)**: Enable **Sync to Kobo (`koboSync`)** on any web Collection or Readlist to include its titles in the sync manifest for your Kobo devices. Whenever enabling `koboSync` or adding items to a Kobo-synced list involves any non-local/SMB remote backend (`115` / `webdav` / `gdrive` / `remote_ma` / `suwayomi`, or a union library containing remote physical layers), the UI shows a remote-traffic confirmation dialog warning that syncing/conversion will read from remote sources (with a "Don't ask again" option); pure local/SMB libraries never trigger this prompt.
- **Sync Unread / In-Progress Only**: Optionally enable **Unread / In-Progress Only (auto-remove when completed)** per device so finished volumes are automatically removed from the Kobo bookshelf on subsequent syncs.
- **Cursor Incremental Sync, Series Aggregation, Dismissal Persistence & 13-Char Short IDs**: `/kobo/{token}/v1/library/sync` implements the Kobo Store Sync protocol with **`100`-item cursor pagination** (`x-kobo-synctoken` + `x-kobo-sync: continue` headers) and deterministic full replay when no cursor is sent. `v4.4.0` added Series and volume number metadata so Kobo's native **Series** tab groups multi-volume manga accurately. `v4.5.0` added idempotent `204` handling for `DELETE /v1/library/{RevisionId}` backed by per-device persistent dismissals (`kobo_device_dismissed_items`), preventing removed books from reappearing after changing conversion settings or running a full resync (re-adding an item to a synced list automatically un-dismisses new entries, and you can inspect or restore single/all dismissed items under `/account#kobo`). Since `v4.7.1`, newly indexed volumes sync using compact 13-character short IDs while legacy books keep their existing sync aliases — **zero re-downloads on already-bound Kobo hardware after upgrading**.

## 2. Preset Device Models & Automatic Detection

MangaAlpha ships with **19 monochrome and color E-Ink KCC device presets**, plus custom screen resolution support:

- **Automatic Model Detection**: When a Kobo device syncs with MangaAlpha, the server inspects the `x-kobo-devicemodel` request header to identify the exact model.
- **One-Click Apply**: View the detected model in `/account#kobo` and apply its matching resolution and monochrome/color E-Ink profile in a single click — no manual lookup tables needed.

## 3. Pure Go KePub Conversion Engine & Bidirectional Progress Mapping

MangaAlpha strictly upholds its **zero implicit archive unpacking** invariant: browsing collections, read-only syncs, and computing sync manifests never open manga archives. Pure Go fixed-layout KePub conversion (`internal/kobo`) runs only when you click **Pre-convert**, when background sliding-window pre-conversion triggers after adding books to a Kobo-synced list or receiving a completion event (configurable), or when a Kobo device actually initiates a download.

### Comic Archives (ZIP / RAR) & PDF Conversion Pipeline

- **Input Sources & Edge-to-Edge EPUB3FL (`v4.4.0+`)**: Existing `.epub` / `.kepub.epub` books in your library stream straight to Kobo untouched by default (preserving fixed layouts and original artwork; optional image recompression is available when low-bandwidth sync is enabled). Standard and unlockable ZIP/RAR comic archives and PDFs (batch-rendered via `RenderPDFPages`) automatically convert into **EPUB3 Fixed-Layout (`pre-paginated`)** KePub files, eliminating surrounding white margins for true edge-to-edge full-screen reading.
- **Image Processing**: Tailored to the target Kobo's monochrome/color screen and pixel resolution — automatic margin cropping, wide-spread handling (split, rotate, or keep wide), Gamma adjustment, anti-rainbow filtering for color E-Ink displays, plus `v4.9.0` optional anti-moiré descreening (`0..100`) and 16-level E-Ink dithering (`floyd16` / `bayer16` on monochrome screens; disabled by default so existing `ProfileHash` keys remain byte-for-byte identical with zero cache invalidation).
- **Bidirectional Split-Page Progress Mapping (`kobo_comic_page_maps`)**: When wide spreads are split into two single pages, Kobo page indices no longer map 1:1 to archive pages. The server persists exact page-split maps in `kobo_comic_page_maps`, keeping reading percentages, chapter positions, and `book_read_progress_tombstones` unread resets accurately aligned across Kobo, Web, and Android readers.
- **Dedicated Cover Channel**: Native Kobo cover sync bypasses the `4s` foreground / `20s` background thumbnail budget used by web and third-party clients.

## 4. `/kobo-send` Wireless EPUB Push

For standalone text or formatted e-books that you do not want to index in a manga library, push them wirelessly straight to Kobo:

- **Dedicated Entry**: Open `/kobo-send` from the **Account Settings (`/account`)** header or the **Kobo Library Sync** card (backed by `/admin/api/kobo-send/*`, strictly isolated per logged-in user via `UserScope`).
- **Automatic `koboSpan` Wrapping**: Upload `.epub` or `.kepub.epub` files and target all or specific Kobo devices under your account. The server parses package structure in pure Go, extracts metadata and covers automatically, and injects `koboSpan` tags into content HTML to produce standard KePubs.
- **Synced Deletion**: Deleting an uploaded book in `/kobo-send` removes it from the Kobo device on its next sync and immediately reclaims your upload quota.

<ThemedShot
  id="web-kobo-send"
  alt="Send to Kobo page showing personal upload quota and pushed e-book list"
  caption="Send to Kobo (/kobo-send) lets you upload EPUB/KePub e-books directly, pick target devices, and track personal storage quota."
/>

- **1. Personal Upload Quota Bar**: Displays used space against the default `5 GiB` per-user quota (with the `200 MiB` per-book limit noted above).
- **2. EPUB / KePub Upload & Target Device Form**: Pick or drop `.epub` / `.kepub.epub` files, keep **Auto-convert to KePub (Recommended)** checked, and push to all or selected Kobo devices under your account.

<details>
<summary>Expand to view: Mobile Send to Kobo upload view</summary>

<ThemedShot
  id="web-kobo-send-mobile"
  alt="Mobile portrait Send to Kobo upload form"
  caption="The mobile-friendly /kobo-send page lets you pick local EPUB files on your phone and push them straight to Kobo."
/>

</details>

## 5. Conversion Queue, Cache Directories & Quotas

Queue monitoring lives in the Admin Console (`/admin/api/kobo/queue`, Primary Admin only), while runtime knobs are centralized in [Cache & System Settings Reference](/en/manual/admin/settings):

| Component / Parameter | Default | Storage Path / Behavior |
| --- | --- | --- |
| Unread Top-10 Sliding-Window Pre-Conversion (`kobo_auto_preconvert_enabled`) | `true` (default on since `v4.4.0`) | When adding items to a Kobo-synced collection/readlist or receiving a device completion event, automatically pre-converts up to `10` unread volumes in priority order (capped within `50%` of the cache limit while guaranteeing the first volume; never triggered during read-only sync or browsing) |
| Background Queue Rate (`kobo_convert_qps`) | `1` QPS | Manual **Pre-convert** and automatic sliding-window jobs share a rate-limited background queue |
| Live Device Download Preemption | Always On | When a Kobo device downloads an uncached comic, that job immediately preempts background pre-conversions to prevent device timeouts |
| KePub Converted Output Cache | `kobo_cache_max_gib = 10` (`10 GiB`) | Stored in `<DataDir>/kobo-cache/` with automatic LRU eviction |
| `/kobo-send` Max Single Upload | `kobo_upload_max_book_mib = 200` (`200 MiB`) | Stored in `<DataDir>/kobo-uploads/` (`v3.7.0` records POSIX relative paths for portable migration) |
| `/kobo-send` Per-User Total Quota | `kobo_upload_user_quota_gib = 5` (`5 GiB`) | Enforced independently per account; deleting uploads immediately frees quota |

## 6. Advanced: `kobopatch` & Offline Compatibility for Signed-Out Devices

If your Kobo device is not signed in to an official Kobo account or cannot keep an online session active, `kobo_offline_compat_enabled` defaults to `true` since `v4.1.0` (with optional `kobo_compat_host`, automatic `200 OK` responses on unmatched auxiliary endpoints, uniform JPEG cover output across all branches, and `v4.7.1` 13-character short IDs for new books with zero re-downloads on existing ones). For firmware patch wizard setup and advanced offline workflows, see:

- [Experimental: Kobo Offline Compatibility & kobopatch Guide](/en/manual/account/kobo-offline-patch)

## Related Pages

- [Official KOReader Plugin (with Kobo NickelMenu One-Tap Launch)](/en/clients/koreader)
- [Kobo Sync Account Configuration](/en/manual/account/kobo-sync)
- [Experimental: Kobo Offline Compatibility & kobopatch Guide](/en/manual/account/kobo-offline-patch)
- [Cache & System Settings Reference](/en/manual/admin/settings)
- [Background Jobs & Conversion Queue](/en/manual/admin/jobs)
- [Reverse Proxy & HTTPS](/en/guide/reverse-proxy)
