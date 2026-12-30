---
title: "Collections, Read Lists & Reading History"
description: "Manage per-account Collections (/collections), Read Lists (/readlists, including koboSync toggles and pre-conversion), the Booklists 3rd Tab Single-Page Favorites gallery (/page-favorites), and the calendar-day grouped Reading History Timeline (/history)."
---

# Collections, Read Lists & Reading History

<PageMetaBar role="All signed-in users" entry="/collections · /readlists · /page-favorites · /history" since="v2.0+ (Page Favorites added in v4.11.0)" />

Every user's collections, read lists, page favorites, and reading history are strictly isolated per account via `UserScope`, and stay synchronized in real time across the official Android client, official KOReader plugin, Kobo wireless sync, and Komga REST-compatible third-party clients.

---

## 1. Collections (`/collections`)

Collections organize **entire series** by theme, author, or reading plan:

- **Create & Organize**: create, rename, or delete collections at `/collections`, manually reorder series within a collection, or add/remove any series in one click directly from its series detail page.
- **Sync to Kobo (`koboSync`)**: checking **Sync to Kobo** in a collection's settings adds all volumes of every accessible series in that collection to your Kobo devices' wireless sync manifest (if a device has **Unread / In-progress Only** enabled, completed volumes are automatically removed on the next sync).
- **Pre-convert**: for any Kobo-synced collection, click **Pre-convert** at any time to let the background `1 QPS` queue convert comic archives and PDFs into finalized KePubs inside `<DataDir>/kobo-cache/`, avoiding long wait times when downloading large volumes directly on your Kobo device.

<ThemedShot id="web-collections" alt="Collections overview list" caption="Collections overview (/collections): groups entire series by theme with series counts and keyword filtering." />

- **① + New Collection Button**: opens the creation modal where you can set the name and optionally enable manual ordering.

<ThemedShot id="web-collection" alt="Collection detail page with Kobo sync and pre-convert controls" caption="Collection detail page (/collections/{id}): provides Edit Collection, Delete Collection, Sync to Kobo toggle, Pre-convert button, and per-series removal." />

<details>
<summary>View the New Collection modal</summary>

<ThemedShot id="web-collection-create" alt="Create new collection modal" caption="New Collection modal: enter a collection name and optionally check Enable Manual Ordering (allows rearranging series on the detail page)." />

</details>

---

## 2. Read Lists (`/readlists`)

Read Lists let you curate specific **individual books/volumes** across different series in a custom sequence (for example, crossover reading orders or anthology picks):

- **Multiple Ways to Add**:
  - Add a book to an existing or new read list directly from any book detail page;
  - Enable batch selection on a series detail page to select multiple volumes at once and **append them in volume order** to a chosen read list.
- **Manual Ordering & Kobo Sync**: rearrange individual volumes in any custom order; read lists also support the **Sync to Kobo (`koboSync`)** toggle and **Pre-convert** warming action. See [Kobo Wireless Sync & Send to Kobo](/en/manual/account/kobo-sync) for full setup details.

<ThemedShot id="web-readlists" alt="Custom per-volume Read Lists overview" caption="Read Lists overview (/readlists): manages cross-series volume playlists with Ordered badges and book counts." />

<ThemedShot id="web-readlist-detail" alt="Ordered volumes inside a Read List detail page" caption="Read List detail (/readlists/{id}): arranges cross-series volumes in custom order (#1 ~ #3), showing reading progress, source library, move-up/down controls, and the Sync to Kobo toggle." />

<details>
<summary>View the New Read List modal</summary>

<ThemedShot id="web-readlist-create" alt="Create new read list modal" caption="New Read List modal: enter a name and optional summary, with Enable Manual Ordering checked by default." />

</details>

---

## 3. Booklists 3rd Tab: Page Favorites Masonry Gallery (`/page-favorites`, added in `v4.11.0`)

Alongside **Collections** and **Read Lists**, the top switcher on Booklists pages gains a 3rd tab starting in `v4.11.0` — **Page Favorites (`/page-favorites`)** — designed for collecting standout panels, iconic spreads, and color illustrations from any manga:

- **One-Tap Star Across All Readers**: tap the star button in the top bar of the built-in Web Reader, either flavor of the Official Android App (Standard and Standalone E-Ink), or the Official KOReader Plugin `v0.3.1+` to save the active page. On two-page spreads, an RTL/LTR-aware picker lets you choose **Save Left** or **Save Right** (hidden with zero network traffic in Incognito mode).
- **Self-Contained Copies, Independent `640px` Thumbnails & Hard Cleanup Isolation**: the moment you save a page, the server validates your `UserScope` and live NSFW permissions and atomically persists both a full-resolution original copy and an independent `640px / Q85` preview thumbnail (deduplicated by content `SHA-256`) under `<dataDir>/page-favorites/`. Browsing the gallery, viewing originals, and downloading read directly from those copies with **0 bytes of archive unpacking**, opening instantly even if the source volume lives on a cloud drive or sleeping NAS. Page Favorites thumbnails remain independently locked at `640px`, and `<dataDir>/page-favorites/` is **100% isolated** from Admin cover quality preset switching (`420px / 600px / 800px`) and every cover cache cleanup action.
- **Survives Book Deletion & Auto-Relinks on Rescan**: page favorites have zero cascading delete links to source books — even if a volume is deleted or offline, your saved artwork stays viewable and downloadable forever. If you replace editions, move folders, or regroup union libraries, two-tier zero-unpack matching (`sha1:size` or Bangumi ID / external source ID / series + volume) automatically re-associates the source book so jump-back links light up again.
- **Responsive Masonry Gallery & Full-Resolution Lightbox (Web & Android Standard Edition)**: adaptive 5→4→3→2 fluid masonry columns, SQL pagination, and search by series title, volume title, or filename; click any card to inspect the full-resolution original in a lightbox, download with the original UTF-8 filename (starting in `v4.12.0`, clicking **Download Original** in the Android Standard Edition routes directly through the native secure download channel and saves atomically to system **`Download/MangaAlpha`** with a bilingual completion Toast), jump directly back to page N of the source book (or see a clear offline notice while the saved copy remains available), or unfavorite (automatically reclaiming disk files once global references hit zero). Pure B&W E-Ink bookshelves remain intentionally waterfall-free to conserve RAM and refresh overhead, letting you star pages while reading and curate them anytime from the web or standard mobile gallery.

---

## 4. Reading History Timeline (`/history`)

The Reading History Timeline aggregates all reading activity generated by the current account across every client (covering both **In Progress** and **Completed** volumes):

- **Grouped by Local Calendar Day**: automatically organizes entries into server/local calendar day groups — `Today`, `1 day ago` ~ `6 days ago`, and `YYYY-MM-DD` date headers for earlier days.
- **Automatic Same-Series Folding**: reading multiple volumes of the same series on the same day automatically folds those records into a single summary card so binge-reading never floods your timeline; click **N more volumes today** to expand and inspect every individual volume read that day.
- **Search & Paginated Loading**: filter history live by series title or volume title from the top search bar, with paginated loading for long histories.
- **Progress Reset & Tombstone Sync**: marking a volume or entire series as read, resetting to unread, or running batch progress actions from the web UI, read lists, or detail pages writes **90-day `book_read_progress_tombstones`** on the server, ensuring progress resets synchronize accurately across Mihon, Koharia, and Kobo devices without old progress resurrecting.

<ThemedShot id="web-history" alt="Reading History Timeline with volume titles and progress" caption="Reading History Timeline (/history): groups completed and in-progress volumes by calendar day with top keyword search and Merge Same Bangumi ID." />

- **① History Filter Bar**: search history in real time by series or volume title, with **Refresh** and **Merge Same Bangumi ID** toggles on the right.
- **② History Entry Card**: displays cover art, volume title, progress badge (e.g., `Completed` / `Page 3 / 5`), timestamp, and a **Series Details →** link; reading multiple volumes of the same series on the same day automatically folds them behind a **▶ N more volumes today** expander.
