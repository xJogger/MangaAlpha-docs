---
title: "Devices & Native E-Ink Mode"
description: "Manage sessions, API Key / OPDS clients, and Kobo devices under My Devices & Connections (/account), learn about the retirement of the legacy web /eink shell, and set up native zero-flicker E-Ink bookshelves via the official Android APKs or KOReader plugin (mangaalpha.koplugin)."
---

# Devices & Native E-Ink Mode

<PageMetaBar role="All signed-in users" entry="/account · Android APK · KOReader" since="v3.7.0 (native E-Ink architecture)" />

MangaAlpha centralizes all active sessions, registered devices, third-party client credentials, and Kobo wireless sync devices inside the **My Devices & Connections** panel in `/account`. For E-Ink hardware, MangaAlpha adopts a **native E-Ink client architecture** — delivering zero-flicker monochrome bookshelves and dedicated E-Ink readers directly through the official Android APKs (open Android e-readers) and the official KOReader plugin `mangaalpha.koplugin` (closed E-Ink devices).

::: info Retirement of the Legacy Server-Side Web `/eink` Shell
The legacy server-side ES5 web `/eink` bookshelf shell has been **retired**. Visiting `/eink` in a browser no longer serves an interactive web bookshelf—instead, it renders a lightweight, pure monochrome **static guidance page** pointing to the recommended native E-Ink clients below.

- **Open Android E-Ink devices**: install the official Android **Dedicated E-Ink APK** (`mangaalpha-eink.apk`) or **Standard APK** (`mangaalpha-arm64.apk`) with its built-in zero-flicker native E-Ink bookshelf.
- **Closed E-Ink devices (Kindle / Kobo / PocketBook)**: install the official KOReader plugin **`mangaalpha.koplugin`**, or use native [Kobo Wireless Sync](/en/manual/account/kobo-sync) on stock Kobo firmware.
:::

---

## 1. Unified Connection Management in `/account` (My Devices & Connections)

Sign in to your MangaAlpha account on the web and open `/account`, then scroll to the **My Devices & Connections** card to manage every client linked to your account from one place:

- **Active Web & App Sessions / Devices (`user_devices`)**: review signed-in browsers and official app sessions, rename devices for easy identification, or force-sign-out individual devices remotely.
- **API Key & OPDS Third-Party Clients**: clearly displays connected Komga REST, KOReader plugin, and OPDS clients labeled with `🔑 Key: <Name> (<Prefix>…)` or `🔐 Password · OPDS`, supporting inline renaming, record cleanup, and one-click API Key revocation.
- **Kobo Wireless Sync Devices (`/account#kobo`)**: create and manage multiple Kobo devices, rotate `/kobo/<token>` sync URLs, configure KCC device presets, and jump directly to **Send to Kobo** (`/kobo-send`). See [Kobo Wireless Sync & Send to Kobo](/en/manual/account/kobo-sync) for full Kobo configuration.

<ThemedShot id="web-account-devices" alt="My Devices & Connections unified management panel in Account Settings" caption="The unified My Devices & Connections card in Account Settings (/account) brings together active login sessions, registered devices, API Key / OPDS clients, and Kobo wireless sync devices." />

---

## 2. Open Android E-Ink Devices: Official Android APKs (Built-In Zero-Flicker Native E-Ink Bookshelf)

Instead of struggling with slow, inconsistent browser engines or legacy WebView shells on Android e-readers, MangaAlpha embeds a **same-codebase, zero-flicker pure monochrome (`#000000` / `#FFFFFF`) native E-Ink bookshelf** directly into its official Android clients:

| Official APK | Package ID & Compatibility | Recommended Scenario |
| --- | --- | --- |
| **Dedicated E-Ink Edition (`mangaalpha-eink.apk`)** | `io.github.xjogger.mangaalpha.eink` · **Android 6.0+ (`minSdk 23`)** · `arm64-v8a` + `armeabi-v7a` | **Recommended for dedicated Android E-Ink devices** (BOOX, iReader, Bigme, Meebook, Hisense, etc.). Physically zero WebView, zero embedded Go server, and zero AI model weight overhead |
| **Standard Edition (`mangaalpha-arm64.apk`)** | `io.github.xjogger.mangaalpha` · **Android 8.0+ (`minSdk 26`)** · `arm64-v8a` | Phones, tablets, or Android E-Ink devices where you also want Standard Reader Mode or Local Embedded Server Mode. Switch to **E-Ink Mode (Native E-Ink Bookshelf)** anytime in **Mobile Settings** (`/__android/settings`) to launch the exact same native zero-flicker E-Ink bookshelf while keeping the embedded local server (`ReaderService`) continuously running when local server mode is active, and switch back to Standard Color Mode in one tap from E-Ink Settings |

### Key Native E-Ink Bookshelf & Reader Advantages

- **Zero-Flicker Pure Monochrome Native UI**: entire bookshelf, series details, jump-to-page modal, and settings use pure black-and-white (`#000000` / `#FFFFFF`) flat pagination with zero animations, zero drag-scrolling ghosting, and a decoupled monochrome dark mode (independent of manga page inversion).
- **Hardware EPD Full Refresh & Physical Keys**: invokes device hardware full-refresh APIs via reflection (Onyx `EpdController` / `ViewUpdateHelper`, Rockchip `requestEpdMode`, NTX, generic `EinkManager`, plus iReader SmartOS ripple tuning), falling back cleanly to a `250ms` white-black flash when unavailable. Full support for `PageUp` / `PageDown`, D-pad, and volume keys across both the bookshelf and reader, plus `85%` viewport stepping for webtoons.
- **Server-Side E-Ink Offload (`eink_offload_v1`)**: when connected to a `v4.9.0+` server with `eink_server_offload_enabled` active, offload KCC-style margin trimming, anti-moiré descreening, levels, and 16-level grayscale dithering to the server on demand while preserving `/raw` originals.
- **Isolated Account Settings & Certificates**: saves E-Ink reader settings under the dedicated `android.reader.eink.*` namespace so they never pollute regular phone/tablet settings; the Dedicated E-Ink APK also bundles Google `GTS Root R1/R4` and Let's Encrypt `ISRG Root X1/X2` root certificates plus per-origin TOFU self-signed certificate pinning for older Android 6–8 devices.

For installation, APK downloads, and hardware tuning, see [Official Android Client](/en/clients/android).

---

## 3. Closed E-Ink Devices: Official KOReader Plugin (`mangaalpha.koplugin`)

For closed-system E-Ink readers that support **KOReader** (such as **Kindle, Kobo, and PocketBook**), use the official standalone pure Lua plugin **`mangaalpha.koplugin`** (AGPL-3.0) rather than any built-in device browser:

- **1:1 Pure Online Native E-Ink Bookshelf**: flat monochrome zero-animation 6-Tab bookshelf (`Home / Libraries / Collections / Read Lists / History / Settings`) with a persistent top system status bar (clock, Wi-Fi, battery), automatic color channel support on color E-Ink devices (e.g., Kobo Libra Colour), cold-cover dashed placeholders (`?placeholder=0&defer=1`), and merged dirty-region refreshes.
- **Zero-Typing Burn-After-Pairing**: drop a two-line `mangaalpha.txt` file containing your server URL and personal `X-API-Key` (created in [API Keys & Bangumi Tracking](/en/manual/account/api-and-bangumi)) into device storage via USB/MTP; opening **Tools → MangaAlpha** verifies connectivity, writes credentials atomically to hidden plugin state, and immediately deletes the plaintext file.
- **One-Tap Native Launch & Online EPUB Handoff**: includes built-in Kobo NickelMenu integration (plus KUAL `mangaalpha.autolaunch` and `.mangaalpha` shortcut files), full day/night polarity switching with anti-double-invert protection, pure Lua HTTP/SOCKS5 proxy with `auto` fallback, collaborative `v4.9.0+` `eink_offload_v1` offload and `koreader.*` cloud config sync, sleep-cover lockscreen, reading Wi-Fi keepalive, and seamless streaming handoff of online `.epub` files to KOReader's native reflow engine.

<ThemedShot id="koreader-bookshelf" alt="Official MangaAlpha KOReader plugin monochrome 6-Tab online bookshelf on an E-Ink screen" caption="The official KOReader plugin (mangaalpha.koplugin) delivers a pure monochrome, zero-animation 6-Tab online bookshelf with a top system status bar directly on Kindle, Kobo, and PocketBook hardware." />

For full plugin installation, pairing, and reader controls, see [Official KOReader Plugin](/en/clients/koreader).

::: tip Stock Kobo OS & Standard OPDS Alternatives
- Prefer using stock Kobo firmware without installing KOReader? Set up native [Kobo Wireless Sync & Send to Kobo](/en/manual/account/kobo-sync) (see also the [Kobo Sync Guide](/en/clients/kobo)).
- Using another third-party reader or legacy OPDS client? Refer to [E-Ink Client Selection & Dual-Entry OPDS](/en/clients/eink-and-opds) for `/api/opds/v1.2` and `/opds/v1.2/catalog`.
:::

---

## 4. What Happens When Visiting `/eink` Today

To eliminate browser compatibility traps, partial-refresh ghosting, and maintenance overhead across aging embedded WebViews, MangaAlpha has retired the interactive server-side web `/eink` bookshelf shell:

- Navigating to `/eink` in any browser displays a minimal, pure black-and-white **static guidance page** summarizing the recommended native clients (**Official Android Standard / Dedicated E-Ink APK** and **Official KOReader Plugin `mangaalpha.koplugin`**) and providing a link back to the standard responsive web bookshelf (`/`).
- Existing account settings, reading progress, collections, read lists, and Kobo configurations stored on your server remain 100% intact and sync seamlessly once you sign in with a native client.

## Related Pages

- [Official Android Client](/en/clients/android)
- [Official KOReader Plugin](/en/clients/koreader)
- [E-Ink Client Selection & OPDS Guide](/en/clients/eink-and-opds)
- [Kobo Wireless Sync & Send to Kobo](/en/manual/account/kobo-sync)
- [API Keys, Bangumi Tracking & Userscript](/en/manual/account/api-and-bangumi)
