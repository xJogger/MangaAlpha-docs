---
title: "Storage Sources Management"
description: "Read-only onboarding rules for all MangaAlpha storage backends: 115 Cloud, Local / SMB, multi-account WebDAV, Google Drive hybrid source, universal Rclone Crypt transparent decryption, remote MangaAlpha & Suwayomi nested mounts, and CloudDrive2 real-time push subscriptions."
---

# Storage Sources Management

<PageMetaBar role="Primary Admin" entry="/admin" since="v2.0.0 (expanded in v4.10.0)" />

MangaAlpha unifies **115 Cloud**, **Server Local / SMB Mount Directories**, **WebDAV (CloudDrive2 / OpenList / NAS)**, and **Google Drive Direct Hybrid Sources** (all four physical sources optionally support a transparent **`Rclone Crypt`** read-only decryption layer), alongside **same-family `MangaAlpha` & `Suwayomi` remote nested virtual mount sources**. Regardless of which source you connect, the server enforces two foundational invariants:

1. **Strictly Read-Only Access**: MangaAlpha never uploads, deletes, moves, or renames anything on your cloud drive, upstream server, or local disks, keeping source comic files 100% untouched.
2. **Zero Implicit Unpacking & Zero Cold-Stage Page Fetching**: directory scanning and bookshelf browsing read only filenames, folder hierarchy, file sizes, and metadata snapshots—never opening archive interior bytes or fetching remote pages proactively. Bytes and remote pages are fetched on demand only when a reader opens pages, an admin triggers explicit maintenance, or a Kobo KePub conversion is requested.

## Storage Backend Comparison

| Storage Backend | Provider Type | Read Method | Range / Page Cache | Key Protection Mechanisms |
| --- | --- | --- | --- | --- |
| 115 Cloud | `115` | 115 Open API `downurl` + HTTP `Range` | Enabled (chunked by `range_block_size`) | Rate limiting, `downurl` TTL cache, empty-root deletion guard, `Rclone Crypt` support, `501` if upstream lacks Range |
| Local / SMB | `local` | Native `*os.File` `io.ReaderAt` random reads | Auto-bypassed (caches ciphertext blocks when Crypt enabled) | Reuses `DirEntry.Info()` to cut `stat` overhead, ignores junk files, empty-mount guard, `Rclone Crypt` support |
| WebDAV | `webdav` | `PROPFIND` + HTTP `Range` streaming | Enabled (chunked by `range_block_size`) | Per-account token bucket, transient / `429` / `5xx` backoff retries, Range preserved across redirects, empty-root guard, `Rclone Crypt` support |
| Google Drive (`v4.10.0`) | `gdrive` | `rclone` `drive` `ListR` scan + `fileId` `O(1)` Range reads | Enabled (chunked by `range_block_size`) | Read-only `drive.readonly` scope, single SQLite `TokenStore` singleflight refresh, dual-channel limiter, `netguard` client, skips Google Docs, `Rclone Crypt` support |
| Same-Family MangaAlpha Mount (`v4.10.0`) | `remote_ma` | Paginated `snapshot` incremental mirror + SSE + on-demand page & `/file` passthrough | Enabled (on-demand proxied pages cached in local LRU) | 3-tier upstream gate (master switch + `can_mount`), downstream admin-only, excluded from Union, local-only progress, zero-storage upstream `/unlock` password proxy, `X-MA-Instance-ID` / `X-MA-Mount-Chain <= 3` |
| Suwayomi Mount (`v4.10.0`) | `suwayomi` | Single-batch GraphQL metadata + on-read `fetchChapterPages` + low-priority streaming `.cbz` | Enabled (on-demand proxied pages cached in local LRU) | Never calls `fetchChapterPages` during scan/poll, excluded from Union, assignable to sub-accounts, multi-scanlator coexistence, Bangumi serialized episode tracking, cross-origin redirect header stripping |

<ThemedShot id="admin-sources" alt="Storage Sources tab in Admin Panel" caption="The Storage Sources tab centrally manages 115 Open Platform tokens, Local / SMB mount notes, and multiple WebDAV accounts." />

## 115 Cloud Onboarding & Authorization

### 1. Obtaining 115 Open Platform Tokens

1. Open the [OpenList Authorization Tool](https://api.oplist.org/) and authorize 115 Cloud via OAuth2 QR scan or login.
2. Check **Use parameters provided by OpenList** to generate your `Refresh Token` and `Access Token`.
3. Sign in to the MangaAlpha Admin Panel, open **Storage Sources → 115 Open Platform Tokens**, paste your `Refresh Token` (`Access Token` optional), and save to validate.
4. For detailed token steps and parameters, consult the [OpenList 115 Driver Documentation](https://doc.oplist.org/guide/drivers/115_open).

::: warning Credential Security Notice
115 Tokens are highly sensitive secrets stored solely in local SQLite. Never paste `Refresh Token`, `Access Token`, or short-lived `downurl` links into public issues, screenshots, or logs. Standard GET admin endpoints (such as `/admin/api/settings`) and diagnostic exports never expose raw credentials.
:::

### 2. Directory Traversal & Streaming Behavior

- **Stable Library / Series / Book IDs**: retains full compatibility with `v1.x` `id.Library` / `id.Series` / `id.Book` derivation formulas, preserving library IDs, reading progress, archive indexes, and cover caches across in-place upgrades and migrations.
- **Paginated Traversal & Empty-Root Guard**: scans paginate automatically across large 115 directories; if the root folder unexpectedly returns zero items while books already exist in SQLite, the scanner aborts without wiping the library.
- **HTTP Range Boundaries**: pulls remote bytes according to `api_rate_per_second` (default `1 req/s`), `downurl_ttl_seconds` (default `1200` seconds), and `range_block_size` (default `1 MiB`). If an upstream `downurl` does not support HTTP `Range`, the server refuses to silently download the whole archive and returns `501 RANGE_NOT_SUPPORTED`.

## Local Disk & SMB Mount Directories

Local storage (`local`) requires no pre-configured credential account—enter any path visible to the server directly when creating a library.

### Common Mount Path Examples

- **Native Linux**: mount your NAS share on the host via `cifs` (e.g., `/share/manga`), then enter `/share/manga` when creating the library.
- **Docker**: bind-mount the host directory read-only (`:ro`) into the container (e.g., `-v /share/manga:/manga:ro`), then enter `/manga` in the Admin Panel.
- **Windows**: supports local drive letters (`D:\Manga`), mapped network drives (`Z:\Manga`), and UNC paths (`\\nas\manga`).
- **Android Local Embedded Server Mode**: authorize device folders through the Android Storage Access Framework (SAF) picker — see [Official Android Client](/en/clients/android).

### Performance & Mount Safety

- **Zero-Cache Direct Random Reads**: archive reads call `*os.File`'s native `io.ReaderAt` to seek byte offsets directly, **automatically skipping the Range disk cache** so local and LAN SMB files are never copied redundantly into cache folders.
- **Reduced SMB Metadata Amplification**: directory scans reuse `DirEntry.Info()` stats wherever available to cut extra network `stat` calls, while filtering out OS junk files automatically.
- **Empty-Mount Anti-Wipe Guard**: if an SMB share disconnects or a NAS goes temporarily offline causing the root path to return `0` entries while the database already holds books for that library, the scanner aborts immediately to protect indexes and reading progress.

## Multi-Account WebDAV (CloudDrive2 / OpenList / NAS)

MangaAlpha allows adding multiple independent WebDAV accounts to connect different cloud aggregators or NAS WebDAV servers side by side.

### Typical Default WebDAV Endpoints

| Service | Common Default WebDAV Root URL | Notes |
| --- | --- | --- |
| CloudDrive2 | `http://<server-ip>:19798/dav` | Commonly mounts 115, Aliyun Drive, and other cloud drives as standard WebDAV |
| OpenList | `http://<server-ip>:5244/dav` | Exposes multiple cloud backends via unified WebDAV |
| Synology / Nextcloud / Self-Hosted NAS | Use your server's configured WebDAV port and path | Check self-signed TLS option for LAN self-signed HTTPS certificates |

### Rate Limiting, Backoff Retries & Compatibility

- **Unified Token-Bucket Rate Limit**: configure a per-account request rate cap where **a single token bucket governs both directory traversal (`PROPFIND`) and page byte fetches (`FetchRange`)**. For cloud drive proxies, setting the limit to **`2 ~ 4 req/s`** helps avoid triggering upstream anti-abuse throttling.
- **Transient Fault & `429` / `5xx` Backoff**: built-in bounded exponential backoff recovers smoothly from transient network blips, upstream `429` throttling, and temporary `5xx` responses during large scans and reading sessions.
- **Redirect Safety & `Range` Preservation**: preserves `Range` headers across `30x` redirects while stripping origin credentials automatically on cross-host redirects.
- **Anomaly Guards**: calibrates zero-size file anomalies, prevents empty-root accidental wipes, and returns `501 RANGE_NOT_SUPPORTED` if upstream does not support HTTP Range.
- **Co-Located Android Tip**: when running both CloudDrive2 and MangaAlpha Local Server Mode on the same Android device, set both apps to **Unrestricted** battery background usage to prevent Android power management from interrupting long scans or reading sessions.

<ThemedShot id="admin-webdav-create" alt="Add WebDAV Storage Account modal" caption="Clicking + Add WebDAV Account opens the configuration modal for endpoint URL, credentials, request rate limit, self-signed TLS, and connection testing before saving." />

## Google Drive Direct Hybrid Source (`gdrive`, added in `v4.10.0`)

Add one or more Google Drive accounts under **Admin → Storage Sources → Google Drive Accounts**, powered by a pure-Go embedded `rclone` drive backend (no external `rclone` binary, zero `rclone.conf` files, zero network calls at startup):

- **Dual Onboarding Flows**: Authorize via your own Google Cloud `client_id` / `client_secret` web OAuth flow, or paste Token JSON generated by local `rclone authorize "drive"`. Strictly requests read-only `drive.readonly` scope, refreshes tokens via a single SQLite `TokenStore` with `singleflight` deduplication, and never returns plaintext credentials in API responses.
- **Per-Account Outbound Proxy Switch (Enabled by Default)**: The Add / Edit Google Drive Account modal includes **`Use outbound proxy configured on the Metadata Scraping page`** (enabled by default, paired with a `Proxy` / `Direct` badge on the account card). When an outbound proxy is configured on the Metadata Scraping page, web OAuth token exchange/refresh, connection tests, directory browsing/scans, and streaming book reads automatically route through that proxy; when no proxy is configured or you manually uncheck the option, connections go direct (ideal for overseas servers or transparent gateway environments).
- **Read/Write Separated Pipeline**: Scans lazily invoke `drive` `ListR` to enumerate directories in batches while skipping Google Docs native files; page reads completely skip directory-tree resolution and stream directly by persisted `fileId` (with `X-Goog-Drive-Resource-Keys` support) via `internal/netguard` and a per-account dual-channel token bucket over HTTP `Range`.

## Universal `Rclone Crypt` Transparent Read-Only Decryption (added in `v4.10.0`)

Any physical library (`local`, `115`, `webdav`, `gdrive`, or physical member of a Union Library) can enable transparent decryption by expanding the collapsed **Rclone Crypt Transparent Decryption** section inside the Create / Edit Library modal:

- **Encoding & Password Compatibility**: Supports standard rclone `base32` as well as OpenList Crypt `base64` and `base32768` filename encodings, and accepts plaintext, `rclone obscure`, and OpenList `___Obfuscated___` passwords (with independent salt/password2 clearing).
- **Zero Implicit Unpacking & Ciphertext-Only Cache**: Scans decrypt folder/file names solely in memory (applying Unicode `NFC` normalization to eliminate macOS `NFD` kana scraping drift), deferring `rawSize <= 32` cold-mount entries until the first real read to calibrate underlying byte length. Page reading runs `DecryptDataSeek` purely in memory above the `1 MiB` ciphertext block disk cache — **100% of cached bytes on disk remain ciphertext**. Virtual mount sources (`remote_ma` / `suwayomi`) and real-time file watching are safely guarded against incompatible `Crypt` toggles.

## Remote Nested Mount Accounts: `remote_ma` & `suwayomi` (added in `v4.10.0`)

Manage same-family `MangaAlpha` instances and `Suwayomi` upstream accounts under **Admin → Storage Sources → Remote Mount Accounts** (including pre-save connectivity tests and live remote library/category pickers). Both remote mount backends operate strictly as **second-class read-only virtual libraries** (excluded from Union Libraries, with no progress write-back):

- **Same-Family `MangaAlpha` (`kind = mangaalpha`)**: Enter the upstream URL and credentials (`api_key`, `bearer`, or `basic`). Upstream follows a three-tier polite authorization flow: a global master switch in System Settings (default off, returning `403 REMOTE_MOUNT_DISABLED` on `/api/v1/mount/*`; once enabled, the primary admin can export physical libraries), per-user dual checkboxes in **Users** requiring explicit `can_mount` authorization for regular accounts (see [Multi-User Management & Permissions](/en/manual/admin/users)), and a read-only reverse summary badge on physical library cards. Syncs incrementally via `/api/v1/mount/libraries/{id}/snapshot?cursor=` and SSE events while keeping **reading progress strictly local** (zero write-back to upstream). The **sole write-back exception** is encrypted archive unlocking: entering a password downstream proxies directly to upstream `/api/v1/books/{id}/unlock` (rate-limited at `10` req/min per account) and refreshes local `page_count` with zero local password storage. Single-volume `/api/v1/books/{id}/file` streams passthrough from upstream (`HEAD /file` performs zero page fetches). Downstream `remote_ma` libraries are **Primary Admin only** and cannot be shared with regular sub-accounts. Built-in `X-MA-Instance-ID` prevents self-mounting and `X-MA-Mount-Chain` (`<= 3` hops) blocks mount loops.
- **`Suwayomi` (`kind = suwayomi`)**: Supports `none`, `basic`, `simple_login` (auto cookie re-login), and `bearer` (GraphQL JWT refresh) authentication, mounting either a specific `category:<id>` or `all` in-library titles. Scans and low-frequency polling issue pure metadata GraphQL queries and **never call `fetchChapterPages` proactively**; multiple scanlators coexist as `[<scanlator>] <chapterName>`; pages are fetched on demand into the local LRU cache only when a reader opens a chapter; single-volume `/api/v1/books/{id}/file` streams pages via a low-priority rate-limited lane into an uncompressed `zip.Store` `.cbz` (`HEAD /file` performs zero page fetches); self-hosted `suwayomi` libraries can be granted to downstream regular sub-accounts in **Users**.
- **Pinned-Origin Network Guard (`NewPinnedOriginClient`)**: Permits admin-configured LAN / NAS / Tailscale addresses (with optional self-signed TLS) while permanently blocking `169.254.0.0/16` and `fe80::/10` metadata ranges, rejecting cross-origin or downgrade redirects on control APIs, and stripping auth headers on cross-origin media redirects.

## CloudDrive2 Real-Time Change Subscription (added in `v4.5.1`)

At the bottom of **Storage Sources**, a collapsed **CloudDrive2 Real-Time Subscription** card lets you enter your CloudDrive2 endpoint and an API Token granted the `Push Messages` permission. After testing connectivity, you can inspect CD2 mount points and map CD2 virtual path prefixes to target physical libraries in MangaAlpha (supporting `115`, `local`, and `webdav` physical libraries; union libraries are automatically excluded and refreshed automatically after ingest). The token is stored in an isolated secret key and never echoed back, and editing the host URL requires re-entering the token to prevent credential exfiltration. See [Real-Time File Watch & CloudDrive2 Guide](/en/guide/realtime-watch) for full setup, reverse-proxy settings, and event boundaries.

## Related Pages

- [Real-Time File Watch & CloudDrive2 Guide](/en/guide/realtime-watch)
- [Libraries & Scheduled Pipelines](/en/manual/admin/libraries)
- [Cache & System Settings Dictionary](/en/manual/admin/settings)
- [System Architecture & Performance](/en/reference/architecture)
- [Official Android Client](/en/clients/android)
