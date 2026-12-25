---
title: "Storage Sources & Union Libraries"
description: "Connect local disks / SMB shares, 115 Cloud Drive, and WebDAV (CloudDrive2 / OpenList / NAS), and unify multi-replica libraries with failover using OverlayFS-style layered union libraries."
---

# Storage Sources & Union Libraries

<PageMetaBar role="Admins" entry="/admin (Storage Sources / Libraries)" since="v3.0+" />

MangaAlpha supports four library types (`provider_type`): three physical storage sources — **`local`** (local disk / SMB), **`115`** (115 Cloud Drive), and **`webdav`** (WebDAV) — plus logical merged **`union`** libraries (layered overlay libraries). All storage sources remain strictly **read-only** and enforce the Zero Implicit Unpacking invariant.

---

## 1. Connecting the Three Physical Storage Sources

### 1. Local Disk & SMB Mounted Directories (`local`)

No pre-configured storage account is needed. Go directly to **Admin → Libraries**, add a new library, and enter its path:

- **Linux / NAS**: Mount your SMB share on the host via `cifs` (for example `/share/manga`).
- **Windows**: Supports mapped drive paths (such as `Z:\Manga`) and UNC network paths (such as `\\nas\manga`).
- **Docker**: Mount host paths read-only using `-v /host/path:/container/path:ro`, then enter the container path.
- **Android embedded local server**: In **Admin → Libraries → Local**, tap **Select Phone Folder** to grant access via Android SAF (if permission is revoked later, simply re-select the same folder to restore it).

**Read & protection characteristics**:
- **Native random-access reads**: Reads local and SMB files directly via `*os.File` (`io.ReaderAt`) and **automatically bypasses the Range block disk cache**, avoiding redundant disk writes.
- **SMB performance optimizations**: Reuses `DirEntry.Info()` during scans to avoid extra SMB `stat` calls and automatically ignores OS junk files.
- **Empty mount-point deletion guard**: If a scan sees `0` entries in the root directory while the library already holds existing book records, MangaAlpha aborts committing the scan so a disconnected SMB mount or unmounted Docker volume never wipes your library or reading progress.

### 2. 115 Cloud Drive (`115`)

1. Open the [OpenList OAuth Tool](https://api.oplist.org/), select **115 Cloud Drive** OAuth2 login, and check the option to use OpenList-provided parameters to obtain your `Refresh Token` and (optional) `Access Token`. See the [OpenList 115 Auth Guide](https://doc.oplist.org/guide/drivers/115_open) for details.
2. Go to **Admin → Storage Sources → 115 Open Platform Token**, paste, save, and verify the token (never share it publicly or commit it to a repository).
3. In **Libraries**, create a new `115` library, select or enter the target cloud folder CID, and start scanning.

**Read & compatibility characteristics**:
- Traverses folders via the 115 Open API, fetches short-lived `downurl` links on demand during reading (default cache TTL `1200` seconds; default API rate `1` req/s), and streams pages through the HTTP `Range` block disk cache.
- If an upstream `downurl` does not support HTTP `Range`, MangaAlpha explicitly returns `501 RANGE_NOT_SUPPORTED` instead of silently downloading the entire archive.
- In-place upgrades from `v1.x` **preserve 100% of existing library IDs, series records, reading progress, archive indexes, and cover caches**.

### 3. WebDAV (CloudDrive2 / OpenList / NAS, `webdav`)

Configure one or more WebDAV accounts under **Admin → Storage Sources**, then select an account and specify the remote folder path under **Libraries**:

| Common Server | Default WebDAV Root URL Example | Recommended Rate Limit |
| --- | --- | --- |
| **CloudDrive2** | `http://<IP>:19798/dav` | `2 ~ 4` req/s |
| **OpenList** | `http://<IP>:5244/dav` | `2 ~ 4` req/s |
| **Synology / Nextcloud / Standard NAS** | Use your server's actual WebDAV URL | Tune to storage array capacity (`0` for unlimited, or a custom rate) |

**Stability & rate-limit protection**:
- **Dual-channel token bucket**: A WebDAV account's rate limit governs both directory listing (`PROPFIND`) and on-demand page reads (`FetchRange`), protecting cloud-backed mounts from throttling.
- **Transient-error & empty-root protection**: Built-in bounded backoff retries for transient drops and `429` / `5xx` responses, `Range` header preservation across redirects with cross-host credential stripping, size calibration when reported file size is `0`, empty-root deletion protection, and optional self-signed TLS certificate tolerance.

### 4. Directory Organization: Standard Series vs. One-Shots

Organize your main library with one dedicated subfolder per multi-volume series, and manage standalone one-shots or artbooks using a dedicated `_oneshots` subfolder or library-wide one-shot mode (`oneShot`):

<ThemedDiagram
  id="storage-layout"
  light="/diagrams/storage-layout-light.svg"
  dark="/diagrams/storage-layout-dark.svg"
  :width="1180"
  :height="520"
  alt="Comparison of standard multi-volume series directory layout and one-shot directory layouts"
  caption="Left: standard one-folder-per-series layout (with automatic parent fallback for edition subfolders like 台版 / 单行本 / 番外篇); Right: three flexible one-shot recognition layouts."
/>

---

## 2. OverlayFS-Style Layered Union Libraries (`union`)

When the same manga collection spans multiple sources — for example, high-resolution uncensored editions on local SSD/NAS combined with complete runs or backups on 115 or WebDAV — create a **Union Library (`union`)** to stack multiple physical libraries by priority into one logical library.

<ThemedDiagram
  id="union-overlay"
  light="/diagrams/union-overlay-light.svg"
  dark="/diagrams/union-overlay-dark.svg"
  :width="1140"
  :height="540"
  alt="OverlayFS-style layered union library architecture diagram"
  caption="Physical member libraries stack by normalized relative path: upper layers override duplicate volumes, missing volumes complement across layers, failures fail over seamlessly, and reading progress syncs bidirectionally back to underlying books."
/>

### How Union Libraries Work

1. **Normalized relative-path alignment**: Each physical member library computes normalized relative paths from its own `root_path` / `root_cid` to align matching series folders and volume files across layers (persisted in `union_layers`, `union_series_sources`, and `union_book_sources`).
2. **Volume-level complementary merging & upper-layer override**:
   - **Complementary merging**: When different layers contain different volumes of the same series, the union library presents them together as a single complete series.
   - **Upper-layer precedence & transparent failover**: When multiple layers hold the same relative path, the higher-priority layer wins. If the preferred layer temporarily fails to read (e.g., cloud throttling or temporary mount drop), MangaAlpha transparently falls back down the stack to lower-layer replicas.
3. **Physical member isolation & serialized union refresh**:
   - Physical libraries belonging to a union library are automatically hidden from the web bookshelf, Komga clients, and OPDS so duplicate series never clutter your shelves.
   - After any member physical library finishes scanning, MangaAlpha queues a serialized union refresh (`trigger_type='union_refresh'`) in `scanner.Manager` to silently update parent union libraries. When multiple member libraries are queued back-to-back, the refresh coalesces and runs only once after the final member finishes.
   - Large incremental refreshes exceeding `1000` changes are automatically chunked into short batched write transactions to avoid long database write locks.
4. **Bidirectional progress writeback & lossless teardown (hardened in `v4.4.0`)**:
   - Reading progress, completion states, and progress-reset tombstones recorded in a union library sync bidirectionally back to the corresponding underlying physical books. PDF indexes and render caches are maintained per physical replica.
   - When deleting a union library, removing a member source, updating collections/readlists, or migrating series ownership, MangaAlpha losslessly writes back user-maintained **collections, readlists, manually locked metadata fields (never overwriting existing locks on standalone sources), manual/Agent scraping bindings, one-shot overrides, and manual/imported covers** to the underlying physical libraries so dismantling or reordering layers never loses data.
5. **One-shot regrouping & NSFW inheritance**:
   - Changing a union library's one-shot rules or `_oneshots` folder name supports in-place regrouping while migrating existing reading progress, metadata, and NSFW flags.
   - If a series is marked NSFW in any underlying physical source, the union series conservatively inherits `is_nsfw = 1`.

---

## 3. Daily Library Management & One-Click Hide

- **Scheduled automation pipelines**: Configure daily or weekly serialized jobs in the server's local timezone from the admin panel: **Scan libraries (including specific union member sub-libraries) → Union refresh → Multi-source incremental metadata scraping → Auto-extract first-volume covers for unmatched series missing covers**.
- **Real-time file watching & CloudDrive2 subscription (added in `v4.5.1`)**: True local disks (Linux / Windows / Unraid `shfs` / `mergerfs`) support low-overhead kernel-level real-time watching; cross-host SMB setups can run the same Docker image in lightweight `watch-agent` mode on the NAS host (~`16 ~ 20 MiB` RAM); CloudDrive2 mounts support active `gRPC-Web PushMessage` subscriptions. See [Real-Time File Watching & CloudDrive2 Subscription](/en/guide/realtime-watch).
- **One-click hide library (`enabled = 0`)**: Take a library offline temporarily without deleting any data. Hiding preserves all series, metadata, reading progress, and cover caches while completely isolating the library from the web bookshelf, Komga API, OPDS, direct reader URLs (returning `404`), and scan/scrape jobs, immediately canceling any active tasks on that library.

For step-by-step admin UI walkthroughs, see [Storage Sources](/en/manual/admin/sources), [Library Management](/en/manual/admin/libraries), [Real-Time File Watching & CloudDrive2](/en/guide/realtime-watch), and [Scheduled Tasks & Pipelines](/en/manual/admin/jobs).
