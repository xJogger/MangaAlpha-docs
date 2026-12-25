---
title: Third-Party Komga Clients Guide
description: Connect Koharia (Android), Mihon (Android), KMReader (iOS / macOS / Android), and standard Komga REST v1/v2 clients (Komikku, Panels, Aidoku, Paperback, etc.) to MangaAlpha — URLs, authentication, reading direction sync, and compatibility notes.
---

# Third-Party Komga Clients Guide

<PageMetaBar role="All Users" entry="/api/v1 · /api/v2" since="v2.0.0" />

MangaAlpha natively implements the Komga REST API (`/api/v1/*` and `/api/v2/*`) and Komga SSE event stream, working out of the box with verified clients including **Koharia (Android)**, **Mihon (Android, Komga extension)**, and **KMReader (iOS / macOS / Android)**, as well as any third-party client supporting standard Komga REST v1/v2 (such as Komikku, Panels, Aidoku, and Paperback).

::: tip Client Selection Recommendation
On Android phones, tablets, and open Android E-Ink devices, we recommend the [Official Android Client](/en/clients/android), which bundles a 1:1 Mihon native reader, shared pure B&W native E-Ink bookshelf, and full Bangumi multi-version shelf. Kobo and KOReader users should refer to [Kobo Sync & `/kobo-send`](/en/clients/kobo) and [E-Ink Ecosystem & Dual-Endpoint OPDS](/en/clients/eink-and-opds).
:::

## Server URL & Authentication

### 1. Server URL Format

When adding a new Komga source or server in any third-party client, enter your MangaAlpha root URL (do **not** append `/opds` or `/api`):

- **Direct LAN**: `http://<server-ip>:25600`
- **Public HTTPS (Recommended)**: `https://<your-domain>` (see [Reverse Proxy & HTTPS](/en/guide/reverse-proxy))

### 2. Authentication Methods

| Auth Method | Supported Clients & Setup | Security & Performance |
| --- | --- | --- |
| **HTTP Basic Auth** | Enter your MangaAlpha username and password directly in the client (supported by Mihon Komga extension, Koharia, and nearly all third-party Komga clients) | The server maintains a short-lived in-memory credential digest cache so concurrent image bursts do not repeatedly pay `argon2id` hashing overhead, backed by per-IP + per-account brute-force rate limiting |
| **`X-API-Key` / `Bearer` Token** | Generate a personal API Key under [Account Settings](/en/manual/account/api-and-bangumi) and send `X-API-Key: <API_KEY>` or `Authorization: Bearer <API_KEY>` in clients supporting API key headers | Only the `SHA-256` digest is stored in SQLite; supports per-device labels and independent revocation; resetting your password automatically revokes old keys |

## Core Protocol Compatibility Features

MangaAlpha implements the following Komga compatibility capabilities tailored to real-world third-party clients:

- **Site-Wide 13-Character Short IDs (`v4.7.1`)**: Series, books, libraries, and other resources use Komga-style 13-character uppercase TSID short IDs, eliminating the iOS/macOS `255`-byte local cache filename errors and reader-settings save failures previously caused by long path-encoded IDs. Legacy long-ID bookmarks automatically `307` redirect and preserve existing reading progress.
- **5-Mode Reading Direction Sync (`readingDirection`, `v3.6.2+`)**:
  - Supports all 5 standard Komga series directions: `""` (unset, follows reader default; Komga API also accepts `null` to clear), `RIGHT_TO_LEFT` (Japanese manga), `LEFT_TO_RIGHT`, `VERTICAL`, and `WEBTOON`, alongside the `readingDirectionLock` lock flag.
  - Bangumi offline scraping and backfill infer and persist explicit directions from stored signals (e.g., Japanese/HK/TW tankobon, webtoons, Western comics), enabling automatic direction switching in clients like **Koharia** and returning the `X-FK115-Reading-Direction-Explicit: 1` response header.
- **Series Volume Metadata Aggregation (`booksMetadata`, `v3.6.0+`) & Book Tags Endpoint (`v4.7.1`)**: Series responses automatically aggregate authors, tags, earliest valid release date, and first non-empty volume summary across child volumes. Series tag filters also match volume tags, and `GET /api/v1/tags/book` exposes the full book-tag listing.
- **Search, Two-Tier Sorting & Cold-Book Live Notifications (`v4.7.1` Hardened)**: Includes a recursive-descent query parser supporting `(<q>) OR tag:(<q>)`, `AND`/`OR`/`NOT` boolean queries, `sort=relevance`, paginated authors endpoints, and OpenCC `4,543`-group Traditional/Simplified/Japanese Kana & variant folding (draining the full-text index queue before scans and scrapes complete so newly scanned books are immediately searchable). Unified two-tier sorting (**ingest/update batch first, file timestamp tie-breaker within the same batch**) applies across series, latest books, and readlists to prevent corrupted timestamps from scrambling order. Cold books emit live sync notifications after lazy page-count indexing.
- **End-to-End Client Compatibility Fixes (`v4.7.1`)**: Fixed false `403` blocks on read-only search behind reverse proxies or IPv6, `504` timeouts on large-library tag endpoints, negative-page out-of-bounds errors on author listings, stale cookies shadowing fresh credentials, oversized pagination truncation, missing standard fields in library responses, and direct chapter reads against hidden libraries.
- **Incremental Sync & Real-Time SSE**: Supports 90-day read-progress reset tombstones (`book_read_progress_tombstones`), HTTP `gzip` compression, and Komga SSE event streams mounted at both `/sse/v1/events` and `/api/v1/sse/v1/events` (sending `: keepalive` heartbeats every `25` seconds).
- **One-Shot Compatibility**: Single-volume one-shots retain distinct series IDs, book IDs, and standard Komga REST access semantics and permission checks.

## Client-Specific Setup Notes

### Mihon (Android & Forked Extension Clients)

1. Install the **Komga** extension in Mihon.
2. Enter your MangaAlpha server URL and personal username/password (HTTP Basic Auth).
3. Behind a public HTTPS reverse proxy, ensure `Host` and `X-Forwarded-Proto` are forwarded accurately and **never** enable CDN or reverse-proxy edge caching on `/api/*`.
4. If an administrator changes your library whitelist or you toggle NSFW visibility, manually refresh the catalog or clear the client's image cache so updated entries load cleanly.
5. **Upgrading from `v4.6.0` or earlier to `v4.7.1+`**: If older Mihon / Komikku library entries need rebinding to the new 13-character short IDs, run the client's built-in **same-source migration** for a lossless transition.

### Koharia (Android)

1. Add a Komga server in [Koharia](https://github.com/Mister-album/Koharia) using your root URL (e.g., `http://<server-ip>:25600`) and username/password or personal API Key.
2. Take advantage of automatic `readingDirection` sync for Japanese RTL manga and webtoons; on E-Ink devices, enable Koharia's no-animation mode if preferred.
3. Behind Nginx, Caddy, or Nginx Proxy Manager, follow [Reverse Proxy & HTTPS](/en/guide/reverse-proxy) to disable buffering on `/api/v1/sse/` and raise read timeouts (e.g., `3600s`) so SSE streams do not disconnect frequently.

### KMReader (iOS / macOS / Android — Full `v4.7.1` Short-ID Support)

1. Install **KMReader** on iOS, macOS, or Android, add a Komga server, and enter your MangaAlpha root URL (e.g., `https://<your-domain>` or `http://<server-ip>:25600`) plus your username and password.
2. `v4.7.1`'s migration to Komga-style 13-character uppercase TSID short IDs completely eliminates the `255`-byte cache filename errors and reader-settings save failures on iOS/macOS, while adding `GET /api/v1/tags/book` and live notifications after lazy cold-book indexing. After upgrading from an older server release, run a **one-time catalog resync** inside KMReader to pick up the short IDs.
3. Continues full compatibility established in `v4.1.0` / `v4.5.1`, including `/api/v1/books/latest`, `/api/v1/libraries/{libraryId}`, `/api/v1/{series,books}/{id}/thumbnails`, `/api/v1/oauth2/providers`, `/api/v1/age-ratings`, `DELETE /api/v1/client-settings/user` with `kmreader.*` keys, multi-field `sort`, `complete` / `ageRating` / `readDate` filters, and PDF `mediaProfile="PDF"`.
4. **Anti-Poison Cover Caching & Singleflight Auth**: Standard `/thumbnail` returns `404` when no cover exists (`503` + `Retry-After` while warming in the background) so KMReader's disk cache never locks a gray placeholder for 7 days; volumes without standalone covers reuse cached series covers without unpacking archives. Concurrent Basic Auth verifications coalesce via singleflight, the Komga v2 current-user endpoint issues per-device sliding 30-day `X-Auth-Token` tokens, and creating Komga API keys allows duplicate labels without re-login errors.
5. ::: tip Switching Backends on the Same Domain
   If KMReader previously connected to another Komga server at the exact same domain or address (for example, migrating from upstream Komga to MangaAlpha), **remove the old server connection and add it fresh** so stale local caches and catalog IDs do not collide or break incremental sync.
   :::

### Other Standard Komga REST v1/v2 Clients

Other clients implementing standard Komga REST v1/v2 (including Komikku, TachiManga, Panels, Aidoku, and Paperback) connect using the same root URL, `UserScope` permission boundaries, and Basic Auth / `X-API-Key` credentials — no special compatibility flag required. `v4.7.1` also resolved proxy/IPv6 read-only search `403` errors, large-library tag `504` timeouts, stale-cookie credential shadowing, negative-page errors, and oversized pagination truncation across Komikku, Mihon, and TachiManga.

## Read-Only Access, Zero Implicit Unpacking & Web Differences

- **Read-Only Libraries & Strict Isolation**: Third-party clients can only read titles inside their authorized library whitelist and can never modify source files on disk or cloud storage. Empty whitelists fail closed with empty results. Regular users see NSFW titles only when both the administrator enables `allow_nsfw` and the user enables NSFW display under `/account`.
- **Cold Covers & Zero Implicit Unpacking**: Browsing lists strictly obeys zero implicit archive unpacking. When third-party clients request an uncached external cover (without the web-only `defer=1` flag), the server waits up to `4s` in the foreground, returning `503` on timeout while continuing the background fetch for up to `20s`, or `404` when no cover exists (preventing long-term client caching of gray placeholders). Page thumbnails (`/pages/{n}/thumbnail`) return compressed output only when an existing cover or page cache hits, otherwise returning `404` without unpacking archives.
- **Low-Bandwidth Pages & Lossless `/raw`**: When personal or server-enforced low-bandwidth mode is active, regular page endpoints serve resized compressed images; request `/api/v1/books/{bookID}/pages/{pageNumber}/raw` whenever lossless originals are needed.
- **Bangumi Grouping vs. Raw Series IDs**: The web bookshelf and official Android bookshelf can merge duplicate titles and cross-library editions by Bangumi ID, whereas standard Komga v1/v2 API and OPDS endpoints always expose and track progress against underlying **original series IDs** to preserve stable third-party data structures and accurate progress alignment.

## Related Pages

- [Official Android Client](/en/clients/android)
- [E-Ink Ecosystem & Dual-Endpoint OPDS](/en/clients/eink-and-opds)
- [API Keys & Bangumi Tracking](/en/manual/account/api-and-bangumi)
- [Reverse Proxy & HTTPS](/en/guide/reverse-proxy)
- [System Architecture & Performance](/en/reference/architecture)
