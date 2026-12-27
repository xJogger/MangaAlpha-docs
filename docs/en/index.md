---
layout: home
title: "MangaAlpha"
titleTemplate: "Self-Hosted Multi-Source Manga Server & Reading Ecosystem"
description: "100% pure-Go, single-binary self-contained Komga-compatible multi-source manga server supporting local/SMB, 115 Cloud, WebDAV, and Union Libraries, with a web reader, official Android app, native E-Ink ecosystem, KOReader plugin, Kobo wireless sync, and AI Agent API."

hero:
  name: "MangaAlpha"
  text: "Self-Hosted Multi-Source Manga Server & Reading Ecosystem"
  tagline: "Pure-Go single binary · Local / SMB, 115 Cloud, WebDAV & layered Union Libraries · Strictly zero implicit extraction · Web Reader, Official Android & Native E-Ink, Official KOReader Plugin, Kobo Wireless Sync, and Dual OPDS"
  image:
    light: /mangaalpha-icon.png
    dark: /mangaalpha-icon-dark.png
    alt: MangaAlpha
  actions:
    - theme: brand
      text: Quick Start
      link: /en/guide/overview
    - theme: alt
      text: Installation
      link: /en/guide/installation
    - theme: alt
      text: Clients
      link: /en/clients/android
    - theme: alt
      text: Download v4.10.0
      link: https://github.com/xJogger/MangaAlpha/releases/tag/v4.10.0

features:
  - title: Multi-Source Storage & Union Libraries
    details: Bring local disk / SMB mounts, 115 Cloud, and WebDAV (CloudDrive2 / OpenList / NAS) into one bookshelf with OverlayFS-style layered Union Libraries, upper-layer overrides, failover fallback, and lossless write-back of reading progress, collections, and locked metadata.
    link: /en/guide/storage-and-libraries
    linkText: Explore storage & union libraries
  - title: Zero Implicit Extraction & Cold-Open Speed
    details: Startup, library scans, offline scraping, and bookshelf browsing never silently unpack archive bytes. Powered by lazy ZIP offset indexing, PDFium WebAssembly dual-layer rendering, groupedShelfCache warm-up, and three-state low-bandwidth resampling.
    link: /en/guide/overview
    linkText: Read design principles
  - title: Multi-Source Metadata & Bangumi Ecosystem
    details: Ships with Bangumi offline enhanced mirrors and one-way OAuth tracking out of the box, plus declarative metadata marketplaces, read-only Komga DB / mangaalpha_meta_v2 / gallery_v1 sidecars, tag dictionaries, and sanitized mapping packages.
    link: /en/guide/metadata-scraping
    linkText: Configure metadata scraping
  - title: Full E-Ink Ecosystem, KOReader & Kobo
    details: Includes the standalone AGPL-3.0 official KOReader plugin (6-tab status-bar bookshelf, zero-typing mangaalpha.txt pairing, NickelMenu integration, manga cover screensaver, and low-memory reader), native Kobo wireless sync, server-side eink=1 image offload, and dual-endpoint OPDS.
    link: /en/clients/koreader
    linkText: Explore KOReader & E-Ink
  - title: Official Android Dual Editions & Native Reader
    details: Available in a Standard Edition (Android 8.0+, web shelf + 1:1 Mihon native reader with switchable embedded server and native E-Ink mode) and a 20 MB zero-model E-Ink Edition (Android 6.0+, zero WebView), both sharing a pure monochrome zero-flicker E-Ink UI, anti-moiré NeeView filters, AI speech-bubble stickers, and hardware EPD full refresh.
    link: /en/clients/android
    linkText: View Android client guide
  - title: Multi-User Isolation & AI Agent API
    details: Strict 1 primary admin + N regular users access model with per-library whitelists, default NSFW isolation, and isolated encrypted-archive keychains. Exposes a high-signal /api/agent/v1 API for AI assistants and an integrated Feedback Center for one-click sanitized log and screenshot reporting.
    link: /en/reference/agent-api
    linkText: Browse Agent API reference
---

## Interface Preview

The web bookshelf, reading history timeline, and built-in spread reader adapt seamlessly between Light and Dark themes (toggle the theme switch in the top-right navigation bar to compare, or click the screenshot to zoom).

<ThemedShot
  id="showcase-bookshelf"
  alt="Desktop web bookshelf home and mobile reading history timeline"
  caption="Desktop web bookshelf home (/) and mobile reading history timeline (/history): unified cross-source union libraries, continue-reading progress, and daily collapsible reading logs."
/>

---

## 5-Minute Quick Start

**Download or start the container → Create the primary admin in the web UI → Add storage sources & libraries → Start reading**

### Docker Deployment (Recommended for Container Users)

The official image is **`xjogger/mangaalpha`** (multi-arch `linux/amd64` and `linux/arm64`; the legacy `blacktal/fake-komga-115` repository stays mirrored in lockstep—existing users can switch images while keeping their `-v fake-komga-115-data:/data` volume intact). Mount host local directories or SMB shares as read-only (`:ro`):

```bash
docker run -d \
  --name mangaalpha \
  --restart unless-stopped \
  -p 25600:25600 \
  -v mangaalpha-data:/data \
  -v /share/manga:/manga:ro \
  -e TZ=UTC \
  xjogger/mangaalpha:v4.10.0
```

### Standalone Binary (Windows / Linux / macOS)

Download and extract the archive for your platform from [v4.10.0 Releases](https://github.com/xJogger/MangaAlpha/releases/tag/v4.10.0):

::: code-group

```bash [Linux / macOS]
chmod +x mangaalpha
./mangaalpha
# Open http://127.0.0.1:25600/ to complete initial admin setup
```

```powershell [Windows]
# Extract mangaalpha_v4.10.0_windows_amd64.zip and run mangaalpha.exe
# Stores database & cache in <exeDir>\data by default, opens your browser, and runs in the system tray
# To run headless without a tray icon:
.\mangaalpha.exe --no-tray
```

:::

::: tip Public Internet Security Notice
MangaAlpha listens on HTTP port `25600` by default. If you expose your server over the public internet, always place it behind a TLS reverse proxy following the [Reverse Proxy & HTTPS Guide](/en/guide/reverse-proxy) (or connect privately over Tailscale / WireGuard). Never expose plaintext port `25600` directly to the internet.
:::

---

## Documentation Map

| Section | Highlights | Direct Links |
| --- | --- | --- |
| **Getting Started & Deployment** | Design principles & zero implicit extraction, multi-platform installation, reverse proxy, storage & scraping | [Overview](/en/guide/overview) · [Installation](/en/guide/installation) · [Reverse Proxy](/en/guide/reverse-proxy) · [FAQ](/en/guide/faq) |
| **Web Bookshelf & Reader** | Filtering, deduplication, multi-version series & volume views, collections, history, built-in reader | [Home & Browse](/en/manual/bookshelf/home-and-browse) · [Series & Books](/en/manual/bookshelf/series-and-books) · [Web Reader](/en/manual/bookshelf/web-reader) |
| **Account Center & E-Ink** | Profile preferences, NSFW isolation, low-bandwidth resampling, Bangumi tracking, native E-Ink & Kobo sync | [Profile & NSFW](/en/manual/account/profile-and-nsfw) · [Devices & E-Ink](/en/manual/account/eink-mode) · [Kobo Sync](/en/manual/account/kobo-sync) |
| **Client Ecosystem** | Official Android Standard & E-Ink APKs, Official KOReader plugin, Kobo sync & third-party Komga apps | [Android App](/en/clients/android) · [KOReader Plugin](/en/clients/koreader) · [Kobo Sync](/en/clients/kobo) · [E-Ink & OPDS](/en/clients/eink-and-opds) |
| **Admin & Technical Reference** | CLI flags & env vars, system architecture, security boundaries, metadata spec & AI Agent API | [CLI & Env](/en/reference/cli-and-env) · [Architecture](/en/reference/architecture) · [Agent API](/en/reference/agent-api) |
| **Releases & Feedback** | Full `v4.10.0` release notes, historical release milestones, and the Official Feedback Center | [v4.10.0 Changelog](/en/changelog/v4.10.0) · [Milestones](/en/changelog/milestones) · [Feedback Center](/en/feedback) |
