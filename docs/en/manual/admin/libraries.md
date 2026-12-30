---
title: "Libraries & Scheduled Pipelines"
description: "Create, edit, and hide MangaAlpha libraries, configure One-shot rules and in-place regrouping, run one-click Scan and multi-source fallback chains, overlay physical libraries into OverlayFS-style Union Libraries, and schedule automated pipelines."
---

# Libraries & Scheduled Pipelines

<PageMetaBar role="Primary Admin" entry="/admin" since="v2.0.0" />

In **Admin Panel → Libraries**, the primary admin mounts configured 115 Cloud, Local / SMB, WebDAV, or Google Drive directories (all four physical sources optionally supporting transparent `Rclone Crypt` read-only decryption and freely stackable into layered Union Libraries) as well as standalone same-family `MangaAlpha` (`remote_ma`) and `Suwayomi` (`suwayomi`) remote read-only virtual mount sources, and centrally manages **multi-source scraping fallback chains**, one-click **Scan** (scan + pure offline incremental scrape + optional per-source cover extraction), and **scheduled automation pipelines**. Each physical library card also displays a **read-only reverse access summary badge** listing users allowed to browse or remotely mount it (clicking jumps to **Users** for management).

<ThemedShot id="admin-libraries" alt="Physical and Union Libraries list in Admin Panel" caption="The Libraries tab offers multi-select batch Scan and Individual Actions menus, per-library metadata fallback chain badges, per-library Scan / Actions / Fallback Chain controls, and expandable union sub-library trees." />

## Creating, Editing & Hiding Libraries

- **Modal Creation, `Rclone Crypt`, Remote Mounts & Local-First Cover Policy (enhanced in `v4.9.0` / `v4.10.0`)**: create or edit libraries (including union libraries) with display name, storage provider (`115` / `local` / `webdav` / `gdrive` / `remote_ma` / `suwayomi` / `union`), one-shot rules, and an independent **Cover Policy (`coverPolicy`: Follow Global Default / Metadata First / Local Cover First)**. All four physical sources expose a collapsed **Rclone Crypt Transparent Decryption** section at the bottom of the modal (automatically hidden and rejected on virtual mount sources, alongside real-time file watch and one-shot regrouping). `remote_ma` mirrors curated upstream metadata and is skipped by default in downstream batch scrapes, while `suwayomi` supports attaching local scraping fallback chains on demand. Under Local Cover First, cached page-1 archive covers take precedence while unextracted titles seamlessly fall back to external metadata covers without implicit unpacking. Union libraries evaluate their own cover policy independently without penetrating sub-library overrides. Changing cover policies automatically increments the catalog cover revision salt to bust 24-hour browser caches immediately across all clients. Batch cover extraction targeting cloud drives or mixed union libraries containing cloud layers triggers a confirmation dialog (and automatically skips virtual mount libraries so no remote pages are fetched in bulk).
- **One-Click Hide Library (`enabled = 0`)**: hiding a library **preserves all series, books, metadata, reading progress, and cover caches** in SQLite while completely isolating the library from the storefront bookshelf, Komga REST API, OPDS feeds, and reader permalinks (consistently returning `404`), and immediately canceling any queued or active scans and scrapes for that library.
- **Safe Deletion**: deleting a library removes only its database records and indexes inside MangaAlpha—it **never touches or deletes original files** on your NAS, local disk, or cloud drive.

<ThemedShot id="admin-library-create" alt="Create Library modal with storage provider options" caption="The Add Library modal lets you select the storage backend (115 Cloud / Local Directory / WebDAV / Union Library), enter a display name, and configure one-shot rules." />

## One-Shot Rules & In-Place Regrouping

For standalone single-volume works and short comics, libraries support flexible one-shot detection and unified viewing:

- **Detection Modes**:
  - Detect individual comic archive files placed directly in the library root as one-shots;
  - Designate a specific subfolder name (such as `_oneshots`) exclusively for one-shot files;
  - Enable library-wide one-shot mode (`oneShot`) so every standalone archive in the library is treated as a one-shot.
- **Unified Detail & Editing (`v3.6.0+`)**: single-volume one-shots display a persistent **One-shot** badge on bookshelf cards and render a combined series + volume detail page directly at `/series/{id}` (retaining original series IDs, book IDs, and user permissions). Admins can edit both series and volume metadata in one modal and commit atomically in a single transaction.
- **In-Place Regrouping (`v3.5.0+`)**: changing one-shot rules or renaming the `_oneshots` subfolder on an existing physical or union library triggers **in-place regrouping** that losslessly migrates reading progress, metadata bindings, and NSFW flags—no need to delete and rebuild the library.

<ThemedShot id="web-library-main" alt="Physical sub-library edit modal showing one-shot configuration" caption="Opening a physical sub-library's edit modal displays its one-shot settings; once attached to a union library, the one-shot folder name is managed uniformly by the parent union library." />

## One-Click Scan, Individual Actions & Multi-Source Fallback Chains (Revamped in `v4.5.0`)

- **All-in-One Scan Workflow (added in `v4.5.0`)**:
  - Both the top multi-select batch bar and every top-level library card (physical or union) feature a prominent **Scan** button executing three stages serially: **Scan Library (for union libraries, scans chosen physical sub-libraries and refreshes the merged view) → Pure Offline Incremental Scrape → Optional Page-1 Cover Extraction for Unmatched Missing-Cover Series**.
  - On first click, the confirmation modal dynamically adapts to the library's storage backends, presenting **Extract Missing Covers for Local Libraries** (unlimited on Local/SMB with zero cloud risk) and **Extract Missing Covers for Cloud Libraries** (default cap of `5` series per run to guard against cloud rate limits, customizable or unlimited). On hybrid union libraries (e.g., `#1 Local/SMB → #2 115/WebDAV`), enabling only local cover extraction strictly reads local physical replicas—never silently falling back to unpack cloud files even if a local archive fails.
  - Check **Remember Choice** at the bottom of the dialog so future single-library and batch scans launch in one click without re-prompting (editable or resettable anytime in each library's **Edit / Edit Layers** modal). On first run for a union library, sub-library selection defaults to its scheduled pipeline selection (or local/SMB sub-libraries if none exists), while manual scan preferences and scheduled pipeline settings stay stored independently.
  - **Dual Entry Points for Local Real-Time File Watch (added in `v4.5.1`)**: when clicking **Scan** for the first time on a local library (or union library with local layers) backed by a kernel-watchable true local disk or local pool, the dialog also shows a **Enable Real-Time File Watch** checkbox; you can also toggle it anytime inside a local library's Create / Edit modal (unsupported mounts such as SMB or macOS are honestly disabled with a clear reason). See [Real-Time File Watch & CloudDrive2 Guide](/en/guide/realtime-watch) for cross-machine SMB and CloudDrive2 subscriptions.
- **Overflow-Safe Individual Actions Menu & Fallback Chains**:
  - Standalone scanning plus **Incremental Match (Recommended)**, **Retry Unmatched**, **Force Re-Match**, and **Allow Slow Online Completion** live cleanly inside the **Individual Actions ▾** popover menu (symmetrical across the batch toolbar and individual library cards).
  - **Single-Library & Batch "Re-extract library covers (discard old cache)" (`v4.12.0`)**: The per-library **Extract first volume as series cover…** dialog adds a **`Re-extract library covers (discard old cache)`** checkbox (`force: true`), which automatically locks full-library force re-extraction of high-resolution page-1 masters (up to `1600px / Q92`, clearing/disabling the "Unmatched only" filter while strictly protecting manual custom covers in `book-covers/` and existing metadata bindings; volumes 2..N continue using **Extract archive volume covers**). The top multi-select bar under **Batch Actions → Individual Actions ▾** also adds **"Batch extract first-volume covers (N)…"** (reusing batch cover jobs per library with cloud-storage confirmation for cloud or cloud-backed union libraries).
  - Every top-level library card shows its active metadata fallback chain badge (e.g., `Chain: Default (Built-in Bangumi)` or `#1 … → #2 …`). Click **Fallback Chain** to pick offline sources and order their `#1 → #2 → ...` priority.
  - Whenever a library's fallback chain or an offline source updates, cards and page banners display `Fallback chain changed · Full re-match recommended`, letting admins apply the new priority order via **Individual Actions ▾ → Force Re-Match** (manual bindings, AI Agent bindings, and locked fields are always preserved).
- **Supported vs. Unsupported Archive Formats**:
  - **Scanned & Streamed On Demand**: standard ZIP, standard RAR4/RAR5, non-solid encrypted ZIP (ZipCrypto / WinZip AES-128/192/256) and RAR4/RAR5 (`-p` / `-hp`), DRM-free `.epub` / `.kepub.epub` (image-based manga streamed page by page; reflowable text EPUBs auto-tagged `EPUB · Text` with cover extraction, original download, and passthrough Kobo sync, plus admin override to **Extract as Image Pages**), and PDF (`.pdf`, including permission-encrypted PDFs with empty user passwords).
  - **Not Supported**: solid RAR, multi-part RAR, 7z, DRM-protected EPUB, PDFs with non-empty open passwords, and `.mobi` / `.azw3`.
- **Scan Speed, Instant Search & Desktop Quick Menu (upgraded in `v4.7.1`)**: scans strictly obey zero implicit unpacking, guard against empty-mount wipes, and suppress cache-warming churn during heavy writes. Since `v4.7.1`, scans, partial refreshes, regrouping, union updates, and batch scrapes drain the FTS5 index queue before completing so newly added books are searchable immediately; on desktop, primary admins can right-click any library pill in the bookshelf to run the full pipeline, scan/rebuild, scrape, sync covers, edit, or hide in place without leaving the page.

## Union Libraries (OverlayFS-Style Layered Stacking)

Union libraries (`provider_type = union`) stack multiple **physical libraries** (`local` / `115` / `webdav` / `gdrive`, encrypted or unencrypted) from highest to lowest priority into a single logical library—for example layering **Local/SMB Fast Storage → WebDAV / Google Drive → 115 Cloud Archive** to combine high-speed local reads, deep coverage, and transparent read failover (remote virtual mount libraries `remote_ma` and `suwayomi` are second-class read-only citizens and cannot join Union Libraries).

<ThemedDiagram
  id="admin-union-overlay"
  light="/diagrams/union-overlay-light.svg"
  dark="/diagrams/union-overlay-dark.svg"
  :width="1140"
  :height="540"
  alt="Union Library OverlayFS-style layered stacking and failover diagram"
  caption="Union libraries overlay physical sub-libraries by priority into a single logical view: physical sub-libraries are automatically hidden from the storefront, and sub-library scans automatically queue a merged union refresh."
/>

<ThemedShot id="web-library-archive" alt="Expanded physical sub-library layer inside a Union Library" caption="Expanding a Union Library in Libraries reveals its physical sub-libraries for individual scans, scheduled pipelines, or editing." />

- **① Archive Sub-Library Card**: acts as layer #2 holding additional volumes (e.g., 1 series / 2 books), automatically hidden from direct storefront and Komga exposure while triggering a parent union refresh upon scan completion.

### Core Merge Rules

1. **Normalized Relative Path Alignment**: series directories and book filenames across physical layers align after path normalization into one unified series card.
2. **Volume-Level Complementation & Priority Override**: volumes missing from layer #1 are filled seamlessly from layers #2 and #3; when the exact same relative path exists in multiple layers, the higher-priority (lower index) replica takes precedence.
3. **Transparent Read Failover**: if reading a volume from the top layer fails due to network outage, offline disk, or expired token, the server transparently falls back down the stack to the next available replica without interrupting the reader.
4. **Bidirectional Progress Write-Back & Lossless Dissolution**: reading progress recorded in a union library writes back to the underlying physical replica; dissolving a union library or removing a layer leaves all reading progress intact in each physical library.
5. **Sub-Library Isolation & Conservative NSFW Inheritance**: physical sub-libraries attached to a union library are hidden from regular storefronts by default; if any physical layer marks a series as NSFW, the merged union series conservatively inherits `is_nsfw = 1`.
6. **Automatic Coalesced Refresh & Short-Transaction Chunking**:
   - Creating a union library, editing its layer order, or completing any member sub-library scan automatically queues a union merge refresh (`trigger_type = 'union_refresh'` in `scanner.Manager`); you can also trigger a manual rebuild via **Scan** or **Individual Actions ▾ → Batch Scan**.
   - When multiple sub-libraries of the same union library are queued together, union refreshes deduplicate and coalesce automatically so the merge runs once after the final sub-library completes.
   - Large union refreshes exceeding `1000` catalog deltas automatically split into short chunked transactions to release SQLite lock pressure and prevent blocking active page reads or progress writes.

<ThemedShot id="web-library-union" alt="Merged series view inside a Union Library storefront" caption="Union Library storefront (/libraries/{id}): merges volumes of the same series across multiple physical sub-libraries into a single unified entry while preserving one-shot badges and advanced filters." />

## Scheduled Automation Pipelines

`internal/pipeline` schedules **daily** or **weekly** automation pipelines based on the **server's local time zone** (set `TZ=Asia/Shanghai` or your local time zone in Docker), executing 4 stages serially:

1. **Library Scan**: scans selected libraries; for union libraries, you can cherry-pick specific physical sub-libraries for each schedule.
2. **Union Library Merge Refresh**: coalesces into the serial scanner queue to rebuild merged views.
3. **Multi-Source Incremental Metadata Scrape**: runs pure offline incremental scraping following each top-level library's fallback chain (touching only newly added or unmatched items; never overwriting manual/Agent bindings or locked fields).
4. **Auto-Fill Missing First-Volume Covers**: extracts cached page-1 covers for unmatched series lacking external covers (strictly respecting zero implicit unpacking and external cover protections).

## Related Pages

- [Real-Time File Watch & CloudDrive2 Guide](/en/guide/realtime-watch)
- [Storage Sources Management](/en/manual/admin/sources)
- [Metadata Scraping Center](/en/manual/admin/metadata)
- [Background Jobs & Queues](/en/manual/admin/jobs)
- [Series Details, One-Shots & Encrypted Archives](/en/manual/bookshelf/series-and-books)
- [System Architecture & Performance](/en/reference/architecture)
