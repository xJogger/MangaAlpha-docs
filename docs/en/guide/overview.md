---
title: "Overview & Design Principles"
description: "Learn about MangaAlpha v3.7.0's positioning, overall data-flow architecture, the Zero Implicit Unpacking invariant, supported archive formats, and current scope limitations."
---

# Overview & Design Principles

<PageMetaBar role="All Users / Admins" entry="http://127.0.0.1:25600/" since="v3.7.0" />

**MangaAlpha** (formerly `fake-komga-115`) is a **100% pure Go (`CGO_ENABLED=0`), single-binary, self-contained** Komga-compatible manga library and reading server, paired with an official Android client that supports both **remote server connections and standalone on-device operation**.

The server unifies **115 Cloud Drive**, **local / SMB-mounted server directories**, and **WebDAV (CloudDrive2 / OpenList / NAS)** into a single library model, supporting layered OverlayFS-style union libraries and a wide range of reading clients:

<ThemedDiagram
  id="arch-overview"
  light="/diagrams/arch-overview-light.svg"
  dark="/diagrams/arch-overview-dark.svg"
  :width="1140"
  :height="560"
  alt="MangaAlpha multi-source read-only storage and cross-platform reading data-flow architecture"
  caption="Read-only mounts for local/SMB, 115 Cloud Drive, and WebDAV served by a pure Go single-binary core with on-demand streaming extraction for every client platform (click to zoom)."
/>

<ThemedShot
  id="web-reader"
  alt="Built-in web reader displaying a manga page in dark mode"
  caption="Built-in web reader (/reader): pure-black eye-friendly canvas and right-to-left two-page spread mode on desktop by default, streaming pages on demand and syncing progress only when opened."
/>

## Core Design Principles

### 1. Zero Implicit Unpacking & On-Demand Streaming Reads (Core Invariant)

Designed for massive remote cloud-drive and NAS libraries with tens or hundreds of thousands of volumes, MangaAlpha strictly enforces a **Zero Implicit Unpacking** rule from the storage layer up to the UI:

- **Stages where archive reads are forbidden**: During service startup, directory scanning, offline metadata scraping, bookshelf browsing, series/one-shot detail rendering, and Kobo sync manifest calculation, MangaAlpha only reads directory trees, file metadata, and already-stored SQLite metadata. It **never implicitly opens or reads bytes inside any manga archive** (local disks and SMB mounts follow this same rule).
- **Stages where on-demand archive reads are allowed**: The system only reads the minimal required bytes via HTTP `Range` (or local random-access reads) when one of the following explicit actions occurs:
  1. A reader actually opens a volume to read pages (which builds the page index on demand and extracts individual pages plus embedded metadata such as `ComicInfo.xml`);
  2. An administrator explicitly triggers an archive maintenance job or batch first-volume cover extraction job in the admin panel;
  3. A user explicitly clicks **Pre-convert** in a collection/readlist, or a Kobo device initiates an actual download request for a book that triggers KePub conversion.

Thanks to this boundary, initial library scans, full-library offline scraping, and everyday bookshelf browsing across tens of thousands of cloud-drive or WebDAV volumes generate zero unnecessary cloud download traffic and avoid triggering cloud rate limits or SMB metadata storms.

### 2. Multi-Source Storage & Native Random-Access Streaming Decoding

- **Pure Go archive engine**: Built-in readers for ZIP (including non-solid ZipCrypto and WinZip AES-128/192/256), RAR4/RAR5 (including `-p` and `-hp` encrypted archives), and PDF (direct single-image extraction plus PDFium WebAssembly rendering for complex pages). Everything runs with random-access streaming so full archives never need to be downloaded to local temporary files.
- **Source-aware transport paths**: 115 and WebDAV share a remote streaming layer with `Range` block disk caching and rate-limit protection; local and SMB mounts read directly via `*os.File` (`io.ReaderAt`) and bypass the `Range` disk cache to avoid redundant copies.
- **Cold-open & large-library optimizations**: ZIP indexing defers parsing local file header `DataOffset` values; concurrent `ListPages` calls are deduplicated via `singleflight`; grouped web browsing across large libraries is backed by `groupedShelfCache` (32 MiB LRU) and background `WarmShelf` prewarming.

### 3. Offline-First Multi-Source Metadata Hub

- **Zero upstream API spamming by default**: Large-scale scraping prioritizes local SQLite databases (the built-in Bangumi Chinese-synopsis-enhanced offline mirror and read-only Sidecar FTS5 + SHA-1 indexes) plus sanitized community mapping packs. Low-rate, circuit-broken online enrichment only runs when explicitly authorized by the administrator.
- **Manual & Agent curation takes precedence**: Manual bindings, `match_origin = 'agent'` records, and per-field `*Lock` flags are strictly protected against subsequent automatic scraping and incremental offline syncs.

### 4. Multi-User Strong Authentication & Read-Only Source Guarantee

- Implements a **1 Primary Admin + N Standard Users** model (`UserScope` data isolation and fail-closed library allowlists), with NSFW content double-gated by per-account permission and personal visibility toggles.
- MangaAlpha strictly maintains **read-only access** to original manga files across every storage source. All indexes, metadata, cover caches, Kobo conversion artifacts, password vaults, and reading progress are stored independently inside MangaAlpha's own data directory.

---

## Archive & E-Book Format Support Matrix

| Format Category | Main Library Scan & Online Reading | Kobo Wireless Sync / Push | Notes |
| --- | --- | --- | --- |
| **ZIP / CBZ** (standard & non-solid encrypted) | Supported | Auto-converted to KePub | Encryption supports ZipCrypto and WinZip AES-128/192/256 |
| **RAR4 / RAR5 / CBR** (non-solid & encrypted) | Supported | Auto-converted to KePub | Supports `-p` and `-hp` encryption; solid and multi-volume RAR are not supported |
| **PDF** (standard & empty-user-password encrypted) | Supported | Batch-rendered to KePub | Direct single-image extraction + PDFium WebAssembly dual-layer rendering (max long edge `2200px`) |
| **EPUB / `.kepub.epub`** (DRM-free comic & text) | Supported (comic EPUB streams by page; text EPUB is auto-tagged with original file download) | Streamed as-is from libraries by default; also supports `/kobo-send` upload & push | First open uses low-Range coalesced reads to parse OPF/`spine` and allows obfuscated embedded fonts; text EPUB auto-caches covers and is skipped during cross-volume continuous reading |

---

## Current Limitations (Not Yet Supported)

Before planning your library and workflow, note that the following features are explicitly unsupported in the current release:

- **Archive format limits**: Solid RAR, multi-volume (split) RAR, DRM-protected EPUB (Adobe ADEPT / Readium LCP / FairPlay), and `7z`, `.mobi`, or `.azw3` files are unsupported. PDFs protected with a non-empty open password immediately return `PDF_PASSWORD_NOT_SUPPORTED`.
- **Online reflowable text e-book rendering**: Reflowable text `.epub` files placed in the main library are automatically labeled `EPUB · Text` and support cover extraction, original file download, and as-is Kobo sync, but the built-in manga reader does not perform reflowable text typesetting.
- **Write operations on source files**: MangaAlpha does not upload, delete, move, or rename original manga files on remote cloud drives, WebDAV servers, or local disks.
- **Public self-registration**: Open self-signup is not supported. All standard user accounts must be created and granted library permissions by the primary administrator in the admin panel.
- **Full-archive download fallback without Range support**: If an upstream 115 `downurl` or WebDAV server does not support HTTP `Range` requests, MangaAlpha will never silently download the entire archive; instead it explicitly returns `501 RANGE_NOT_SUPPORTED`.

---

## Next Steps

- Ready to deploy the server: read [Installation & First Launch](/en/guide/installation)
- Planning cloud drives, NAS mounts, and union libraries: read [Storage Sources & Union Libraries](/en/guide/storage-and-libraries)
- Picking the right client for each device: read [Client Selection Guide](/en/guide/clients-choice)
- Exploring internal modules and performance design: read [System Architecture](/en/reference/architecture)
