---
title: "Storage Sources Management"
description: "Read-only onboarding rules for all three MangaAlpha storage backends: 115 Cloud Open Platform OAuth streaming, Local / SMB direct random I/O with mount guards, multi-account WebDAV with backoff throttling, and CloudDrive2 real-time push subscriptions."
---

# Storage Sources Management

<PageMetaBar role="Primary Admin" entry="/admin" since="v2.0.0" />

MangaAlpha unifies **115 Cloud**, **Server Local / SMB Mount Directories**, and **WebDAV (CloudDrive2 / OpenList / NAS)** behind a single storage abstraction layer. Regardless of which source you connect, the server enforces two foundational invariants:

1. **Strictly Read-Only Access**: MangaAlpha never uploads, deletes, moves, or renames anything on your cloud drive or local disks, keeping source comic files 100% untouched.
2. **Zero Implicit Unpacking**: directory scanning and bookshelf browsing read only filenames, folder hierarchy, file sizes, and modification times—never opening or downloading archive interior bytes proactively. Bytes are fetched on demand only when a reader opens pages, an admin triggers explicit maintenance, or a Kobo KePub conversion is requested.

## Storage Backend Comparison

| Storage Backend | Provider Type | Read Method | Range Disk Cache | Key Protection Mechanisms |
| --- | --- | --- | --- | --- |
| 115 Cloud | `115` | 115 Open API `downurl` + HTTP `Range` | Enabled (chunked by `range_block_size`) | Rate limiting, `downurl` TTL cache, empty-root deletion guard, `501` if upstream lacks Range |
| Local / SMB | `local` | Native `*os.File` `io.ReaderAt` random reads | Auto-bypassed (zero duplicate disk writes) | Reuses `DirEntry.Info()` to cut `stat` overhead, ignores junk files, empty-mount guard |
| WebDAV | `webdav` | `PROPFIND` + HTTP `Range` streaming | Enabled (chunked by `range_block_size`) | Per-account token bucket, transient / `429` / `5xx` backoff retries, Range preserved across redirects, empty-root guard |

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

## CloudDrive2 Real-Time Change Subscription (added in `v4.5.1`)

At the bottom of **Storage Sources**, a collapsed **CloudDrive2 Real-Time Subscription** card lets you enter your CloudDrive2 endpoint and an API Token granted the `Push Messages` permission. After testing connectivity, you can inspect CD2 mount points and map CD2 virtual path prefixes to target physical libraries in MangaAlpha (supporting `115`, `local`, and `webdav` physical libraries; union libraries are automatically excluded and refreshed automatically after ingest). The token is stored in an isolated secret key and never echoed back, and editing the host URL requires re-entering the token to prevent credential exfiltration. See [Real-Time File Watch & CloudDrive2 Guide](/en/guide/realtime-watch) for full setup, reverse-proxy settings, and event boundaries.

## Related Pages

- [Real-Time File Watch & CloudDrive2 Guide](/en/guide/realtime-watch)
- [Libraries & Scheduled Pipelines](/en/manual/admin/libraries)
- [Cache & System Settings Dictionary](/en/manual/admin/settings)
- [System Architecture & Performance](/en/reference/architecture)
- [Official Android Client](/en/clients/android)
