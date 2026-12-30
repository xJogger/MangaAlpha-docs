---
title: "Series Details, One-Shots & Encrypted Archives"
description: "Explore MangaAlpha series detail pages (/series/{id}): list/cover views, 60-volume pagination and lazy maintenance stats, unified one-shot detail view, encrypted ZIP/RAR unlocking, and per-book metadata & cover management."
---

# Series Details, One-Shots & Encrypted Archives

<PageMetaBar role="All users / Admin" entry="/series/{id} · /book/{id}" since="v3.0+ (optimized in v3.6.3)" />

Clicking any manga card on the bookshelf opens its series detail page (`/series/{id}`). Every detail page is rendered strictly from persisted database records and existing caches, upholding the **zero-implicit-unpacking** principle.

---

## 1. Core Structure of the Series Detail Page

### 1. Metadata Display & Volume Aggregation (`booksMetadata`)

The series detail page brings together the series title, authors, summary, tags, publication status, reading direction, NSFW badge, library source, multi-edition switcher bar, and the most recent resume button (`startTarget`):
- **Volume-level Fallback Aggregation**: when a series itself has an empty summary, the bookshelf and detail page automatically display the first non-empty volume summary aggregated in volume order from persisted `book_metadata` (with its source clearly labeled). Authors, tags, and the earliest valid release date are also aggregated automatically, allowing you to search for series directly by volume-level tags.
- **Original Filename Visibility**: the volume list always preserves the complete original filename so you can easily distinguish scanlation groups and image quality editions.

<ThemedShot id="web-series" alt="Series detail page in a Union Library" caption="Union Library series detail page (/series/{id}): lists contributing physical layers by priority while keeping unopened volumes in an unindexed page-count state (zero implicit unpacking)." />

- **① Top Series Action Bar**: integrates **Continue Reading · Volume Name (Current Page)**, **+ Collection**, **Mark All Read**, and the **Manage ▼** menu; below it sit the collapsible lazy-loaded maintenance stats bar and volume toggles for **Batch Select / List / Cover** views.

### 2. List / Cover Views, 60-Volume Pagination & Lazy Maintenance Stats

- **Dual View Modes**: switch between a compact **Volume List View** and a **Cover Grid View**. High-resolution cover masters from offline metadata sources and local archive extraction are automatically derived and generationally cached on demand via `/thumbnail` as JPEGs according to the Admin **Cover Thumbnail Quality** preset (default HD **`600px / Q82`**, with Compact `420px` and UHD `800px` options), balancing visual sharpness with public-network bandwidth.
- **60-Volume Incremental Pagination**: for long-running series with hundreds of volumes, the initial screen fetches only the first **`60` volumes** (`booksLimit=60`) along with server-aggregated total volume count, total byte size, and resume target; click **Load More** to fetch additional volumes on demand without freezing the initial render.
- **Lazy-Loaded Admin Maintenance Stats**: admin-oriented series/volume maintenance stats and job lists no longer block initial page rendering—they load lazily on demand (`maintOnly`) only when the maintenance panel is expanded, while covers are prefetched in parallel to reduce waiting time.
- **Batch Operations**: select multiple volumes on the series page to append them in order to a personal read list in one click, or add the series to a collection.

<details>
<summary>Comparison of series formats and mobile detail view (Webtoon / PDF / Spread Artbook / Mobile)</summary>

<ThemedShot id="web-series-webtoon" alt="Webtoon series detail page" caption="Webtoon series detail page: shows genre tags along with each volume's ComicInfo and custom sort status." />

<ThemedShot id="web-series-pdf" alt="PDF picture book series detail page" caption="PDF series detail page: local or remote PDF volumes are browsed and read under the exact same bookshelf model as comic archives." />

<ThemedShot id="web-series-spread" alt="Wide double-page spread artbook series detail page" caption="Wide spread artbook detail page: preserves wide-aspect cover artwork and volume metadata, automatically adapting to spread layout inside the reader." />

<ThemedShot id="web-series-mobile" alt="Series cover and reading controls on mobile" caption="Mobile series detail page (390px viewport): stacks cover artwork, cover source switcher, union library layers, and primary action buttons cleanly for narrow screens." />

</details>

---

## 2. In-Place Unified One-Shot Detail View

For standalone single-volume works marked as a **One-shot**:

- A persistent **One-shot** badge is shown on the corner of its bookshelf card;
- Clicking it renders a **unified series + volume detail view** directly at the original **`/series/{id}`** URL (eliminating the extra click into `/book/{id}` just to inspect file size and page count);
- Under the hood, it preserves the existing series ID, book ID, user access permissions, and reading progress;
- When an admin opens the edit modal, **both series-level and book-level metadata can be edited in a single form** and saved atomically within one SQLite transaction.

<ThemedShot id="web-series-oneshot" alt="Unified in-place one-shot detail page" caption="Unified one-shot detail page (/series/{id}): consolidates file format, total pages, file size, volume number, and multi-replica union library sources on one screen." />

- **① One-Shot Action Bar**: combines **Start Reading**, **+ Collection**, **+ Read List**, **Mark as Read**, and **Manage ▼** in a single row.

<ThemedShot id="web-oneshot-edit" alt="Unified series and volume metadata editor modal for one-shots" caption="Combined one-shot metadata edit modal: displays grouped series and volume fields with per-field locks, committing atomically in one transaction when you click Save Metadata." />

---

## 3. Encrypted ZIP / RAR Unlocking & Password Vault

MangaAlpha's pure Go archive engine streams non-solid encrypted archives on demand without downloading the full archive or pre-extracting files:

| Format & Encryption Algorithm | Support Status | Notes |
| --- | --- | --- |
| **Encrypted ZIP** (ZipCrypto / WinZip AES-128 / 192 / 256) | Supported | Non-solid archives use HTTP Range seeking and per-page decryption |
| **Encrypted RAR4 / RAR5** (`-p` file encryption / `-hp` header encryption) | Supported | Pure Go streaming decode; solid RAR and multi-part RAR are not supported |
| **7z** | Not supported | — |
| **Encrypted PDF** | Partial | Only permission-encrypted PDFs with an **empty user password** are supported; non-empty open passwords explicitly return `PDF_PASSWORD_NOT_SUPPORTED` |

### Password Prompt & Reuse Flow

1. Opening an encrypted archive in the web reader, book detail page, or official Android native reader automatically prompts for the archive password.
2. Once verified, you can choose to remember the password. Saved passwords are **automatically reused across other encrypted volumes inside the same folder**, so you do not have to re-enter the password for every volume of a series.
3. **Password Vault Security Boundary**: saved plaintext archive passwords are strictly isolated inside the server's SQLite database. Regular users can never view other users' or stored vault passwords—**only the primary admin can inspect or clear the password vault in the Admin Panel**. When unlocking an encrypted archive from a same-family remote mount (`remote_ma`), passwords entered downstream proxy directly to upstream (rate-limited) to unlock and refresh local page counts with **zero password storage in downstream SQLite**.

<details>
<summary>View locked state on an encrypted archive series page</summary>

<ThemedShot id="web-series-encrypted" alt="Locked encrypted archive series detail page" caption="Encrypted archive series detail: retains a placeholder cover and unindexed page-count state prior to password verification, upholding zero implicit unpacking." />

</details>

<ThemedShot id="web-book-encrypted" alt="Locked encrypted volume detail page" caption="Protected archive volume detail (/book/{id}): indicates Encrypted Archive · Locked and ComicInfo skipped at the top, with an Unlock Encrypted Archive button in the action bar." />

<ThemedShot id="web-book-unlock" alt="Encrypted archive password unlock modal" caption="Volume unlock modal: validates the password on demand via streaming, builds the page index immediately, and reuses the password for sibling encrypted archives in the same folder." />

- **① Archive Password Input**: enter the extraction password for the encrypted archive.
- **② Verify & Unlock Submit Button**: triggers on-demand streaming password validation and generates the volume's page table index.

---

## 4. Per-Volume Metadata, Bangumi Volume Matching & Cover Management

### 1. Editing Volume Metadata & Covers

On the book detail page (`/book/{id}`) or unified one-shot page, admins can:
- Edit volume title, number (`number` / `number_sort`), release date, ISBN, authors, tags, external links, and summary. During editing, the system distinguishes fallback filenames from explicit titles so filenames are not accidentally overwritten into explicit titles; changes are protected by 9 per-book field locks;
- Upload custom volume or series covers, or switch with one click between cached covers and built-in cover candidates.

<ThemedShot id="web-book-detail" alt="Single volume detail page with reading progress" caption="Volume detail page (/book/{id}): displays volume number, active union library layer, file size, page/index status, live download speed, and inferred load progress." />

- **① + Read List Button**: adds the current volume to an existing or newly created personal read list. The same action bar also provides **Continue Reading**, **Next Volume →**, **Mark as Read**, and **Manage ▼**, with **Manage Cover** right beneath the cover image.

<ThemedShot id="web-book-metadata-edit" alt="Single volume metadata edit form" caption="Volume metadata edit modal: toggle individual locks across all 9 volume-level fields or click Unlock All so future automated scraping never overwrites manual edits." />

### 2. Bangumi Volume Matching (Series-Linked Tankobon)

Once a parent series is bound to a Bangumi subject, the book detail page unlocks the **Bangumi Volume Match** modal for admins:
- Automatically lists linked **`tankobon`** (collected volumes), **`related`** (associated books and one-hop child tankobon), and **`parent`** (parent series subject) candidates from the Bangumi v6 relation graph, supporting keyword filtering and optional `?live=1` live verification of ratings;
- Binding writes volume metadata and covers with manual lock protection;
- Clicking **Clear Binding** removes the volume's Bangumi binding and cover candidate and records a `manual_unmatched` marker (subsequent offline backfills skip this volume automatically while preserving data from other sources, custom covers, field locks, and reading progress).
