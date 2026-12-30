---
title: "Metadata Scraping Center"
description: "Guide to the MangaAlpha multi-source Metadata Scraping Center: Bangumi offline archive with Chinese synopsis mirror, declarative metadata marketplace, external SQLite imports and scheduled syncs, cellular guard, and library fallback chains."
---

# Metadata Scraping Center

<PageMetaBar role="Primary Admin" entry="/admin" since="v3.0.0" />

MangaAlpha's built-in multi-source Metadata Scraping Center (`internal/bangumi` and `internal/extmeta`) delivers millisecond local auto-matching across huge libraries, multi-source fallback enrichment, and redacted community mapping sharing—while strictly upholding **zero implicit unpacking** and **offline-first** design.

## 1. Bangumi Offline Index & Multi-Source Switching

### Default Chinese-Enhanced Synopsis Mirror

In **Admin Panel → Metadata Scraping**, the admin can download, verify, and build the Bangumi offline index database (v6 relation graph including series, tankobon volumes, and spin-off links) with one click:

- **Chinese Synopsis Enhanced Mirror (Default, `zh_cn`)**: pulls from [`xJogger/bangumi-archive-zh`](https://github.com/xJogger/bangumi-archive-zh), 100% schema-identical to the official snapshot with all non-NSFW foreign-language synopses translated into Simplified Chinese.
- **Official Snapshot (`official`) & Custom Source (`custom`)**: switch anytime to the upstream [`bangumi/Archive`](https://github.com/bangumi/Archive) snapshot or supply a custom compatible `aux/latest.json` endpoint.
- **Scheduled Checks & Incremental Diff Sync**: schedule **weekly** or **monthly** snapshot checks in the server's local time zone; updates automatically perform local incremental diff backfills (updating unlocked fields, refreshing only synopsis/release date/ISBN on pinned tankobon bindings, and respecting field locks, non-empty guards, existing bindings, and covers).
- **5th-Gen Pure-Go Offline Scraping Engine (`v4.11.0`: `MASM v3` + `PHON v3`)**: builds on the `4,543` OpenCC CJK/Japanese variant folding table and multi-rule title cleaning with a hybrid title parser, `1B` authoritative cross-language alias dictionary, `PHON v3` phonetic skeleton companion index, and the 5th-gen pure-Go quantized micro-model (`MASM v3` with Micro-GateScan and a dynamic 64-bit `POPCNT` bi-encoder across 254,000+ entries), paired with zero-unpack volume probing, the `2A` homonym brake, and the **`Tier 2F` authorless bi-encoder safety brake** (`0 / 500` misbindings, retaining Top-3 candidate summaries for one-click manual confirmation).

### Dedicated Metadata Proxy & AI Agent Quick Card

- **AI Agent Assisted Matching Card**: positioned right below the onboarding guide at the top of the page—no LLM API keys needed on the server; copy the built-in prompt in one click for Claude Code, Codex, Cursor, or Antigravity to verify and batch-bind unmatched series.
- **Side-by-Side NSFW Classification & Dedicated Network Proxy Cards**: displays NSFW classification stats alongside dedicated proxy settings (`http`, `https`, `socks5`, or `socks5h`). This proxy applies to Bangumi offline/API calls, metadata marketplace manifests and offline packs, external cover downloads, GitHub update checks, and — starting in `v4.10.0` — Google Drive accounts with **Use outbound proxy configured on the Metadata Scraping page** enabled (enabled by default; uncheck per account for direct connection), while **never routing 115 Cloud or WebDAV storage traffic through the proxy**. Starting in `v4.5.0`, the proxy connectivity test probes `api.bgm.tv`, `raw.githubusercontent.com`, and a redirect-free `GitHub Releases` URL (zero API quota spent); direct mode natively supports standard transparent router Fake-IP ranges (`198.18.0.0/15`, `fc00::/18`).

<ThemedShot id="admin-bangumi" alt="Metadata Scraping tab with Bangumi offline index, proxy, and metadata marketplace" caption="The Metadata Scraping tab consolidates scraping stats, onboarding guide, AI Agent prompt helper, NSFW classification & dedicated proxy settings, Bangumi offline archive, and the open metadata marketplace." />

## 2. Declarative Metadata Marketplace (`mangaalpha-repo-v1`)

Beyond built-in Bangumi, MangaAlpha subscribes to open metadata marketplaces adhering to the `mangaalpha-repo-v1` (`repo.json`) specification:

- **One-Click Community Repo Subscription**: click **Fill Community Recommended Repo URL** in the Admin Panel to prefill `https://raw.githubusercontent.com/BlackMuseCode/mangaalpha-metadata-repo/main/repo.json` and fetch the manifest after confirmation (capped at `4 MiB`).
- **Supported Source Kinds (`kind`)**:
  - `bangumi_archive`: Bangumi offline archive snapshots;
  - `offline_sqlite`: offline metadata databases supporting `mangaalpha_meta_v1`, `mangaalpha_meta_v2`, `komga_sqlite_v1`, and four-table `gallery_v1` schemas;
  - `tag_dictionary`: tag translation dictionaries (`tag_translation_text_v1`, supporting Chinese-only `zh`, bilingual `bilingual`, and original `raw` display modes; since `v4.10.0` also powers `EhTagTranslation` Japanese artist/group name translation for external gallery sources);
  - `mapping_pack`: community redacted mapping packs (`mangaalpha_mapping_v1`).

### `EhTagTranslation` Japanese Artist/Group Translation & 3-Gate Bangumi-Safe Refresh (added in `v4.10.0`)

For romaji `artist:` and `group:` tags parsed from external gallery sources such as `gallery_v1`, MangaAlpha provides three-tier name resolution and an in-place background refresh workflow:

1. **Three-Tier Safe Fallback**: First looks up `artist` / `group` entries in the active `TagDictionary` (automatically stripping Markdown links and HTML tags) to resolve native Japanese names; if no dictionary is installed or the entry is absent, falls back to parsing `[Group (Japanese Artist)]` headers from `title_jpn` (skipping event tags like `(C104)` and edition tags like `[DL版]` / `[Digital]`); finally preserves the original romaji so authors are never cleared.
2. **Three-Gate Bangumi-Safe In-Place Refresh**: Triggering an author/group translation refresh for an external source in the Admin Console (`POST /metadata/sources/{sourceID}/refresh-authors`, updating both `series_metadata.authors_json` and `series_authors` in chunked short transactions) enforces three hard isolation gates at both SQL and transaction layers — **never touching Bangumi-matched series (`COALESCE(bgm_subject_id, 0) > 0`), higher-priority sources, or manually bound/locked author entries (`authors_lock = 1` or `match_origin = 'manual'`)**.

See [Metadata Repository & Mapping Specification](/en/reference/metadata-spec) for complete schema definitions.

## 3. External SQLite Offline Imports & Scheduled Sync

### Ingestion Methods

| Method | Supported Formats & Limits | Key Characteristics & Guardrails |
| --- | --- | --- |
| **Web Streaming Upload** | `.sqlite`, `.sqlite3`, `.db`, `.zip`, `.gz`, `.zst`; single-file limit **`10 GiB`** (total multipart cap `10 GiB + 2 MiB`) | Streams temp files into `<DataDir>/extmeta/tmp` (never filling system `/tmp` or Windows `%TEMP%`); validates headers and schema before atomic publish/swap |
| **Local Read-Only Mount (`localPath`)** | Readable SQLite path on host or inside container | Rejects symlink escapes and `..` traversal; detects uncheckpointed `-wal` files and displays a `walWarning` recommending `PRAGMA wal_checkpoint(TRUNCATE);`; opens with `immutable=1` when no `-wal` exists |
| **Marketplace Remote Sync** | Pure Go streaming decompression up to **`8 GiB`** (`64 MiB` for dictionaries/mapping packs) | Supports `weekly` / `monthly` auto-checks via SSRF-hardened HTTP client; tracks rolling tags via `releaseApiUrl` + `assetName`, with automatic fallback to `downloadUrl` on `403`/`429` or transient errors since `v4.5.0` |

Every mounted external SQLite database is opened strictly read-only (`mode=ro&_pragma=query_only(1)`), accompanied by an auto-generated read-only companion Sidecar (housing FTS5 full-text search tables and cover SHA-1 fingerprint indexes; `v4.5.0` adds an exact-title short-circuit path for multi-million-row `gallery_v1` databases to dramatically speed up batch matching).

::: tip Disk Space & Automatic Archive Cleanup
MangaAlpha automatically cleans up all downloaded or uploaded compressed archives so you **never waste double disk space** on leftover zip/zst files:
- **Bangumi Offline Snapshots (`.zip`)**: deletes the temporary `.zip` automatically once the local SQLite index finishes building;
- **Marketplace Remote Sync**: streams `.zst` / `.gz` directly through HTTP decompression without ever writing compressed files to disk; removes `.zip` temporary packs immediately after validation and atomic activation;
- **Web Streaming Uploads**: stages into `<DataDir>/extmeta/tmp` and deletes temp files right after atomic replacement; startup sweeps clean up any leftovers after power loss or crashes;
- **Local Read-Only Mounts (`localPath`) Exception**: references your external SQLite path read-only in place and never moves, edits, or deletes the source file (maintaining only a lightweight read-only Sidecar inside `<DataDir>`).
:::

### Metered Cellular Protection (Android Embedded Server)

When running the embedded Go server in the official Android client's **Server + Reader Mode** on a metered cellular connection, `mobile.SetNetworkMetered` syncs metered state to `internal/netguard` and protects all remote offline pack downloads (Bangumi archive, external SQLite, tag dictionaries, mapping packs):

- **Manual Downloads Require Confirmation**: returns `409 Conflict` (`CELLULAR_CONFIRM_REQUIRED`) until the user confirms in the prompt and resends with `allowCellular: true` (or `?allow_cellular=1`).
- **Scheduled Auto-Syncs Skipped**: periodic updates skip automatically on cellular (`skipped` / `skipped_metered`); multi-pack mapping syncs re-verify network state before every sub-pack.
- **Local Imports Unaffected**: Web streaming uploads and `localPath` mounts use zero external bandwidth and are never intercepted.

## 4. Per-Library Fallback Chains & Batch Scraping (Located in Libraries)

Since `v3.8.2`, **per-library metadata fallback chain configuration** and **batch scraping triggers** live inside [Libraries](/en/manual/admin/libraries) (`/admin?tab=libraries`), cleanly separating source preparation from day-to-day library operations:

### Multi-Source Fallback Chain (`#1 → #2 → ...`)

Click **Fallback Chain** on any top-level library (including union libraries; union sub-libraries are skipped) in **Libraries** to configure its priority chain:

1. Unconfigured libraries default to the built-in Bangumi source;
2. With a custom chain configured, batch scraping merges series metadata, volume metadata, and covers in `#1 → #2 → ...` priority order;
3. If no offline source matches, enabled **community redacted mapping packs** act as a fallback using four-tier dual-key (including author disambiguation) matching;
4. Only when online-capable sources exist AND **Allow Slow Online Completion** is explicitly checked will remaining misses invoke single-threaded rate-limited online completion with ban-prevention circuit breaking.

### Three Scrape Modes & Binding Protection

- **Scrape Triggers, Manual Default Source & Modes**: inside **Libraries**, use one-click **Scan** (scan + offline incremental scrape + optional cover fill), or run `incremental` (recommended daily), `retry_unmatched`, or `force` (full re-match after changing chains) under **Individual Actions ▾**. Since `v4.5.0`, opening **Manual Match** on a series detail page automatically groups and orders sources by that library's fallback chain and pre-selects the first ready source. All scrape runs are persisted uniformly in `bangumi_scrape_runs` (multi-source runs prefixed with `ext_`).
- **Manual & AI Agent Bindings Never Overwritten**: manual Admin UI bindings write `match_origin = 'manual'` and AI Agent bindings write `match_origin = 'agent'`. **All batch scrapes and offline incremental syncs (including `force` mode) automatically skip both** while strictly honoring every series and book `*Lock` field lock.
- **Volume-Level Alignment**: matching `mangaalpha_meta_v1`/`v2` or `komga_sqlite_v1` sources containing a `books` table aligns individual volumes via a three-stage waterfall (filename → unambiguous volume number → title/single-book fallback) while respecting all 9 per-book field locks. Once a series is bound to Bangumi, admins can also manually bind individual volumes to `tankobon` or related entries from the book detail page.

## 5. Decoupled Covers, Offline `.sqlite` Export & Community Mapping Packs

- **Decoupled Covers, Dual-Layer Masters & Three-Tier Derived Thumbnails (upgraded in `v4.12.0`)**: toggle automatic external cover downloads independently, or let scheduled pipelines fill page-1 covers only for unmatched series lacking external covers. `cover_blob` columns in external SQLite databases use lazy virtual `sqlite-blob://...` references without unpacking images to disk during sync. Bangumi, external HTTP, and imported covers are stored **100% raw with zero transcoding**, and dynamically derive generational JPEG thumbnails under `<DataDir>/thumbnails/derived/e<epoch>/` via `/thumbnail` matching the Admin **Cover Thumbnail Quality** preset (`420px / 600px default / 800px`). Bangumi covers run an upgrade-safe state machine that keeps serving existing `420px` caches on default `600px` (`epoch == 0`) with zero upstream fetch storms, fetches `large` masters on demand when actively switching to `800px` UHD (falling back to `common` if absent), and reuses local `large` masters with zero network calls when downgrading — see [Cache & System Settings Dictionary](/en/manual/admin/settings).
- **Offline `.sqlite` Library Export (`Cover Quality` option added in `v4.12.0`)**: stream-export any curated physical library (automatically excluding hidden and virtual union libraries) into a standard `mangaalpha_meta_v2` `.sqlite` offline source — or register it locally as your top-priority scraping source in one click — with **zero implicit archive unpacking and zero network traffic**. Starting in `v4.12.0`, the export card adds a **`Cover Quality` (`coverQuality`)** selector:
  - **`Current thumbnail` (`derived`, default)**: rapidly reuses derived thumbnail caches for compact `.sqlite` packages;
  - **`Original master` (`original`)**: reads high-resolution master covers first (falling back to derived thumbnails when absent), enforcing a `16 MiB` single-image safety cap;
  - Automatically disabled whenever `coverMode === 'none'` (no covers exported); in the Android Standard Edition, exports stream straight to system `Download/MangaAlpha` via native `downloadPost` with zero memory spikes.
- **Community Mapping Pack Preview & Export**: expand the collapsed **Export Community Redacted Mapping Pack** card at the bottom of **Metadata Scraping**, select scope and match origins (defaulting to `manual` and `agent`, excluding NSFW and hidden libraries by default), click **Preview Redacted Output** to audit block counts and the first 30 samples, and download `.ndjson` ready for community contribution.

## Related Pages

- [Metadata Repository & Mapping Specification](/en/reference/metadata-spec)
- [AI Agent API Reference](/en/reference/agent-api)
- [Libraries & Scheduled Pipelines](/en/manual/admin/libraries)
- [Background Jobs & Queues](/en/manual/admin/jobs)
- [Security & SSRF Boundaries](/en/reference/security)
