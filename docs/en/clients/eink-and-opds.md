---
title: E-Ink Ecosystem & Dual-Endpoint OPDS
description: Complete E-Ink client guide for MangaAlpha — shared native E-Ink bookshelf across Android Standard & E-Ink APKs, official KOReader plugin (mangaalpha.koplugin), native Kobo sync, /api/v1/eink/* server compute offload, retirement of the Web /eink shell, and dual-endpoint OPDS v1.2 + OPDS-PSE specification.
---

# E-Ink Ecosystem & Dual-Endpoint OPDS

<PageMetaBar role="All Users" entry="Android E-Ink · KOReader · Kobo · /api/v1/eink/* · /api/opds/v1.2 · /opds/v1.2/catalog" since="v3.0.0" />

MangaAlpha provides purpose-built native E-Ink clients and open protocol endpoints tailored to every major E-Ink hardware platform — spanning the shared pure black-and-white native E-Ink bookshelf across both official Android APKs, the official pure Lua KOReader plugin (`mangaalpha.koplugin`), native Kobo Store Sync with pure Go KePub conversion, server-side real-time E-Ink compute offload (`/api/v1/eink/*`), and dual-endpoint OPDS v1.2 + OPDS-PSE.

::: info Web `/eink` Browser Shell Retired
The legacy browser-based Web `/eink` zero-scroll ES5 bookshelf shell has been **retired**. Visiting `/eink` in a browser now renders only a lightweight, pure black-and-white **migration guide notice page** directing readers to the native E-Ink clients below (or back to the standard web bookshelf `/` on regular devices). For a true zero-flicker, hardware-refreshed E-Ink experience, use the official Android Standard/E-Ink APKs, the official KOReader plugin (`mangaalpha.koplugin`), Kobo native sync, or dual-endpoint OPDS.
:::

## 1. E-Ink Device Selection Matrix

| Device Type | Recommended Client / Protocol | Highlights & Sync Capabilities | Guide |
| --- | --- | --- | --- |
| **Open Android E-Ink Devices** (Boox, iReader, Bigme, Meebook, etc.) | **Official Android Client (Standard APK in E-Ink Mode or Standalone E-Ink APK)** | Both APKs share the exact same pure black-and-white (`#000000`/`#FFFFFF`), zero-flicker, zero-animation **native E-Ink bookshelf and native reader** (no browser `/eink` shell or WebView needed). The Standalone E-Ink APK (`minSdk 23`, `arm64-v8a` + `armeabi-v7a`) strips WebView, embedded server, and AI models to zero overhead; the Standard APK lets you switch into the same native E-Ink bookshelf while keeping the embedded local server continuously connected. Includes hardware-reflected EPD full refresh + `250ms` white-black flash fallback, iReader ripple refresh, zero-scroll paginated overlays, physical key pagination, `85%` webtoon stepping, isolated `android.reader.eink.*` settings, decoupled B&W night mode, and optional server-side compute offload (`eink_offload_v1`). *(Alternative: Koharia in no-animation mode.)* | [Official Android Client](/en/clients/android) |
| **Closed E-Ink Readers Running KOReader** (Kindle, Kobo, PocketBook, Android) | **Official KOReader Plugin (`mangaalpha.koplugin`)** | Pure Lua zero-animation native E-Ink bookshelf (top status bar + 6-tab navigation with embedded settings), system-aware Day/Night mode with anti-double-invert & cover compensation, pure Lua HTTP/SOCKS5 proxy with auto-fallback, `v4.9.0+` server-side compute offload (`eink_offload_v1`) & three-tier cloud config sync, optional external remote page turning, zero-typing `mangaalpha.txt` pair-and-burn, NickelMenu / KUAL one-tap launch, sleep cover lockscreen, Wi-Fi keepalive, and online EPUB handoff. *(Standard OPDS alternative: `opdsforcomic.koplugin` via `/api/opds/v1.2`.)* | [Official KOReader Plugin](/en/clients/koreader) |
| **Kobo E-Ink Readers** | **Native Kobo Store Sync + `/kobo-send`** | Wireless sync directly to Kobo's native bookshelf, pure Go fixed-layout KePub conversion tuned for 19 KCC presets (auto margin crop, bidirectional split-page progress mapping, color E-Ink anti-rainbow, optional anti-moiré & 16-level dithering), plus `/kobo-send` wireless EPUB push. | [Kobo Sync & `/kobo-send`](/en/clients/kobo) |
| **Other Standard OPDS Readers** | **Dual-Endpoint OPDS v1.2 + OPDS-PSE** | Full `UserScope` permission and NSFW isolation over HTTP Basic Auth, supporting OpenSearch, OPDS-PSE page streaming, and on-demand `?convert=jpeg` transcoding. | [Dual-Endpoint OPDS](#dual-endpoint-opds) |

## 2. Why Native E-Ink Clients Replaced the Web `/eink` Shell

Embedded browsers on E-Ink hardware suffer from outdated WebView engines, scroll jitter, high RAM overhead, and lack of direct vendor EPD waveform control. By retiring the legacy Web `/eink` shell and unifying on native E-Ink clients, MangaAlpha delivers:

- **Unified Native E-Ink Bookshelf Across Both Android APKs**: Whether you install the lightweight **Standalone E-Ink APK** (`io.github.xjogger.mangaalpha.eink`, zero WebView / zero embedded server / zero AI weights) or switch the **Standard APK** (`io.github.xjogger.mangaalpha`) into E-Ink Mode, you get the exact same pure B&W zero-flicker native bookshelf, series details, paginated settings, and Mihon-derived native reader. In the Standard APK, entering E-Ink Mode connects directly to the native bookshelf and **keeps the embedded local Go server running continuously without disconnecting**.
- **Native Hardware Refresh & Low-Memory Resilience**: Direct reflection calls into vendor EPD full-refresh APIs (Onyx, Rockchip, NTX, generic `EinkManager`, iReader SmartOS ripple refresh) on Android and direct `libturbojpeg` / `libwebp` memory-bounded pipelines (tested down to 160 MiB zero-swap hardware) in `mangaalpha.koplugin`.
- **Clean Migration Notice at `/eink`**: Bookmarks or legacy devices hitting `/eink` receive a clean, zero-JavaScript, pure black-and-white guidance page explaining the retirement and listing the recommended native client options — never a broken shell.

## 3. Server-Side E-Ink Compute Offload (`/api/v1/eink/*` & `eink_offload_v1`)

Introduced in `v4.9.0` and upgraded in **`v4.10.0` (`pipeline_rev: 2` / `einkimg-v2`)**, MangaAlpha provides server-side real-time image compute offload so low-power, low-RAM E-Ink devices can achieve crisp KCC-grade output without burning local CPU or battery:

- **Dedicated Offload Endpoints & Page Parameters**: Exposes `/api/v1/eink/*` offload capabilities (`ver: 1`, `pipeline_rev: 2`) alongside `eink=1` query support on `/api/v1` and `/opds/v1.2` page delivery endpoints (`eink_offload_v1`), backed by versioned `MAEINK01` (`einkimg-v2`) envelope caching that automatically invalidates legacy blurry caches upon upgrade.
- **Scale-Adaptive Anti-Moiré & 16-Level Dithering (with `atkinson16`)**: `v4.10.0` eliminates pre-halving for normal reading scales (`r >= 0.13`), aligns all 6 resampling kernels (`Mitchell`, `Lanczos3`, `Spline36`, `Catmull-Rom`, `Area`, `Bilinear`), and applies scale-adaptive spatial filtering (`r >= 0.85` tapers smoothly to zero blur for razor-sharp `1:1` fine strokes) within a `< 900 KiB` rolling window. Supports 16-level `floyd16`, the new `< 40 KiB` 3-row ring-buffer **`atkinson16`**, and `bayer16` dithering across three grayscale presets (plus opt-in color-panel parameters):
  - **`balanced`**: Balanced clarity grayscale preset (automatic margin cropping, Mitchell resampling, moderate adaptive descreening and USM sharpening, auto-levels, no 16-level dithering — 8-bit grayscale output).
  - **`crisp_bw`**: Sharp monochrome screentone preset (stronger adaptive descreening and USM sharpening + 16-level grayscale dithering for high-contrast B&W panels, lossless 8-bit grayscale PNG).
  - **`fast`**: Lightweight low-latency grayscale preset (automatic margin cropping, Catmull-Rom resampling, auto-levels, zero descreening/USM/dithering) for constrained servers or rapid page flipping.
  - **Color E-Ink Preservation (`gray=0` / `anti_rainbow=1`)**: All three named presets default to 8-bit grayscale (`gray=1`); color E-Ink clients preserve color channels by explicitly passing `gray=0` (and optional `anti_rainbow=1` anti-rainbow smoothing).
- **Automatic Client Negotiation & Fallback**: Consumed on demand by both the official Android Standard/E-Ink APKs (in native E-Ink mode) and the official KOReader plugin (`mangaalpha.koplugin` `v0.2.0+` / `v0.3.0+` with automatic `pipeline_rev < 2` anti-blur compatibility). When connecting to pre-`v4.9.0` servers or when offload is switched off, clients transparently fall back to their local rendering pipeline.
- **Zero Implicit Unpacking & Permanent `/raw` Guarantee**: Bookshelf cover requests strictly follow zero implicit archive unpacking (`?placeholder=0&defer=1`, bounded LRU cover caching), and `/api/v1/books/{bookID}/pages/{pageNumber}/raw` permanently bypasses all offload and compression to serve untouched lossless originals.

## 4. Dual-Endpoint OPDS v1.2 + OPDS-PSE {#dual-endpoint-opds}

MangaAlpha exposes two dedicated OPDS v1.2 endpoints that strictly enforce `UserScope` library permissions and NSFW isolation, accommodating the protocol differences between KOReader's comic OPDS plugin and standard Komga OPDS clients:

| Dimension | `/api/opds/v1.2` (KOReader Dedicated Endpoint) | `/opds/v1.2/catalog` (Standard Komga OPDS Endpoint) |
| --- | --- | --- |
| **Recommended Clients** | **KOReader** with [`opdsforcomic.koplugin`](https://github.com/hugo1120/opdsforcomic.koplugin/releases) | Standard Komga OPDS v1.2 / OPDS-PSE reading clients |
| **`pse:lastRead` Page Base** | **`0-based`** (first page is `0`) | **`1-based`** (first page is `1`) |
| **Indexing Behavior** | Zero upfront archive indexing; fetches chapters on demand | Volume details report indexed page counts; cold archives index via dedicated reading entry |
| **Extended Capabilities** | Direct chapter reading, previous/next chapter navigation, seamless next-chapter transition, and bidirectional progress sync | OpenSearch queries, OPDS-PSE online page streaming, and `?convert=jpeg` on-demand transcoding |
| **Authentication** | HTTP Basic Auth (username & password) | HTTP Basic Auth (username & password) |

::: tip Configuring `opdsforcomic.koplugin` in KOReader
If you prefer OPDS-PSE over the official `mangaalpha.koplugin`, install [`opdsforcomic.koplugin`](https://github.com/hugo1120/opdsforcomic.koplugin/releases) in KOReader, open `OPDS catalog (Comic)`, add a new catalog pointing to `http://<server-ip>:25600/api/opds/v1.2` (or your public HTTPS reverse proxy URL), and sign in with your MangaAlpha username and password. If you see `404` errors or off-by-one progress mismatches, double-check that you did not enter `/opds/v1.2/catalog` by mistake.
:::

## 5. Lossless Originals, Transcoding & Low-Bandwidth Mode

- **Low-Bandwidth Mode Integration**: When an administrator sets the global low-bandwidth policy (`default_on` or `force_on`) or a user enables personal low-bandwidth mode (`users.low_bandwidth_mode`), regular page images pass through a concurrency-bounded worker pool and resample to a maximum width of `1280px` at JPEG quality `75%` (applied only when the output is strictly smaller, tagged with `X-FK115-Low-Bandwidth: 1`), dramatically cutting public-network latency and data usage on E-Ink devices.
- **On-Demand Transcoding & Lossless `/raw`**: Standard OPDS supports `?convert=jpeg` on page stream URLs for legacy readers lacking WebP/AVIF/JXL support. Whenever you need an untouched lossless original for saving or zooming, `/api/v1/books/{bookID}/pages/{pageNumber}/raw` always streams the original archive image directly.
- **Cold-Cover Wait Budget**: OPDS thumbnail requests omit the web-only `defer=1` flag. If an external cover triggers a cold fetch and exceeds the `4s` foreground wait budget, the server returns a placeholder immediately while finishing the download and disk write asynchronously under a `20s` background budget so OPDS catalog pages never time out.

## Related Pages

- [Official KOReader Plugin](/en/clients/koreader)
- [Official Android Client](/en/clients/android)
- [Kobo Sync & `/kobo-send` Guide](/en/clients/kobo)
- [Account E-Ink & Device Settings](/en/manual/account/eink-mode)
- [Low-Bandwidth Mode & Lossless Originals](/en/manual/account/low-bandwidth)
- [Third-Party Komga Clients](/en/clients/third-party)
