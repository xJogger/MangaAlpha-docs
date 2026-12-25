---
title: System Architecture & Performance
description: MangaAlpha 100% pure Go (CGO_ENABLED=0) architecture, core SQLite tables and WAL concurrency guards, two-tier PDF pipeline, cold-open acceleration, sqlite_stat1-free index guardrails, groupedShelfCache, and pre-compressed static assets.
---

# System Architecture & Performance

<PageMetaBar role="Developers & Architects" entry="Internal Architecture" since="v3.0.0" />

The MangaAlpha server and desktop binaries are built on a **100% pure Go (`CGO_ENABLED=0`)** self-contained architecture with zero system shared-library dependencies at runtime. Supported clients span the browser SPA, `/reader/*`, official Android Standard & E-Ink clients, Kobo, third-party Komga clients, KOReader (plugin & OPDS), and AI Agents.

## 1. Overall Data & Request Flow

<ThemedDiagram
  id="system-layers"
  light="/diagrams/system-layers-light.svg"
  dark="/diagrams/system-layers-dark.svg"
  :width="1140"
  :height="696"
  alt="MangaAlpha four-layer pure Go system architecture overview"
  caption="End-to-end architecture from the multi-protocol client ecosystem (L1), auth/low-bandwidth/hot-cache gateway (L2), pure Go streaming archive & offline sidecar engine (L3), down to read-only multi-source storage and SQLite WAL persistence (L4)."
/>

### Core Invariant: Zero Implicit Archive Unpacking & On-Demand Streaming

**Library scans inspect only directory listings and filenames, and initial metadata and covers come strictly from offline databases and existing caches. The server must never implicitly open or read internal bytes of any comic archive (including local disk and SMB mounts) during startup, scanning, offline metadata scraping, bookshelf/detail browsing, or Kobo sync manifest calculation.** Archive internals (page tables, `ComicInfo.xml`, embedded first-page covers, KePub conversions, etc.) are read and cached on demand only when a reader actively opens a book, an admin explicitly launches a maintenance job, a user initiates Kobo conversion, or an optional scheduled task is explicitly enabled.

## 2. Pure Go (`CGO_ENABLED=0`) Technology Stack

| Component | Upstream Project / Choice | Purpose |
| --- | --- | --- |
| SQLite Engine | `modernc.org/sqlite` (`v1.42.2`) | Pure Go CGO-free SQLite runtime with FTS5 support |
| Zstandard Decompression | `klauspost/compress/zstd` | Pure Go streaming decompression for external offline SQLite packages |
| RAR Decoding | `nwaples/rardecode` | Pure Go RAR4 / RAR5 (including `-p` / `-hp` encrypted archives) page-by-page streaming |
| HTTP Router | `go-chi/chi` | Routing for REST, Komga API, OPDS, Kobo, and Admin APIs |
| Complex PDF Rendering | `go-pdfium` + `wazero` + PDFium | Pure Go WebAssembly-sandboxed rendering of rich-layout, vector, and permission-encrypted PDFs |
| CJK Folding Dictionary | OpenCC open-source dictionary (4,543 groups) | Unified Traditional/Simplified Chinese and Japanese variant normalization for search |

## 3. Core SQLite Tables & WAL Concurrency Hardening

### Site-Wide 13-Character Short IDs & Upgrade Maintenance Gate (`v4.7.1`)

- **Site-Wide 13-Char Uppercase TSID Short IDs**: Core entities (series, books, libraries, etc.) use Komga-style 13-character uppercase TSID short IDs (keeping web reader URLs to a compact 47-character canonical path `/reader/series/<shortID>/book/<shortID>`, automatically `307`-redirecting legacy long-ID bookmarks, and preserving legacy sync aliases on already-bound Kobo hardware for zero re-downloads).
- **Major-Upgrade Maintenance Progress Page**: When a major upgrade requires one-time schema or ID migration on first boot, `/api/maintenance/status` drives a visual progress page and automatically forwards to the bookshelf upon completion. Routine restarts boot instantaneously with no maintenance screen, and live offline metadata updates continue hot-swapping in the background.

### Core Table Families

- **Authentication & User Isolation**: `auth_admin`, `users` (including `low_bandwidth_mode`), `user_devices` (per-account E-Ink device registry).
- **Libraries & Union Libraries**: `libraries`, `union_layers`, `union_series_sources`, `union_book_sources`, `series`, `books`, `series_metadata`, `book_metadata`, `series_books_metadata`, `series_book_tags`.
- **Indexes, Caches & Sync State**: `zip_indexes` (versioned archive page tables & PDF indexes), `cache_entries`, `book_read_progress_tombstones` (90-day tombstones), `book_progress_write_order` (monotonic single-tab write-order guard preventing progress regression), `shelf_revision` (tracks `catalog` and `progress` revisions plus `bulk_mode`).
- **Multi-Source Metadata & Covers**: `metadata_repos`, `metadata_sources`, `library_metadata_sources`, `series_source_bindings`, `bangumi_scrape_runs` (`ext_` prefix for multi-source runs), `bgm_terms`, `book_cover_candidates`.
- **Kobo Sync & Push**: `kobo_devices`, `kobo_device_entitlements`, `kobo_uploads`, `kobo_comic_page_maps`.

### WAL Concurrency Resilience & Anti-Lock Strategy

- **WAL + `_txlock=immediate` & Pinned-Connection `WithTx`**: The primary database runs in WAL mode with `_txlock=immediate` in its DSN. All write transactions execute on a pinned `*sql.Conn` via `WithTx` / `beginTx`; if `tx.Commit()` fails, an explicit `ROLLBACK` runs on the same connection (discarding the connection if rollback fails), guaranteeing concurrent writers queue cleanly via `busy_timeout` without leaking dirty connections.
- **30-Second Busy Timeout, Read/Write Decoupling & `RetryOnBusy`**: Default `busy_timeout` is **`30000ms` (30s)**. Scan writes/finalization, reading-progress commits, batch cover jobs, and FTS5 backfill loops wrap full transactions in bounded-backoff `RetryOnBusy`. Comic page reads and Range fetches run under `WithOptionalCacheWrites`, while `cache.GetFresh`'s `last_access_at` updates coalesce asynchronously in memory so background writes never stall foreground page turns.
- **`SQLITE_BUSY_SNAPSHOT (517)` Fix**: Upgrading `modernc.org/sqlite` to `v1.42.2` resolved leaked unclosed `SELECT` statements on client-canceled (`499`) requests that previously left stale WAL read snapshots pinned in the connection pool.
- **Chunked Lock Yielding for Large Union Refreshes (>1,000 Items)**: Large union library delta refreshes exceeding `1,000` catalog changes split automatically into short chunked transactions so foreground reading progress writes are never blocked by long write locks.

## 4. Pure Go Two-Tier PDF Pipeline

1. **Lazy Tail Cross-Reference Indexing**: Scans record only the `.pdf` extension. On explicit read or maintenance, the engine locates the cross-reference table from the tail of the file and persists results in the versioned `zip_indexes` cache. When an interleaved `/Pages` tree spans multiple `256 KiB` chunks, only the tail `/Count` and page 1 are probed upfront; subsequent pages resolve lazily by subtree on page turn or jump.
2. **Tier 1 (Direct Single-Image Fast Path)**: Single-image scanned PDF pages extract raw JPEG streams directly (zero re-encoding when no rotation is needed), or decode `FlateDecode` (supporting `1/2/4/8`-bit `Indexed`, `DeviceGray`, PNG Predictors `10..15`, and `8`-bit `DeviceRGB`) and `CCITTFaxDecode` directly into lossless PNG; blank pages render cleanly at their original aspect ratio.
3. **Tier 2 (PDFium WebAssembly Instance Pool)**: Mixed text/image layouts, vector overlays, whitespace-framed pages, and permission-encrypted PDFs (empty user password) render page-by-page via a lazily initialized `go-pdfium` + `wazero` pool over `io.ReaderAt` callbacks with a **`2200px`** long-edge cap, cached to `<DataDir>/cache/pdf-pages/` (sharing `page_cache_max_bytes` accounting and eviction with archive pages). `RenderPDFPages` reuses batch cross-page rendering for explicit Kobo conversion; PDFs requiring a non-empty open password return `PDF_PASSWORD_NOT_SUPPORTED`.

## 5. Public-Network Cold Book Opening & Cold-Cover Budget Control

- **Lazy ZIP `DataOffset` Resolution & `singleflight`**: ZIP indexing parses only Central Directory metadata (`ArchiveIndex`), deferring local file header `DataOffset` lookup until a page is actually read and caching recent directory entries. Concurrent `ListPages` calls for the same version/logical library/password context coalesce via `singleflight`.
- **Range Disk-Write Grace (`rangeWriteGrace`)**: Range cache disk persistence applies a **`1.5s`** write grace timeout so slow storage never stalls an active foreground read stream.
- **Parallel Preload, Outbound Connection Pooling & Cold-Cover `bgmSlotPool` Budgeting**: The web reader preloads startup resources in parallel with `ImageSingleflight` deduplication. 115, WebDAV, Bangumi, and external cover clients reuse pooled `http.Transport` instances (`MaxIdleConnsPerHost >= 16`) with Happy Eyeballs enabled. Web `?defer=1` cover requests wait at most **`1.5s`** in the foreground (failing fast in ~**`60ms`** when the 10-slot `bgmSlotPool` is saturated, prioritizing active viewports LIFO), while non-`defer=1` clients keep a **`4s`** foreground budget and all misses finish asynchronously under a **`20s`** background budget into `<DataDir>/thumbnails/bangumi/`:
  - When a web SPA `?defer=1` request times out in the foreground, it returns `503` (`Retry-After: 2`, `X-FK115-Cover-Status: warming`), and the frontend retries the exact URL through a bounded 4-concurrency `fetch` queue (without appending cache-busting `_r=` params, canceling stale retries on navigation/pagination).
  - Non-`defer=1` third-party clients bypass the `60ms` fast-fail, returning a placeholder only on `4s` timeout (and aborting immediately if the client cancels, never returning a `200` placeholder).
  - Native Kobo cover sync bypasses foreground budgets, and `sync` / `HEAD /download` strictly never trigger implicit unpacking or background conversion. Offline-verified non-NSFW Bangumi entries skip redundant live JSON prechecks, and public cover hits never write back to the primary DB.

## 6. Large-Library Query Optimization, LRU Caches & Startup Warmup (`v3.7.0`)

### `sqlite_stat1`-Free Index Guardrails

On fresh or newly upgraded large databases lacking `ANALYZE` statistics (`sqlite_stat1`), query plans are enforced with explicit guardrails verified by `EXPLAIN QUERY PLAN` regression tests:

- Single-series `BooksPage` and `SeriesDetailSummary` force `idx_books_series_eff_number`, using `+b.library_id` and `NOT EXISTS (... +is_nsfw=1)` to avoid low-selectivity index traps.
- `bookshelfVersions` forces `idx_series_metadata_bgm_id` + `CROSS JOIN series` + `+gm.is_nsfw=0`, driving `lastRead` lookups via `json_each`.
- `BooksWithExternalCover` probes `book_cover_candidates` directly by its primary key `book_id`.
- **Contentless FTS5 Index & Instant Post-Scan Search (`v4.7.1`)**: Combined with the 4,543-group OpenCC table, supports Traditional/Simplified/Japanese Kana & variant folding and a recursive-descent parser (`(<q>) OR tag:(<q>)`, `AND`/`OR`/`NOT`, `sort=relevance`). Since `v4.7.1`, scans, partial refreshes, one-shot regrouping, union merges, and batch scrapes drain the full-text index queue before completion so new titles are immediately searchable. Across all sources (115, Local, SMB, WebDAV, Union), series, latest books, and readlists use unified two-tier sorting (**ingest/update batch first, file timestamp tie-breaker within the same batch**) to eliminate buried old files and `1970`/`0001`/future corrupted timestamps.

### `groupedShelfCache`, `WarmShelf` & Single-Scan CTEs

- **`groupedShelfCache` (`32 MiB` / max `32` entries LRU)**: Caches grouped representative `seriesID` slices keyed by `VisibilityCacheKey` + `libraryID` + normalized sort key (`groupedShelfSort`, skipping oversized single entries), covering ascending/descending orders across the 5 common sorts (`lastModifiedDate`, `createdDate`, `bgmRank`, `bgmScore`, `metadata.titleSort`) and all page sizes/offsets. Invalidation tracks `shelf_revision.catalog` with double revision verification before and after `SeriesByIDs` hydration.
- **Per-Library Count Cache & Single-Scan CTE**: Unfiltered ungrouped per-library views use `cachedLibrarySeriesCount` (re-checking top-level visibility inside SQL). Filtered or cache-miss grouped queries execute a single-scan `WITH grouped AS MATERIALIZED` + `_page AS MATERIALIZED` + `_total` CTE inside `querySeriesPage` for both pagination and exact totals.
- **`WarmShelf` Debounced Background Warmup**: Polls `shelf_revision` every `1s`, skips bulk-write phases (`!rev.bulk`), and fires once the revision stays quiet for `1s` — warming in-progress `BooksPage`, common global sorts (grouped and ungrouped), the first `16` enabled top-level libraries (populating both `groupedShelfCache` and `cachedLibrarySeriesCount`), global totals, and filter facets.

## 7. Static Asset Pre-Compression & Cache-Control Matrix

| Asset Category | Cache & Transfer Headers | Notes |
| --- | --- | --- |
| Content-hashed embedded static assets<br>(`/ui/app.js?v=<hash>`, `/ui/app.css?v=<hash>`, `/ui/mangaalpha-icon*.png?v=<hash>`, `/ui/codename-subset.woff2?v=<hash>`, `/reader/assets/*`, etc.) | `Cache-Control: public, max-age=31536000, immutable` + `ETag` / `HEAD` / `304` | Pre-compressed in memory at startup with **Level-9 `gzip`** (`app.js + app.css` wire size ~`177 KiB`), zero runtime compression CPU |
| Protected real covers (verified `?u=<userId>&v=<coverVer>` and NSFW display off) | `Cache-Control: private, max-age=86400, must-revalidate` + `ETag` | Zero redundant downloads across bookshelf/detail navigation and official Android OkHttp 4.12 for 24h; sign-in/sign-out emits `Clear-Site-Data: "cache"` for instant isolation |
| Unscoped covers or real covers with NSFW display enabled | `Cache-Control: private, no-cache` + `ETag` | Zero-byte `304` hits while invalidating immediately if permissions are revoked |
| Verified `?u=<userId>` non-`/raw` content pages | `Cache-Control: private, max-age=3600` + `ETag` (tracks low-bandwidth state) | Flipping back reuses browser/client cache for the same user; mismatched `u` downgrades automatically to `no-store` |
| Unscoped content pages, `/raw` originals, fallback placeholders, `/kobo/{token}/...` | `Cache-Control: private, no-store` | Prevents unauthorized leakage via shared caches or browser disk storage |

## Related Pages

- [CLI Flags, Environment Variables & Directory Layout](/en/reference/cli-and-env)
- [Security Model, SSRF & Migration Safety](/en/reference/security)
- [Cache & System Settings Reference](/en/manual/admin/settings)
- [Official Android Client](/en/clients/android)
- [Kobo Sync & `/kobo-send` Guide](/en/clients/kobo)
