---
title: "Upgrade & Data Directory Migration"
description: "Perform lossless in-place upgrades of MangaAlpha, use single-binary self-update, migrate legacy Windows C: drive data to a portable directory, and move full data directories between Linux and Docker."
---

# Upgrade & Data Directory Migration

<PageMetaBar role="Admins / Ops" entry="Admin Self-Update / Data Directory Migration" since="v3.7.0" />

MangaAlpha supports **direct lossless in-place upgrades** from `v4.6.0` and earlier `v3` / `v4` releases. On first launch after upgrading, MangaAlpha executes idempotent SQLite migrations while **never opening or reading bytes inside any manga archive**, with no library rescan required.

::: tip `v4.8.0` Upgrade Maintenance Page (True Row Progress + Error Red Card + Lock-Free Log Export) & Cache Compatibility
- **Dynamic memory boost & smooth true row progress for large libraries**: When upgrading from `v4.7.2` or earlier to `v4.8.0+`, heavy tasks (startup migrations, FTS5 rebuilds, index maintenance) temporarily borrow a dedicated high-memory connection and immediately release it back to the OS afterward. The maintenance wait page (`/api/maintenance/status`) replaces full-page flicker with smooth 1-second updates showing actual processed/total rows per substage, halts immediately with a red error banner on failure, and lets administrators export sanitized diagnostic logs in `< 300ms` even while an upgrade write lock is active. Historical covers and indexes are preserved 100% in place, normal restarts boot instantaneously, and routine online offline-metadata updates hot-swap in the background without showing a maintenance page.
- **Site-wide 13-character short IDs & seamless client transition**:
  - Legacy long-ID bookmarks automatically receive a `307` redirect to the new short-ID URLs, while existing online and offline reading progress carries over cleanly;
  - **KMReader users**: Re-sync your catalog once after upgrading the server to switch seamlessly to 13-character short IDs, eliminating iOS/macOS cache filename errors above `255` bytes;
  - **Mihon / Komikku users**: If legacy entries need re-linking after upgrading, run the extension's built-in one-tap same-source migration for a lossless transition;
  - **Kobo users**: Newly scanned books sync using 13-character short IDs while previously synced books retain their original sync aliases — **zero re-downloads on existing paired Kobo devices**.
- **`v4.12.0` dual-layer cover upgrade compatibility (zero unpacking, zero upstream storms)**: Upgrading in place to `v4.12.0` defaults to the `hd` (`600px / Q82`) cover preset with `cover_preset_epoch = 0`; existing legacy flat covers and `420px` Bangumi caches continue to be served seamlessly with **0 bytes of implicit unpacking and zero upstream fetch storms** on first boot. To upgrade legacy local covers into high-resolution masters, opt in anytime via **Re-extract library covers (discard old cache)** in Library Management.
:::

::: warning Always Back Up Before Upgrading
Regardless of deployment method, stop the service and create a full backup of your data directory before any cross-version upgrade (especially `fake-komga-115.db` along with any companion `-wal` and `-shm` files). Backups contain sensitive credentials such as storage tokens and encrypted archive password vaults — store them securely and never upload them publicly.
:::

---

## 1. Special Notes for Upgrading from `v1.x`

Upgrading from `v1.x` to `v2+` / `v3+` is a **breaking upgrade**:
- First launch requires setting up a primary administrator username and password (and adding credentials to third-party clients);
- Legacy `v1` external CORS allowlists were removed (the built-in bookshelf and reader are served same-origin);
- NSFW series are hidden by default and governed by per-account permissions and personal toggles.

Upgrade steps: stop `v1` and back up your entire data directory → start the new release pointing at the **exact same data directory**. MangaAlpha automatically migrates SQLite and **preserves 100% of existing 115 library IDs, reading progress, archive indexes, and cover caches** with no rescan needed.

---

## 2. Single-Binary Seamless Self-Update (Windows / Linux / macOS)

MangaAlpha checks GitHub Releases automatically every **24 hours** (reusing the server's configured network proxy). Administrators can also trigger manual checks or configure version-ignore rules in the admin panel.

When a new official release is available, administrators can run one-click self-update:
1. Automatically downloads the matching platform archive and verifies `SHA256SUMS`;
2. Optionally backs up `fake-komga-115.db` beforehand;
3. Atomically replaces the executable and restarts cleanly (preserving the exact resolved `--data-dir` flag on restart):
   - **Windows tray build**: Handles renaming/replacing the running `.exe` and relaunching the new version automatically;
   - **Unix `symlink_current` layout**: Stages downloads inside `releases/` on the same mount point to avoid cross-device `EXDEV` errors, then atomically swaps the `current` symlink in the root folder.

::: info Automatic Backoff in Docker & Read-Only Directories
MangaAlpha automatically detects Docker containers (`/.dockerenv` or `FK115_IN_DOCKER`) and non-writable install directories, hiding or disabling the self-update button with an explanation so container image layers are never mutated in place.
:::

---

## 3. Manual Binary Replacement, Docker, and Android Upgrades

### Linux `systemd` Manual Upgrade Example

```bash
systemctl --user stop fake-komga-115
cp -a /path/to/data /path/to/backup/mangaalpha-before-upgrade
# Replace the mangaalpha binary with the new version (keep the same --data-dir argument)
systemctl --user start fake-komga-115
```

### Docker Upgrade & Smooth Switch to `xjogger/mangaalpha`

Keep your `/data` persistent volume (and any mounted manga directories), pull the target version tag (recommended official image: **`xjogger/mangaalpha:v4.12.0`**), and recreate the container. In production, always pin explicit version tags rather than floating tags.

- **Seamless switch for legacy `blacktal/fake-komga-115` users**:
  Official releases continue publishing byte-identical multi-arch builds to `blacktal/fake-komga-115`. Whenever you are ready to switch to `xjogger/mangaalpha`, **keep your existing host bind mount or named volume (`-v fake-komga-115-data:/data`) mounted at `/data` unchanged** for a zero-data-loss upgrade:

```bash
docker stop fake-komga-115 && docker rm fake-komga-115
docker run -d \
  --name mangaalpha \
  --restart unless-stopped \
  -p 25600:25600 \
  -v fake-komga-115-data:/data \
  -v /share/manga:/manga:ro \
  -e TZ=Asia/Shanghai \
  xjogger/mangaalpha:v4.12.0
```

### Official Android Client In-Place Upgrade

Install a newer signed release APK with the same package ID (Standard Edition `io.github.xjogger.mangaalpha` or Standalone E-Ink Edition `io.github.xjogger.mangaalpha.eink`), the same signing key, and a higher `versionCode` (`4120000` for `v4.12.0`) directly over the existing install to preserve your runtime mode, remote server URL, native reader preferences, and embedded local libraries (Standard and E-Ink Editions can coexist on the same device). You can also check for updates inside **Mobile Settings**, verify `SHA256SUMS`, and install via Shizuku / a third-party installer or the system `PackageInstaller`.

---

## 4. Three-Step Migration Out of C: Drive (Legacy Windows Users)

Since `v3.7.0`, fresh Windows installs default to the portable `<exeDir>\data` folder beside `mangaalpha.exe`. However, when upgrading in place from an older release, if `%LOCALAPPDATA%\fake-komga-115\data\fake-komga-115.db` already exists and `<exeDir>\data` has no database yet, MangaAlpha continues using the C: drive directory so your libraries do not appear empty.

To move your existing data off the C: drive in three steps:

1. **Cleanly exit all running instances**: Right-click the MangaAlpha tray icon and choose **Quit**, verifying no `mangaalpha.exe` process remains running.
2. **Copy the complete data directory**: Copy the entire `%LOCALAPPDATA%\fake-komga-115\data` folder (including any `-wal` and `-shm` files, plus `thumbnails`, indexes, and cache subdirectories) next to `mangaalpha.exe` and name it `data` (so the main database sits at `<exeDir>\data\fake-komga-115.db`).
3. **Verify before deleting the old copy**: Double-click `mangaalpha.exe`, open `/admin` **Overview**, confirm the displayed **Data Directory** now points to `<exeDir>\data`, and verify your accounts, libraries, and reading progress before deleting the old C: drive folder.

---

## 5. Full Directory Relocation Between Linux and Docker / Across Disks

Since `v3.7.0`, path handling across cache cleanup & LRU eviction (`cache_entries`), Kobo upload records (`kobo_uploads`, storing relative paths for new uploads while remaining compatible with legacy absolute paths), extended metadata Sidecar cover previews, and offline upload staging (`<DataDir>/extmeta/tmp`) has been unified for **lossless cross-disk and Linux ↔ Docker directory moves**.

1. **Stop the service and copy the entire data directory**: After stopping the source instance, copy the full data directory (`fake-komga-115.db`, `-wal`, `-shm`, indexes, and all cache subdirectories) to the new location.
2. **Docker mount & permissions**: When moving into Docker, mount the directory at `/data` and ensure the host directory is readable and writable by container UID **`10001`**.
3. **Preserving IDs for local/SMB libraries**: If you have `local` or SMB libraries and want to keep existing library and series IDs intact, make sure the manga mount path inside the new environment (e.g., container path) matches the existing `root_path` stored in the database.

---

## 6. Overview of `v3.7.0` Schema & Runtime Parameter Changes

### Idempotent Schema Additions

- **New tables**: `user_devices`, `kobo_devices`, `kobo_device_entitlements`, `kobo_uploads`, `kobo_comic_page_maps`
- **New columns**: `users.low_bandwidth_mode`, `collections.kobo_sync`, `readlists.kobo_sync`
- **New data subdirectories**: `<DataDir>/kobo-cache/`, `<DataDir>/kobo-uploads/`, `<DataDir>/extmeta/tmp/`

### Runtime Defaults & Admin Form Fallbacks

| Setting Key | `v3.7.0` Default | Description |
| --- | --- | --- |
| `api_rate_per_second` | `1` (req/s) | 115 API request rate limit |
| `downurl_ttl_seconds` | `1200` (seconds) | Short-lived 115 `downurl` cache TTL |
| `range_block_size` | `1048576` (`1 MiB`) | Range block cache chunk size |
| `range_cache_max_bytes` | `10737418240` (`10 GiB`) | Range block cache size limit |
| `page_cache_max_bytes` | `5368709120` (`5 GiB`) | Rendered and extracted page cache size limit |
| `max_page_size` | `104857600` (`100 MiB`) | Single-page image size limit |
| `low_bandwidth_policy` | `off` | Server-wide low-bandwidth policy (`off` / `default_on` / `force_on`) |
| `kobo_convert_qps` | `1` | Background Kobo KePub conversion rate |
| `kobo_cache_max_gib` | `10` (`GiB`) | LRU size limit for `<DataDir>/kobo-cache/` |
| `kobo_upload_max_book_mib` | `200` (`MiB`) | Per-book upload limit for `/kobo-send` |
| `kobo_upload_user_quota_gib` | `5` (`GiB`) | Per-user total upload quota for `/kobo-send` |
| `kobo_offline_compat_enabled` | `false` | Experimental Kobo offline compatibility stub toggle |

> The admin settings form aligns its fallback defaults with the first 6 settings above while preserving explicit `0` values entered by administrators. See [v3.7.0 Release Notes (zh)](/changelog/v3.7.0) and [System Settings](/en/manual/admin/settings) for details.
