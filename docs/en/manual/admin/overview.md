---
title: "Admin Panel Overview"
description: "Overview of the MangaAlpha Admin Panel (/admin): version and data directory status, cross-platform update checks, single-binary seamless self-upgrade, official feedback center, redacted diagnostics export, and encrypted archive password vault management."
---

# Admin Panel Overview

<PageMetaBar role="Primary Admin" entry="/admin" since="v2.0.0" />

`/admin` is MangaAlpha's global administration panel, accessible exclusively to the primary admin account. It is strictly separated from personal account preferences (`/account`): regular users attempting to call administrative endpoints under `/admin/api/*` (anything outside personal `/admin/api/me/*` and `/admin/api/kobo-send/*`) are blocked immediately by the `requireAdmin` middleware with HTTP `403`.

The Admin Panel is organized into 7 global configuration and operations tabs covering Overview & Connections, Storage Sources, Libraries, Metadata Scraping, Background Jobs, Cache & Settings, and Users & Security.

<ThemedShot id="admin-overview" alt="Admin Panel overview and library statistics" caption="The Overview & Connections tab displays library statistics, client connection URLs, index metrics, and the redacted diagnostics export entry." />

- **① 7-Tab Admin Navigation Bar**: switch across **Overview & Connections**, **Storage Sources**, **Libraries**, **Metadata Scraping**, **Background Jobs**, **Cache & Settings**, and **Users**.

## Version Info & Data Directory Overview

Opening the **Overview** tab in `/admin` summarizes key runtime state in one place:

- **Software Version & Major Release Codename**: displays the running server version; unauthenticated sessions and public read-only endpoints never expose version strings or codenames.
- **Active Data Directory (`DataDir`)**: shows the resolved data directory currently mounted by the server (including the location of the primary `fake-komga-115.db` database). After migrating drives on Windows (e.g., C→D) or moving between Linux native and Docker, check this panel first to verify the data directory path, library count, and series/book counts (see [CLI Flags, Environment Variables & Directory Layout](/en/reference/cli-and-env) and [v3.7.0 Release Notes (Chinese)](/changelog/v3.7.0)).
- **Library & Client Access Summary**: summarizes active libraries, hidden libraries, total series and books, and quick setup hints for the official Android client and third-party Komga/OPDS apps.

## Cross-Platform Update Checking

The built-in `internal/updater` module manages release discovery across the Admin Panel and Agent API:

- **Automatic Schedule & Three-Tier Discovery Fallback (hardened in `v4.5.0`)**: checks GitHub Releases every `24` hours by default (network calls reuse the dedicated metadata proxy configured in Admin Settings and never implicitly pick up system proxies; after `3` consecutive background failures, automatic exponential backoff scales to `6h` / `12h`, while manual checks always run immediately). If `api.github.com` returns `403`/`429`, times out, resets connections, hits TLS errors, or responds with `5xx`, the updater falls back to GitHub web `302` redirect discovery, and if both fail it consults the read-only static version pointer at `https://malpha.cc/releases/latest.json` (**bare `malpha.cc` is used solely for lightweight version discovery and is permanently blocked from hosting binaries, APKs, or `SHA256SUMS`**).
- **Three-Domain Isolation & `dl.malpha.cc` Mandatory `Ed25519` Verification Fallback (`v4.10.0+`, Windows `10061` fixed in `v4.11.0`)**: server self-updates enforce strict physical separation across three host domains — ① Read-only version pointer (`malpha.cc`, never serves binaries); ② Official GitHub origin (`github.com` / `api.github.com` / `*.githubusercontent.com`, preferred download origin validating `SHA256SUMS.sig` and `SHA256SUMS`); ③ Mandatory signed accelerated mirror (`https://dl.malpha.cc/releases/<tag>/`, pinned to exact host `dl.malpha.cc` with cross-host redirects rejected). Whenever fetching `SHA256SUMS` or the release archive from GitHub times out, resets, refuses connections (including Windows `WSAECONNREFUSED 10061`), hits TLS blocks, or returns `403`/`429`/`5xx`, the updater seamlessly falls back to `dl.malpha.cc` and **unconditionally enforces Fail-Closed verification** against compiled-in `Ed25519` public keys (verifying `SHA256SUMS.sig` bound to `xJogger/MangaAlpha` and exact target `tag` to defeat downgrade replay, then matching the streamed archive's SHA-256). Missing signatures, verification failures, or dual-origin download failures abort immediately (keeping the update banner visible with one-click self-upgrade disabled).
- **Manual Check & Release Notes**: admins can trigger a manual update check from Overview and inspect release summaries directly.
- **Auto-Check Toggle & Ignore Version**: enable or disable the 24-hour background check, or ignore a specific release version to mute repeat notifications.
- **Android Client Coordination**: in remote mode, the official Android app runs update checks natively; in local embedded server mode, it can share the embedded Go server's update checker and proxy configuration (automatically skipping non-manual background checks on metered cellular connections).

## Single-Binary Seamless Self-Upgrade (`v3.5.0+`)

On deployments that support in-place executable replacement, the Admin Panel offers one-click self-upgrade upon detecting a new version—no manual archive downloads or stop-and-replace steps required.

### Supported & Auto-Disabled Environments

| Runtime Environment | Self-Upgrade Support | Behavior & Notes |
| --- | --- | --- |
| Standalone binary (Linux / macOS) | Supported | Downloads platform archive, verifies checksum, atomically replaces executable, and restarts smoothly |
| `symlink_current` versioned layout (Unix) | Supported | Stages downloads inside `releases/` on the same mount (preventing cross-device `EXDEV`), extracts, and atomically swaps the `current` symlink |
| Windows desktop tray edition | Supported | Safely renames the running `.exe`, puts the new binary in place, spawns the new process, and preserves the resolved `--data-dir` |
| Docker container (`/.dockerenv` / `FK115_IN_DOCKER`) | Auto-disabled | Hides or disables the self-upgrade button with an explanation to prevent overwriting container layers; upgrade by pulling the new image |
| Read-only or non-writable binary directory | Auto-disabled | Automatically disables self-upgrade with an explanation whenever the directory lacks write permission |

### Self-Upgrade Flow & Safeguards

1. **Dual-Origin Download, Offline `Ed25519` Verification & Checksum Match**: prefers fetching the official OS/arch release archive (named `mangaalpha_vX.Y.Z_<os>_<arch>` since `v2.3.0`) from GitHub Releases and verifying `SHA256SUMS.sig` + `SHA256SUMS`; if GitHub is blocked or times out, seamlessly switches to `https://dl.malpha.cc/releases/<tag>/` and enforces compiled-in `Ed25519` signature verification (bound to repository and version tag) plus streamed archive SHA-256 verification, aborting immediately on any failure.
2. **Optional Database Backup**: optionally backs up `fake-komga-115.db` right before applying the upgrade to minimize major-version migration risk.
3. **Atomic Swap & Flag Forwarding**: on both Windows and Linux/macOS restarts, automatically locks and forwards the currently resolved `--data-dir` flag so the upgraded process mounts the exact same data directory (legacy Windows installations still pointing to `%LOCALAPPDATA%\fake-komga-115\data` will never accidentally switch databases).

::: tip Container & Upgrade Advice
For Docker deployments, pin explicit release tags (recommended `xjogger/mangaalpha:v4.11.0`; the legacy image repo `blacktal/fake-komga-115` stays synced in parallel) and recreate the container to upgrade. Back up your data directory before cross-major upgrades — see [Upgrade, Self-Upgrade & Migration](/en/guide/upgrade-and-migration).
:::

## Official Feedback Center & Redacted Diagnostic Logs

Starting in `v4.2.0`, **Cache & Settings** (`/admin?tab=settings#diagnostics`) places the **Official Feedback Center** card right above **Redacted Diagnostic Logs**:

- **One-Click Bug Reports with Logs & Screenshots**: claim your personal feedback token via GitHub at the [Official Feedback Center](/en/feedback) and bind it in Admin Settings. When reporting bugs, E-Ink issues, or scraping anomalies, you can attach the current redacted diagnostic bundle and up to 3 PNG / JPEG / WebP screenshots (EXIF / GPS metadata is automatically stripped);
- **Strict Privacy & Non-Blocking Design**: feedback tokens are redacted across all logs and responses, the official submission endpoint is hardcoded so environment variables cannot hijack it, and the card loads asynchronously with a 5-second timeout and 60-second negative offline cache so offline or slow networks never block other settings.

### Redacted Diagnostic Logs & Export

MangaAlpha includes a cross-platform redacted diagnostics engine (`internal/diagnostics`) that produces clean, shareable troubleshooting context:

- **Storage & Rotation**: records allowlisted runtime events in structured JSONL files rotated with size caps under `<DataDir>/diagnostics/` and **never uploads them automatically to any external server**. Since `v4.3.0`, a separate high-priority alert log (`alerts.jsonl` / `alerts.jsonl.1`, `2×256 KiB`) permanently reserves space for `504` database timeouts and `500` database errors so verbose debugging traffic can never flush out critical faults.
- **Covered Subsystems & Phases**: storage scanning, archive decoding & decryption (corrupt-archive page errors are short-window throttled against log flooding), WebDAV calls, Bangumi scraping & sync, external metadata hub (`extmeta_repo`, `extmeta_sync`, `extmeta_cover`), update checks (default `concise` allowlist preserves `update_check`, startup `version`, and proper Windows WinSock `CONN_RESET` classification), startup failure diagnostics, plus `v4.5.1` throttled `60s` error telemetry for Komga / OPDS / SSE / Kobo API anomalies, cover timeouts, and PDF page reads (missing API resource paths automatically redact IDs to `{id}`).
- **Verbose Troubleshooting Mode**: toggle verbose diagnostics in Admin Settings, reproduce the issue, and export the sanitized report or clear historical logs in one click.
- **Mandatory Redaction**: strips full URLs, credentials, Access/Refresh Tokens, Session Cookies, API Keys, short-lived `downurl` links, raw IP addresses, and private file paths before disk write or export. `ClassifyError` strips URLs prior to classification so unusual filenames never skew error categories.

## Encrypted Archive Password Vault

The server natively supports non-solid encrypted ZIP (ZipCrypto and WinZip AES-128 / 192 / 256) and non-solid encrypted RAR4 / RAR5 (`-p` file encryption and `-hp` header encryption); solid RAR, multi-part RAR, and 7z are not supported.

- **Reader Workflow**: opening a password-protected archive in the web reader (`/reader/*`) or official Android native reader prompts for the password; once unlocked, the saved password automatically reuses across sibling encrypted volumes in the same folder.
- **Security Boundary & Vault Controls**: saved archive passwords reside in local SQLite (governed by `0600` file permissions alongside the data directory). **Regular users can never read stored vault passwords**; only the primary admin can inspect the plaintext vault or clear it with one click in the Admin Panel.

## Related Pages

- [Storage Sources Management](/en/manual/admin/sources)
- [Cache & System Settings Dictionary](/en/manual/admin/settings)
- [Multi-User Management & Permissions](/en/manual/admin/users)
- [Security & Privacy Boundaries](/en/reference/security)
- [CLI Flags, Environment Variables & Directory Layout](/en/reference/cli-and-env)
