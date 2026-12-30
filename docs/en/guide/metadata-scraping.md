---
title: "Multi-Source Metadata Scraping Chain"
description: "Configure the Bangumi Chinese-synopsis-enhanced mirror, open metadata repositories (mangaalpha_meta_v2 / komga_sqlite_v1 / gallery_v1), tag translation dictionaries, sanitized mapping packs, and per-library fallback chains."
---

# Multi-Source Metadata Scraping Chain

<PageMetaBar role="Admins" entry="/admin (Metadata Scraping)" since="v3.2+ (aligned in v3.7.0)" />

MangaAlpha implements an **offline-first, per-library multi-source fallback chain + community mapping pack fallback + manual/Agent binding protection** architecture. Every batch scraping phase strictly upholds the **Zero Implicit Unpacking** rule, matching solely against cleaned directory names and metadata already stored in the database (such as `ComicInfo.xml` hints cached during prior reading or explicit maintenance jobs).

---

## 1. Metadata Source Ecosystem

| Source Type (`kind`) | Data Schema (`schema`) | Core Purpose & Capabilities |
| --- | --- | --- |
| **Built-in / Synced Bangumi Index** (`bangumi_archive`) | Bangumi v6 offline snapshot | Defaults to the Chinese-synopsis-enhanced mirror [`xJogger/bangumi-archive-zh`](https://github.com/xJogger/bangumi-archive-zh) (non-NSFW foreign synopses translated into Chinese, 100% schema-identical to upstream), with one-click switching back to official `bangumi/Archive` or a custom `aux/latest.json` |
| **Extended Offline SQLite Sources** (`offline_sqlite`) | `mangaalpha_meta_v1` / `v2`<br>`komga_sqlite_v1`<br>`gallery_v1` | Pure Go streaming extraction (`.zst`/`.gz`/`.zip`, remote download extraction limit `8 GiB`, web upload limit `10 GiB`) or local `localPath` read-only mount; builds a read-only FTS5 + SHA-1 Sidecar index for `< 5ms` recall |
| **Tag Translation Dictionary** (`tag_dictionary`) | `tag_translation_text_v1` | Supports `db.text.json` or `.gz` (limit `64 MiB`) with three display modes: `zh` (Chinese only), `bilingual` (Chinese + original), and `raw` (original) |
| **Sanitized Community Mapping Pack** (`mapping_pack`) | `mangaalpha_mapping_v1` | `.ndjson` / `.ndjson.gz` (limit `64 MiB`; empty packs tolerated without error); automatically acts as a fallback when no offline source in the library chain matches |

### 1. Declarative Metadata Market & Three SQLite Schemas

In **Admin → Metadata Scraping**, administrators can subscribe to standard `mangaalpha-repo-v1` manifests (`repo.json`, size limit `4 MiB`, with one-click prefill of the recommended community repository URL before fetching), upload files directly from the browser, or attach local files read-only via `localPath`:

- **`mangaalpha_meta_v1` / `mangaalpha_meta_v2`**: `v2` is 100% backward-compatible with the `v1` single-table format and adds `status`, `title_sort`, `publisher`, `language`, `release_date`, `total_book_count`, `age_rating`, `reading_direction`, `links_json`, `sharing_labels_json`, `cover_blob`, plus an optional `books` table for per-volume alignment.
- **`komga_sqlite_v1`**: Directly attaches a read-only exported Komga `database.sqlite`. Before copying or uploading via web streaming (`/admin/api/metadata/sources/upload`, `10 GiB` limit, staged under `<DataDir>/extmeta/tmp`) or mounting via `localPath`, stop Komga or run `PRAGMA wal_checkpoint(TRUNCATE);`. If a non-empty `-wal` file is detected, the source list and overview surface a `walWarning`.
- **`gallery_v1`**: Generic four-table offline gallery schema (`gallery`, `tag`, `gid_tid`, `gallery_meta`). Automatically extracts `artist:` / `group:` tags into authors and strictly treats an entry as non-NSFW **only when `category` equals `"Non-H"` (case-insensitive)**.

::: tip Clean-on-Use Archives — Never Consumes Double Disk Space
Whether downloading a **Bangumi offline snapshot** (the temporary `.zip` is deleted automatically once the SQLite index is built), syncing a **remote Metadata Market archive** (`.zst` / `.gz` streams straight through HTTP decompression to the target file without writing the compressed file to disk, and `.zip` temp archives are deleted immediately after validation), or **uploading an offline package in the web UI** (staged in `<DataDir>/extmeta/tmp` and removed immediately after atomic publish, with startup cleanup for interrupted uploads), **original compressed archives are never left behind on disk**. The sole exception is **Local Read-Only Mount (`localPath`)**, which references an external SQLite file in place and never modifies or deletes your original file.
:::

### 2. Bangumi Live Search & Authorized NSFW Enrichment

- On any series detail page, you can search `api.bgm.tv/v0` live, paste a Subject ID or `bgm.tv` URL for exact binding, or switch the search box to any ready extended offline source.
- When the current user (or, via fallback, the primary admin) has linked a Bangumi OAuth / PAT token and enabled NSFW display, MangaAlpha can perform authorized searches for NSFW entries and covers on `api.bgm.tv` (enforcing 5 anti-leak safeguards; if a Bangumi NSFW cover is restricted and a ready extended offline source exists, MangaAlpha can display the offline cover read-only without altering the Bangumi binding).
- Tip: Outbound metadata traffic supports explicit `http` / `https` / `socks5` / `socks5h` proxies (**without affecting direct 115 or WebDAV connections**). Direct mode natively tolerates transparent-proxy Fake-IP ranges (`198.18.0.0/15`, `fc00::/18`) and dual-stack sinkhole placeholders, alongside built-in SSRF and DNS rebinding defenses.

---

## 2. Per-Library Fallback Chains & Matching Strategy

1. **Per top-level library `#1 → #2 → ...` priority chain**:
   Each top-level library (including union libraries; physical union sub-libraries are skipped automatically) defines its own ordered `sourceIds` fallback chain in the admin panel, defaulting to the built-in Bangumi index when unconfigured.
2. **Directory name cleaning & disambiguation**:
   The built-in normalizer combines an OpenCC table of `4,543` Traditional/Simplified Chinese and Japanese variant character folds, handling dual-order bracket tags, `x` co-author splitting, CJK/Latin word boundaries, scanlation group noise, and automatic parent-folder fallback for regional/edition subfolders such as `台版`, `港版`, or `番外篇`. Titles joined by `+` or `&` only auto-match when the full title matches or every segment resolves to official titles/aliases of the same work, preventing omnibus mis-matches.
3. **Sanitized community mapping pack fallback**:
   When every offline source in the library chain misses, MangaAlpha queries enabled mapping packs in a 4-tier cascade: `normKey + normAuthor` → conflict-free `normKey` → `normRawKey + normAuthor` → conflict-free `normRawKey` (refusing to guess when multiple distinct authors share the same title).
4. **Strict protection for manual, Agent, and locked fields**:
   Automatic batch scraping (even in `force` mode) and incremental offline syncs strictly skip series with `match_origin IN ('manual', 'agent')` as well as any individual fields carrying `*Lock` flags.
5. **Optional low-rate online fallback**:
   Scraping runs purely offline at high speed by default. Only when both the global setting and the library-level switch are explicitly enabled will unmatched series query online APIs sequentially with rate limiting and exponential backoff circuit breaking (`30s → 60s → 180s → 10m`) on `403` / `429` / `503`.

---

## 3. Per-Volume Alignment (`v2` Book Matching) & Decoupled Cover Import

### Per-Volume Alignment Waterfall

When a series matches an entry in a `mangaalpha_meta_v1`/`v2` or `komga_sqlite_v1` source that includes a `books` table, MangaAlpha aligns volume-level metadata into `book_metadata` via a 3-tier waterfall (honoring all 9 book-level field locks and skipping `manual` / `agent` locked books):

1. **Normalized exact filename match** (stripping extensions and common bracketed group tags, with CJK/variant folding);
2. **Unambiguous volume-number match** (parsing `Vol.XX`, `第XX巻` / `第XX卷`, and structured `number` / `number_sort`, isolating chapters from volumes to prevent cross-matching);
3. **Normalized title similarity** (single-book one-to-one fallback allowed only when both the local series and upstream series contain exactly one book).

Series-level `series_books_metadata` is then aggregated purely inside SQLite (deduplicated authors and tags, earliest valid release date, first non-empty summary in volume order) for Komga `booksMetadata` and series detail pages. For Bangumi-bound series, individual book detail pages also allow manually searching, binding, or unbinding tankobon volumes linked to that series.

### Decoupled Cover Import & On-Demand Lazy Caching

- **Zero pre-extraction for SQLite `cover_blob`**: When syncing `mangaalpha_meta_v2` or `komga_sqlite_v1`, if `cover_url` is empty while `cover_blob` / `thumbnail_series` / `thumbnail_book` is present, the Sidecar records a virtual reference (`sqlite-blob://...`) rather than extracting thousands of images to disk during sync. Only when a reader browses or an admin previews an entry does MangaAlpha validate JPEG / PNG / WebP / GIF magic bytes (limit `16 MiB`) and cache it atomically via `singleflight`.
- **Remote covers & auto-cover extraction**: External remote cover fetches are bounded to concurrency `2`, rate `1 req/s`, `10 MiB` per image, a 5-minute negative cache, and exponential backoff circuit breaking. Raw bytes are stored zero-transcode in `<DataDir>/thumbnails/extmeta/` and lazily derived into generational JPEG thumbnails (`<DataDir>/thumbnails/derived/e<epoch>/`) according to the Admin cover quality preset (`420px / 600px default / 800px`).
- **Independent toggles**: An extended source's `import_covers_auto` flag operates independently of the scheduled pipeline's **Auto-extract first-volume cover for unmatched series missing covers** option (which skips series that already have external covers bound), so neither overwrites the other.

---

## 4. Sanitized Mapping Pack Export & Cellular Network Protection

- **Sanitized export**: The admin panel offers **Preview Sanitized Output → Download `.ndjson`**. Exports default to `manual` and `agent` entries only, exclude NSFW and hidden libraries, and actively reject any record containing URLs, local paths, private IPs, tokens, or credential keywords.
- **Metered cellular protection**: In Android embedded server mode, scheduled offline metadata package updates are automatically skipped on metered cellular connections, and manual remote package pulls return `409 CELLULAR_CONFIRM_REQUIRED` until explicitly confirmed by the user (web uploads and local `localPath` mounts are unaffected).

For detailed admin UI walkthroughs and schema specifications, see [Metadata Scraping Center](/en/manual/admin/metadata) and [Metadata Repository & Mapping Spec](/en/reference/metadata-spec).
