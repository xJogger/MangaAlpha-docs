---
title: "Client Selection Guide"
description: "Compare the MangaAlpha standard web bookshelf, official Android Standard & E-Ink Edition APKs (with a unified zero-flicker native E-Ink bookshelf), official KOReader plugin, Kobo wireless sync, and third-party Komga clients to choose the best setup for your devices."
---

# Client Selection Guide

<PageMetaBar role="All Users" entry="/ · Android · KOReader · /kobo-send · OPDS" since="v3.7.0" />

MangaAlpha provides a built-in web client, official Android clients (Standard Edition and Standalone E-Ink Edition), an official KOReader plugin, native Kobo wireless sync, and standard Komga / OPDS interfaces. Use the decision matrix below to pick the best client for each device you own.

::: info Web `/eink` Shell Retired
The legacy browser-based Web `/eink` shell has been retired and is no longer recommended.
- **Open Android E-Ink devices**: Install the official Android **Standard Edition** (`mangaalpha-arm64.apk`, E-Ink Mode) or **Standalone E-Ink Edition** (`mangaalpha-eink.apk`), both built on the same zero-flicker native E-Ink bookshelf and native reader.
- **Closed E-Ink devices** (Kindle / Kobo / PocketBook, etc.): Use the official **KOReader plugin (`mangaalpha.koplugin`)** (or native Kobo wireless sync on Kobo devices).
:::

---

## Client Capability Comparison

| Option | Target Devices | Runtime Mode | Bookshelf & Reader Experience | Offline Support | Sync & Key Highlights |
| --- | --- | --- | --- | --- | --- |
| **Web Standard Bookshelf + Reader**<br>(`/` + `/reader/*`) | Desktop, tablet, and phone browsers | Zero-install direct access | Responsive bookshelf (title grouping / multi-edition / history) + Suwayomi-WebUI `r3592` reader with client-side margin cropping and dual-layer PDF rendering | Online | Cookie session sync; dual pagination / infinite scroll, encrypted archive unlock, low-bandwidth toggle, and slow-load prompts |
| **Official Android · E-Ink Mode / Standalone E-Ink Edition**<br>(`mangaalpha-arm64.apk` / `mangaalpha-eink.apk`) | Open Android E-Ink devices (BOOX / Hanvon / Hisense / iReader; Standard APK: Android 8.0+ ARM64; Standalone E-Ink APK: Android 6.0+ `arm64-v8a` & `armeabi-v7a`) | Remote connection (no persistent background service; Standalone E-Ink APK has zero WebView, zero Go server, and zero AI model overhead) | Unified built-in zero-flicker pure black-and-white (`#000000`/`#FFFFFF`) native E-Ink bookshelf + built-in Mihon native reader with `ReaderEinkColors` theme and independent day/night mode | Online streaming | Hardware reflection EPD full refresh + `250ms` double-flash fallback, optional `eink_offload_v1` server-side compute offload, isolated `android.reader.eink.*` settings, physical key page-turning, and `85%` webtoon stepping |
| **Official Android · Reader Mode**<br>(Remote connection) | Android 8.0+ ARM64 phones and tablets | Remote connection (no persistent service) | Full-screen standard bookshelf + built-in Mihon `v0.21.3` native reader (6 reading modes, anti-moiré `stb_image_resize2`, double-page spread pairing, filters) | Online streaming | Komga REST sync; `/raw` lossless image save/share, slow-load low-bandwidth prompts, and instant switching to the web reader |
| **Official Android · Local Server Mode** | Android 8.0+ ARM64 phones and tablets | Embedded pure Go server via `gomobile bind` | Complete bookshelf and native reader (plus web UI access and optional LAN sharing) | **Offline capable** (SAF / 115 / WebDAV) | Self-contained admin panel and storage management; cellular download confirmation for remote offline metadata packages |
| **Kobo Wireless Sync + `/kobo-send`** | Native Kobo E-Ink readers (grayscale / color E-Ink) | Native Kobo OS direct sync | Native Kobo bookshelf and reader; 19 built-in KCC device presets with color E-Ink optimization | **Supported** (offline reading after sync) | Requires only updating `api_endpoint` in `Kobo eReader.conf`; pure Go KePub conversion + split-page bidirectional progress mapping, collection sync, and EPUB push |
| **Official KOReader Plugin**<br>(`mangaalpha.koplugin`) | Closed E-Ink devices running KOReader (Kindle / Kobo / PocketBook / Android E-Ink) | Pure Lua standalone plugin (AGPL-3.0) | Top status bar + 6-Tab bookshelf, day/night mode (anti-double-inversion & zero-copy cover compensation), `v4.9.0+` server-side compute offload & 3-key cloud sync, 256B LUT clean background, wide-page split / 10-inch spreads, 4-quadrant full-res view, and manga cover sleep screen | Online streaming (EPUB streams into cache and hands off to native `ReaderUI`) | Pure Lua HTTP/SOCKS5 proxy with auto-fallback, optional external remote page turner, burn-after-read `mangaalpha.txt` pairing, NickelMenu / KUAL one-tap launch, Wi-Fi keepalive, and sanitized diagnostic upload (standard OPDS alternative: `opdsforcomic.koplugin`) |
| **Third-Party Komga Clients**<br>(Koharia on Android / Mihon on Android / KMReader on iOS & macOS, etc.) | Android / iOS / macOS and other third-party apps | Basic Auth / API Key | Native bookshelf and reader of each third-party app | Depends on client | Full compatibility with Komga `/api/v1`, `/api/v2`, Komga SSE (including root `/sse/v1/events`), On Deck, 90-day progress-reset tombstones, and standard OPDS (`/opds/v1.2/catalog`) |

---

## Quick Recommendations by Device

1. **Windows / macOS / Linux desktops**: Open the standard web bookshelf (`/`) directly in your browser. Desktop defaults to right-to-left two-page spreads with automatic solo display for wide double-page spreads. See [Home & Bookshelf Browsing](/en/manual/bookshelf/home-and-browse) and [Built-In Web Reader](/en/manual/bookshelf/web-reader).
2. **Android phones & tablets**: Install the official signed **`mangaalpha-arm64.apk`** and select **Reader Mode (Connect to Remote Server)**. If you want to store manga locally on your device or manage libraries offline away from home, switch to **Server + Reader Mode (Embedded Local Server)**. See [Official Android Client](/en/clients/android).
3. **Open Android E-Ink devices**: Directly install the official Android **Standard Edition (`mangaalpha-arm64.apk`, E-Ink Mode)** or the lightweight **Standalone E-Ink Edition (`mangaalpha-eink.apk`, Android 6.0+ `arm64-v8a`/`armeabi-v7a`, zero WebView & zero AI model overhead)**. Both share the same built-in zero-flicker native E-Ink bookshelf, hardware EPD full refresh, and isolated E-Ink reader settings (the legacy browser Web `/eink` shell has been retired). See [Official Android Client](/en/clients/android) and [E-Ink & OPDS Access](/en/clients/eink-and-opds).
4. **Native Kobo E-Ink readers**: Generate your sync endpoint in [Kobo Wireless Sync & Push](/en/manual/account/kobo-sync), add it to `Kobo eReader.conf`, and enable `koboSync` on your collections or readlists — no extra plugins required.
5. **Closed E-Ink readers with KOReader (Kindle / Kobo / PocketBook, etc.)**: Install the official [**`mangaalpha.koplugin`**](/en/clients/koreader) for a dedicated pure black-and-white E-Ink bookshelf, zero-typing pairing, NickelMenu/KUAL one-tap launch, and low-memory streaming reader. If you prefer standard OPDS-PSE, you can alternatively point `opdsforcomic.koplugin` at `/api/opds/v1.2`. See [Official KOReader Plugin](/en/clients/koreader) and [E-Ink & OPDS Access](/en/clients/eink-and-opds).
