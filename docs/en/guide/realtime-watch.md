---
title: "Real-Time File Watching & CloudDrive2 Subscription"
description: "Complete guide to enabling zero-polling real-time file watching on true local disks, deploying the lightweight watch-agent container on a remote SMB NAS, and connecting CloudDrive2 gRPC-Web PushMessage live subscriptions."
---

# Real-Time File Watching & CloudDrive2 Subscription

<PageMetaBar role="Admins / Ops" entry="/admin (Libraries / Storage Sources)" since="v4.5.1" />

Starting in `v4.5.1`, MangaAlpha adds **kernel-level real-time file watching on true local disks**, a lightweight **`watch-agent`** mode built into the same binary/image for cross-host SMB setups, and **CloudDrive2 `gRPC-Web PushMessage` live subscriptions**. Whenever new or updated manga files arrive, a unified debounce pipeline scans only the changed subdirectories and automatically triggers parent union library refreshes — no waiting for daily schedules and no full-library rescans.

The entire pipeline strictly upholds MangaAlpha's two foundational guarantees: **read-only mounts** and **Zero Implicit Unpacking** (real-time events only trigger incremental directory scans and index updates without ever opening archive contents).

---

## 1. Choose the Right Approach: Which Storage Supports Real-Time Watching?

MangaAlpha includes pure Go mount-type auto-detection (`localfs.ProbeMount`). Match your deployment setup against the table below:

| Your Storage Setup | Kernel Real-Time Support | Recommended Approach |
| --- | --- | --- |
| **Linux / NAS / Docker local disk on the same host** (`ext4` / `xfs` / `btrfs` / `zfs` / `ntfs-3g` / Unraid `shfs` / `mergerfs`) | Supported (Linux `inotify` `IN_CLOSE_WRITE`) | Enable real-time watching directly in the admin panel (see Section 2) |
| **Windows local disk** (`NTFS` / `ReFS` / `exFAT` / local drive letter) | Supported (single root handle `ReadDirectoryChanges`; never locks subfolder renames/deletes) | Enable real-time watching directly in the admin panel (see Section 2) |
| **Host A runs MangaAlpha + Host B (NAS) shares manga over SMB / NFS** | SMB clients cannot receive remote kernel events (the admin UI probes and honestly disables the toggle rather than falling back to disk-waking polling) | Deploy the same Docker image in lightweight **`watch-agent`** mode on the **NAS host** (see Section 3), or use scheduled scans |
| **CloudDrive2-mounted 115 / cloud libraries** (whether MangaAlpha connects via native 115, local CD2 mount, or WebDAV) | Cloud FUSE mounts do not emit local `inotify` events | Enable **CloudDrive2 Real-Time Change Subscription** (see [Section 4](#clouddrive2)) |
| **macOS local / WSL2 `9p` / OpenList WebDAV / direct 115 without CD2** | Reliable kernel event push is not yet supported | Use scheduled automation pipelines or manual one-click **Scan** under **Admin → Libraries** |

::: tip Why Not Use Scheduled Polling as "Fake Real-Time" for SMB Shares?
Walking tens of thousands of manga folders over SMB every few seconds prevents NAS hard drives from spinning down and generates relentless network metadata traffic. MangaAlpha refuses to fake real-time watching: instead, it transparently explains why SMB mounts cannot use kernel watching and offers a `~16–30 MiB` RAM `watch-agent` for decoupled storage/compute setups.
:::

---

## 2. Local Disk on the Same Host: Enabling Real-Time Watching & NAS Tuning

### 1. Two Places to Enable

- **Prompted on first manual Scan**: The first time you click **Scan** on a local physical library (or a union library containing local physical members) in **Admin → Libraries**, if the underlying mount supports kernel watching, the scan dialog displays an **Also enable real-time file watching** checkbox (per local member for union libraries). Confirm to activate immediately.
- **Anytime in Create / Edit Library**: When entering a path in the create or edit library dialog, MangaAlpha auto-probes the mount type after a `400ms` debounce or on blur. When supported, check **Real-time file watching**; active libraries show a `Live Watch` badge (upgraded in `v4.6.0` to a tri-state health indicator).

### 2. Anti-Partial-Write & Anti-Storm Protection

- **Native Linux `IN_CLOSE_WRITE` listening**: Copying multi-hundred-MB `.cbz` or `.pdf` files to a NAS creates virtually zero event storms during transfer and triggers only once the writer closes the file handle or renames it into place. Renaming a parent directory atomically rewrites the watch path map for its entire subtree without restarting the server.
- **Unified debounce & large-transfer extension**: Local events coalesce through a `2.5s` quiet debounce window (capped at `12s`) to batch bulk copies. If active file growth is still detected in a directory, MangaAlpha automatically defers scanning (up to `30 minutes`) without consuming retry counts, preventing half-written archives from being ingested.

### 3. Notes for Major NAS Platforms

- **Synology DSM (must raise `max_user_watches`)**: Synology's default `fs.inotify.max_user_watches` is often only `8192`. Once your manga directory exceeds a few thousand subfolders, new directories cannot be watched (logs record `INOTIFY_ENOSPC`). Add a **Triggered Task → User-defined script** on **Boot-up** running as `root` in **Control Panel → Task Scheduler**:

```bash
sysctl -w fs.inotify.max_user_watches=524288
sysctl -w fs.inotify.max_user_instances=1024
```

- **QNAP**: MangaAlpha automatically ignores the `@recycle` network recycle bin directory so deleting books does not trigger spurious rescans. Still verify that host `fs.inotify.max_user_watches` comfortably exceeds your total subfolder count.
- **Unraid (`shfs`) & `mergerfs` pooled mounts**: Both are automatically detected and allowed for real-time watching, but make sure both your downloaders/organizers (e.g., qBittorrent or scripts) and MangaAlpha access files **through the same pooled mount path** (such as `/mnt/user/...` on Unraid). Writing directly to `/mnt/disk1/...` bypasses the pool layer and will not emit `inotify` events on the pooled mount.

---

## 3. Cross-Host SMB Separation: Deploying Lightweight `watch-agent`

When your MangaAlpha server runs on a router, mini-PC, or VPS while manga files live on a separate NAS mounted via SMB, run the official image in lightweight `watch-agent` mode directly on the **NAS host holding the disks**.

### Architecture & Resource Footprint

- **Same binary & Docker image**: No extra software to download — set `FK115_MODE=watch-agent` or run the `mangaalpha watch-agent` subcommand. The binary branches on its very first entry line, completely skipping the database, embedded frontend assets, and AI models. Measured resident memory on Linux is only **`16 ~ 20 MiB`**.
- **Read-only mount + zero manual path mapping**: Simply pass each library's `libraryID` paired with its local path on the NAS. When files are added or renamed locally on the NAS, `watch-agent` computes paths **relative to the library root** and pushes incremental ingest notices to `/api/agent/v1/libraries/{id}/ingest` on the main server, which joins them with its own SMB mount root for targeted scanning — eliminating manual cross-host path-prefix maps.

### Prerequisites (Two Steps)

1. **Create an admin API key**: Sign in to MangaAlpha as the primary administrator, open **Account → API Keys**, create a dedicated API key for `watch-agent`, and copy it (e.g., `ma_xxxx`).
2. **Find target physical library IDs (`libraryID`)**: In **Admin → Libraries**, edit the target physical library (or expand a union library's physical members) or check **Admin → Overview / Libraries** to note each physical library's `libraryID` (e.g., `lib_xxxx` — this must be the **physical library ID**, not the union library ID).

### Method A: Docker Compose on the NAS (Recommended)

Reuse the official `xjogger/mangaalpha:v4.12.0` image (its built-in `HEALTHCHECK` automatically supports `FK115_MODE=watch-agent` heartbeat verification):

```yaml
services:
  mangaalpha-watch-agent:
    image: xjogger/mangaalpha:v4.12.0
    container_name: mangaalpha-watch-agent
    restart: unless-stopped
    environment:
      TZ: Asia/Shanghai
      FK115_MODE: watch-agent
      FK115_WATCH_SERVER: http://<main-server-ip-or-domain>:25600
      FK115_WATCH_API_KEY: "<your-primary-admin-api-key>"
      # Separate multiple libraries with commas: <libraryID>:<container-mount-path>
      FK115_WATCH_TARGETS: "lib_abc123:/manga/jp,lib_def456:/manga/cn"
    volumes:
      # Always mount read-only (:ro); never mount an entire drive root or you may exhaust inotify watches
      - /volume1/manga/jp:/manga/jp:ro
      - /volume1/manga/cn:/manga/cn:ro
```

::: warning Container UID & Permissions Note
The official image runs as non-root UID `10001` (`fakekomga`) by default. On Synology, QNAP, TrueNAS, or Unraid, ensure the host manga folders grant read/traverse permission to others (`o+rX`), or add `user: "<your-nas-uid>:<your-nas-gid>"` in `docker-compose.yml` (making sure `/tmp` stays writable for the healthcheck heartbeat file).
:::

### Method B: Single Binary Directly on Linux / Windows

If the machine hosting your manga is a Windows PC or a Linux box without Docker, run the official binary directly:

::: code-group

```bash [Linux]
./mangaalpha watch-agent \
  --server "http://<main-server-ip-or-domain>:25600" \
  --api-key "<your-primary-admin-api-key>" \
  --watch "lib_abc123:/data/manga/jp" \
  --watch "lib_def456:/data/manga/cn"
```

```powershell [Windows]
.\mangaalpha.exe watch-agent `
  --server "http://<main-server-ip-or-domain>:25600" `
  --api-key "<your-primary-admin-api-key>" `
  --watch "lib_abc123:D:\Manga\JP" `
  --watch "lib_def456:E:\Manga\CN" `
  --log-file ".\watch-agent.log"
```

:::

::: tip Running Windowless in the Background on Windows
`mangaalpha.exe` is compiled with the Windows GUI subsystem by default. When started with `watch-agent`, it attempts to attach to the parent console. If launched headlessly via Task Scheduler, pass `--log-file` explicitly to capture logs (if omitted and startup fails, errors are automatically written to `%LOCALAPPDATA%\fake-komga-115\watch-agent-error.log`).
:::

### Common `watch-agent` Flags & Environment Variables

| CLI Flag | Environment Variable | Description |
| --- | --- | --- |
| Subcommand `watch-agent` | `FK115_MODE=watch-agent` | Starts lightweight watch-agent mode (skips server DB and models) |
| `--server` | `FK115_WATCH_SERVER` | Base URL of the main MangaAlpha server (`http://` or `https://`) |
| `--api-key` | `FK115_WATCH_API_KEY` | Primary admin API key (sent via `Authorization: Bearer`) |
| `--watch <id>:<dir>` (repeatable) | `FK115_WATCH_TARGETS` (comma-separated) | Watch targets; if a path contains a literal comma `,`, use repeated `--watch` flags or single-library `FK115_WATCH_LIBRARY_ID` + `FK115_WATCH_ROOT` |
| `--log-file` | `FK115_WATCH_LOG_FILE` | Optional log file path |
| `--heartbeat-file` | `FK115_WATCH_HEARTBEAT_FILE` | Optional heartbeat file path (added in `v4.6.0`; defaults to system temp dir and stops refreshing if degraded) |
| `--healthcheck` | — | Verifies heartbeat freshness (invoked automatically by Docker `HEALTHCHECK`; pairs with `--heartbeat-file` / `FK115_WATCH_HEARTBEAT_FILE` for custom paths) |

---

## 4. CloudDrive2 Real-Time Change Subscription {#clouddrive2}

If you mount 115 or other cloud drives using **CloudDrive2 (CD2)**, you can enable MangaAlpha's built-in **CloudDrive2 `gRPC-Web PushMessage` live subscription** regardless of whether MangaAlpha accesses the files via a **native 115 library**, a **local CD2 mount**, or **WebDAV**.

Implemented in pure Go with zero extra dependencies, MangaAlpha connects outbound to CD2's official `PushMessage` event stream — no insecure inbound webhook port and no cloud polling required.

### 1. Create a Dedicated API Token in CloudDrive2

1. Sign in to the CloudDrive2 web UI (default port `19798`).
2. Open Account / API Token management and create a new API token.
3. Under permissions, **make sure to enable `Push Messages`** (plus read-only permission to list mount points). Do not grant file write or delete permissions.
4. Copy the generated API token.

### 2. Configure & Test in the MangaAlpha Admin Panel

1. Open **Admin → Storage Sources**, scroll to the bottom, and expand the collapsed **CloudDrive2 Real-Time Change Subscription** card.
2. Check **Enable CloudDrive2 real-time change subscription**.
3. Enter the **CloudDrive2 URL** (e.g., `http://<cd2-host-ip>:19798`; optionally skip TLS verification for self-signed LAN HTTPS) and paste the **API Token** (stored under a dedicated secret key and never echoed back in plaintext; changing the host clears/requires re-entering the token to prevent credential leakage).
4. Click **Test Connection**: MangaAlpha connects to CD2 and fetches its mounted paths as reference.
5. Add **Path Prefix → Target Physical Library** mapping rows:
   - **CD2 Path Prefix**: Enter the virtual path prefix inside CD2 (for example `/115/Manga`).
   - **Target Physical Library**: Choose the matching physical library (`115`, `local`, or `webdav`; **union libraries are excluded automatically** — when a physical member updates, its parent union library refreshes silently on its own).
   - Click **Save & Apply** to establish the live stream immediately.

### 3. Reverse Proxy, Keepalive & Rate-Limit Notes

- **Nginx / reverse proxy pass-through**: If a reverse proxy sits between MangaAlpha and CloudDrive2, disable buffering and extend the read timeout on that `location` so the `PushMessage` stream is not buffered or dropped:

```nginx
proxy_buffering off;
proxy_request_buffering off;
proxy_read_timeout 3600s;
```

- **Idle sideband keepalive**: To prevent router NAT tables or proxies from silently dropping idle streams into a "half-open" state, the subscriber runs a lightweight `GetSystemInfo` probe every `5 minutes` of inactivity and reconnects immediately on error.
- **Wider anti-throttling window for 115 targets**: When the mapped target library is a `115` library, the unified debounce pipeline automatically widens its quiet/max window from the local `2.5s / 12s` to **`8s / 25s`**, coalescing batch moves into a single incremental scan to stay gentle on 115 API quotas.
- **CD2 VFS event boundary**: CloudDrive2's `PushMessage` primarily emits VFS changes performed through CD2 itself or its mounted filesystem. If you modify files externally via the 115 web portal or mobile app before CD2 notices the remote change, CD2 will not push an event — rely on scheduled pipelines or manual **Scan** as a fallback.

---

## Related Pages

- [Storage Sources & Union Libraries](/en/guide/storage-and-libraries)
- [Storage Sources Management](/en/manual/admin/sources)
- [Libraries & Scheduled Pipelines](/en/manual/admin/libraries)
- [CLI Flags & Environment Variables](/en/reference/cli-and-env)
- [v4.12.0 Release Notes](/en/changelog/v4.12.0)
- [v4.11.0 Release Notes](/en/changelog/v4.11.0)
- [v4.10.0 Release Notes](/en/changelog/v4.10.0)
- [v4.9.0 Release Notes](/en/changelog/v4.9.0)
- [v4.8.0 Release Notes (zh)](/changelog/v4.8.0)
- [v4.7.2 Release Notes (zh)](/changelog/v4.7.2)
- [v4.6.0 Release Notes (zh)](/changelog/v4.6.0)
- [v4.5.1 Release Notes (zh)](/changelog/v4.5.1)
