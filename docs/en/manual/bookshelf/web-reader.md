---
title: "Built-in Web Reader"
description: "Deep dive into the MangaAlpha built-in web reader (/reader, based on Suwayomi-WebUI r3592): reading modes, client-side auto whitespace cropping, AI in-place irregular speech bubble stickers, zero-AI local magnifier, Safari sendBeacon progress sync, encrypted archive unlocking, low-bandwidth toggle, and dual-layer PDF rendering."
---

# Built-in Web Reader

<PageMetaBar role="All signed-in users" entry="/reader/*" since="v2.0+ (enhanced in v4.11.0)" />

MangaAlpha includes an integrated bilingual (Chinese / English, defaulting to Simplified Chinese) web reader (`/reader/*`) adapted from upstream [Suwayomi-WebUI](https://github.com/Suwayomi/Suwayomi-WebUI) (`MPL-2.0`, pinned to `r3592`) for a pure REST host architecture (no GraphQL or WebSocket) and bundled on the same origin. Entry data is prefetched in parallel at launch to minimize cold-open latency.

Since `v4.7.1`, with unified 13-character uppercase Komga-style TSID short IDs across the entire system, the web reader address bar directly preserves canonical 47-character permalinks (`/reader/series/<shortID>/book/<shortID>`), eliminating ephemeral ID mappings so page reloads and cross-device direct links work seamlessly. Visiting legacy long-ID bookmarks automatically returns a `307` redirect to the corresponding short-ID route.

---

## 1. Default Layout & Reading Mode Switching

The reader ships with an eye-friendly **pure black canvas** out of the box (with zero intrusive full-screen touch tutorials or popups blocking your first open):

| Preset | Desktop / Wide (`>= 900px`) Default | Mobile / Narrow (`< 900px`) Default | Notes |
| --- | --- | --- | --- |
| **Paging / Reading Direction** | Right-to-left double-page spread (wide spreads automatically display solo) | Single-page fit | Supports single page, double-page spread, vertical paged, continuous webtoon, and seamless cross-volume reading |
| **Auto-Crop White / Black Margins** | Off by default (preserves original print aspect ratio) | On by default (full-bleed immersive reading) | Toggle globally or override per series at any time |
| **Theme Following** | Follows bookshelf light / dark theme live | Follows bookshelf light / dark theme live | Settings page and tab favicon stay in sync; fullscreen toggle sits inside the reader settings modal |
| **Interface Language** | Follows bookshelf `语言 / Language` live (defaults to Simplified Chinese) | Follows bookshelf `语言 / Language` live (defaults to Simplified Chinese) | Shares `fk115_ui_lang`, driving both upstream reader UI and all host extension panels |
| **Double-Page Offset** | Off by default | — | Toggleable globally and per series to align cover / title-page spreads |

<ThemedShot id="showcase-reader" alt="Desktop RTL double-page spread vs. mobile client-side auto margin cropping" caption="Side-by-side comparison of desktop RTL double-page spreads and mobile client-side auto whitespace cropping: desktop preserves tankobon margins while mobile trims borders for full-screen immersion." />

<ThemedShot id="web-reader" alt="Manga page in the desktop web reader" caption="Standard desktop web reader (/reader): pure black canvas with right-to-left double-page spread by default, and page counter plus chapter scrubber at the bottom." />

<ThemedShot id="web-reader-settings" alt="Global web reader settings panel" caption="Global reader settings panel (/reader/settings/reader): switch between Layout, General, Custom Filters, Behavior, and Shortcuts to configure low-bandwidth mode, scroll step, double-page offset, and auto-webtoon detection." />

### Three-Tier Reading Direction Priority & Auto-Webtoon Detection

Reading direction strictly follows the three-tier priority chain **`Per-Series Manual Override > Explicit Server Metadata Direction > Global Default / Auto-Webtoon Detection`**:
- Server-side series metadata supports 5 semantic values: `""` (unset, follows reader default), `RIGHT_TO_LEFT`, `LEFT_TO_RIGHT`, `VERTICAL`, and `WEBTOON`;
- When no explicit direction is set, auto-webtoon detection analyzes page aspect ratios and automatically switches long vertical strips into continuous webtoon scrolling.

### Interface Language Sync (`语言 / Language`)

Starting in `v4.10.0`, the built-in web reader directly follows the web bookshelf's **`语言 / Language`** setting (sharing `localStorage` key `fk115_ui_lang` directly without resetting or mutating the bookshelf preference):
- **Full Upstream & Host Extension Coverage**: upstream Suwayomi reader components automatically load the matching `zh-Hans` or `en` catalog, while all MangaAlpha host overlays — including Manga Filter / Anti-Moiré panels, Smart Bubble Magnifier and Local Magnifier controls, the Low-Bandwidth toggle, the Encrypted Archive password dialog, and streaming load-status indicators — switch seamlessly in lockstep;
- **Instant Cross-Tab Sync**: after toggling the language in the bookshelf top bar or `/account`, opening `/reader/*` or returning to an already-open reader tab automatically updates the interface and tab title (e.g., `Reader · MangaAlpha`) with zero extra configuration.

<ThemedShot id="web-reader-webtoon" alt="Continuous vertical webtoon in the desktop web reader" caption="Desktop continuous webtoon mode: automatically engages seamless vertical scrolling based on series classification or vertical page aspect ratio." />

<details>
<summary>View solo full-width wide spread rendering on desktop</summary>

<ThemedShot id="web-reader-spread" alt="Wide double-page spread displayed solo in the web reader" caption="Desktop wide-spread display: detected wide spreads automatically occupy the full centered viewport without being forcibly split in half." />

</details>

---

## 2. Client-Side Auto Margin Cropping (Zero Server CPU)

Rather than cropping images on the server and burning server CPU, MangaAlpha performs automatic margin trimming entirely inside the browser:
- The browser samples border pixel colors locally and uses `OffscreenCanvas` to compute and cache the effective crop box on the client with **zero server CPU overhead**;
- Automatically enabled on portrait mobile screens (`< 900px`) to strip wide margins from scanned tankobon pages; disabled by default in desktop double-page mode to preserve gutter alignment (and freely toggleable in reader settings).

<details>
<summary>Mobile portrait reader &amp; webtoon views (adaptive layout below 900px)</summary>

<ThemedShot id="web-reader-mobile" alt="Manga reader on a portrait phone screen" caption="Mobile portrait reader (390px viewport): automatically switches to single-page fit-width with client-side auto margin cropping enabled." />

<ThemedShot id="web-reader-webtoon-mobile" alt="Vertical webtoon strip on a portrait mobile screen" caption="Mobile portrait webtoon mode (390px viewport): renders long-strip pages full-width in a continuous vertical scroll for one-handed reading." />

</details>

---

## 3. Progress Sync, Encrypted Archive Unlock & Stream Loading Indicator

- **Reliable Progress Sync, Conflict Banner & No-Reload Tab Switching**:
  - Page turns and webtoon scrolling track the active viewport page in real time, committing per-book serialized writes when switching tabs or leaving the reader; server-side `book_progress_write_order` enforces single-tab write ordering so delayed stale requests can never roll back newer progress;
  - **Compact Cross-Device Progress Conflict Banner (added in `v4.11.0`)**: when another device advances further in the same volume, the reader displays a compact non-blocking top banner letting you keep your local page or jump directly to the latest remote progress; server SSE also upgrades to a 1024-slot ring buffer with `Last-Event-ID` reconnect replay;
  - **One-Tap Reader Top-Bar "Save Page" Star (added in `v4.11.0`)**: both desktop and mobile web readers include a top-bar star button supporting instant single-page/webtoon toggling and an RTL/LTR-aware **Save Left / Save Right** picker on two-page spreads (hidden with zero network requests in Incognito mode); browse saved pages anytime in the Booklists 3rd Tab (**Page Favorites**, `/page-favorites`);
  - **Instant Tab-Close Beacon Sync for Safari / WebKit (`v4.4.0+`)**: during tab close or page unload (`pagehide`), the reader dispatches `navigator.sendBeacon` to `POST /api/v1/books/{bookID}/read-progress/beacon?u=<uid>` (protected by same-origin CSRF, multi-account `?u` validation, and monotonic write ordering), solving Safari / iOS / iPadOS aborting standard `PATCH` calls during teardown. If the device is offline, a pending fallback record is persisted in `localStorage` for later replay;
  - Returning to a backgrounded reader tab silently compares settings and avoids unmounting or resetting your page unless settings actually changed; Incognito reading never writes back progress; promoting a per-series override to Global Default immediately deletes the redundant override key.
- **Encrypted Archive Unlock Modal**: opening a non-solid encrypted ZIP / RAR4 / RAR5 prompts for the archive password, with an option to remember it and automatically reuse it across other encrypted archives in the same folder.
- **Visual Remote Streaming Progress**: when reading 115 Cloud or WebDAV archives triggers initial page-table indexing or slow fetches, the UI polls `GET /api/v1/books/{bookID}/load-status` to show the storage source (115 / WebDAV, etc.), current stage, buffered bytes, percentage bar, and elapsed time. Local disk reads and warm caches stay completely free of extra overlay noise.

<ThemedShot id="web-reader-unlock" alt="Encrypted archive unlock prompt inside the web reader" caption="In-reader encrypted archive prompt: requesting a protected page pops up the password input; clicking Unlock & Remember decrypts on the fly and reuses the password across the same folder." />

---

## 4. Low-Bandwidth Mode, Slow-Load Prompt & `/raw` Originals

- **Personal Low-Bandwidth Override**: toggle Low-Bandwidth Mode directly inside the reader settings modal (if the admin set `low_bandwidth_policy = force_on`, the toggle stays locked on). When enabled, the server delivers resampled images capped at `1280px` max width and `75%` JPEG quality.
- **Slow-Load Temporary Low-Bandwidth Prompt**: during remote access, if a single page takes **`> 3.5s`** to load and its original size is **`>= 1.5 MiB`**, while low-bandwidth mode is currently off and the prompt has not been dismissed for this volume, the reader displays a non-intrusive toast letting you enable Low-Bandwidth Mode temporarily **for the current volume only**.
- **Lossless Original Endpoint**: `GET /api/v1/books/{bookID}/pages/{pageNumber}/raw` always remains available to fetch the untouched original image. See [Three-State Low-Bandwidth Mode](/en/manual/account/low-bandwidth) for full details.

---

## 5. Anti-Moiré, Full NeeView Filter Pipeline & AI In-Place Speech Bubble Stickers (`v4.3.0` / `v4.5.0`)

- **Three-Layer Orthogonal Manga Filter Pipeline & Unified Scale-Adaptive Anti-Moiré (upgraded in `v4.10.0`)**: built-in image enhancement aligned against shared golden vectors with native Android C++ and server Go (`<= 2 LSB / PSNR >= 59.7 dB`) — supporting all 6 separable resampling kernels (`Mitchell`, `Lanczos3`, `Spline36`, `Catmull-Rom`, `Area`, `Bilinear`), scale-adaptive descreening and USM sharpening (smoothly tapering to zero when scale ratio `r >= 0.85` for zero blur and bit-exact `0 LSB` identity at `1.0x`, with corrected `Canvas2D` fallback target-space `sigma` scaling), plus levels (black/white/midtone), brightness, contrast, saturation, hue, invert, and monochrome controls. Supports per-series overrides and reuses single-flight decoded page results inside WebGL2 / offscreen canvases (never triggering duplicate network fetches).
- **Zero-AI / Zero-WASM Local Magnifier & Unified 3-Mode Selector (added in `v4.9.0`)**: reader magnification settings are unified into three modes: **Off / Smart Bubble Zoom / Local Magnifier**. The Local Magnifier requires zero AI models and zero WASM SIMD (remaining accessible even on older browsers with zero extra downloads), drawing a 60fps rounded-rectangle loupe directly from existing page pixels: on desktop, hold `Z` (customizable) or hold the right mouse button and drag, use the scroll wheel to adjust `1.5x ~ 4.0x` zoom live, and press `Shift + Right-Click` to keep the native context menu; even while in Smart Bubble Zoom mode, holding `Z` still summons the local magnifier on demand to inspect small notes outside speech bubbles. On mobile, a ~`350ms` long press shifts the loupe upward away from your finger for smooth dragging, and placing a second finger immediately yields to native pinch-zoom.
- **Zero-Implicit-Fetch In-Place Irregular Speech Bubble Stickers (upgraded in `v4.11.0` with 4-platform `0-LSB` C++17/WASM deterministic box-filter resampling + `arch=5 W8A8` Web-tier `v5-Fast-320 v6` `1.04 MiB` three-head model)**:
  - With bubble zoom enabled, browser pre-inference image downscaling runs inside the shared C++17/WASM `0-LSB` deterministic integer box-filter sandbox (eliminating `> 2x` blur divergence between Chromium Skia and Safari/WebKit Cairo), then invokes `bubble_core.wasm` (`arch=5` zero-bloat SIMD128 `W8A8` microkernel + `15×1 / 1×15` `StripDW`) inside a **background Web Worker** with the Web-tier **`v5-Fast-320 v6` `320×320×5` `1.04 MiB`** three-head model (`probSticker` + `probOwnRim` + `probNeckWall`) plus fast guided filtering. It transparently cuts out along the real ink outline of the speech bubble, applies a soft three-pass box-blur drop shadow, and returns the result via zero-copy `Transferable` to float cleanly in place — transparent edges with no white rectangle, zero occlusion of adjacent panels, reusing already-displayed pixels with zero extra network traffic. Supports burst-bubble dark-border protection, off-center multi-lobe local seed decoupling to prevent neighbor-lobe leaks, delicate shoujo thin-line protection, passthrough long-press/right-click native menus on blank regions, and unbaked-source decoupling when advanced baked filters are active (automatically disabling drop shadows in invert mode to prevent white halos);
  - **Hardware Admission & Session Circuit Breaker**: web bubble stickers require a modern browser supporting standard **WebAssembly SIMD128** and `Worker` (Chrome 91+ / Edge 91+ / Firefox 89+ / Safari 16.4+) with device memory `>= 2 GiB`. Older or ineligible devices automatically hide the toggle with `0 B` downloaded for `.wasm` and `.mabm`. Each Worker inference has a `6000ms` timeout budget; an out-of-memory error or 2 consecutive timeouts trips the session circuit breaker and fully releases heap memory;
  - Switch anytime between **Natural Sticker (Recommended)** and **Classic Card** in **Settings → Bubbles**. Clicking anywhere while a sticker is open deterministically dismisses it; double-clicking toggles between `1.95x` and `2.5x` zoom; arrow keys or bottom pill buttons step through bubbles in reading order (automatically skipping false candidates rejected at Stage 3 with zero flicker);
  - Desktop additionally offers **Auto-Zoom on Hover** (off by default): hovering over a bubble for `80ms` pops up its sticker and moving away dismisses it, with seamless bubble-to-bubble transitions and zoom-gesture anti-misfire protection.
  - **Model Dataset Acknowledgments & Zero Dataset Redistribution**: offline micro-model training referenced the [Manga109-s](http://www.manga109.org/) and [MS92 / MangaSegmentation](https://github.com/msxie92/MangaSegmentation) (`"Copyrighted by Minshan Xie"`) academic datasets. MangaAlpha distributes only independently trained offline model weights (`.mabm`, Web `1.04 MiB` / Android Standard Edition `1.48 MiB`) and never bundles or redistributes any manga artwork or raw annotations.

<ThemedShot id="showcase-bubble-sticker" alt="Classic Card vs. v4.4.0 in-place irregular speech bubble sticker comparison" caption="Side-by-side comparison of Classic Card (left) and v4.4.0 In-Place Natural Sticker (right): the micro-model traces the real ink outline transparently with a soft contour shadow, eliminating rectangular backdrop occlusion." />

<ThemedShot id="web-reader-bubble-settings" alt="Web reader Bubble Zoom settings tab" caption="Reader Settings → Bubbles panel: enable Bubble Zoom, toggle detection outlines, configure Desktop Hover Auto-Zoom (off by default), choose display style (Natural Sticker / Classic Card), and adjust magnification." />

---

## 6. Default PDF Support & Pure Go Dual-Layer Rendering

All storage sources (115, Local / SMB, WebDAV) scan and open `.pdf` files page-by-page in the web reader by default while strictly observing **zero implicit unpacking** (scanning records only file metadata; cross-references at the file tail are parsed only upon opening or explicit maintenance and stored in versioned `zip_indexes`):

1. **Fast-Path Direct Extraction**: for typical single-image-per-page scanned PDFs, extracts raw JPEGs directly (zero re-encoding when no rotation is needed) or decodes `FlateDecode` / `CCITTFaxDecode` streams into lossless PNGs on demand;
2. **PDFium WebAssembly Rendering**: for PDFs with mixed text/graphics, vector overlays, whitespace layouts, or permission encryption with an **empty user password**, a lazily initialized built-in `go-pdfium` + `wazero` worker pool renders pages in pure Go (capped at **`2200px`** on the long edge) and caches results in `cache/pdf-pages`, sharing cache capacity limits and eviction policies with regular archive pages;
3. **Interleaved Tree Lazy Seeking**: for interleaved PDFs whose `/Pages` tree spans multiple chunks, indexing reads only the tree's total `/Count` and probes page 1, then lazily navigates subtree `/Count` nodes on subsequent page flips/jumps so remote mounts never download an entire PDF upfront.
4. **Limitation**: if a PDF requires a **non-empty open password**, opening explicitly returns `PDF_PASSWORD_NOT_SUPPORTED`.

<ThemedShot id="web-reader-pdf" alt="PDF picture book page rendered inside the web reader" caption="Desktop page-by-page PDF reading: the pure Go engine either extracts scanned images directly or renders complex mixed pages via PDFium WebAssembly right inside the built-in reader." />
