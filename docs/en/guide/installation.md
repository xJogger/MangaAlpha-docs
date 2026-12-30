---
title: "Installation & First Launch"
description: "Deploy MangaAlpha v4.12.0 on Windows, Linux, macOS, Docker, or from source, and complete initial administrator account setup."
---

# Installation & First Launch

<PageMetaBar role="Admins / Deployers" entry="mangaalpha / docker run" since="v3.7.0" />

MangaAlpha is a pure Go (`CGO_ENABLED=0`) single-binary release with no external database or runtime dependencies. Choose one of the four deployment methods below based on your environment.

::: tip Official Accelerated Direct Mirror (`dl.malpha.cc`) + GitHub Releases Dual Links & `Ed25519` Offline Verification
- **Dual Download Channels**: Every official release provides both an **Official Accelerated Direct Link** (`dl.malpha.cc`, direct proxy-free access worldwide and in mainland China) and a **GitHub Releases official origin fallback**. Check [`https://dl.malpha.cc/releases/latest.json`](https://dl.malpha.cc/releases/latest.json) for the latest release pointer.
- **Offline `Ed25519` Signature & Checksums**: Each release folder ships [`SHA256SUMS`](https://dl.malpha.cc/releases/latest/SHA256SUMS) alongside a detached `Ed25519` signature [`SHA256SUMS.sig`](https://dl.malpha.cc/releases/latest/SHA256SUMS.sig) (published starting in `v4.10.0+`, binding the repository and exact version tag to prevent cross-version downgrade replay) for offline verification.
- **Hosting Scope**: `dl.malpha.cc` hosts **only MangaAlpha's own official server archives, signed Android APKs, and the official KOReader plugin** (strict asset allowlist, single file `<= 160 MiB`), and never mirrors third-party large offline tag databases or external archive dumps.
:::

## Method 1: Windows Ready-to-Run

1. Download the portable Windows (`x86_64`) archive and extract it to a dedicated folder (for example, a folder on a non-system drive with plenty of free space):
   - **Official Accelerated Direct Link (Proxy-Free)**: `https://dl.malpha.cc/releases/v4.12.0/mangaalpha_v4.12.0_windows_amd64.zip` (or the latest release path `https://dl.malpha.cc/releases/latest/mangaalpha_v<X.Y.Z>_windows_amd64.zip` per [`latest.json`](https://dl.malpha.cc/releases/latest.json))
   - **GitHub Releases Official Fallback**: download `mangaalpha_v<X.Y.Z>_windows_amd64.zip` from [GitHub Releases](https://github.com/xJogger/MangaAlpha/releases/latest) (e.g., current stable [v4.12.0](https://github.com/xJogger/MangaAlpha/releases/tag/v4.12.0))
   - **Integrity Verification**: download `SHA256SUMS` and `SHA256SUMS.sig` (`Ed25519` offline signature) from the same directory, then verify via `certutil -hashfile <archive> SHA256` or offline with `releasesign verify`.
2. Double-click **`mangaalpha.exe`**:
   - The app starts windowless in the system tray and automatically opens `http://127.0.0.1:25600/` in your default browser to guide you through initial administrator setup.
   - Left-click the tray fish icon at any time to open the web bookshelf; right-click the tray menu for quick access to the admin panel, data directory, runtime log (`mangaalpha.log`), or clean shutdown.
   - To run as a command-line process or under a Windows service manager, pass `--no-tray` to disable the system tray icon.

::: info Windows Default Data Directory Strategy (v3.7.0+)
When neither `--data-dir` nor `FK115_DATA_DIR` is explicitly provided:
- **Fresh installation**: Prefers creating and using `<exeDir>\data` next to `mangaalpha.exe` (avoiding long-term C: drive usage). If the executable folder is not writable (such as under `C:\Program Files\`) or resides in a temporary directory, it automatically falls back to `%LOCALAPPDATA%\fake-komga-115\data`.
- **In-place upgrade from legacy versions**: If the legacy C: drive directory `%LOCALAPPDATA%\fake-komga-115\data` already contains the primary database `fake-komga-115.db` and `<exeDir>\data` does not yet have one, MangaAlpha automatically continues using the legacy directory to guarantee zero data loss. If `<exeDir>\data` already contains a database but has permission errors, MangaAlpha reports an explicit error rather than silently switching databases.

To migrate legacy C: drive data to a portable directory, see [Upgrade & Data Directory Migration](/en/guide/upgrade-and-migration).
:::

---

## Method 2: Linux / macOS Single Binary

1. Download the single-binary archive matching your OS and architecture (`linux` / `darwin` × `amd64` / `arm64`), then extract the `mangaalpha` binary:
   - **Official Accelerated Direct Link (Proxy-Free)**: `https://dl.malpha.cc/releases/v4.12.0/mangaalpha_v4.12.0_<os>_<arch>.tar.gz` (or the latest release at `https://dl.malpha.cc/releases/latest/mangaalpha_v<X.Y.Z>_<os>_<arch>.tar.gz`; see [`latest.json`](https://dl.malpha.cc/releases/latest.json))
   - **GitHub Releases Official Fallback**: download `mangaalpha_v<X.Y.Z>_<os>_<arch>.tar.gz` from [GitHub Releases](https://github.com/xJogger/MangaAlpha/releases/latest) (e.g., current stable [v4.12.0](https://github.com/xJogger/MangaAlpha/releases/tag/v4.12.0))
   - **Integrity Verification**: fetch `SHA256SUMS` and `SHA256SUMS.sig` (`Ed25519` offline signature) from the same directory, then check with `sha256sum -c --ignore-missing SHA256SUMS` or verify offline via `releasesign verify`.
2. Mark it executable and start the server:

```bash
chmod +x mangaalpha
./mangaalpha
```

When `--data-dir` is omitted on Linux/macOS, MangaAlpha defaults to `./data` in the current working directory. If managed via `systemd` or a background supervisor, **always pass an explicit absolute path**:

```bash
./mangaalpha --data-dir /var/lib/mangaalpha
```

---

## Method 3: Docker / Docker Compose

For new deployments, use the official multi-architecture image **`xjogger/mangaalpha`** (`linux/amd64` and `linux/arm64`). The legacy image repository `blacktal/fake-komga-115` continues to receive identical synchronized builds, keeping the container entrypoint, `FK115_*` environment variables, and default `/data` volume path 100% backward-compatible.

### Using `docker run`

To read local host disks or SMB shares mounted on the host (for example `/share/manga`), bind-mount them read-only (`:ro`) into the container:

```bash
docker run -d \
  --name mangaalpha \
  --restart unless-stopped \
  -p 25600:25600 \
  -v mangaalpha-data:/data \
  -v /share/manga:/manga:ro \
  -e TZ=Asia/Shanghai \
  xjogger/mangaalpha:v4.12.0
```

### Using `docker-compose.yml`

```yaml
services:
  mangaalpha:
    image: xjogger/mangaalpha:v4.12.0
    container_name: mangaalpha
    restart: unless-stopped
    ports:
      - "25600:25600"
    environment:
      TZ: Asia/Shanghai
      FK115_HOST: 0.0.0.0
      FK115_PORT: "25600"
      FK115_DATA_DIR: /data
      FK115_OPEN_BROWSER: "false"
    volumes:
      - mangaalpha-data:/data
      # Uncomment below to mount a host manga directory read-only:
      # - /share/manga:/manga:ro

volumes:
  mangaalpha-data:
```

Start the container:

```bash
docker compose up -d
```

::: tip Smooth Switch from Legacy Image `blacktal/fake-komga-115`
`blacktal/fake-komga-115` continues to receive identical multi-arch image builds for each release. When switching an existing setup to `xjogger/mangaalpha`, simply keep your existing host bind mount or named volume mounted at `/data` (for example, keep `-v fake-komga-115-data:/data` and do not replace it with a fresh empty volume) for a seamless zero-data-loss transition.
:::

::: warning Public Exposure & Same-Host Reverse Proxy Recommendation
If this container is only proxied by a reverse proxy on the same host and should not be directly reachable on the LAN, bind `ports` to `"127.0.0.1:25600:25600"`. If the reverse proxy shares the same Docker network as MangaAlpha, you can omit `ports` altogether and proxy directly to `http://mangaalpha:25600`.
:::

---

## Method 4: Build from Source

A full build (including the embedded Suwayomi web reader frontend bundle and `tsc --noEmit` type checks) requires:
- Go `1.26+`
- Node.js `24+`
- Python 3
- `pnpm` (or `corepack` enabled)

```bash
git clone https://github.com/xJogger/MangaAlpha.git
cd MangaAlpha
make build
./mangaalpha
```

---

## First Launch & Admin Initialization

On first launch, before any administrator exists in the database, all application pages redirect to `/setup` and API endpoints return `401 SETUP_REQUIRED`.

1. **Interactive web initialization**: Open `http://127.0.0.1:25600/` and set your primary administrator username and a strong password. Once created, `/setup` and `/api/v1/claim` are **permanently locked**.
2. **Unattended initialization (recommended for public deployments)**: Pre-configure the two environment variables below before the very first startup so MangaAlpha creates the primary administrator automatically on an empty database and immediately locks the claim endpoint, eliminating any registration race window:

```bash
FK115_ADMIN_USERNAME=your_admin_name
FK115_ADMIN_PASSWORD=your_strong_password
```

After initialization completes, both environment variables are ignored on subsequent restarts and can be safely removed from your configuration.

<ThemedShot
  id="web-setup"
  alt="Initial administrator setup form on first launch"
  caption="First-launch administrator setup page (/setup): once the primary admin account is created, the setup endpoint is permanently locked."
/>

- **① Admin username field**: Enter the primary administrator username (2–64 characters), followed by a login password of at least 8 characters and its confirmation.
- **② Complete Setup & Enter Bookshelf button**: Validates the password, creates the administrator account, and redirects directly into the bookshelf.

---

## Common CLI Flags & Environment Variables

| Flag | Environment Variable | `v3.7.0` Default | Description |
| --- | --- | --- | --- |
| `--host` | `FK115_HOST` | `0.0.0.0` | HTTP listen address (set to `127.0.0.1` when behind a same-host reverse proxy) |
| `--port` | `FK115_PORT` | `25600` | HTTP listen port |
| `--data-dir` | `FK115_DATA_DIR` | Windows: prefers `<exeDir>\data` (retains legacy C: drive DB if present; falls back to `%LOCALAPPDATA%\fake-komga-115\data` if unwritable)<br>Linux / macOS: `./data`<br>Docker: `/data` | Directory for the primary SQLite database, Bangumi index, extended metadata, covers, and caches |
| `--open-browser` | `FK115_OPEN_BROWSER` | Windows: `true` / Others: `false` | Whether to automatically open the default browser on startup |
| `--no-tray` | `FK115_NO_TRAY` | `false` | Windows only: disable the system tray icon and run headless in the background |
| `--trusted-proxies` | `FK115_TRUSTED_PROXIES` | Loopback & common private ranges by default | Comma-separated trusted proxy IPs/CIDRs or presets (`default`, `cloudflare`, or `none` to disable) |
| `--version` | — | — | Print the version number and exit |
| — | `FK115_ADMIN_USERNAME` | — | Primary admin username (applied only on first uninitialized boot) |
| — | `FK115_ADMIN_PASSWORD` | — | Primary admin password (applied only on first uninitialized boot) |

For the complete reference, see [CLI Flags & Environment Variables](/en/reference/cli-and-env).

---

## Next Steps

- Exposing MangaAlpha on the public internet with a domain: continue to [Public Reverse Proxy & HTTPS](/en/guide/reverse-proxy)
- Connecting 115 Cloud Drive, local/SMB directories, or WebDAV: continue to [Storage Sources & Union Libraries](/en/guide/storage-and-libraries)
