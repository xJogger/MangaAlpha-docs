---
title: "Cache & System Settings Dictionary"
description: "Complete MangaAlpha system settings dictionary: runtime defaults for fresh databases, form fallback alignment, explicit 0 semantics, cache directory layout, eviction policies, and Kobo quota rules."
---

# Cache & System Settings Dictionary

<PageMetaBar role="Primary Admin" entry="/admin" since="v2.0.0" />

**Admin Panel → Cache & Settings** centralizes the **Global Low-Bandwidth Policy** (pinned top card with direct jump from `/account`), software update checking and one-click self-upgrade, categorized disk and database cache cleanup, upstream storage throttling, and Kobo quota parameters. All configuration endpoints are protected by `requireAdmin` and accessible solely to the primary admin (regular users receive `403`).

<ThemedShot id="admin-settings" alt="Global system settings and cache controls in Admin Panel" caption="The Cache & Settings tab pins the Global Low-Bandwidth Policy card at the top, followed by update/self-upgrade status, categorized cache metrics, and global system parameters." />

## Complete Runtime Default Parameters Dictionary

The table below lists all runtime defaults and aligned form fallback values for newly initialized databases and fresh deployments:

| Parameter Key | Runtime Default | Unit / Enum Values | Subsystem & Description |
| --- | --- | --- | --- |
| `api_rate_per_second` | `1` | `req/s` (integer) | 115 Open Platform API request rate ceiling |
| `api_rate_burst` | `1` | integer (`1..20`) | 115 Open Platform API token-bucket burst concurrency limit (default `1` is safest; raising to `2~3` when rate-limit headroom is stable speeds up initial page loads and hot-applies immediately) |
| `downurl_ttl_seconds` | `1200` | seconds (`20` min) | Server-side cache TTL for short-lived 115 download URLs (`downurl`) |
| `range_block_size` | `1048576` | bytes (`1 MiB`) | Single HTTP Range fetch and disk cache chunk size for 115 / WebDAV |
| `range_cache_max_bytes` | `10737418240` | bytes (`10240 MiB` / `10 GiB`) | Maximum disk space allowed for Range chunk caching |
| `page_cache_max_bytes` | `5368709120` | bytes (`5120 MiB` / `5 GiB`) | Shared disk cache ceiling for extracted archive pages and rendered PDF pages |
| `max_page_size` | `104857600` | bytes (`100 MiB`) | Maximum single page image byte size allowed for decoding/delivery |
| `low_bandwidth_policy` | `"off"` | `off` \| `default_on` \| `force_on` | Global low-bandwidth policy: `off` disabled / `default_on` enabled by default with user opt-out / `force_on` enforced server-wide |
| `default_cover_policy` | `"metadata_first"` | `metadata_first` \| `local_first` | Global default cover precedence: `metadata_first` prefers scraped external covers / `local_first` prefers cached local page-1 archive covers (seamlessly falling back to external covers when unextracted, with zero implicit unpacking; toggling immediately bumps `shelf_revision.catalog` to bust cross-client caches) |
| `cover_size_preset` | `"hd"` | `compact` \| `hd` \| `uhd` | Site-wide **Cover Thumbnail Quality** preset (added in `v4.12.0`): `compact` (`420px / Q78`), `hd` (`600px / Q82`, default), or `uhd` (`800px / Q85`); switching atomically advances `cover_preset_epoch` and `shelf_revision.catalog` and cleans stale derived generations asynchronously without ever deleting master covers |
| `cover_preset_epoch` | `0` | non-negative integer (auto-incremented) | Derived cover cache generation counter (added in `v4.12.0`): increments on every `cover_size_preset` change, mapping to `<DataDir>/thumbnails/derived/e<epoch>/`; initial `0` after upgrade preserves legacy `420px` Bangumi caches to avoid upstream fetch storms |
| `eink_server_offload_enabled` | `true` | boolean (`true` \| `false`) | Allows E-Ink clients (official KOReader plugin and Android E-Ink APK) to use `eink_offload_v1` real-time single-page KCC-style and anti-moiré server offload; disabling falls back cleanly to client-side rendering and returns original pages gracefully on legacy requests |
| `kobo_convert_qps` | `1` | `QPS` | Rate cap for background Kobo KePub pre-conversion queue (live device downloads preempt immediately) |
| `kobo_cache_max_gib` | `10` | `GiB` | LRU cache size cap for finalized KePubs in `<DataDir>/kobo-cache/` |
| `kobo_upload_max_book_mib` | `200` | `MiB` | Single `.epub` / `.kepub.epub` upload limit for `/kobo-send` (account for `1 MiB` multipart overhead when setting reverse-proxy body limits) |
| `kobo_upload_user_quota_gib` | `5` | `GiB` | Cumulative `/kobo-send` storage quota per user |
| `kobo_offline_compat_enabled` | `true` | boolean (`true` \| `false`) | Enables Kobo offline compatibility mode (default `true` since `v4.1.0`, serving built-in local stubs or rewriting to an external compat host; legacy DBs migrate to enabled on first upgrade and can be toggled off anytime) |
| `kobo_compat_host` | `""` | string (URL or empty) | Optional external compatibility host when offline compatibility is enabled (e.g., `https://kb.malpha.cc`); leave empty to serve auxiliary endpoints locally from `/kobo/{token}` |
| `kobo_base_url` | `""` | string (URL or empty) | Explicitly overrides the external base URL generated in Kobo sync responses; when empty, inferred from `Host` and trusted proxy headers (automatically restoring non-standard ports stripped by Kobo on LAN direct connections) |
| `kobo_auto_preconvert_enabled` | `true` | boolean (`true` \| `false`) | Enables background sliding-window pre-conversion of the next `10` unread volumes in Kobo-synced collections/read lists (default `true` since `v4.4.0`; triggers only on book additions or device completions, stays within `50%` of cache cap, and respects zero implicit unpacking) |

### Form Fallback Alignment & Explicit `0` Semantics (`v3.7.0`)

- **First 6 Parameter Fallbacks Aligned**: starting in `v3.7.0`, fallback placeholders shown in the Admin Settings form for `api_rate_per_second` (`1`), `downurl_ttl_seconds` (`1200`), `range_block_size` (`1 MiB`), `range_cache_max_bytes` (`10240 MiB`), `page_cache_max_bytes` (`5120 MiB`), and `max_page_size` (`100 MiB`) match the true runtime defaults for fresh databases.
- **Explicit `0` Values Preserved**: defaults apply only when a field is empty or unset. If an admin **explicitly enters and saves `0`**, the server preserves `0` verbatim rather than silently overwriting it with a positive fallback.

## Global Low-Bandwidth Policy (`low_bandwidth_policy`)

| Policy Value | User Control | Server Processing When Active |
| --- | --- | --- |
| `off` (Default) | Users may enable personal low-bandwidth mode in `/account` or reader | Users with toggle off receive untouched originals |
| `default_on` | New and non-overridden accounts default to low-bandwidth; users can opt out | Processes via a CPU- and container-memory-aware bounded worker pool (`1~4` slots, `40,000,000` max decode pixels; hard-capped at `1` worker on single-core or `<= 1024 MiB` containers), resampling to max `1280px` width at `75%` JPEG quality (cached `5 minutes`, returned only when smaller than original, tagged `X-FK115-Low-Bandwidth: 1`) |
| `force_on` | Enforced server-wide; web and Android reader toggles are locked on | Forces resampled page delivery; lossless saves/shares/views remain accessible through `/api/v1/books/{bookID}/pages/{pageNumber}/raw` |

Outside local embedded server mode, whenever low-bandwidth mode is off and a single page takes over `3.5s` to load while weighing at least `1.5 MiB`, both the web reader and official Android native reader prompt the user to temporarily enable low-bandwidth mode for the current volume.

## Dual-Layer Cover Master Vault, Three-Tier Presets & Split Cache Cleanup (`v4.12.0`)

Starting in `v4.12.0`, MangaAlpha physically separates **high-resolution cover masters** from **generational derived thumbnails**, eliminating double compression and rescanning when switching quality tiers:

- **High-Resolution Master Vault & Zero-Transcode Storage**: Local archive extraction (series page-1 and individual volumes) stores masters up to **`1600px / Q92`** under `<DataDir>/thumbnails/originals/{series,books}/` (keeping safe images under the cap verbatim). Bangumi, imported `.sqlite`, external HTTP, manual custom covers (`<DataDir>/book-covers/`), and remote-mount covers are saved **100% raw with zero transcoding**. Existing pre-`v4.12` flat covers (`thumbnails/series/`, `book-thumbnails/`) continue to serve seamlessly as fallbacks with **zero implicit archive unpacking**.
- **Three-Tier Quality Presets & Generational Switching**: Under **Runtime Parameters & Cache Strategy**, switch anytime between **Compact (`420px / Q78`)**, **HD (`600px / Q82`, default)**, and **UHD (`800px / Q85`)**. Derived thumbnails reside in generational directories (`<DataDir>/thumbnails/derived/e<epoch>/`), enabling zero-reencode passthrough exclusively for `image/jpeg` images `<= targetMaxEdge` and `<= 256 KiB` (never upscaling; `png` / `webp` derive high-quality JPEG for OPDS/Kobo/third-party client compatibility). Changing presets atomically advances `cover_preset_epoch` and `shelf_revision.catalog` in a single transaction to bust client caches immediately and sweeps stale generation folders asynchronously, **never deleting master covers**.
- **Upgrade-Safe Bangumi Tiered Fetching State Machine**:
  - Immediately after upgrading to default `hd` (`600px`) with `cover_preset_epoch == 0`, existing legacy `420px` Bangumi caches continue serving smoothly with **zero upstream fetch storms**;
  - For uncached entries or once `epoch > 0`, `compact` / `hd` fetch official `common` raw bytes, while `uhd` (`800px`) skips legacy `420`/`common` caches and fetches official `large` raw bytes on demand (falling back to `common` if absent), cleaning obsolete `common` masters along with their `.public` sidecars to preserve NSFW public visibility isolation. Downgrading from `800px` back to `600`/`420` reuses the local `large` master with **zero repeat network traffic**.
- **Split Cache Stats & Hard-Isolated Cleanup**:
  - Admin Cache Stats & Cleanup cleanly separate **Derived Thumbnail Cache** (`O(1)` atomic counters with one-shot async reconciliation, zero synchronous disk walk — clears derived thumbnails only without touching masters), **Local Archive Cover Masters** (clears masters + derived, requires confirmation), **Bangumi Cover Cache** (requires confirmation), and **Clear All Caches** (requires confirmation);
  - **100% Physical Isolation**: Every cache cleanup path strictly protects Single-Page Favorites (**`<DataDir>/page-favorites/`**, whose preview thumbnails remain independently at `640px / Q85` unaffected by preset switches) and manual custom covers (**`<DataDir>/book-covers/`**).

## Cache Directory Layout, Eviction & Quotas

| Cache / Storage Category | Location (Relative to `<DataDir>`) | Size Limit & Eviction Policy | Special Behavior & Migration Portability |
| --- | --- | --- | --- |
| Range chunk cache | `<DataDir>/cache/` (tracked by `cache_entries`) | `range_cache_max_bytes` (default `10 GiB`) LRU | Applies a `1.5s` write grace window (`rangeWriteGrace`) so slow cache disk writes never stall active page streaming; Local/SMB libraries bypass Range cache entirely |
| Page & PDF render cache | `<DataDir>/cache/` & `<DataDir>/cache/pdf-pages/` | Shares `page_cache_max_bytes` (default `5 GiB`) accounting & LRU | PDFium complex-page rendering capped at `2200px` long edge; supports per-book and global cleanup; resolved relative to active `DataDir` since `v3.7.0` so eviction works cleanly after migrations |
| Local archive cover masters | `<DataDir>/thumbnails/originals/{series,books}/` | Up to `1600px / Q92` (verbatim if within bounds); tracked in `O(1)` via `series_thumbnails.size` | Managed under **Local Archive Cover Masters** with confirmation; pre-`v4.12` flat directories serve as seamless fallbacks with zero implicit unpacking |
| Generational derived thumbnail cache | `<DataDir>/thumbnails/derived/e<epoch>/` | Derived on demand per `cover_size_preset` (`420 / 600 / 800px`); `O(1)` atomic counters | Preset changes bump `epoch` and clean old generation folders asynchronously; **Derived Thumbnail Cache** cleanup clears only derived outputs without touching masters |
| External cover cache | `<DataDir>/thumbnails/extmeta/` | Validated with URL-versioned caching | Single external cover download limit `10 MiB`, stored raw zero-transcode; lazily derives JPEG thumbnails via `/thumbnail` according to the active `cover_size_preset` |
| Page Favorites & custom covers (protected) | `<DataDir>/page-favorites/` & `<DataDir>/book-covers/` | Permanently retained; hard-isolated from all cache cleanup actions | Page Favorites keep independent originals and `640px / Q85` thumbnails; custom covers store untouched raw bytes and are never deleted by cache cleanup |
| Kobo KePub cache | `<DataDir>/kobo-cache/` | `kobo_cache_max_gib` (default `10 GiB`) LRU | Stores converted comic and PDF KePubs; clearable or pre-warmable from the UI |
| `/kobo-send` upload store | `<DataDir>/kobo-uploads/` (tracked by `kobo_uploads`) | `200 MiB` per book, `5 GiB` per user | New `v3.7.0+` records store POSIX relative paths while remaining compatible with legacy absolute paths for effortless drive/container moves; deleting an upload reclaims quota immediately |
| Offline metadata upload staging | `<DataDir>/extmeta/tmp/` | `10 GiB` single-file Web upload cap | Auto-cleaned at request end; startup sweeps remove any residue after crashes |
| Merged shelf memory cache | Process RAM (`groupedShelfCache`) | `32 MiB` / max `32` entries LRU | Caches representative `seriesID` slices (invalidated via `shelf_revision.catalog`); oversized single entries skip caching safely |

## Related Pages

- [Three-State Low-Bandwidth Mode](/en/manual/account/low-bandwidth)
- [Kobo Sync & Device Presets](/en/clients/kobo)
- [Background Jobs & Queues](/en/manual/admin/jobs)
- [CLI Flags, Environment Variables & Directory Layout](/en/reference/cli-and-env)
- [System Architecture & Performance](/en/reference/architecture)
