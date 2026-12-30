---
title: CLI Flags, Environment Variables & Directory Layout
description: Complete reference for MangaAlpha CLI flags, FK115_* environment variables, watch-agent mode, DataDir directory tree, Windows default portable data directory decision tree, and cross-platform migration paths.
---

# CLI Flags, Environment Variables & Directory Layout

<PageMetaBar role="Operators & Developers" entry="CLI / Environment Variables" since="v2.0.0" />

Since `v2.3.0`, desktop and server binaries published on GitHub Releases use the unified executable name `mangaalpha` (`mangaalpha.exe` on Windows). The official Docker image is `xjogger/mangaalpha` (the legacy image name `blacktal/fake-komga-115` continues to receive identical synchronized pushes). Container entrypoints, `FK115_*` environment variables, and default data directory layouts remain fully backward-compatible.

## CLI Flags & Environment Variables Reference

The HTTP listen address and port are configured independently via `--host` and `--port` (or `FK115_HOST` and `FK115_PORT`). Complete CLI flags and environment variables:

| CLI Flag | Environment Variable | Default | Description |
| --- | --- | --- | --- |
| `--host` | `FK115_HOST` | `0.0.0.0` | HTTP listen address (use `127.0.0.1` when deployed publicly behind a local reverse proxy) |
| `--port` | `FK115_PORT` | `25600` | HTTP listen port |
| `--data-dir` | `FK115_DATA_DIR` | Windows: prefers `<exeDir>\data` (see decision tree below)<br>Linux / macOS: `./data` (pass an absolute path for service deployments)<br>Docker: `/data` | Root directory for main SQLite DB, offline indexes, covers, Kobo cache, and logs |
| `--open-browser` | `FK115_OPEN_BROWSER` | Windows: `true`<br>Other platforms: `false` | Whether to open the default browser automatically on startup |
| `--no-tray` | `FK115_NO_TRAY` | `false` | Windows only: disable the system tray icon and run headlessly in CLI / Windows Service mode |
| `--trusted-proxies` | `FK115_TRUSTED_PROXIES` | Trusts loopback and standard private ranges by default | Comma-separated list of trusted reverse-proxy IPs, CIDRs, or presets (supports `default` for loopback + private subnets, and `cloudflare` for official Cloudflare IPv4/IPv6 origin ranges, e.g., `default,cloudflare`; honors both `X-Forwarded-Proto` and `CF-Visitor` from trusted proxies; set `none` to disable proxy header trust completely) |
| `--version` | — | — | Print the current server version and exit |

### Supplemental Environment Variables

| Environment Variable | Scope & Default | Description |
| --- | --- | --- |
| `FK115_ADMIN_USERNAME` | Applied only before initial setup | Pre-seeds the Primary Admin username for unattended deployments (must be paired with `FK115_ADMIN_PASSWORD`); automatically locks `/setup` and is ignored once initialized |
| `FK115_ADMIN_PASSWORD` | Applied only before initial setup | Pre-seeds the Primary Admin password for unattended deployments (safe to remove from runtime config after initialization completes) |
| `FK115_IN_DOCKER` | Container environment marker | Paired with `/.dockerenv` to detect containerized execution so the Admin Console automatically disables single-binary in-place self-upgrade |
| `FK115_SSRF_STRICT_FAKE_IP` | Default `false` (`v4.6.0`) | When set to `true` or `1`, also blocks router transparent-proxy Fake-IP ranges (`198.18.0.0/15`, `fc00::/18`) across the SSRF guard; allowed by default for compatibility with common home transparent proxies |
| `TZ` | e.g., `Asia/Shanghai` | Sets server and container timezone for scheduled pipelines, Bangumi offline DB scheduled updates, and calendar-day grouping in reading history |

### `watch-agent` Lightweight File Watcher Subcommand (`v4.5.1`, enhanced in `v4.6.0`)

The same server binary and official Docker image also embed a lightweight file-watcher mode for split compute/storage SMB setups. Invoking `mangaalpha watch-agent` or setting `FK115_MODE=watch-agent` branches on the very first line of `main` (skipping the primary SQLite database and AI models, consuming roughly `16–20 MiB` RSS on Linux), supporting CLI flags, environment variables, and `--healthcheck`. For full Docker Compose and cross-platform deployment instructions, see [Realtime File Watch & CloudDrive2 Subscriptions](/en/guide/realtime-watch).

| Environment Variable | Corresponding Flag & Default | Description |
| --- | --- | --- |
| `FK115_MODE` | Matches subcommand `watch-agent` (default empty) | When set to `watch-agent`, branches immediately at startup to launch the lightweight file-watcher agent (skips main DB and AI models) |
| `FK115_WATCH_SERVER` | `--server` (required) | MangaAlpha primary server root URL (`http://` or `https://`) |
| `FK115_WATCH_API_KEY` | `--api-key` (required) | Primary Admin API Key (sent via `Authorization: Bearer`) |
| `FK115_WATCH_TARGETS` | `--watch <id>:<dir>` | Comma-separated watch target list (`<libraryID>:<rootPath>`); used when `--watch` is not passed |
| `FK115_WATCH_LIBRARY_ID` | Single-library fallback (pair with `FK115_WATCH_ROOT`) | Target physical library ID when `--watch` and `FK115_WATCH_TARGETS` are unset (useful when directory paths contain commas) |
| `FK115_WATCH_ROOT` | Single-library fallback (pair with `FK115_WATCH_LIBRARY_ID`) | Local root directory to monitor for that physical library when `--watch` and `FK115_WATCH_TARGETS` are unset |
| `FK115_WATCH_LOG_FILE` | `--log-file` (default empty) | Optional log output path (defaults to stdout; on console-less Windows errors, falls back to `%LOCALAPPDATA%\fake-komga-115\watch-agent-error.log`) |
| `FK115_WATCH_HEARTBEAT_FILE` | `--heartbeat-file` (default `/tmp/fk115-watch-agent.alive`; system temp dir on Windows) | Optional heartbeat file path checked by `--healthcheck` and Docker `HEALTHCHECK`; stops updating when degraded |

### Default Trusted Reverse-Proxy Ranges

When `--trusted-proxies` / `FK115_TRUSTED_PROXIES` is not explicitly overridden, the server trusts the following ranges when parsing `X-Forwarded-Proto` and `X-Forwarded-For`:

- Loopback: `127.0.0.0/8`, `::1/128`
- Standard Docker and private LAN ranges: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `fc00::/7`

For public deployments with a reverse proxy running on the same host, tighten this to `FK115_TRUSTED_PROXIES=127.0.0.1/32,::1/128`. If sitting behind Cloudflare CDN (orange cloud) or chaining Cloudflare with an internal proxy, set `FK115_TRUSTED_PROXIES=default,cloudflare` (or `cloudflare` alone if only Cloudflare hits the origin directly). If no reverse proxy is used, set `none`.

## Windows Default Portable `<exeDir>\data` Decision Tree (`v3.7.0+`)

On Windows, when neither `--data-dir` nor `FK115_DATA_DIR` is specified, MangaAlpha resolves the data directory in this exact order:

| Priority | Condition | Selected Path & Behavior |
| --- | --- | --- |
| **1. Portable DB Exists** | `<exeDir>\data\fake-komga-115.db` exists | Uses `<exeDir>\data` if readable/writable; exits with an explicit error on permission issues (never silently falls back to an empty database) |
| **2. Legacy C-Drive DB Exists** | `%LOCALAPPDATA%\fake-komga-115\data\fake-komga-115.db` exists | Existing users upgrading or self-updating continue using the legacy AppData directory without data loss |
| **3. Fresh Install Auto-Probe** | Executable directory `<exeDir>` is writable (and not a temporary build folder) | Creates and uses `<exeDir>\data` (portable mode by default, keeping C: clean); falls back to `%LOCALAPPDATA%\fake-komga-115\data` if `<exeDir>` is read-only (e.g., `C:\Program Files\`) |

- **Self-Update Restart Pinning**: When Windows tray builds or Linux/macOS binaries perform one-click self-upgrades from the Admin Console, the process pins and forwards its resolved `--data-dir` flag on restart so the data directory never shifts unexpectedly.
- **Migrating Off C: on Windows**: To move an existing `%LOCALAPPDATA%\fake-komga-115\data` installation into portable `<exeDir>\data`, right-click the tray icon to exit all running instances, copy the entire old data directory (including any `-wal` / `-shm` files) next to `mangaalpha.exe` as `data`, restart, and verify the active data path and library counts in `/admin`.

## Data Directory Structure (`<DataDir>`)

`<DataDir>` holds all runtime databases, indexes, caches, and configuration state, allowing clean cross-disk or cross-container migration after stopping the server:

| Path | Purpose |
| --- | --- |
| `<DataDir>/fake-komga-115.db` | Primary SQLite database (with runtime `-wal` / `-shm` sidecar files) |
| `<DataDir>/mangaalpha.log` | Windows desktop tray runtime log |
| `<DataDir>/cache/` | Remote storage `Range` block disk cache and extracted page image cache root |
| `<DataDir>/cache/pdf-pages/` | PDFium WebAssembly rendered page disk cache (shares eviction cap with archive pages) |
| `<DataDir>/thumbnails/originals/{series,books}/` | High-resolution local-archive cover master vault (up to `1600px / Q92`, added in `v4.12.0`) |
| `<DataDir>/thumbnails/derived/e<epoch>/` | Generational derived cover thumbnail cache matching `cover_size_preset` (`420 / 600 / 800px`, added in `v4.12.0`) |
| `<DataDir>/thumbnails/extmeta/` | Raw zero-transcode external metadata cover masters and SQLite BLOB lazy cover cache |
| `<DataDir>/book-covers/` | Persistent raw-byte manual custom covers (hard-isolated from all cache cleanup actions) |
| `<DataDir>/page-favorites/` | Persistent self-contained Page Favorites originals and independent `640px / Q85` thumbnails (hard-isolated from cache cleanup and cover preset changes) |
| `<DataDir>/extmeta/tmp/` | Streaming staging folder for web offline metadata uploads (cleaned upon publish and on startup) |
| `<DataDir>/kobo-cache/` | Kobo KePub converted output LRU cache (default cap `10 GiB`) |
| `<DataDir>/kobo-uploads/` | `/kobo-send` uploaded e-books directory (new records store POSIX relative paths) |
| `<DataDir>/diagnostics/` | Locally rotated redacted diagnostic events across all platforms |
| `<DataDir>/*.db` / Sidecars | Bangumi offline index DB, imported external metadata SQLite files, and read-only FTS5 + SHA-1 sidecar indexes |

### Cross-Platform Migration & Path Hardening (`v3.7.0`)

- **Repository-Wide Relative Resolution**: `cache_entries` (per-book cleanup and LRU eviction), `kobo_uploads` (reads, quota accounting, and deletion — new entries store POSIX relative paths while remaining compatible with legacy absolute paths), and admin external-metadata sidecar cover previews all resolve relative to the active `DataDir`.
- **SQLite `file:` URI Escaping**: All database open paths escape `#`, `%`, and `?` so directories or external SQLite paths containing special characters open reliably.
- **Linux ↔ Docker Migration**: Stop the source instance and copy `<DataDir>` in full (Docker containers mount it at `/data`; ensure UID `10001` has read/write permissions). For `local` disk/SMB libraries, keeping the container mount path identical to the original library `root_path` preserves all library IDs and reading progress seamlessly.

::: warning Never Commit Sensitive Data
`<DataDir>` contains sensitive credentials — including 115 tokens, WebDAV passwords, Bangumi credentials, encrypted archive password vaults, and session hashes. Never commit `<DataDir>` to Git or share it publicly; store backups securely.
:::

## Related Pages

- [Admin Overview, Diagnostics & Self-Upgrade](/en/manual/admin/overview)
- [Cache & System Settings Reference](/en/manual/admin/settings)
- [System Architecture & Performance](/en/reference/architecture)
- [Security Model, SSRF & Migration Safety](/en/reference/security)
- [v3.7.0 Changelog (ZH)](/changelog/v3.7.0)
