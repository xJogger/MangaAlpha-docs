---
title: Release Milestones & Archive
description: Historical milestones across MangaAlpha v3.0 through v4.8.0, highlighting major architectural leaps with links to full per-release Chinese changelogs.
---

# Release Milestones & Archive (`v3.0` — `v4.8.0`)

<PageMetaBar role="All Users" entry="Release Archive" since="v3.0.0" />

This archive summarizes the major milestones from `v3.0` through `v4.8.0`. For the latest stable release in English, see the [v4.12.0 Changelog](/en/changelog/v4.12.0) (as well as [v4.11.0](/en/changelog/v4.11.0), [v4.10.0](/en/changelog/v4.10.0), and [v4.9.0](/en/changelog/v4.9.0)). Each milestone below links directly to the complete Chinese release notes; release binaries and `SHA256SUMS` are published on [GitHub Releases](https://github.com/xJogger/MangaAlpha/releases).

---

## `v4.8.0` — Upgrade Engine Acceleration, User Data Vault & Library-to-Source Export

Full notes: [`v4.8.0` (Chinese)](/changelog/v4.8.0)

- **High-speed large-library upgrades & lock-free diagnostics**: Dedicated dynamic-memory SQLite connections for heavy upgrade jobs, real row-level progress tracking, fault-halt safety guards, and read-only instant log export during maintenance.
- **User Data Vault across destructive actions**: Automatic snapshotting and one-click recovery of metadata, covers, collections, readlists, and per-user reading progress across library deletion, re-creation, and rescans, plus tunable 115 API burst concurrency (`api_rate_burst`).
- **One-click library export to offline scraping source**: Stream-export any curated physical library into a pinned `mangaalpha_meta_v2` `.sqlite` offline source with zero implicit archive extraction, alongside cross-library duplicate audit logs and streaming `ComicInfo.xml` batch export.
- **Core user feedback codes & optional daily telemetry**: Maintainer-issued GitHub-free feedback codes, `★ Core User` badges, and opt-in daily sanitized diagnostic telemetry.

## `v4.7.1` & `v4.7.2` — 13-Char Komga TSID Short IDs, Independent Volume Covers & Full-Text Search

Full notes: [`v4.7.2` (Chinese)](/changelog/v4.7.2) · [`v4.7.1` (Chinese)](/changelog/v4.7.1)

- **Site-wide 13-character uppercase TSID short IDs (`v4.7.1`)**: Unified Komga-compatible short IDs with automatic `307` redirects from legacy bookmarks, lightweight Kobo zero-redownload ID alignment, and a first-boot upgrade maintenance progress screen.
- **Third-party Komga compatibility & instant full-text search (`v4.7.1`)**: Hardened Komikku, Mihon, TachiManga, and KMReader compatibility, instant scan-time FTS indexing, and upgraded web bookshelf filtering and context menus.
- **Cache revival & strict per-volume cover independence (`v4.7.2`)**: Automatic version alignment reviving legacy local/SMB cover and index caches after upgrades, strict separation prohibiting volume covers from borrowing series covers, and improved offline title-parsing guards.

## `v4.6.0` — Site-First Updates, Unicode NFD Normalization & Zero-Block Hot Startup

Full notes: [`v4.6.0` (Chinese)](/changelog/v4.6.0)

- **Fast rate-limit-free update checks & legacy Android TLS hardening**: Official-site-first update checks, automatic 24-hour Android update polling, and bundled Google `GTS Root R1/R4` certificates for older devices.
- **Five-family Unicode NFD/CJK normalization**: In-place surgical repair of 3.92M offline index rows and zero-blocking async warm-up for large libraries.
- **Android E-Ink navigation fix**: Eliminated bookshelf page drift when returning from series details in `mangaalpha-eink.apk`.

## `v4.5.0` & `v4.5.1` — ScrapeEngine v2, BubbleMicroUNet v4, Real-Time Watch & KMReader Support

Full notes: [`v4.5.1` (Chinese)](/changelog/v4.5.1) · [`v4.5.0` (Chinese)](/changelog/v4.5.0)

- **Pure-Go `ScrapeEngine v2` & `BubbleMicroUNet v4` (`v4.5.0`)**: Rewritten high-speed offline scraping engine, half-size `384px` three-head bubble sticker model (`0 LSB` parity across Web WASM and Android), one-click library scan pipeline, and Kobo device-side book removal sync.
- **Cross-platform real-time file watching (`v4.5.1`)**: Native local filesystem watching, lightweight `watch-agent` split-compute mode, and CloudDrive2 event subscription for instant incremental library updates.
- **Deep KMReader compatibility (`v4.5.1`)**: Strengthened dual-platform KMReader support with cover anti-poisoning, sliding sessions, and four zero-rebuild `gallery_v1` matching fixes.

## `v4.4.0` — `v4.4.3` — Natural Speech-Bubble Stickers, Kobo EPUB3FL & Union Write-Back

Full notes: [`v4.4.3` (Chinese)](/changelog/v4.4.3) · [`v4.4.2` (Chinese)](/changelog/v4.4.2) · [`v4.4.1` (Chinese)](/changelog/v4.4.1) · [`v4.4.0` (Chinese)](/changelog/v4.4.0)

- **In-place contoured speech-bubble stickers**: Evolved from `v4.4.0`'s initial 215 KB micro-model + guided filter through `v4.4.1`/`v4.4.2` multi-lobe fixes to `v4.4.3`'s 100% single-source C++17 / WebAssembly SIMD128 kernel with 4-thread Android inference and `< 4 GiB` RAM guards.
- **Kobo sync overhaul (`v4.4.0`)**: Resolved three long-standing Kobo sync edge cases, added full-bleed EPUB3FL output with unread sliding-window pre-conversion, and enabled full lossless write-back from Union Libraries to underlying physical libraries.
- **Safari / WebKit close-tab sync (`v4.4.0`)**: `sendBeacon` instant progress sync and clock-skew rollback protection.

## `v4.3.0` — Standalone Android E-Ink APK, NeeView Filters & O(1) Large-Library Stats

Full notes: [`v4.3.0` (Chinese)](/changelog/v4.3.0)

- **Standalone Android 6.0+ E-Ink Edition (`mangaalpha-eink.apk`)**: Zero-WebView, zero-model monochrome native client coexisting cleanly alongside the streamlined Standard Edition.
- **Cross-platform anti-moiré & NeeView filter suite**: Three-layer orthogonal spatial/color/viewport filter pipeline and zero-extra-fetch bubble zoom across Web and Android.
- **Large-library HDD reliability**: `O(1)` pre-aggregated statistics, blank-screen fallbacks, and an `alerts.jsonl` safety log.

## `v4.2.0` — Official Feedback Center, AI Agent Ingest & Legacy WebView Support

Full notes: [`v4.2.0` (Chinese)](/changelog/v4.2.0)

- **Integrated Official Feedback Center**: One-click sanitized diagnostic log and screenshot reporting from the Admin Console.
- **External incremental ingest via AI Agent API**: High-signal `/api/agent/v1` endpoints for automated library governance and ingestion.
- **Android Chromium 80+ WebView hardening**: Eliminated legacy syntax incompatibilities, tightened Bangumi edition matching, and streamlined Kobo offline patch guidance.

## `v4.1.0` — WebGL2 Manga Filters, KMReader & Driverless E-Ink Hardware Probing

Full notes: [`v4.1.0` (Chinese)](/changelog/v4.1.0)

- **WebGL2 anti-moiré & color filters**: Hardware-accelerated manga color grading and descreening in the built-in web reader.
- **KMReader (iOS / macOS) & Kobo sync fixes**: Full Komga protocol alignment for Apple clients, online port editing, and faster large-library startup.
- **Android installer & E-Ink probing**: Support for Shizuku / third-party APK installers and ADB-free E-Ink hardware capability probing.

## `v4.0.0` ("Oath") — Transaction Architecture, Scoped 24h Cover Cache & E2E Gates

Full notes: [`v4.0.0` (Chinese)](/changelog/v4.0.0)

- **Pinned-connection SQLite transactions & narrowed revision triggers**: Major backend stability leap eliminating lock contention and spurious cache churn across physical and Union Libraries.
- **Scoped 24-hour cover caching & LIFO concurrency slots**: Single-directory Bangumi cover cache, fast `503` backpressure on saturated outbound pools, and strict archive fault tolerance.
- **Modular frontend & architecture invariant gates**: Split monolithic SPA scripts into clean modules backed by executable invariant unit tests and cloud E2E suites.

## `v3.9.0` — Native DRM-Free EPUB / KePub Support & `gallery_v1` Exact Matching

Full notes: [`v3.9.0` (Chinese)](/changelog/v3.9.0)

- **Native `.epub` and `.kepub.epub` reading**: Closed-loop support for both image-based manga EPUBs and text-based EPUBs.
- **Improved `gallery_v1` periodical alignment**: Exact magazine year/issue matching and global candidate re-ranking during manual search.

## `v3.8.0` — `v3.8.4` — 500k-Volume SQL Tuning, Unified Device Panel & Non-UTF-8 Archive Fixes

Full notes (Chinese): [`v3.8.4`](/changelog/v3.8.4) · [`v3.8.3`](/changelog/v3.8.3) · [`v3.8.2`](/changelog/v3.8.2) · [`v3.8.1`](/changelog/v3.8.1) · [`v3.8.0`](/changelog/v3.8.0)

- **Scale & CDN readiness (`v3.8.0` / `v3.8.1`)**: SQL optimizations verified to 500,000 volumes, `20 MiB` chunked uploads for CDN compatibility, trusted-proxy presets, and cold-start dashboard caching.
- **Unified "My Devices & Connections" panel (`v3.8.2`)**: Consolidated web/app sessions, API Key / OPDS clients, and Kobo devices under `/account`, and centered multi-source scraping in Library Management.
- **Encoding & reader reliability (`v3.8.3` / `v3.8.4`)**: Automatic GBK / Big5 / Shift-JIS archive entry decoding without rescanning, plus user-scoped reader page caching eliminating duplicate page downloads.

## `v3.7.0` — Kobo Wireless Sync, Low-Bandwidth Resampling & Relocation Hardening

Full notes: [`v3.7.0` (Chinese)](/changelog/v3.7.0)

- **Kobo Store Sync & `/kobo-send`**: Native Kobo wireless bookshelf sync with device-tailored pure-Go KePub conversion and bidirectional reading progress.
- **End-to-end low-bandwidth mode & cellular guard**: Three-state resampling (`1280px` / JPEG 75%), metered-network confirmation prompts, and OkHttp 4.12 disk caching for the Android remote shell.
- **Relocation & migration hardening**: Streamlined Windows `C → D` and Linux ↔ Docker migrations with idempotent schema upgrades.

## `v3.0.0` ("Long Night") — `v3.6.3` — Foundation Era

Full notes: [`v3.0.0` — `v3.6.3` Archive (Chinese)](/changelog/history)

- **`v3.6.0` — `v3.6.3`**: Launched the official Android app with 1:1 Mihon native reader, one-shot series view, Bangumi chapter tracking, `/load-status` real-time progress, and dual-layer scoped cover caching (`ETag` / `304`).
- **`v3.5.0`**: Introduced pure-Go dual-layer PDF reading via PDFium WebAssembly, single-binary self-updating, and Bangumi v6 offline indexes.
- **`v3.0.0` — `v3.4.x`**: Established the single-binary pure-Go Komga-compatible architecture, multi-source storage (Local/SMB, 115 Cloud, WebDAV), layered Union Libraries, strict zero implicit extraction, multi-user NSFW isolation, and dual-endpoint OPDS v1.2.
