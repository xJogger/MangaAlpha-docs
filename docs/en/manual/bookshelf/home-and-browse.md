---
title: "Home & Bookshelf Browsing"
description: "Use the MangaAlpha web bookshelf (/): home sections, advanced filters, Bangumi duplicate merging (fk115_merge_bangumi), top + bottom dual pagination bars, infinite scroll return anchor, and unified multi-library edition view."
---

# Home & Bookshelf Browsing

<PageMetaBar role="All signed-in users" entry="/" since="v2.0+ (enhanced in v4.7.1)" />

The web bookshelf (`/`) uses an adaptive responsive layout deeply tuned for both wide desktop monitors and `360px ~ 412px` portrait mobile screens (with zero background polling when idle). It automatically follows light/dark themes and synchronizes the browser tab favicon accordingly.

---

## 1. Home Modules & Library Filters

### 1. Home Display Sections

Visiting the root path `/` opens the bookshelf home page, showcasing content from all libraries the current account is authorized to access:
- **Continue Reading**: displays volumes currently in progress so you can jump straight back to your last page with one click;
- **Recently Added / Recently Updated**: lists newly imported or updated manga series sorted by import time or modification time;
- The item count for each home section and items per bookshelf page can be customized per user in [Account Preferences](/en/manual/account/profile-and-nsfw) (`/account`).

<ThemedShot id="web-home" alt="Web bookshelf home page and Continue Reading cards" caption="Global layout of the bookshelf home page (/): Continue Reading at the top, followed by Recently Updated and Recently Added shelves below." />

- **① Global Top Search Bar**: search across the entire authorized library by title, original folder name, or author from any page.
- **② Continue Reading Section Header**: directly above recent in-progress volume cards showing read page counts and a quick **Continue** button.

<ThemedShot id="web-home-continue" alt="Home Continue Reading and Recently Updated sections" caption="Focused view of Continue Reading: clicking Continue on a volume card returns directly to your last read page." />

- **① Continue Reading Section**: gathers in-progress volumes across multiple series with current page progress indicators (such as `Page 3 / 5`), eliminating repetitive browsing.

<details>
<summary>Mobile portrait home layout (390px viewport)</summary>

<ThemedShot id="web-home-mobile" alt="Web bookshelf home page on a portrait phone screen" caption="Mobile bookshelf home page: keeps the top global search bar while arranging Continue Reading cards and series covers compactly in portrait mode." />

</details>

### 2. Advanced Filters & CJK Variant Search

Common toggles sit in the top bookshelf toolbar, while richer criteria (publication status, author, tags, genres, publisher, reading progress, etc.) live inside the expandable **Advanced Filters** panel:
- **Multi-select Include + Exclude for Genres & Tags (upgraded in `v4.7.1`)**: Advanced Filters support multi-selecting both **Include** and **Exclude** conditions for genres and tags and combining them freely. The tag bar displays the **Top 20 popular tags** sorted by series count by default and integrates an instant library-wide tag search API (`/admin/api/bookshelf/tags`), allowing untruncated lookup of any tag with Simplified/Traditional Chinese folding.
- **Per-page Temporary NSFW Rating Filter (added in `v4.7.1`)**: for accounts that have enabled NSFW visibility in Account Settings, Advanced Filters adds an independent **Rating: All / Exclude NSFW / NSFW Only** dropdown for the current page so you can temporarily switch views without altering your global `/account` NSFW toggle.
- **CJK Simplified/Traditional & Japanese Kana-Folded Search with Instant Post-Scan Indexing (enhanced in `v4.7.1`)**: built on `4,543` OpenCC folding character mappings and a contentless FTS5 inverted index, you can search Traditional Chinese titles, Japanese Kana/Shinjitai variants, or author aliases using Simplified Chinese. Library scans, partial refreshes, regrouping, union library updates, and batch scraping drain the full-text index queue before marking completion, so newly added books are immediately searchable as soon as the UI reports scan completion.
- **Unified Two-Level Sorting Across All Clients (upgraded in `v4.7.1`)**: supports ascending or descending sorting by `lastModifiedDate` (recently updated), `createdDate` (date added), `bgmRank` (Bangumi rank), `bgmScore` (Bangumi rating), and `metadata.titleSort` (title sort). Across 115, Local / SMB, WebDAV, and Union Libraries, sorting uniformly uses a two-level tie-breaker (**import/update batch first, file timestamp within the same batch** — covering series, latest book, and read lists), preventing newly imported manga with old file timestamps from sinking to the bottom and eliminating misordering caused by dirty timestamps (`1970`, `0001`, or future dates).

<ThemedShot id="web-libraries" alt="All Libraries series grid and filter toolbar" caption="Main Browse Libraries (/libraries) view: switch between physical/union libraries, change sort order, or toggle Merge Same Bangumi ID from the top toolbar." />

- **① In-Library Filter Search Box**: filters the current library scope in real time by title, original folder name, alias, or author.
- **② Advanced Filters Expand Button**: clicks open the multi-criteria filter panel.
- **③ Match Count**: shows live feedback on how many series match the active filter combination (e.g., `7 series`).

<ThemedShot id="web-library-filters" alt="Expanded Advanced Filters panel" caption="Expanded Advanced Filters panel: combine reading progress, metadata match status, format/type, publication status, genres, tags, publisher, and author." />

- **① Advanced Filters Panel**: freely stack 8 groups of filter conditions, or click **Reset** on the right to clear all active filters at once.

<ThemedShot id="web-library-search" alt="Keyword-filtered bookshelf results" caption="Keyword search results: submitting a query displays a dismissible Keyword chip and narrows the series grid to matching entries." />

- **① Keyword Input**: entering a title keyword and submitting immediately updates the matching series cards and result count below.

<details>
<summary>Mobile portrait library browsing &amp; advanced filters (390px viewport)</summary>

<ThemedShot id="web-libraries-mobile" alt="Series grid on a portrait mobile screen" caption="Mobile Browse Libraries view: retains library switching, search bar, and Merge Same Entry toggle, with series cards adapting to a two-column grid." />

<ThemedShot id="web-library-filters-mobile" alt="Expanded Advanced Filters on mobile" caption="Expanded Advanced Filters on mobile: reading progress, metadata match, and status controls stack cleanly in two columns for touch selection." />

</details>

### 3. Desktop Library Pill Context Menu & Modal UX Hardening (`v4.7.1`)

- **Desktop Right-Click Quick Menu on Library Pills**: the primary admin can right-click any specific library pill at the top of the desktop bookshelf to open an in-place quick menu for one-click full pipeline, scan / rebuild union library, metadata scraping, cover sync, edit library configuration, or hide library. Every action displays toast feedback in place without navigating away, while mobile keeps horizontal pill scrolling completely clean with zero accidental triggers.
- **Anti-Dismiss & Anti-Jump Modals**: dragging to select text inside an input field (such as the metadata matching modal) and releasing the pointer outside the modal boundary no longer accidentally closes the modal. Search modals use a top-anchored layout so result count changes never cause vertical jumping, stale async responses never overwrite what you are currently typing, and pressing `Esc` strictly closes nested overlays one layer at a time.

---

## 2. Duplicate Merging (`fk115_merge_bangumi`) & Multi-Library Unified Editions

### 1. Merge Same Bangumi ID

When multiple scanlation groups, resolution editions, or backup copies of the same manga live across several libraries, you can enable **Merge Same Bangumi ID** in the web bookshelf (and the embedded bookshelf in the official Android client; frontend preference key `fk115_merge_bangumi`):
- Groups multiple series entries sharing the same positive `bgm_subject_id` into a single representative card to reduce bookshelf clutter;
- To keep large libraries snappy, the server caches representative merged lists for all 5 common sort orders using `groupedShelfCache` (`32 MiB` / up to `32` LRU entries) and a single-scan `WITH grouped AS MATERIALIZED` CTE, automatically pre-warming the global view and the top 16 enabled top-level libraries via `WarmShelf` at startup and after catalog changes.
- Duplicate merging affects only the web bookshelf and the official Android bookshelf view. Underlying series IDs and reading progress in each physical or union library remain stored independently, and Komga v1/v2 API and OPDS clients continue to receive the original unmerged series structure.

### 2. Unified Multi-Library Edition Display

Whether a reader opens a series detail page from **All Libraries**, a single physical or union library card, or a legacy bookmark like `?versions=1&library_id=...`, the system uniformly queries and presents **all library editions accessible to the current account**:
- Cross-library merged cards and detail pages clearly label each edition's library name and storage source;
- The top of the series detail page provides one-click edition switching and a **Continue Most Recent** shortcut, so you never have to back out to All Libraries to look for another version.

---

## 3. Dual Pagination Bars & Infinite Scroll Return Anchor

The web bookshelf supports two browsing modes: **Pagination Mode** and **Infinite Scroll Mode**:

| Browsing Mode | Toolbar & Interaction Behavior | Return-from-Detail Position Recovery |
| --- | --- | --- |
| **Pagination Mode** | Displays **dual pagination bars** simultaneously in the top toolbar and below the grid (Previous / Next / direct page number input); turning pages, switching libraries, or opening details scrolls cleanly to the top | Jump precisely via page number input |
| **Infinite Scroll Mode** | Reaching the bottom appends the next page automatically without jumping back to the top; silent background refreshes preserve the currently loaded page range | Pressing the browser **Back** button from a series detail page automatically backfills **up to 5 pages** based on the card anchor and restores your original viewport scroll offset (auto-append pauses until you actively scroll again) |

---

## 4. Progressive Cold-Cover Warming & Privacy Cache Boundaries

- **Zero-Implicit-Unpacking & Cold Covers**: bookshelf and detail lists uniformly request real covers via `coverThumbURL` with user-scoped parameters `?u=<userId>&v=<coverVer>&defer=1`. If a cover is being warmed on demand from a remote or offline source and exceeds the `1.5s` foreground wait budget (returning fast in ~`60ms` when `bgmSlotPool` concurrency slots are full, while continuing disk persistence in the background for up to `20s`), the endpoint responds with `503` (`Retry-After: 2`, `X-FK115-Cover-Status: warming`). The web frontend displays a theme-aware breathing skeleton and automatically retries the exact original URL via a bounded `fetch` queue of up to 4 concurrent requests (without appending `_r=` cache-busters, and aborting automatically on route change), ensuring slow covers never clog same-origin connections or stall page loads.
- **Cache Control**: real covers for non-NSFW-enabled accounts use `Cache-Control: private, max-age=86400, must-revalidate` + `ETag` (zero redundant downloads when moving between the shelf and detail pages within 24 hours, with `Clear-Site-Data: "cache"` emitted on login/logout for instant isolation). Accounts with NSFW display enabled receive `private, no-cache` + `ETag`. Scoped non-`/raw` comic page images with a verified `?u=<userId>` use `private, max-age=3600` + `ETag`. Placeholder images, `/raw` originals, and unscoped comic pages always return `private, no-store`.
