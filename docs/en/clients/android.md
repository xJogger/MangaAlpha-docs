---
title: Official Android Client
description: Complete guide to the official MangaAlpha Android clients (io.github.xjogger.mangaalpha & .eink) — shared pure B&W zero-flicker native E-Ink bookshelf and reader, v3.7.0 remote shell acceleration, 1:1 Mihon v0.21.3 native reader, E-Ink optimizations, and embedded local server constraints.
---

# Official Android Client

<PageMetaBar role="All Users" entry="Android Client (io.github.xjogger.mangaalpha / .eink)" since="v3.6.0" />

Since `v4.3.0`, the official MangaAlpha Android client ships in two independently coexisting signed flavors (same signing certificate, distinct package names, installable side by side on the same device):

- **Standard Edition (`mangaalpha-arm64.apk`, `io.github.xjogger.mangaalpha`)**: Built for **Android 8.0+ (`minSdk 26`) ARM64** phones and tablets (`v4.12.0` stable, `versionCode=4120099`). Fresh installs default straight into the Remote Connection web bookshelf (with a fixed 5-tab mobile bottom bar, the Booklists 3rd Tab **Page Favorites** masonry gallery, and the `v4.12.0` universal secure WebView download channel) + built-in native reader (including one-tap top-bar **Save Page** favorites, compact cross-device progress conflict banner, zero-AI basic local magnifier, three magnification modes, and a fixed top-bar page actions entry), with 24-hour background update checks on unmetered networks. You can switch anytime in **Mobile Settings** to **Embedded Local Server Mode** or **E-Ink Mode**. **Both the Standard APK and the E-Ink Edition APK share the exact same pure black-and-white (`#000000`/`#FFFFFF`), zero-flicker native E-Ink bookshelf and native reader**: enabling E-Ink Mode in the Standard APK enters the native E-Ink bookshelf directly (no longer relying on the retired browser web `/eink` shell) while keeping the embedded local server continuously connected when local server mode is active. In-place upgrades over older local-server installs automatically preserve the previous running mode.
- **Standalone E-Ink Edition (`mangaalpha-eink.apk`, `io.github.xjogger.mangaalpha.eink`)**: Purpose-built for open Android E-Ink devices, with backward compatibility down to **Android 6.0+ (`minSdk 23`)** and dual-ABI **`arm64-v8a` + `armeabi-v7a`** builds (`v4.12.0` stable, `versionCode=4120099`). It physically strips out **WebView, the embedded Go server, and AI model weights** (zero footprint). Its entire bookshelf, series details, settings, and reader run on the same shared pure black-and-white (`#000000`/`#FFFFFF`), zero-animation paginated native interface (`v4.9.0` adds a pure B&W night mode decoupled from manga color inversion and optional `eink_offload_v1` `/api/v1/eink/*` real-time server-side compute offload; `v4.11.0` adds the shared pure B&W zero-animation top-bar **Save Page** star toggle in the reader while keeping the E-Ink bookshelf waterfall-free; `v4.12.0` consolidates EPUB export onto the shared `Download/MangaAlpha` download core) with a high-contrast monochrome icon. It bundles Google `GTS Root R1/R4` and Let's Encrypt `ISRG Root X1/X2` root certificates alongside per-origin TOFU self-signed certificate pinning, VeraDroid hardware full refresh, ADB-free hardware ripple probing, pure B&W shaped bubble stickers, and 24-hour independent self-update checks.
- **Downloads & In-Place Upgrades (Official Accelerated Direct Link + GitHub Releases Fallback)**: Any APK of the same flavor, same signature, and higher `versionCode` upgrades in place while preserving all data and settings (uninstalling wipes internal app data). All release APKs are verified for `16 KB` ELF page alignment:
  - **Standard Edition (`mangaalpha-arm64.apk`)**: [Official Accelerated Direct Link (Proxy-Free)](https://dl.malpha.cc/releases/latest/mangaalpha-arm64.apk) · [GitHub Releases Official Fallback](https://github.com/xJogger/MangaAlpha/releases/latest)
  - **Standalone E-Ink Edition (`mangaalpha-eink.apk`)**: [Official Accelerated Direct Link (Proxy-Free)](https://dl.malpha.cc/releases/latest/mangaalpha-eink.apk) · [GitHub Releases Official Fallback](https://github.com/xJogger/MangaAlpha/releases/latest)
  - **Checksums & Offline `Ed25519` Signature**: [`SHA256SUMS`](https://dl.malpha.cc/releases/latest/SHA256SUMS) + [`SHA256SUMS.sig`](https://dl.malpha.cc/releases/latest/SHA256SUMS.sig) (published starting in `v4.10.0+`, binding the repository and exact version tag to prevent cross-version downgrade replay)

## Runtime Architecture & Mode Switching (`v4.3.0` Streamlined)

The Standard Edition supports two runtime architectures: **Remote Connection** and **Embedded Local Server**. Since `v4.3.0`, fresh installs default straight into Remote Reader Mode, and all modes can be switched anytime in **Mobile Settings** (the Standalone E-Ink Edition always uses the pure B&W native remote architecture without WebView or embedded server overhead):

| Launch Mode | Architecture | Target Devices & Use Cases | Core Behavior |
| --- | --- | --- | --- |
| **E-Ink Mode (Native E-Ink Bookshelf)** | Remote Connection / Embedded Local Server | Open Android E-Ink tablets and phones | Enters the shared pure B&W, zero-flicker **native E-Ink bookshelf** and Mihon native reader directly (identical to the Standalone E-Ink APK), no longer relying on the retired browser web `/eink` shell. In remote mode it starts no local Go server or persistent notification; when enabled in the Standard APK with the embedded local server active, it connects over loopback and **keeps the background `ReaderService` continuously connected**. You can switch back to Standard Color Mode in one tap anytime from the native E-Ink settings page. |
| **Reader Mode (Remote Server)** | Remote Connection | Android phones and tablets | Starts no local Go server or persistent notification; connects to your home NAS or reverse proxy (LAN HTTP or public HTTPS) using the full-screen WebView bookshelf and built-in Mihon native reader. |
| **Server + Reader Mode (Embedded Local Server)** | Embedded Local Server | Standalone mobile hosting or offline reading | Runs the embedded pure Go server (`internal/app.App`) via `gomobile bind`, managing Android SAF directories, 115 Cloud Drive, and WebDAV libraries, with optional LAN sharing. Can switch into the native E-Ink bookshelf at any time without disconnecting the embedded local server. |

- **Remote Sync Mechanism**: Both E-Ink Mode and Reader Mode synchronize reading progress, collections, readlists, low-bandwidth preferences, and native reader settings bidirectionally via Komga REST under the active account. The Standard Edition's native E-Ink settings page includes a one-tap entry to **Switch back to Standard Color Mode / Mobile Settings**, with no URL parameter workaround required.
- **Embedded Local Server Listening & LAN Sharing**: By default, the embedded server listens only on `127.0.0.1` (isolated loopback access with internal credentials). After setting the primary administrator password, you can enable **LAN Access** in **Mobile Settings** to bind an additional listener on `0.0.0.0:<port>` (default `25600`). Even if the LAN port conflicts, the loopback service remains fully usable. A foreground service keeps the server alive when the screen locks or the app moves to the background, and you can stop it from the notification or settings (it never auto-starts on device boot).

## `v3.7.0` Remote Shell Cold-Start Bookshelf Acceleration

To eliminate long spinners on first bookshelf load over public networks, `v3.7.0` overhauled the shell networking and sync pipeline:

- **OkHttp 4.12 & Whitelist Disk Cache**: `OriginWebRequests` migrated from `HttpURLConnection` to OkHttp 4.12 with HTTP/2 multiplexing, a process-wide shared connection pool, transparent Gzip, and a strict path-whitelisted **`48 MiB`** disk cache.
- **Scoped Thumbnail Caching**: Thumbnail requests carrying `?u=<userId>&v=<coverVer>` honor the server's `private, max-age=86400, must-revalidate` and `Vary: Cookie` headers (local and unversioned static assets use in-memory conditional requests that transparently materialize `304` into `200`). The disk cache is **immediately purged on logout, account switch, or server switch**, while HTML documents and private JSON/SSE endpoints always bypass cache.
- **Startup Auth & Preference Deduplication**: `ReaderPreferences` caches the `session.key -> userId` mapping and deduplicates preference sync triggered by `MainActivity`'s `onResume` and `onPageFinished` callbacks, preventing redundant startup blocking.
- **Full-Screen Viewport, Legacy WebView (Chromium 80+) Hardening & Native Fallback (`v4.2.0+`)**: Removed the legacy `44dp` native top bar so the web bookshelf fills the viewport with proper status-bar and cutout insets; the injected `reader-return.js` bridge stays strictly ES5. `v4.2.0` eliminated Chromium 80 syntax incompatibilities across the SPA and stylesheets. `WebViewCompat` parses the actual `Chrome/<major>` version from the User-Agent (failing open on non-standard engines such as Huawei ArkWeb to avoid false positives), displaying a friendly native fallback page only when WebView is missing/corrupted, `< 80`, or fails to mount the SPA (offering Retry, **Mobile Settings**, or switching to the zero-WebView **native E-Ink bookshelf**). When Chromium is `< 95`, the web reader settings prompt you to prefer the built-in native reader or update Android System WebView.

## 1:1 Mihon `v0.21.3` Native Reader

The built-in native reader is adapted from Mihon `v0.21.3`'s Jetpack Compose Material 3 interface and paged/webtoon rendering engine:

- **Classic Mihon Light/Dark 30-Token Palette**: Standard mode defaults to Mihon `v0.21.3`'s classic light and dark **30-token** palettes (`ReaderMihonLightColors` / `ReaderMihonDarkColors`), featuring translucent slide-in top/bottom bars, a pill-shaped horizontal scrubber, optional left or right vertical stepper slider, outlined page numbers, and tap-zone hints. Chapter transition pages adapt automatically to the background color (pure black, dark gray, pure white, or auto-sampled edge color), E-Ink mode, and inversion state, with **Next Volume** / **Previous Volume** buttons and tap/volume-key navigation.
- **6 Reading Modes & 6 Scale Types**:
  - Reading modes: Default, Left to Right, Right to Left, Vertical Paged, Webtoon, and Continuous Vertical (resolved strictly by **Per-Series Manual Override > Server Explicit Direction > Global Default / Auto-Webtoon**).
  - Scale types: Fit Screen, Stretch, Fit Width, Fit Height, Original Size, and Smart Fit; zoom start position supports Auto, Left, Right, or Center; includes landscape zoom, tap-to-pan priority, automatic border cropping, wide spread splitting and rotation handling, and tablet/landscape dual-page spreads (including cover-first single-page toggle).
- **Three-Platform Scale-Adaptive Anti-Moiré, Full NeeView Filter Suite & 5th-Gen AI In-Place Shaped Bubble Stickers (`v4.10.0` / `v4.11.0`)**: Verified against shared golden vectors across Web, Android C++, and Server Go (13 `scaleAdaptiveCases` + 7 raster fixtures within `<= 2 LSB / PSNR >= 59.7 dB`), the **three-layer orthogonal manga filter engine** runs Spatial Layer (all 6 separable kernels `Mitchell`/`Lanczos3`/`Spline36`/`Catmull-Rom`/`Area`/`Bilinear` + scale-adaptive anti-moiré/USM sharpening tapering cleanly to zero blur at `r >= 0.85`, with webtoon tiles locked to `dstW/srcW` horizontal scale ratio to prevent seams) → Color Layer (levels, brightness/contrast, saturation, hue, invert, monochrome — hardware-accelerated via AGSL on Android 13+, with a pure C++17 zero-STL 1D/33³ tetrahedral 3D LUT fallback on all versions and `v4.4.0` `NaN`/`±Inf` safety guards) → Viewport Layer, with zero re-fetching on color tweaks. `v4.11.0` upgrades the zero-implicit-fetch manga speech-bubble magnifier to the 5th-generation **`arch=5 W8A8`** single-source kernel (`0 LSB` deterministic box-filter parity with Web `bubble_core.wasm`):
  - **Standard Edition (`>= 4 GiB` RAM recommended)**: Bundles the `v4.11.0` Android golden-tier **`v5-Unified-22` `384×384×5` `arch=5 W8A8` `1.48 MiB`** offline three-head model (`-32.4%` smaller than `2.19 MiB`) with `15×1 / 1×15` `StripDW`, `0-LSB` cross-platform SiLU, and `2–4` thread `pthread` parallel inference. Speech bubbles lift transparently along their real ink contours in place; older devices with `< 4 GiB` RAM or `isLowRamDevice` automatically disable neural mode for stability. On Android 13+, dual-layer shadow/foreground separation and an AGSL fringe-removal shader prevent filters from tinting drop shadows. Tap any sticker to cycle zoom levels, or switch back to **Classic Card** anytime.
  - **Standalone E-Ink Edition (runs on `>= 512 MiB` RAM)**: Maintains a literal `0 B` model footprint and automatically enables `0ms` pure B&W "white moat + black outline" shaped stickers with zero grayscale gradients or ghosting.
- **Dual-Flavor Reader Top-Bar "Save Page" Star & Cross-Device Progress Conflict Banner (`v4.11.0`)**: Both Standard and E-Ink flavors share the reader top-bar star toggle (one-tap on single pages, RTL/LTR spread picker on two-page spreads, hidden with zero network calls in Incognito; E-Ink renders pure B&W zero-animation inverted states and dialogs). When another device advances further in the same volume, a compact top banner lets you jump to the remote page in one tap, alongside unified offline-queue `stale` conflict handling.
- **Live `/load-status` Progress & Dual-Priority Channels**: Book opening and slow pages poll `/api/v1/books/{id}/load-status[?page=N]` alongside real OkHttp byte-progress callbacks to show the storage source, current stage, and downloaded bytes/percentage. Requests split into high-priority visible-page and low-priority background-prefetch channels, canceling stale prefetches immediately on page turn or scrub; foreground visible pages automatically perform one silent retry on transient `502`/`503` responses.
- **Color Filters, Brightness & Image Codecs**: Supports `-75%` to `100%` custom brightness (negative values apply a dimming overlay), 4-channel RGBA filters (6 blend modes), grayscale, and color inversion (opening the **Color Filter** tab automatically clears the modal scrim for live preview). Native decoding supports JPEG, PNG, GIF, WebP, AVIF, HEIF, and JXL with tiled rendering, plus an in-reader password dialog for encrypted archives.
- **Long-Press `/raw` Lossless Actions & Low-Bandwidth Sync**: Long-pressing a page opens the page action sheet (Save to Gallery, Share Image, Copy to Clipboard, and Admin Set as Volume Cover); Save, Share, and Copy **always fetch `/api/v1/books/{id}/pages/{page}/raw`** for untouched lossless originals. Reader settings stay synchronized with the account low-bandwidth toggle (`1280px` / JPEG 75%; locked when the server enforces low bandwidth). In Remote Mode, if a single page takes longer than `3.5s` and is at least `1.5 MiB`, the reader suggests enabling temporary low-bandwidth mode for the current volume. Outside E-Ink Mode you can switch back to the built-in web reader anytime; standard native settings persist under the account-scoped `android.reader.*` (`android.reader.global` / `android.reader.series.<seriesID>`) namespace.

<ThemedShot
  id="android-reader-bars"
  alt="Android native reader horizontal toolbar and scrubber"
  caption="The Android native reader uses the classic Mihon v0.21.3 light/dark 30-token palette, providing top return/web-switch controls, a bottom pill page bar, and 4 quick-action buttons."
/>

<details>
<summary>Expand to view: Reading Mode & Scale Settings Panel / Quick Switcher</summary>

<ThemedShot
  id="android-reader-settings"
  alt="Android native reader full settings panel"
  caption="The full reader settings panel includes Reading Mode, General, and Color Filter tabs for configuring direction, rotation, 6 scale types, and zoom start position."
/>

<ThemedShot
  id="android-reader-quick-settings"
  alt="Android native reader quick reading mode switcher"
  caption="Tap the bottom reading-mode icon to open the quick switcher and override the current series direction or revert to the global default."
/>

</details>

<details>
<summary>Expand to view: Long-Press Page Action Sheet (Save / Share / Copy / Set Cover)</summary>

<ThemedShot
  id="android-reader-page-actions"
  alt="Android native reader long-press page action sheet"
  caption="Long-press a page to open the action sheet (choosing the specific page on spreads); Save, Share, and Copy always request /raw lossless originals."
/>

</details>

## Dedicated E-Ink Mode Optimizations (`v3.7.0` – `v4.10.0`)

Designed specifically for high-latency, ghosting-prone E-Ink displays and older devices, the native E-Ink experience is shared identically across **both the Standard APK (in E-Ink Mode) and the Standalone E-Ink Edition APK**:

- **Shared Native E-Ink Bookshelf, Session Mirror & Continuous Embedded Server (`v4.10.0`)**: Enabling E-Ink Mode in the Standard APK launches the exact same pure B&W, zero-flicker native E-Ink bookshelf (`EinkBookshelfActivity` plus details, settings, cover loader, and EPUB export) as the Standalone E-Ink APK — completely independent of the retired browser web `/eink` shell. Standard Edition's `PlatformCookieStore` dual-writes and reconciles cookies with `CookieManager` (including logout cleanup) so switching between color WebView and native E-Ink never drops sessions. When Local Embedded Server mode is active, entering E-Ink Mode keeps `ReaderService` continuously alive on `127.0.0.1` (providing an uninitialized escape button when needed, plus one-tap entries in E-Ink Settings to switch back to Standard Color Mode or open Mobile Settings).
- **Isolated E-Ink Settings (`android.reader.eink.*`), Decoupled Night Mode & Tab 3 Four-Dimension Server Offload**: E-Ink Mode maintains independent defaults saved under `android.reader.eink.global` and `android.reader.eink.series.<seriesID>`, **never cross-polluting standard phone/tablet settings**. Showing full-screen controls keeps system bars stable without triggering transition animations. Top of reader settings **Tab 3 (Color Filter)** aligns identically with the official KOReader plugin's 4-dimension `eink_offload_v1` (`pipeline_rev=2`) offload controls (**Preset** `Crisp B&W / Balanced / Fast`, **Anti-Moiré**, **Server Dithering** `Floyd / Atkinson / Bayer / Off`, and **Line Sharpening**), with automatic anti-blur fallback against legacy `pipeline_rev < 2` servers, alongside pure B&W night mode decoupled from manga page inversion.
- **Pure B&W Zero-Animation UI, Zero-Scroll Pagination & Clean Account/Server Reset**: Automatically activates the pure B&W zero-animation theme (`ReaderEinkColors`). Reader settings, quick settings, and page actions all use **same-Activity zero-scroll adaptive paginated overlays** (paginated by measured block height, with static `Prev / Page X / Y / Next` buttons, dismissed via Back, backdrop tap, or Close, with zero clipping even on tiny viewports or large font scales). All sliders become static stepper buttons with `250ms` coalesced write-back. Switching remote servers or accounts wipes all in-memory bookshelf state, cover caches, navigation stacks, and account state (`v4.4.0` hardened).
- **Tap-Only Page Bar & Numeric Jump Dialog**: Bottom and side page controls are replaced by pure tap steppers (`-1 / Page X / Y / +1`, respecting RTL reading direction); tapping the page indicator opens a same-window numeric page-jump dialog.
- **Hardware-Reflected EPD Full Refresh, iReader Ripple & ADB-Free Hardware Probe (`v4.1.0+`)**: `EinkRefreshHelper` probes and invokes vendor hardware full-refresh APIs at runtime via reflection (covering Onyx `EpdController` / `ViewUpdateHelper`, Rockchip `requestEpdMode`, NTX, and generic `EinkManager`). If unavailable or failing, it automatically falls back to a **`250ms` white-black double flash** (`125ms` pure white + `125ms` pure black) software de-ghosting cycle, defaulting to every `5` page turns (configurable `1–10`). iReader SmartOS 4+ devices with `EPDCDevice` support global **Ripple Refresh** (`Off / Slow / Standard / Fast`, default `Standard`, with `v4.1.0` refresh elevation fixes eliminating degradation after ~15 pages when full refresh is off). E-Ink Mode also includes a one-tap read-only **Record Baseline / Probe & Report E-Ink Hardware Info** tool (privacy-safe whitelisted fields) that exports alongside server diagnostic logs to help support new E-Ink models without physical hardware on hand.
- **Physical Key Pagination & `85%` Webtoon Stepping**: Supports `PageUp` / `PageDown`, D-pad, and volume keys (volume-key turning is enabled by default in E-Ink Mode and invertible, working across both the native E-Ink bookshelf and the reader). Webtoon mode disables smooth scrolling and fling inertia: swipes and tap zones step strictly by **`85%` viewport height** (snapping cleanly to the exact remaining distance near chapter transitions) to eliminate drag ghosting.

## Interface Language Switching (`语言 / Language`)

Starting in `v4.10.0`, both Android flavors natively support explicit **简体中文** (default) and **English** UI switching with self-named labels persisted in internal `SharedPreferences`, without restarting the OS or changing your device system language:

- **Standard Edition (`mangaalpha-arm64.apk`)**: The top first card in **Mobile Settings** provides **`语言 / Language`** (`简体中文` / `English`). Switching immediately redraws native settings and **synchronizes bidirectionally in real time with zero delay** across the embedded WebView bookshelf (`fk115_ui_lang`) and the background embedded-server notification (`ReaderService`) — whether toggled from the web top bar or native settings, both stay in lockstep.
- **Native E-Ink Bookshelf (Standalone E-Ink Edition & Standard Edition E-Ink Mode)**: Bottom 5 primary tabs switch cleanly to **`Home | Library | Saved | Lists | History`** (and Settings sub-tabs to **`Account | Display | Offload | Device | Update`**). Under **Settings → Display (`显示 / Display`)**, a **`语言 / Language`** chip row refreshes the entire Compose UI instantaneously via pure Kotlin `CompositionLocal` with zero flicker, zero WebView dependency, and zero mutation of global system `Locale`, verified overflow-free even at `1.30x` large text scale.

## Universal Secure Download Channel & Shared Dual-Flavor Download Core (`v4.12.0`)

Starting in `v4.12.0`, both Android flavors share a unified download foundation in `android/app/src/main` (`DownloadFileNameResolver`, `PublicDownloadStore`, and `AppDownloadEngine`), enabling every web-shell download and export in the Standard Edition while consolidating EPUB saving across Standard and Standalone E-Ink flavors:

- **End-to-End WebView Shell Downloads & Exports (Standard Edition)**: Covers Single-Page Favorites ("Download Original"), EPUB downloads, diagnostic & duplicate-manga `.txt` logs, streaming `ComicInfo.xml` `.zip` archives, offline metadata `.sqlite` exports, sanitized `.ndjson` mapping packs, and admin `pprof` snapshots via the dedicated `03-android-download-bridge.js` shard and the 6-method native `WebViewDownloadBridge`:
  - Same-origin `<a download>` clicks route directly through single-request `downloadGet` (eliminating duplicate `GET` streams under `OriginWebRequests` while keeping `WebView.setDownloadListener` as a safety net for unknown `Content-Disposition: attachment` responses);
  - Large `POST` exports (`.sqlite` / mapping packs) stream directly to disk via `downloadPost` with zero memory spikes, strictly enforcing an export-path allowlist and same-origin `Origin`;
  - In-memory `Blob` exports stream in `384 KiB` raw chunks (`<= 512 KiB` Base64) with automatic orphan `.part` cleanup on page reload or exit (desktop and mobile browsers remain 100% unchanged).
- **Atomic `Download/MangaAlpha` Storage & Security Guards**: All downloads write atomically into system **`Download/MangaAlpha`** with RFC 5987 UTF-8 filename decoding, `<= 180`-byte UTF-8 safe stem truncation, automatic `(1)` collision numbering, strict non-`2xx` rejection (never saving error HTML/JSON), `ServerHttp` TOFU certificate pinning & same-origin redirect isolation, `Semaphore(2)` bounded concurrency, and `<= 10 Hz` progress throttling preserving first and final frames.
- **Low-Distraction Notifications, Permission-Free Toast Fallback & Safe Open**: Displays progress via a silent `IMPORTANCE_LOW` notification channel that degrades smoothly to Toasts on Android 13+ when notification permission is not granted (never prompting mid-reading). Completed files show a bilingual Toast (`Saved to Download/MangaAlpha/{filename}`) and open safely via `content://` + `FLAG_GRANT_READ_URI_PERMISSION` (with Android 6–9 `<external-path>` `FileProvider` support and zero `file://` URI fallback). Diagnostics logs record only file extensions and byte sizes, never manga titles.

## Mobile Settings, In-App Updates & Redacted Diagnostics

- **Multiple Entry Points to Mobile Settings**: Accessible from the top bar of `/account`, `/admin`, `/login`, and `/setup`, the settings entry inside the native E-Ink bookshelf, the disconnected status screen, and the launcher long-press shortcut. In Embedded Local Server mode, it is also reachable from the persistent notification (pull down or long-press collapsed notifications on MIUI / HyperOS to expand the Settings and Stop actions).
- **In-App Updates, `dl.malpha.cc` Auto-Verified Fallback & Cellular Confirmation**:
  - Both architectures can check for updates from **Mobile Settings** (or **Settings → Update** in the Standalone E-Ink Edition), view release notes, and track download progress (fetched natively in Remote Mode, or reusing the embedded server's update/metadata proxy in Local Mode). Only lightweight version discovery falls back to `https://malpha.cc/releases/latest.json` when GitHub is unreachable — **bare `malpha.cc` never serves APK binaries or checksums**.
  - **Automatic Mirror Fallback & Mandatory `Ed25519` Offline Verification (`v4.10.0+`)**: APK downloads prefer GitHub Releases first; when direct GitHub access times out, resets, encounters TLS blocks, or returns `403`/`429`/`5xx`, the updater automatically falls back to `https://dl.malpha.cc/releases/<tag>/`. On the mirror path, a built-in zero-dependency pure-Java RFC 8032 `Ed25519` verifier (compatible down to `minSdk 23` Android 6.0) **unconditionally enforces Fail-Closed verification** using compiled-in public keys: it verifies `SHA256SUMS.sig` (bound to repository `xJogger/MangaAlpha` and exact target `tag` to prevent cross-version downgrade replay) plus the APK's SHA-256 against `SHA256SUMS`, blocking installation immediately on any missing signature, bad key, or tag mismatch.
  - Non-manual background update checks automatically skip on metered cellular connections; manual APK downloads display a data confirmation dialog first. After verification succeeds, installation since `v4.1.0` prefers standard `ACTION_VIEW` + `FileProvider` so configured **Shizuku / third-party installers** (e.g., InstallerX) work smoothly (offering an in-app chooser when no default is set to bypass vendor ROM hijacking, with silent fallback to the built-in `PackageInstaller`).
  - Embedded Local Server mode bridges metered network state in real time to the Go server (`internal/netguard`) via `mobile.SetNetworkMetered`, ensuring Bangumi and external metadata offline package syncs require confirmation on cellular (`409 CELLULAR_CONFIRM_REQUIRED`) and skip scheduled automatic runs.
- **Redacted Diagnostic Logs & Export**: Export or share troubleshooting reports from **Mobile Settings → Redacted Diagnostic Logs & Export** (verbose mode available in Local Mode). Logs rotate locally under a strict whitelist, never auto-upload, and strip credentials, download URLs, raw addresses, and private file paths during export.

## SAF & WebDAV Runtime Constraints

- **Read-Only Random Access for Android SAF Folders**: After authorizing a folder in **Admin → Libraries → Local → Select Phone Folder**, the app stores only the system-granted directory URI (if the OS revokes permission, re-selecting the same folder restores access). Scanning enumerates only file/folder names, sizes, and modification times; actual reading or maintenance performs random reads through system file descriptors (with document ID caching, transient `EXTRA_LOADING` retries, real FD size calibration, and ZIP/RAR magic-byte fallbacks). **Document providers that do not support random reads will never trigger full-archive copying** — switch to a local directory with random access or WebDAV instead.
- **WebDAV & Background Keepalive**: WebDAV supports transient disconnect and bounded backoff retries on `429` / `5xx`, preserves `Range` headers across redirects while stripping cross-host credentials, and calibrates zero-reported file sizes. If running CloudDrive2 on the same phone for large scans or long reading sessions, set Android battery optimization to **Unrestricted** for both CloudDrive2 and MangaAlpha.
- **Storage Paths**: Local databases, covers, Range caches, and page caches live in the app's private storage directory, and SQLite temp files write to the app's private cache directory. Adjust cache caps in System Settings to match available phone storage.

## Related Pages

- [E-Ink Ecosystem & Dual-Endpoint OPDS](/en/clients/eink-and-opds)
- [Account E-Ink & Device Settings](/en/manual/account/eink-mode)
- [Low-Bandwidth Mode & Lossless Originals](/en/manual/account/low-bandwidth)
- [Storage Source Management](/en/manual/admin/sources)
- [v4.12.0 Changelog](/en/changelog/v4.12.0)
- [v4.11.0 Changelog](/en/changelog/v4.11.0)
- [v4.10.0 Changelog](/en/changelog/v4.10.0)
- [v4.9.0 Changelog](/en/changelog/v4.9.0)
- [v4.8.0 Changelog (ZH)](/changelog/v4.8.0)
- [v4.7.2 Changelog (ZH)](/changelog/v4.7.2)
- [v4.6.0 Changelog (ZH)](/changelog/v4.6.0)
- [v4.5.1 Changelog (ZH)](/changelog/v4.5.1)
- [v4.5.0 Changelog (ZH)](/changelog/v4.5.0)
- [v4.4.3 Changelog (ZH)](/changelog/v4.4.3)
- [v4.4.2 Changelog (ZH)](/changelog/v4.4.2)
- [v4.4.1 Changelog (ZH)](/changelog/v4.4.1)
- [v4.4.0 Changelog (ZH)](/changelog/v4.4.0)
- [v4.3.0 Changelog (ZH)](/changelog/v4.3.0)
- [v4.2.0 Changelog (ZH)](/changelog/v4.2.0)
- [v4.1.0 Changelog (ZH)](/changelog/v4.1.0)
- [v4.0.0 Changelog (ZH)](/changelog/v4.0.0)
- [v3.9.0 Changelog (ZH)](/changelog/v3.9.0)
- [v3.8.4 Changelog (ZH)](/changelog/v3.8.4)
- [v3.8.3 Changelog (ZH)](/changelog/v3.8.3)
- [v3.8.2 Changelog (ZH)](/changelog/v3.8.2)
- [v3.8.0 Changelog (ZH)](/changelog/v3.8.0)
- [v3.7.0 Changelog (ZH)](/changelog/v3.7.0)
