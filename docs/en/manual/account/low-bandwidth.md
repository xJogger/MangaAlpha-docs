---
title: "Three-State Low-Bandwidth Mode & Cellular Guard"
description: "Master MangaAlpha's three-state global low-bandwidth policy (off / default_on / force_on), 1280px JPEG 75% bounded server resampling guardrails, slow-load prompts, /raw lossless originals, and mobile metered-network protection."
---

# Three-State Low-Bandwidth Mode & Cellular Guard

<PageMetaBar role="All signed-in users / Admin" entry="/account · /reader/*" since="v3.7.0" />

For bandwidth-constrained public networks, metered mobile data, or large high-resolution scan originals, MangaAlpha provides an end-to-end three-state Low-Bandwidth Mode and smart slow-load prompts while always preserving a dedicated lossless original image endpoint.

---

## 1. Three-State Global Policy & Personal Overrides

The primary admin configures the global policy `low_bandwidth_policy` in [Cache & Settings](/en/manual/admin/settings) (the top **Global Low-Bandwidth Policy** card in `/admin?tab=settings`). Meanwhile, each user can set their personal preference in `/account`, the built-in web reader, or the official Android native reader (persisted in `users.low_bandwidth_mode` and synced per account between web and Android native readers):

| Global Policy (`low_bandwidth_policy`) | `v3.7.0` Default | User Override Capability | Effective Runtime Behavior |
| --- | --- | --- | --- |
| `off` | **Default** | Can enable manually or keep off | Serves original images by default; delivers resampled pages once the user opts in |
| `default_on` | — | Can disable manually or keep on | Serves low-bandwidth pages by default; users prioritizing full quality can switch back to originals |
| `force_on` | — | **Locked; cannot disable** | Enforces low-bandwidth delivery server-wide; user and reader toggles remain locked on |

<ThemedShot id="web-account-preferences" alt="Personal low-bandwidth toggle and global policy badge in Account Settings" caption="In Account Settings (/account), inspect the active Global Policy badge, toggle personal Low-Bandwidth Mode, and (for admins) jump directly to global policy settings." />

- **① Personal Low-Bandwidth Mode Toggle**: checking **Low-Bandwidth Mode (scale pages to 1280px / JPEG 75% to save data)** persists your per-account preference. Below it sits a status badge showing `Global Policy: Off / Default On / Force On` (admins also see a **Global Low-Bandwidth Settings →** shortcut, and users who overrode the default can click **Follow Global Policy** anytime).

---

## 2. Bounded Server-Side Resampling Guardrails

When a page request hits Low-Bandwidth Mode, the server resamples the comic page under strict resource guardrails rather than consuming unbounded CPU or RAM:

- **Bounded Worker Pool**: limits concurrent resampling workers to `2 ~ 4` cores (capped down to `1` on single-core hosts or containers with `<= 1024 MiB` memory) so concurrent public reads cannot exhaust server compute;
- **Maximum Decode Pixel Limit**: `40,000,000` pixels (oversized inputs are safely guarded);
- **Output Profile**: proportionally scaled to a maximum width of **`1280px`** and re-encoded at **JPEG quality `75%`**;
- **Return Only When Smaller**: the resampled JPEG is returned **only if its byte size is strictly smaller** than the original image; if the original is already compact (such as small JPG/WebP scans), the original is served verbatim so images never grow larger;
- **Short-Lived Memory Cache & Response Header**: resampled outputs are cached in memory for **`5 minutes`** and tagged with `X-FK115-Low-Bandwidth: 1`.

---

## 3. Slow-Load Temporary Prompt & `/raw` Lossless Originals

### 1. Slow-Load Temporary Low-Bandwidth Prompt (Remote Access Only)

Outside local embedded server mode (i.e., accessing a remote server from the web reader or official Android client), whenever a single page fetch meets **all** of the following criteria:
- Load duration **`> 3.5s`**;
- Original page size **`>= 1.5 MiB`**;
- Low-bandwidth mode is currently off, and the prompt has not been dismissed for the current volume;

Both the **built-in web reader** and the **official Android native reader** display a lightweight prompt allowing you to enable Low-Bandwidth Mode temporarily **for the current volume only** (without modifying other series or your global account preference).

### 2. `/raw` Lossless Original Endpoint

Even when Low-Bandwidth Mode is active (including under `force_on`), the server always keeps a dedicated lossless original endpoint available:

```http
GET /api/v1/books/{bookID}/pages/{pageNumber}/raw
```

All page actions in the official Android native reader — **Save to Gallery**, **Share Image**, **Copy to Clipboard**, and **Set as Volume Cover (Admin)** — **always fetch from `/raw`** to guarantee untouched original quality.

### 3. Range Disk-Write Grace Window

Underneath 115 / WebDAV remote archive streaming, Range block caching applies a **`1.5s` write grace window (`rangeWriteGrace`)** — even if slow local or mounted cache storage occasionally causes disk writes to time out, the active page reader still consumes the already-fetched block directly instead of stalling frontend streaming.

---

## 4. Mobile Metered Cellular Protection (Android & Embedded Server)

When a mobile device switches to a metered cellular network, the official Android client and embedded Go server apply two layers of data protection:

1. **Android APK Update Guard**: automatically skips non-manual background app update checks; tapping manual APK download displays a cellular data confirmation prompt and verifies `SHA256SUMS` before installing.
2. **Embedded Server Offline Pack Guard (`internal/netguard`)**: the Android native layer synchronizes metered network status into the embedded Go server in real time via `mobile.SetNetworkMetered`. While on cellular data:
   - **Scheduled Syncs Auto-Skipped**: periodic Bangumi offline database and external metadata source updates are skipped automatically (recorded as `skipped` / `skipped_metered`);
   - **Manual Downloads Require Explicit Confirmation**: manually triggering remote downloads for Bangumi or external metadata (`offline_sqlite`, `tag_dictionary`, `mapping_pack`) returns `409 Conflict` (error code `CELLULAR_CONFIRM_REQUIRED`); after the user confirms in the UI, resending with `"allowCellular": true` or `?allow_cellular=1` authorizes that single download;
   - **Per-Pack Re-Check for Multi-Pack Manifests**: when syncing a mapping pack with multiple sub-packs, network status is re-verified before every sub-pack download—switching back to cellular mid-sync immediately aborts remaining downloads;
   - **Local Imports Unaffected**: Web uploads (`POST /admin/api/metadata/sources/upload`) and local `localPath` mounts consume zero external network traffic and are never blocked by the guard.
