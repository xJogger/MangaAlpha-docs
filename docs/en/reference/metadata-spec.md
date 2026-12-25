---
title: Metadata Repository & Schema Specification
description: Open technical specification for MangaAlpha metadata sources — mangaalpha-repo-v1 declarative manifests, mangaalpha_meta_v1/v2, komga_sqlite_v1, gallery_v1, tag dictionaries, redacted mapping packs, and SSRF/rate-limit/circuit-breaker protections.
---

# Metadata Repository & Schema Specification

<PageMetaBar role="Source Maintainers & Developers" entry="metadata-spec" since="v3.2.0" />

This specification defines MangaAlpha's external metadata repository manifests, offline SQLite index schemas, tag translation dictionaries, community redacted mapping packs, embedded archive metadata hints, and network/security safeguards. It is written for source maintainers, dictionary/mapping contributors, and third-party tool developers.

## 1. Design Principles

1. **Offline-First by Default**: Batch scraping queries only local SQLite databases (plus read-only FTS5 + SHA-1 sidecar indexes built beside them) and local community mapping packs, avoiding upstream API rate limits and IP bans.
2. **Per-Library Priority Chain**: Every top-level library (including union libraries, automatically skipping union child libraries) can define its own `sourceIds` fallback order (defaulting to built-in Bangumi when unset). Matching walks `#1 → #2 → ...`, falling back to enabled community mapping packs if all offline sources miss.
3. **Opt-In Low-Rate Online Enrichment**: Single-threaded, rate-limited online lookups for unmatched titles run only when an administrator explicitly enables both the global toggle and the per-library online enrichment toggle, guarded by exponential-backoff circuit breakers.
4. **Privacy & Community Collaboration**: All mapping packs exported for community sharing undergo strict redaction checks (stripping local paths, private IPs, tokens, and URLs) and strictly exclude NSFW entries by default.

## 2. Declarative Repository Manifest: `mangaalpha-repo-v1`

The Admin Console includes a **Fill Community Recommended Repository URL** shortcut pointing to the independent community repository **`BlackMuseCode/mangaalpha-metadata-repo`**:

- Default manifest URL: `https://raw.githubusercontent.com/BlackMuseCode/mangaalpha-metadata-repo/main/repo.json` (fetched only after explicit administrator confirmation)
- **Size Limit**: `4 MiB` (`4194304` bytes)
- **Encoding & Media Type**: UTF-8 JSON, `Content-Type: application/json`

### Top-Level Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `schema` | `string` | Yes | Fixed value `"mangaalpha-repo-v1"` |
| `name` | `string` | No | Display name of the repository |
| `description` | `string` | No | Repository summary |
| `homepage` | `string` | No | Repository homepage URL (`http://` or `https://` only) |
| `version` | `string` | No | Manifest version string (e.g., `"2026.11.25.1"`, displayed in preference to `updatedAt`) |
| `updatedAt` | `string` | No | Last updated timestamp (RFC3339 recommended) |
| `sources` | `RepoSource[]` | Yes | Array of declared metadata sources |

### `sources[]` Field Definitions

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | Yes | Unique source ID; allowed characters `[a-zA-Z0-9._-]`, length `1..128`; cannot be `.`, `..`, or duplicated within a repo |
| `kind` | `string` | Yes | Source kind: `bangumi_archive` / `offline_sqlite` / `tag_dictionary` / `mapping_pack` |
| `schema` | `string` | No | Schema identifier, such as `mangaalpha_meta_v1`, `mangaalpha_meta_v2`, `komga_sqlite_v1`, `gallery_v1`, `tag_translation_text_v1`, `mangaalpha_mapping_v1` (auto-probed when omitted on `offline_sqlite`) |
| `name` | `string` | Yes | Source display name |
| `description` | `string` | No | Source description |
| `manifestUrl` | `string` | No | Manifest URL (e.g., `aux/latest.json` for `bangumi_archive`; `http/https` only) |
| `downloadUrl` | `string` | No | Direct package URL (supports `.zst`/`.zstd`, `.gz`/`.gzip`, `.zip`, or raw files; `http/https` only) |
| `releaseApiUrl` | `string` | No | GitHub Release API (or compatible JSON) endpoint used to detect rolling-tag updates (e.g., `nightly`) via `updated_at` and `size` |
| `assetName` | `string` | No | Asset filename matched against `releaseApiUrl` |
| `compression` | `string` | No | Compression format: `auto` (or empty, inferred from URL suffix), `zst`/`zstd`, `gz`/`gzip`, `zip`, `none`/`raw` |
| `sizeHintBytes` | `int64` | No | Estimated package size in bytes (non-negative integer) |
| `defaultTagDictId` | `string` | No | Default linked `tag_dictionary` source `id` |
| `nsfwRule` | `string` | No | Hint describing NSFW classification rule (e.g., `non_h_safe`, `non_h_exempt`) |
| `autoUpdateDefault` | `string \| bool` | No | Default auto-update schedule: `"manual"` / `"weekly"` / `"monthly"` (backward-compatible with legacy booleans: `true` → `"weekly"`, `false` → `"manual"`) |
| `homepage` | `string` | No | Source project homepage URL (`http/https` only) |
| `contributeUrl` | `string` | No | Mapping contribution / PR / Issue URL (`http/https` only) |
| `default` | `bool` | No | Whether flagged as a default recommended source |

### Manifest Example

```json
{
  "schema": "mangaalpha-repo-v1",
  "version": "2026.11.25.1",
  "name": "Community Open Metadata Repository",
  "description": "Offline index databases, tag translation dictionaries, and redacted mapping packs",
  "homepage": "https://github.com/BlackMuseCode/mangaalpha-metadata-repo",
  "updatedAt": "2026-11-25T00:00:00Z",
  "sources": [
    {
      "id": "bgm-zh",
      "kind": "bangumi_archive",
      "name": "Bangumi Enhanced Synopsis Mirror",
      "manifestUrl": "https://example.invalid/bgm/latest.json",
      "autoUpdateDefault": "weekly",
      "default": true
    },
    {
      "id": "open-meta-v1",
      "kind": "offline_sqlite",
      "schema": "mangaalpha_meta_v1",
      "name": "Community Open Manga Offline DB",
      "downloadUrl": "https://example.invalid/open-meta.sqlite.zst",
      "releaseApiUrl": "https://api.example.invalid/repos/org/repo/releases/latest",
      "assetName": "open-meta.sqlite.zst",
      "compression": "zst",
      "sizeHintBytes": 52428800,
      "defaultTagDictId": "zh-tags-v1",
      "nsfwRule": "non_h_safe"
    },
    {
      "id": "zh-tags-v1",
      "kind": "tag_dictionary",
      "schema": "tag_translation_text_v1",
      "name": "Tag Chinese Translation Dictionary",
      "downloadUrl": "https://example.invalid/db.text.json.gz",
      "compression": "gz"
    },
    {
      "id": "community-mappings-v1",
      "kind": "mapping_pack",
      "schema": "mangaalpha_mapping_v1",
      "name": "Community Redacted Mapping Pack",
      "downloadUrl": "https://example.invalid/mappings.ndjson.gz",
      "compression": "gz",
      "contributeUrl": "https://github.com/BlackMuseCode/mangaalpha-metadata-repo/pulls"
    }
  ]
}
```

## 3. Official SQLite Schema: `mangaalpha_meta_v1` & `v2`

### `mangaalpha_meta_v1` Table Definition

```sql
CREATE TABLE entries (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  title_alt TEXT DEFAULT '',
  authors TEXT DEFAULT '[]',
  summary TEXT DEFAULT '',
  tags TEXT DEFAULT '[]',
  category TEXT DEFAULT '',
  cover_url TEXT DEFAULT '',
  rating REAL DEFAULT 0,
  is_nsfw INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER DEFAULT 0,
  extra_json TEXT DEFAULT '{}'
);
```

- `authors` and `tags` should be JSON string arrays (`,`, `;`, `|`, and `\n` delimited text is also accepted and deduplicated on ingest).
- If `cover_url` contains a 40-character hexadecimal SHA-1 digest, the sidecar builder extracts it into the `thumb_sha1` lookup index automatically.
- **Pure Go Streaming Decompression & Read-Only Sidecar**: Downloads support `.zst`/`.zstd`, `gzip`, `.zip` (extracting the first `.sqlite`/`.sqlite3`/`.db` while skipping `__MACOSX/`), and raw `.sqlite`, guarded by an **`8 GiB`** decompression limit (**`10 GiB`** for web uploads). Upstream files are strictly opened read-only (`mode=ro&_pragma=query_only(1)`, adding `immutable=1` when no `-wal` exists), and a sibling sidecar index (`ext_meta`, `ext_entries`, `ext_entry_keys`, `ext_fts` FTS5 virtual table) provides `< 5ms` title recall, alias matching, and SHA-1 fingerprint lookup.

### Backward-Compatible Extension: `mangaalpha_meta_v2`

Automatically detected as `mangaalpha_meta_v2` whenever `entries` includes extended columns or `cover_blob`, a `books` table is present, or `meta`/`ext_meta` defines `key='schema'` as `'mangaalpha_meta_v2'`:

#### Optional `entries` Extended Columns

| Column | Type | Description |
| --- | --- | --- |
| `status` | `TEXT` | Publication status (e.g., `ONGOING`, `ENDED`, `HIATUS`, `ABANDONED`) |
| `title_sort` | `TEXT` | Sort title (indexed into sidecar exact aliases and FTS5) |
| `publisher` | `TEXT` | Publisher / imprint |
| `language` | `TEXT` | Language code (e.g., `zh`, `ja`, `en`) |
| `release_date` | `TEXT` | Release date (`YYYY-MM-DD` recommended) |
| `total_book_count` | `INTEGER` | Planned total volume count |
| `age_rating` | `INTEGER` | Age rating; values `>= 18` conservatively set `is_nsfw = true` |
| `reading_direction` | `TEXT` | Reading direction (`RIGHT_TO_LEFT`, `LEFT_TO_RIGHT`, `VERTICAL`, `WEBTOON`) |
| `links_json` | `TEXT` | External links JSON array, e.g., `[{"label":"Bangumi","url":"https://..."}]` |
| `sharing_labels_json` | `TEXT` | Sharing labels JSON array or delimited text (adult keywords trigger NSFW) |
| `cover_blob` | `BLOB` | Binary series cover image (JPEG/PNG/WebP/GIF, max `16 MiB`) |

When `entries.cover_url` is empty and `cover_blob` is non-empty, the sidecar records only a virtual reference `sqlite-blob://<sourceID>/open-entry/<entryID>`; on first cover request, bytes are lazily loaded, magic-byte validated, and atomically cached to disk.

#### Optional `books` Sub-Table Schema

```sql
CREATE TABLE books (
  series_entry_id TEXT NOT NULL,
  book_key TEXT NOT NULL,
  file_name TEXT DEFAULT '',
  number TEXT DEFAULT '',
  number_sort REAL,
  title TEXT DEFAULT '',
  summary TEXT DEFAULT '',
  release_date TEXT DEFAULT '',
  authors_json TEXT DEFAULT '[]',
  tags_json TEXT DEFAULT '[]',
  isbn TEXT DEFAULT '',
  links_json TEXT DEFAULT '[]',
  cover_url TEXT DEFAULT '',
  cover_blob BLOB,
  PRIMARY KEY (series_entry_id, book_key)
);
```

- When a matched entry contains `books` rows, MangaAlpha aligns volumes into `book_metadata` through a three-tier waterfall: (1) exact normalized filename match → (2) unambiguous volume number match → (3) normalized title similarity (with 1:1 fallback allowed only when both sides contain exactly one volume). Alignment honors all 9 per-book field locks (`TitleLock`, `SummaryLock`, `NumberLock`, `NumberSortLock`, `ReleaseDateLock`, `ISBNLock`, `AuthorsLock`, `TagsLock`, `LinksLock`) and skips volumes locked with `match_origin IN ('manual', 'agent')`.
- `books.cover_blob` encodes as `sqlite-blob://<sourceID>/open-book/<recordID>` (with escaped composite keys and parent-entry ownership validation; ambiguous keys are rejected). Applying non-Bangumi external sources always preserves any existing `bgm_subject_id` on the series.

## 4. Direct Komga Offline Database Spec: `komga_sqlite_v1`

`ProbeSQLiteFile` automatically identifies `komga_sqlite_v1` whenever core tables (`SERIES`, `SERIES_METADATA`, `BOOK`, `BOOK_METADATA`) are present. Two read-only ingestion paths are supported:

- **Web Streaming Upload (`POST /admin/api/metadata/sources/upload`)**:
  - Protected by `requireAdmin`, same-origin CSRF, and `X-FK115-User-Id`. Accepts `multipart/form-data` fields `name`, `sourceId`, `description`, `kind`, `enabled`, `tagDictSourceId`, `tagDisplayMode`, `autoUpdate`, and `file` (`.sqlite`, `.sqlite3`, `.db`, `.zip`, `.gz`, or `.zst`; single-file cap **`10 GiB`**, total request cap **`10 GiB + 2 MiB`** — set Nginx `client_max_body_size` or Caddy `request_body max_size` to `10739515392` bytes).
  - Streams into `<DataDir>/extmeta/tmp` (cleaned on completion and startup) and validates the SQLite header, table schema, and sidecar build before publishing (`201 Created`) or replacing (`200 OK`).
- **Local Read-Only Mount (`localPath`) & WAL Checkpoints**:
  - Blocks symlink escapes and `..` traversal. Before copying or uploading a Komga database, stop Komga or run `PRAGMA wal_checkpoint(TRUNCATE);` on the Komga side.
  - Local sources attempt WAL reading + schema validation when both `-wal` and `-shm` are readable, falling back to `immutable=1` on the main file if sidecars are unreadable or missing (while in immutable fallback, accounts hiding NSFW cannot read BLOB covers from that source to prevent leaking uncheckpointed rating changes). Non-empty `-wal` files surface `walWarning`, `walWarningBytes`, and `walWarningMessage` in list and overview APIs.
- **Full Mapping & Lazy BLOB Caching**: Maps full series and book metadata (preserving `bgm_subject_id`) and aligns volumes via the three-tier waterfall. Series and book covers store virtual references `sqlite-blob://<sourceID>/komga-series/<thumbnailID>` and `sqlite-blob://<sourceID>/komga-book/<thumbnailID>`, lazily validated for JPEG/PNG/WebP/GIF magic bytes (max `16 MiB`) and cached under `<DataDir>/thumbnails/extmeta/` via `singleflight`.

## 5. Generic Four-Table Gallery SQLite Schema: `gallery_v1`

Activated when `sqlite_master` contains a `gallery` table or `schemaType = "gallery_v1"` is specified explicitly:

```sql
CREATE TABLE gallery (
  gid INTEGER PRIMARY KEY,
  token TEXT,
  title TEXT,
  title_jpn TEXT,
  category TEXT,
  thumb TEXT,
  uploader TEXT,
  posted INTEGER,
  filecount INTEGER,
  filesize INTEGER,
  expunged INTEGER,
  removed INTEGER,
  replaced INTEGER,
  rating REAL,
  root_gid INTEGER
);

CREATE TABLE tag (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE gid_tid (gid INTEGER NOT NULL, tid INTEGER NOT NULL, PRIMARY KEY (gid, tid));
CREATE TABLE gallery_meta (key TEXT PRIMARY KEY, value TEXT);
```

- **Tag & Author Extraction**: `artist:<name>` and `group:<name>` extract and deduplicate into `authors`; remaining `namespace:tag` entries stay in `tags` with optional dictionary translation.
- **Strict NSFW Rule**: **An entry is marked `isNsfw = false` strictly only when trimmed `gallery.category` equals `"Non-H"` (case-insensitive).** Every other category (`Manga`, `Doujinshi`, `Artist CG`, `Game CG`, `Image Set`, `Cosplay`, `Western`, `Misc`, or empty) defaults to `isNsfw = true`.

## 6. Tag Translation Dictionary: `tag_translation_text_v1`

Accepts plain `db.text.json` or Gzip-compressed `db.text.json.gz`, with a **`64 MiB`** decompression cap:

```json
{
  "data": [
    {
      "namespace": "female",
      "data": {
        "glasses": { "name": "眼镜" }
      }
    }
  ]
}
```

- Namespaced tags look up by exact `namespace` + lowercase `tag`; bare tags fall back to an aggregated non-`rows` namespace table.
- Supports three display modes (`tagDisplayMode`): `zh` (default — returns translated label on hit), `bilingual` (`translated (raw)` when distinct), and `raw` (always untranslated).

## 7. Community Redacted Mapping Pack: `mangaalpha_mapping_v1`

Formatted as `.ndjson` or `.ndjson.gz` (streaming limit **`64 MiB`**; empty mapping packs sync cleanly with `0` records, though they do not independently satisfy the "ready offline source present" check):

```json
{"schema":"mangaalpha_mapping_v1","key":"水星领航员","rawKey":"[天野梢] ARIA Vol.01","author":"天野梢","targetSource":"bangumi","targetId":"539","isNsfw":false,"origin":"manual"}
```

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `schema` | `string` | Yes | Fixed `"mangaalpha_mapping_v1"` |
| `key` | `string` | Yes | Normalized core title key (`ExactTitleKey`) |
| `rawKey` | `string` | No | Raw directory name or subtitle key (`SearchKey` + `ExactTitleKey`) |
| `author` | `string` | No | Author name used to disambiguate identical titles |
| `targetSource` | `string` | Yes | `"bangumi"`, `"gallery_v1"`, or `"mangaalpha_meta_v1"` |
| `targetId` | `string` | Yes | Target entry ID |
| `isNsfw` | `bool` | No | NSFW flag; excluded by default during export |
| `origin` | `string` | No | `"manual"`, `"agent"`, or `"auto"` |

- **Four-Tier Dual-Key Priority**: (1) `normKey + normAuthor` → (2) `normKey` (when no author conflict exists) → (3) `normRawKey + normAuthor` → (4) `normRawKey` (when no author conflict exists). Conflicting author mappings for the same title refuse to guess.
- **Mandatory Redaction Rules (Rejected on Both Import & Export)**: Records are discarded if they contain control characters, URL schemes (`http://`, `https://`, `ftp://`, `dav://`, `davs://`, `smb://`, `file://`, `socks5://`, `magnet:?`, etc.), Windows drive/UNC or common Unix system paths, literal IPv4/IPv6 addresses, JWTs, or credential keywords (`fk115_`, `Bearer `, `access_token`, `refresh_token`, `downurl`, `password=`, `api_key=`, `ghp_`, `github_pat_`, etc.).
- **Community PR Workflow**: In the Admin Console, select libraries and binding origins (default `manual` + `agent`, NSFW unchecked) → click **Preview Redacted Output** and spot-check the first 30 samples → download `.ndjson` → fork `BlackMuseCode/mangaalpha-metadata-repo` and submit a PR.

## 8. Embedded Archive Metadata Hints (`ComicInfo.xml` / `galleryinfo.txt`)

Strictly upholding zero implicit archive unpacking, batch scraping reuses only first-volume `book_metadata` already cached in SQLite (`512 KiB` per-file safety limit, automatic UTF-8 BOM stripping):

- **`ComicInfo.xml`**: Parsed via standard Go `encoding/xml` (immune to XXE); extracts `<Title>`, `<Series>`, `<Summary>`, `<Genre>`, `<Tags>`, and aggregated creators (`<Writer>`, `<Penciller>`, `<Inker>`, `<Colorist>`, `<Letterer>`, `<CoverArtist>`, `<Editor>`, `<Translator>`); extracts entry IDs from `<Web>` (`http`/`https` only); flags NSFW when `<AgeRating>` is `Adults Only 18+`, `18+`, `R18`, `R18+`, `X`, or `Explicit`.
- **`galleryinfo.txt`**: Parses `Title`, `Japanese Title`/`title_jpn`, `Series`, `Artist`/`Author`/`Group`/`Circle`, `Tags`/`Tag`, `Category` (`Non-H` NSFW rule), `URL`/`Source`, `GID`/`Gallery ID`, and multiline `Uploader Comment`/`Comment`/`Summary`.

## 9. SSRF Guard, Cover Rate-Limiting, Circuit Breakers & Cellular Guard

- **SSRF-Hardened HTTP Client**: Enforces `http`/`https`, blocks literal private/loopback/CGNAT/Fake-IP addresses and internal hostnames, prevents DNS Rebinding (skipping `0.0.0.0`/`::`, allowing `198.18.0.0/15` and `fc00::/18` Fake-IP ranges unless strict mode is set), caps redirects at 5 hops, and strips sensitive headers across origins (see [Security Model](/en/reference/security)).
- **Cover Fetch Rate Limit & Validation**: Max `2` concurrent fetches, token bucket defaulting to `1 req/s` (burst `2`), `singleflight` deduplication; `10 MiB` per-cover limit with JPEG/PNG/WebP/GIF magic-byte validation; cache paths locked inside `<DataDir>/thumbnails/extmeta/`.
- **Negative Cache & Circuit Breaker**: `404` responses or non-image payloads enter a **`5-minute`** negative cache. Upstream `403` / `429` / `503` trips an exponential-backoff circuit breaker cooling down **`30s → 60s → 180s → 10m` (capped)**, resetting once `200 OK` returns.
- **Metered Cellular Guard**: On Android's embedded server, manual syncs over cellular return `409 CELLULAR_CONFIRM_REQUIRED` requiring explicit confirmation (`allowCellular: true` or `?allow_cellular=1`); scheduled syncs skip automatically, and multi-package syncs re-check before each package. Local web uploads and `localPath` mounts are exempt.

## Related Pages

- [Metadata Scraping Center](/en/manual/admin/metadata)
- [AI Agent API & Feedback Contract](/en/reference/agent-api)
- [Security Model, SSRF & Migration Safety](/en/reference/security)
- [Metadata Scraping Chain Guide](/en/guide/metadata-scraping)
