---
title: "Background Jobs & Queues"
description: "Monitor and manage MangaAlpha asynchronous queues: library scans, union library merge refreshes, unified scraping jobs (with storage badges and cancellation), Kobo KePub conversion queue, and external incremental ingest logs."
---

# Background Jobs & Queues

<PageMetaBar role="Primary Admin" entry="/admin" since="v2.0.0" />

The **Background Jobs** tab in the Admin Panel monitors and controls all asynchronous server jobs and queues. A **6-category quick jump bar** sits at the top (**Kobo Conversion**, **Scheduled Pipelines**, **Library Scans**, **Metadata Scraping**, **Batch Covers**, **Archive Maintenance**). If records have been written via the Agent external incremental ingest API, a 7th **External Ingest** jump pill and redacted log card appear dynamically. Each category displays live total or active job counts and jumps directly to its section (with zero background polling when idle).

## Job Queues & Storage Source Badges

Since `v3.5.0`, the Background Jobs page shows a storage source badge alongside every library name so admins can see concurrency domains and rate-limit scopes at a glance:

| Badge | Source Backend | Notes |
| --- | --- | --- |
| `115 Cloud` | 115 Open API storage source | Governed by 115 API rate limits |
| `Local / SMB` | Host local disk / CIFS mount / UNC | Native read-only traversal |
| `WebDAV · <Account>` | WebDAV storage source | Governed by that account's token bucket |
| `Union Library` | OverlayFS-style logical union library | Merge refresh jobs additionally show a `Merge Refresh` badge |

<ThemedShot id="admin-jobs" alt="Library scan and background job queues in Admin Panel" caption="The Background Jobs tab provides 6-category quick navigation at the top, followed by Kobo conversion, scheduled pipelines, library scans, metadata scraping, batch covers, and archive maintenance." />

## Library Scans & Union Library Merge Refreshes

All directory scans and union library merge refreshes run sequentially through `scanner.Manager`:

- **Library Scan Jobs**: execute in submission order whether triggered manually, atomically in batches, or via scheduled pipelines. Hidden libraries (`enabled = 0`) cannot be scanned, and hiding a library immediately cancels any queued or running jobs belonging to it.
- **Union Library Merge Refreshes (`trigger_type = 'union_refresh'`)**:
  - Queued automatically after scanning any physical sub-library belonging to a union library;
  - Clearly labeled with a **Merge Refresh** badge and merged series/book counts;
  - When multiple physical sub-libraries of the same union library are queued together, refreshes automatically deduplicate and coalesce to run once after the final sub-library finishes;
  - Can be canceled manually from the job list or automatically resumed after an unexpected server restart.

## Unified Scraping Table & Job Cancellation

Since `v3.6.0`, both Bangumi scrape runs and multi-source fallback scrape runs persist uniformly in `bangumi_scrape_runs` (multi-source jobs prefixed with `ext_`), presenting unified live status, progress counters, and summaries:

- **Mutual-Exclusion Concurrency Guard**: only one multi-source scrape job may run at a time (concurrent API triggers return `409 METADATA_BUSY`); preflight checks immediately reject libraries whose fallback chain has zero ready offline sources (`NO_READY_METADATA_SOURCES`) rather than spawning empty jobs.
- **Cancelable Job Types**: admins can cancel active runs directly from the table, or call `POST /api/agent/v1/jobs/{jobType}/{runID}/cancel` supporting `scan` (library scan), `bangumi` (Bangumi scrape), `metadata` (multi-source scrape), and `cover` (batch cover extraction).
- **Explicit Batch Maintenance & Cover Jobs**: archive index builds, embedded `ComicInfo.xml` extraction, and batch page-1 cover extraction triggered explicitly from the Jobs page or series maintenance panel are protected by `RetryOnBusy` resilient retries so transient SQLite contention never falsely cancels them.

## Kobo KePub Conversion Queue (`v3.7.0+`)

To prevent large Kobo syncs from saturating CPU and disk I/O, `internal/kobo` runs a dedicated KePub conversion queue (management endpoint `/admin/api/kobo/queue` is restricted to the primary admin; regular users receive `403`):

- **Rate-Limited Background Queue (Default `1 QPS`)**: batch jobs queued by clicking **Pre-convert** on Collections or Read Lists, as well as the **sliding-window pre-conversion of the next `10` unread volumes** triggered when books are added or completed (`kobo_auto_preconvert_enabled`, enabled by default since `v4.4.0`), run smoothly at `kobo_convert_qps` (default `1`) and write outputs to `<DataDir>/kobo-cache/` (managed by `kobo_cache_max_gib`, default `10 GiB` LRU; automatic sliding-window pre-conversion stays strictly within `50%` of the cache cap while guaranteeing the first volume, and never triggers on read-only sync or list browsing).
- **Instant Live-Download Preemption**: whenever a Kobo device requests an actual download (`/kobo/{token}/v1/books/.../download`) for a book not yet present in `kobo-cache/`, the server **immediately elevates and preempts the queue** to crop/split comic pages or render PDFs first, minimizing wait time on the device.

## External Incremental Ingest Log (Conditional Display, `v4.2.0+`)

External incremental ingest notifications designed for `rclone`, CloudDrive2 hooks, and download scripts (`POST /api/agent/v1/ingest/notify` and `POST /api/agent/v1/libraries/{libraryID}/ingest`) maintain a local redacted ring buffer of the latest 200 entries:

- **Zero-Noise Conditional Rendering**: stays completely hidden unless the external ingest API has been used, keeping the default 6-section layout uncluttered;
- **Full Status & Restart Recovery**: shows source label, target physical library, operation (`refresh` / `delete`), redacted path summary, add/delete counts, offline micro-scrape flag, and status (`queued` / `running` / `retrying` / `waiting_scan` / `success` / `partial` / `failed` / `canceled`). On shutdown or restart, non-terminal entries converge cleanly to `canceled` to prevent stuck UI polling.

## Related Pages

- [Libraries & Scheduled Pipelines](/en/manual/admin/libraries)
- [Metadata Scraping Center](/en/manual/admin/metadata)
- [Cache & System Settings Dictionary](/en/manual/admin/settings)
- [Kobo Sync & Device Presets](/en/clients/kobo)
- [AI Agent API Reference](/en/reference/agent-api)
