---
title: Official KOReader Plugin
description: Official universal MangaAlpha KOReader plugin (mangaalpha.koplugin) v0.3.1 guide — one-tap reader Page Favorites with server v4.11.0+, Fail-Closed HTTP 206 resume & automatic LTR direction injection, instant Chinese/English UI switching, 4-dimension scale-adaptive anti-moiré & Atkinson 16-level offload, Day/Night mode, pure Lua HTTP/SOCKS5 proxy, external remote page turning, zero-typing pairing, and online EPUB handoff.
---

# Official KOReader Plugin

<PageMetaBar role="All Users" entry="Tools → MangaAlpha · Kobo NickelMenu / KUAL Direct Launch" since="v0.1.0 (Latest v0.3.1 · Server v4.11.0+, compatible with v4.8.0+)" />

**`mangaalpha.koplugin`** is the official, independently maintained pure Lua plugin for **KOReader** (released separately under **AGPL-3.0**). It brings MangaAlpha's zero-animation, pure black-and-white E-Ink bookshelf and full-screen streaming manga reader to **Kindle, Kobo, PocketBook, and Android E-Ink** devices capable of running KOReader. The latest **`v0.3.1`** release pairs with **MangaAlpha `v4.11.0+`** to add a lightweight **one-tap "Save Page" star action** to the E-Ink reader top bar (single-page toggle plus RTL/LTR two-page spread picker, degrading silently against older servers) alongside foundation reliability hardening (Fail-Closed HTTP `206` resume validation and stale `.part` cleanup, automatic server LTR `readingDirection` injection, full HTTP/SOCKS5 proxy forwarding into native EPUB reading, backward-jump progress outbox CAS protection, and monotonic `X-FK115-Progress-Order`), building on `v0.3.0`'s instant **Chinese / English** switching and `pipeline_rev=2` 4-dimension server offload while remaining 100% plug-and-play with `v4.8.0+` servers.

::: tip Downloads & Repository (Official Accelerated Direct Link + GitHub Releases Fallback)
- **Official Accelerated Direct Link (Proxy-Free Worldwide & Mainland China)**: [`mangaalpha.koplugin.zip`](https://dl.malpha.cc/koplugin/latest/mangaalpha.koplugin.zip) (latest metadata pointer: [`latest.json`](https://dl.malpha.cc/koplugin/latest.json))
- **GitHub Releases Official Fallback**: [`mangaalpha.koplugin.zip`](https://github.com/mangaalpha/mangaalpha.koplugin/releases/latest/download/mangaalpha.koplugin.zip) · [All Releases](https://github.com/mangaalpha/mangaalpha.koplugin/releases)
- **Checksums & `Ed25519` Offline Signature**: [`SHA256SUMS`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS) + [`SHA256SUMS.sig`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS.sig) (bound to `mangaalpha/mangaalpha.koplugin` and exact release `tag` to prevent cross-repo or cross-version downgrade replay)
- **Open-Source Repository (AGPL-3.0)**: [github.com/mangaalpha/mangaalpha.koplugin](https://github.com/mangaalpha/mangaalpha.koplugin)
:::

---

## 1. Supported Devices & Compatibility

The plugin adapts its layout automatically by physical screen diagonal, probed system RAM, E-Ink driver waveform, and `FocusManager` focus matrices rather than hardcoding pixel coordinates per device:

| Dimension | Support Scope & Adaptation |
| --- | --- |
| **KOReader Version** | `v2025+` / `v2026+` (official Linux, Kobo, Kindle, PocketBook, and Android builds) |
| **Screen Sizes & Types** | 6-inch entry-level readers, 7–8-inch mainstream monochrome and color E-Ink screens (e.g., Kobo Aura ONE / Libra Colour), and 10.3-inch large screens (e.g., Kindle Scribe / Kobo Elipsa in portrait or landscape) |
| **Memory Tiers** | Automatically detects `< 384 MiB` (Ultra-Low survival tier, verified on 160 MiB zero-swap hardware), `< 768 MiB` (512 MB low-RAM tier: 8 MiB prefetch + 8 MiB single-page budget + 2 subprocesses), and `>= 768 MiB` (high-RAM tier: 24 MiB prefetch + 16 MiB single-page budget + 3 subprocesses) |
| **Input Methods** | Full touch gestures, hardware page-turn buttons, Bluetooth page turners, optional external HTTP remote page turning (off by default; never auto-starts `:8080`), and non-touch button-only devices |
| **Server Version** | Connecting to **`v4.11.0+`** unlocks one-tap E-Ink reader Page Favorites; connecting to **`v4.10.0+`** unlocks `pipeline_rev=2` scale-adaptive anti-moiré and `Atkinson` 16-level 4-dimension offload (legacy `404` on page favorites degrades silently); connecting to **`v4.9.0`** automatically disables legacy descreening to prevent blur; connecting to **`v4.8.0`** or earlier stays 100% backward-compatible and falls back seamlessly to local rendering |

---

## 2. Three-Step Installation & Zero-Typing Pairing

### Step 1: Download and Extract the Plugin

Download [`mangaalpha.koplugin.zip`](https://dl.malpha.cc/koplugin/latest/mangaalpha.koplugin.zip) via the official accelerated direct mirror (or fall back to [GitHub Releases](https://github.com/mangaalpha/mangaalpha.koplugin/releases/latest/download/mangaalpha.koplugin.zip); optionally verify against [`SHA256SUMS`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS) and its `Ed25519` detached signature [`SHA256SUMS.sig`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS.sig)), extract it, and copy the entire **`mangaalpha.koplugin/`** directory into your device's KOReader plugins folder:

| Platform | KOReader Plugins Directory |
| --- | --- |
| **Kobo** | `.adds/koreader/plugins/mangaalpha.koplugin/` |
| **Kindle (MTP / USB)** | `extensions/koreader/plugins/mangaalpha.koplugin/` or `koreader/plugins/mangaalpha.koplugin/` |
| **PocketBook** | `applications/koreader/plugins/mangaalpha.koplugin/` |
| **Android E-Ink / Tablet** | `/sdcard/koreader/plugins/mangaalpha.koplugin/` |

### Step 2: Zero-Typing `mangaalpha.txt` Pair-and-Burn (Recommended)

Typing long URLs and API keys on an E-Ink soft keyboard is tedious. Instead, while connected to a computer via USB/MTP, create a plain text file named **`mangaalpha.txt`** in the device's user storage root (or inside `mangaalpha.koplugin/`; Windows accidental double extensions like `mangaalpha.txt.txt` are also accepted):

```text
https://manga.example.com
fk_your_personal_api_key
```

- **Line 1**: Your MangaAlpha server URL (e.g., `http://<server-ip>:25600` on LAN, or `https://manga.example.com` behind a reverse proxy).
- **Line 2**: Your personal `X-API-Key` generated in the web UI under [Account Settings → API Key](/en/manual/account/api-and-bangumi).
- **Line 3+ (optional `key=value` pairs)**:
  - `insecure_tls=1`: Connect immediately to a LAN self-signed HTTPS certificate without opening settings first.
  - `proxy_mode=auto` (`off` / `auto` / `always`), `proxy_url=socks5h://host:1080` (or `http://host:port`), `proxy_username=...`, `proxy_password=...`: Import a pure Lua HTTP/SOCKS5 network proxy in one step (if `proxy_url` is set without `proxy_mode`, `auto` fallback is activated by default).

Next, open **Tools → MangaAlpha** in KOReader's top menu. The plugin automatically detects and verifies connectivity, persists credentials atomically into its hidden state directory, and **immediately deletes** the plaintext `mangaalpha.txt` file.

::: info Manual Sign-In & First-Run Proxy Entry
If connecting to a computer is inconvenient, opening the plugin for the first time presents a native sign-in screen where you can type the server URL and `X-API-Key` directly — or sign in once with your MangaAlpha username and password to exchange for a personal API key (plaintext passwords are never stored). The bottom of the first-run pairing screen also embeds a compact **Network Proxy** entry and connectivity probe so proxy-dependent devices can pair on the first try.
:::

### Step 3: One-Tap Direct Launch (Optional, Strongly Recommended)

Tired of navigating "Open KOReader → Open top menu → Tools → MangaAlpha" every session? The plugin offers two direct-launch shortcuts:

1. **Kobo NickelMenu One-Tap Launch (Built-In Installer)**: Open tab 6 **Settings → Plugin** and tap **Install Kobo NickelMenu Direct Entry**. After rebooting Kobo, tap **MangaAlpha** straight from NickelMenu on Kobo's native home screen to jump directly into the bookshelf. Tapping **Exit MangaAlpha** in Settings returns directly to the native Kobo desktop by default (and can be uninstalled in one tap from the same screen). Launchers such as Kindle KUAL can reuse the same `mangaalpha.autolaunch` trigger.
2. **KOReader File Browser Shortcut**: Place a 0-byte file named **`MangaAlpha.mangaalpha`** in any frequently visited directory and tap it inside KOReader's file manager to launch the plugin bookshelf directly.

---

## 3. Pure Online E-Ink Bookshelf & Multi-Version Details

The plugin strictly maintains **pure black-and-white sharp corners, zero transition animations, and zero local library scanning**. It displays only your online MangaAlpha libraries and never mixes with or alters local e-books on the device:

- **Top System Status Bar + Bottom 6-Tab Embedded Settings**: A compact status bar stays pinned at the top (current time on the left; Wi-Fi and battery on the right). The bottom bar offers 6 equal-width tabs (Home / Libraries / Collections / Readlists / History / Settings). Low-frequency **Search Manga** and a thick-bordered **Exit MangaAlpha** button sit inside the top of tab 6 Settings so browsing never triggers accidental exits. Library filters, sort order, series grouping, and home view mode persist automatically across sessions.
- **Full-UI Day / Night Mode & Instant Chinese / English UI Switching (`v0.2.0` / `v0.3.0`)**: Under **Settings → Display**, choose **Follow Host (default) / Day / Night** across all screens (with XOR anti-double-invert protection and zero-copy in-place `invertRect` cover/artwork compensation), and toggle **语言 / Language (`简体中文` / `English`)** with self-named native labels that redraw instantaneously in place and persist locally in `device_prefs.language` (zero pollution of KOReader host `gettext` and never overwritten by cloud sync).
- **Dashed Cold-Cover Placeholders & Dirty-Rect Coalescing**: Cover fetches append `?placeholder=0&defer=1`, stream directly to `cache/covers/` (bounded 32 MiB LRU disk cache — never touching `/tmp` RAM disk), and coalesce refreshes over `200ms / 450ms` windows to minimize E-Ink flashing.

<ThemedShot
  id="koreader-bookshelf"
  alt="MangaAlpha KOReader plugin 6-tab online bookshelf with status bar on a 7.8-inch monochrome E-Ink screen"
  caption="Pure black-and-white, sharp-cornered, zero-animation 6-tab online bookshelf (captured on a 7.8-inch 300 DPI Kobo Aura ONE), with a persistent clock/Wi-Fi/battery status bar on top and 6 equal-width bottom tabs embedding Settings to prevent accidental exits."
/>

On color E-Ink devices (such as Kobo Libra Colour, where `Device:hasColorScreen()` is true), the plugin automatically enables the color image channel — rendering covers and color pages in full color while keeping crisp pure monochrome UI chrome:

<ThemedShot
  id="koreader-bookshelf-color"
  alt="MangaAlpha KOReader plugin color cover bookshelf on a 7-inch color E-Ink screen"
  caption="On a 7-inch color E-Ink display (1264×1680), the plugin automatically enables color rendering for every cover illustration while preserving crisp pure black-and-white UI borders."
/>

Tapping any series opens the multi-version series detail page, featuring the full title, expandable multi-line synopsis, a multi-library version selector (automatically aggregating volumes across union sources), and a static volume grid with progress badges (e.g., `2/8`, `Unread`):

<ThemedShot
  id="koreader-series-detail"
  alt="MangaAlpha KOReader plugin series detail page with two-row 6-volume cover grid"
  caption="Series detail page on a 7.8-inch screen showing synopsis, multi-library version switcher, a 2-row 6-volume grid (with 2/8 progress and unread badges), and bottom pagination buttons."
/>

---

## 4. Low-Memory, High-Performance Manga Reader

### Reader Controls, One-Tap "Save Page", Slider-Free Page Bar & 5-Button Footer

Tap the center of any page to reveal the top and bottom overlays: the top bar shows Back and the active volume title on the left, and starting in **`v0.3.1`** adds a lightweight **`☆ Save Page / ★ Saved`** star toggle on the right (paired with `v4.11.0+` servers); the bottom reproduces the Android E-Ink Edition's **slider-free horizontal page bar** (automatically mirrored in Japanese RTL mode: `Next Vol | +1 | Page X / Y | -1 | Prev Vol`), with tap-to-jump on the page counter; the bottom row provides 5 high-frequency controls (Spread / Rotate / Crop / Zoom / Settings) with zero sliders to avoid accidental E-Ink touches:

- **One-Tap E-Ink Reader Page Favorites (added in `v0.3.1`, server `v4.11.0+`)**:
  - Opening a volume syncs saved page numbers asynchronously on the non-interactive prefetch lane without delaying first-page rendering. In single-page mode, tapping the top-bar star saves a self-contained full-resolution original and preview thumbnail to the server (tapping again removes it, with automatic rollback on error and duplicate-tap protection); on two-page spreads, a crisp monochrome two-choice dialog (**Save Left / Save Right**) maps pages strictly by the active RTL/LTR reading direction.
  - The E-Ink bookshelf stays strictly waterfall-free with zero extra gallery RAM overhead; browse and download your saved pages anytime in the Web or Android Standard Edition Booklists 3rd Tab (**Page Favorites**, `/page-favorites`). Against `v4.10.0` and older servers, initial `404` probes degrade silently without popups, and tapping the star shows a localized notice that server `v4.11.0+` is required.
- **Automatic LTR Direction Injection & Outbox Progress Protection (`v0.3.1`)**: Automatically injects server `readingDirection` / `readingDirectionHint` (preserving LTR manga layout across volume switches while honoring explicit per-series/device overrides); explicit backward page jumps force-overwrite stale higher outbox pages using exact CAS checks and monotonic `X-FK115-Progress-Order` headers.

<ThemedShot
  id="koreader-reader-chrome"
  alt="MangaAlpha KOReader plugin streaming manga reader with 5-button footer bar"
  caption="Tapping the center reveals the top title bar, RTL horizontal page-jump bar, and 5-button footer (Spread / Rotate / Crop / Zoom / Settings) with zero sliders to prevent accidental taps."
/>

### Reading Modes & Four-Quadrant Original Zoom

- **Budget-Safe Upscaling & Conservative Edge Cropping**: After trimming margins, pages smaller than screen resolution automatically scale up within the memory budget to fill the viewport. The conservative crop algorithm hugs panel borders tightly while preserving 100% of printed page numbers outside the frames. Persistent footer page numbers stay hidden by default (tap center to inspect, or enable persistent page numbers under **General**).
- **Full-Resolution Single Pages + Server Transcode Fallback**: Single pages fetch 300 PPI full-resolution images (`low_bw=0`) by default. When encountering rare formats unsupported by local decoders (`AVIF / HEIC / JXL`), the plugin transparently falls back to server-side JPEG transcoding for universal compatibility.
- **Single-Page Fit & Automatic Wide-Spread Splitting**: Double-page wide spreads are detected by aspect ratio and split automatically into two halves in RTL (Japanese right-to-left) or LTR (Western/Korean left-to-right) order.
- **10-Inch Landscape Dual-Page Spreads (with Cover First)**: On 10.3-inch screens in landscape, automatic dual-page side-by-side spreads keep cover page 1 solo to reproduce physical tankobon proportions:

<ThemedShot
  id="koreader-reader-spread"
  alt="10.3-inch landscape dual-page manga spread layout in KOReader plugin"
  caption="Automatic RTL dual-page spread pairing in 10.3-inch landscape mode (with Cover First solo cover handling), faithfully reproducing printed tankobon spreads."
/>

- **85% Stepped Paging for Long Webtoons**: Eliminates choppy, ghosting-heavy continuous drag scrolling on E-Ink by stepping long vertical webtoons by 85% viewport height with a 15% overlap band so dialogue bubbles are never cut in half.
- **Zero-Copy Four-Quadrant Zoom & `/raw` Regional Originals**: Tap **Zoom** in the footer to cycle quickly across four screen quadrants (with a 12% overlap band), optionally pulling from the server's `/raw` endpoint for crisp regional high-resolution decoding of tiny footnotes and ruby text.
- **Low-Memory Magic-Byte Image Pipeline**: Downloads pages in a background subprocess and routes by file magic bytes directly to native `libturbojpeg` (full support for print-grade Adobe APP14 YCCK/CMYK color covers and pages) and `libwebp` (with automatic `ffi/webp` fallback on monolithic Android builds), strictly honoring 512 MB RAM budgets.

### Zero-Scroll 3-Tab Settings Drawer, 256B LUT Background Cleaning & Smart Ghosting Refresh

Tap **Settings** in the footer to open a 1:1 reproduction of the Android E-Ink zero-scroll auto-paginated **3-tab bottom drawer** (Reading Mode / General / Color Filter), supporting dual scopes (**Current Series / Global Default**) and one-tap reset of series overrides:

<ThemedShot
  id="koreader-reader-settings"
  alt="MangaAlpha KOReader plugin fixed-height zero-scroll 3-tab reader settings drawer"
  caption="Fixed-height zero-scroll 3-tab settings drawer (top edge never shifts across tabs or pages, eliminating ghosting), supporting Current Series / Global Default scopes, default full refresh every 1 page, partial refresh, and 256B background-cleaning levels."
/>

- **256B LUT Background Cleaning & Levels Enhancement**: Built-in high-contrast background-cleaning LUT for monochrome screens removes gray/yellow scan casts, alongside color inversion. Color E-Ink screens use luminance-preserving proportional scaling so boosting contrast never skews hues or washes out colors.
- **Default Full Refresh Every 1 Page + Optional Partial Refresh & `24×32` Smart Ghosting Refresh**: Ships with crisp **full refresh every 1 page** (`Partial Refresh` off by default) to eliminate high-contrast manga ghosting completely. If you prefer faster flash-free turning, enable **Partial Refresh** under **General** or switch to the `24×32` spatial ghosting-aware strategy (Night Mode automatically respects the host's `night_full_refresh_count` to reduce white flashes). The fixed-height drawer keeps its top edge rock-steady across pages and tabs for instant, artifact-free redraws.
- **Synergy with `v4.9.0+` / `v4.10.0+`: 4-Dimension Server Offload (`eink_offload_v1`), Soft/Hard Dithering Mutex & Cloud Sync (`v0.2.0` / `v0.3.0`)**:
  - **4-Dimension Offload & Cross-Client UI Alignment**: Top of the reader's **Tab 3 (Color Filter)** drawer mirrors the Android native E-Ink app with unified 4-dimension offload controls (**Preset** `Crisp B&W / Balanced / Fast / Custom / Off`, **Anti-Moiré**, **Server Dithering** `Floyd / Atkinson / Bayer / Off`, and **Line Sharpening**) plus shared naming for **Cover-First Solo Spread** and **Full Refresh Frequency**. Paired with `v4.10.0+` (`pipeline_rev=2`), `1:1` fine ink strokes stay pure black and crisp (measured `min_stroke_luma = 0`, `94.85%` edge gradient retention) while enforcing **`applied_ops.dithered` ↔ KOReader hardware `refreshdither` mutual exclusion** to prevent double-dithering noise. Against legacy `v4.9.0` (`pipeline_rev < 2`) servers, it automatically sets `descreen=0` to avoid softness; against older servers or when disabled, it falls back 100% seamlessly to the local low-RAM pipeline.
  - **Cross-Device Three-Tier Cloud Sync**: Automatically syncs reading and display preferences via `koreader.reader.global`, `series.<id>`, and `device.<id>`, while keeping `api_key`, proxy URL/credentials, `insecure_tls`, external remote page-turn toggles, and per-device `language` strictly local on disk (never uploaded).
- **Sleep Manga Cover Lockscreen + Reading Wi-Fi Keepalive & Anti-Blank-Screen Retry**: Displays the active manga cover on suspend via KOReader's native `document_cover` hook and seamlessly restores your host screensaver on wake or exit (never mutating `lastfile` history). While actively reading with the screen awake, a lightweight `90s` heartbeat prevents aggressive E-Ink Wi-Fi sleep (timers unregister immediately on suspend for zero standby drain); dropped connections during page turns trigger safe LAN wakeup reconnects and a crisp B&W loading/retry overlay instead of a silent blank screen.

---

## 5. Network Proxy, External Remote Page Turning & Online EPUB Handoff

### Pure Lua HTTP / SOCKS5 Network Proxy with Auto-Fallback (`v0.2.0`)

Configure standard **HTTP / SOCKS5 / SOCKS5H (remote DNS resolution)** proxies directly in **Settings → Account** (or on the first-run pairing screen / via `mangaalpha.txt`). All pooled connections (bookshelf, details, reader, covers, keepalive) route uniformly through the proxy layer while physically isolating the host's global proxy settings and blocking `30x` redirects from leaking credentials over direct connections:

- **Off (default)**: Direct connection; toggling to Off preserves your saved proxy address for easy re-enabling.
- **Auto (recommended for multi-network use)**: Uses a zero-credential `/health` fingerprint probe (verifying `service == "mangaalpha"` to resist captive-portal fake `200` responses). Uses direct LAN connections when reachable and fails over transparently to the proxy when roaming or when direct access is unreachable.
- **Always**: Forces 100% of traffic through the proxy and fails closed with an explicit error if the proxy is unreachable — never silently leaking to a direct route.

Tap **Test Connection / Probe Proxy** on the Account page to see whether traffic hit Direct or Proxy along with measured latency.

### Optional External Remote Page Turning (Hugo Page Turner Compatible, Never Auto-Starts `:8080`)

Under **Settings → Plugin**, toggle the local-only **Allow External Remote Page Turning** switch (**off by default**, never synced to the cloud):

- When enabled, the reader, bookshelf, series details, embedded settings, and paginated setting drawers/dialogs respond to standard KOReader remote events (`GotoViewRel` including zero-side-effect `GotoViewRel/0` probes, `GotoView`, `GotoPage`, `FullRefresh`, and `SetRotationMode`), compatible with [koreader_remote_turnpages](https://github.com/hugo1120/koreader_remote_turnpages) and similar controllers. Top-level modal dialogs safely intercept events to prevent pass-through, and multi-step turns stop cleanly at volume boundaries.
- The plugin **never auto-starts** KOReader's HTTP Inspector (`:8080`) and never alters the host's `httpinspector.autostart` preference. Check live port status and manually tap **Start / Stop 8080 Remote Service** under **Settings → Plugin** when needed (recommended only on trusted LANs).

### Seamless Online EPUB Handoff & Fail-Closed HTTP `206` Resume (`v0.3.1`)

Selecting an online `.epub` text book from your library streams it in fixed 64 KiB chunks into a hidden cache directory and hands it off directly to KOReader's native `ReaderUI` for full font, layout, annotation, and dictionary support. Starting in `v0.3.1`, the dedicated EPUB `ApiClient` inherits your full HTTP/SOCKS5 proxy settings (preventing progress-sync drops behind proxies) and hardens HTTP `206` resume with strict `Content-Range` / `.part` validation, `.<pid>.tmp` in-flight isolation, and automatic `cache/epub_temp/` orphan cleanup. Reading progress debounces back to MangaAlpha automatically, reaching the end of a volume prompts to continue to the next volume, and closing the book returns straight to the MangaAlpha bookshelf without cluttering your local e-book folders:

<ThemedShot
  id="koreader-epub-handoff"
  alt="Online streaming EPUB seamlessly handed off to KOReader native typesetting engine"
  caption="Selecting an online EPUB streams it to a hidden cache and hands off directly to KOReader's native ReaderUI; closing returns straight to the MangaAlpha bookshelf with progress synced."
/>

### One-Tap Redacted Diagnostic Reporting

To troubleshoot flaky networks, archive parsing edge cases, or device driver quirks, the plugin maintains a 48 KiB in-memory ring buffer and crash hook that case-insensitively scrubs `X-API-Key`, query tokens, and private host details before writing or uploading. Tap the one-click report button under **Settings → Plugin** to upload redacted logs viewable in the server Admin Console.

---

## 6. License, Boundaries & Acknowledgements

- **Strict License Isolation**: `mangaalpha.koplugin` is distributed under **AGPL-3.0** in its own repository ([mangaalpha/mangaalpha.koplugin](https://github.com/mangaalpha/mangaalpha.koplugin)), strictly separated from the MIT-licensed MangaAlpha server; the two communicate solely over standard HTTP APIs.
- **Ecosystem Acknowledgements & Alternatives**: Warm thanks to the [KOReader](https://github.com/koreader/koreader) community and [hugo1120/opdsforcomic.koplugin](https://github.com/hugo1120/opdsforcomic.koplugin) for pioneering low-memory decoding and E-Ink comic reading workflows. If you prefer standard OPDS-PSE or juggle multiple OPDS catalogs simultaneously, you can still use `opdsforcomic.koplugin` against `/api/opds/v1.2` (see [E-Ink Ecosystem & Dual-Endpoint OPDS](/en/clients/eink-and-opds)).

## Related Pages

- [Client Selection Guide](/en/guide/clients-choice)
- [E-Ink Ecosystem & Dual-Endpoint OPDS](/en/clients/eink-and-opds)
- [Official Android Client](/en/clients/android)
- [Kobo Sync & /kobo-send](/en/clients/kobo)
- [API Keys & Bangumi Tracking](/en/manual/account/api-and-bangumi)
