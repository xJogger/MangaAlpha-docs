---
title: "Frequently Asked Questions (FAQ)"
description: "Answers to the most common MangaAlpha deployment and daily-use questions: offline metadata archive cleanup, missing covers after scanning and Zero Implicit Unpacking, Windows C: drive migration, Cloudflare 100 MB upload limits, Docker image migration, and 115 / WebDAV rate-limiting or Range errors."
---

# Frequently Asked Questions (FAQ)

<PageMetaBar role="All Users / Admins" entry="Troubleshooting Reference" since="v3.7.0" />

This page collects the most frequent deployment, scraping, reverse-proxy, and cloud-storage questions from the community along with their standard solutions.

---

## 1. Do downloaded or uploaded offline metadata packages / Bangumi snapshots keep the original archive and use double disk space?

**No.** Every managed import channel either decompresses on the fly or deletes temporary archives immediately after activation, leaving only the active SQLite database (and lightweight Sidecar search index) on disk:

- **Background Bangumi offline snapshot sync (`.zip`)**: Once downloaded and converted into the local SQLite index, the temporary `.zip` file is automatically deleted.
- **Remote Metadata Market sync**: `.zst` and `.gz` sources decompress straight over the HTTP stream in pure Go so the compressed archive never touches disk; `.zip` sources delete their temporary archive immediately after extraction, validation, and atomic swap.
- **Web UI offline package upload**: Uploads stage inside `<DataDir>/extmeta/tmp` (never filling system `/tmp` or Windows `%TEMP%`) and are deleted immediately upon atomic publish. Even if power loss or a container restart interrupts an upload, MangaAlpha automatically sweeps leftover temporary files under `<DataDir>/extmeta/tmp` on next boot.
- **Only Local Read-Only Mount (`localPath`) is an exception**: This mode reads an existing SQLite file on your host or container in place and **never modifies or deletes your original file**.

See [Multi-Source Metadata Scraping Chain](/en/guide/metadata-scraping) and [Metadata Scraping Center](/en/manual/admin/metadata) for details.

---

## 2. Why are many manga missing covers right after scanning, and why doesn't browsing the bookshelf extract page 1 from archives automatically?

This is intentional behavior mandated by MangaAlpha's **Zero Implicit Unpacking** invariant, not a bug.

- **Design rationale**: On 115 Cloud Drive, WebDAV (CloudDrive2 / OpenList), or large NAS SMB libraries containing tens of thousands of volumes, silently opening every `.zip` / `.cbz` / `.rar` / `.pdf` during scans, offline scraping, or bookshelf scrolling to grab page 1 would trigger a flood of random reads, risking cloud rate limits, API bans, or spinning-disk I/O storms. Newly scanned libraries therefore display placeholders until a volume is actually opened (which caches the first-volume cover as a side effect) or matched to an external cover.
- **How to populate covers in bulk without opening books one by one?** Use the following two-stage on-demand workflow:
  1. **Use offline/online metadata covers first (zero archive reads)**: Run Bangumi and extended offline source scraping under **Admin → Metadata Scraping**, and enable external cover import (`import_covers_auto`) on extended sources. Matched series fetch metadata covers or lazily read `cover_blob` from offline SQLite without ever touching archive bytes on your cloud drive.
  2. **Enable scheduled first-volume cover extraction as a fallback**: For niche, self-packaged, or unmatched titles, enable **Auto-extract first-volume cover for unmatched series missing covers** in your scheduled pipeline under **Admin → Libraries** (or run the cover extraction task explicitly). MangaAlpha extracts page 1 through a rate-limited queue only for series without covers or external cover bindings, never overwriting bound tankobon covers.

See [Overview & Design Principles](/en/guide/overview) and [Libraries & Scheduled Pipelines](/en/manual/admin/libraries).

---

## 3. How do I move the Windows data directory off the C: drive to another drive?

Starting with `v3.7.0`, fresh Windows extractions already default to the portable `<exeDir>\data` folder beside `mangaalpha.exe` whenever that folder is writable. If you upgraded in place from an older release, MangaAlpha preserves your existing `%LOCALAPPDATA%\fake-komga-115\data\fake-komga-115.db` automatically so your library does not appear empty.

Moving your existing data off the C: drive takes three steps:

1. **Exit all running instances completely**: Right-click the MangaAlpha tray icon and click **Quit**, verifying no `mangaalpha.exe` process remains active.
2. **Copy the entire data directory**: Place `mangaalpha.exe` in your target drive folder (for example `D:\MangaAlpha\mangaalpha.exe`), then copy the entire `%LOCALAPPDATA%\fake-komga-115\data` folder (including any `-wal` and `-shm` files plus `thumbnails`, `cache`, `extmeta`, and all other subdirectories) into that folder and name it `data` (`D:\MangaAlpha\data\fake-komga-115.db`). Alternatively, pass `FK115_DATA_DIR=D:\MangaAlpha\data` explicitly.
3. **Verify before deleting the old copy**: Double-click `mangaalpha.exe`, open `/admin` **Overview**, confirm the active **Data Directory (`DataDir`)** points to the new drive, and check that all libraries, covers, and reading progress match before deleting `%LOCALAPPDATA%\fake-komga-115` on C:.

See [CLI Flags, Environment Variables & Directory Layout](/en/reference/cli-and-env) and [Upgrade & Data Directory Migration](/en/guide/upgrade-and-migration).

---

## 4. Will uploading > 100 MB offline metadata packages or EPUBs fail behind Cloudflare CDN / Tunnel?

- **`v3.8+` web UI automatically bypasses the 100 MB limit with chunked uploads**: Cloudflare Free plan proxying (orange cloud) and Cloudflare Tunnel enforce a hard `100 MB` cap on **single HTTP request bodies** (returning `413 Payload Too Large` at the edge). Since **`v3.8+`**, MangaAlpha's web **Offline Metadata Upload** and **Send to Kobo (`/kobo-send`)** automatically switch to **`20 MiB` chunked streaming uploads** for any file **`> 20 MiB`** (with per-chunk retry and server-side verified atomic assembly), allowing multi-GB offline SQLite databases and large EPUBs to upload reliably on Cloudflare's free tier.
- **Legacy clients or direct single-request scripts**: Calling single-request multipart upload endpoints directly from `v3.7.0` or custom scripts will still hit Cloudflare's `100 MB` cap. Upgrade to `v3.8+` for browser chunked uploads, use **Metadata Market Remote Sync** in the admin panel, or copy the file to the host and attach it read-only via `localPath`.
- **Two mandatory Cloudflare checks**:
  1. **Trusted proxies**: When your origin receives traffic from Cloudflare, set `FK115_TRUSTED_PROXIES=default,cloudflare` (covering loopback/private subnets plus official Cloudflare IPv4/IPv6 origin ranges, and honoring both `X-Forwarded-Proto` and `CF-Visitor`) so login rate limiting sees real visitor IPs and session cookies receive the `Secure` attribute.
  2. **Never enable `Cache Everything` ignoring origin headers**: Configure Cloudflare Cache Rules to respect origin `Cache-Control` headers so permission- and NSFW-scoped covers and pages are never cached publicly at the edge.

See [Public Reverse Proxy & HTTPS — Cloudflare Guide](/en/guide/reverse-proxy) for the full checklist.

---

## 5. Will switching from the legacy Docker image `blacktal/fake-komga-115` to `xjogger/mangaalpha` lose data?

**Not at all — it is a zero-cost, zero-data-loss drop-in switch.**

- **Synchronized dual-repository publishing**: New deployments should use the branded image **`xjogger/mangaalpha`**. Meanwhile, the legacy repository **`blacktal/fake-komga-115`** continues to receive **byte-for-byte identical** `linux/amd64` and `linux/arm64` multi-arch builds with the exact same entrypoint, `FK115_*` environment variables, UID `10001` runtime permissions, and default `/data` path.
- **Key rule for existing users**: When updating `docker run` or `docker-compose.yml` to `image: xjogger/mangaalpha:v4.10.0`, **keep your existing host bind mount or named data volume mounted at `/data` unchanged** (for example, keep `-v fake-komga-115-data:/data` instead of creating a new empty volume) and preserve your manga volume mount paths. After recreating the container, 100% of accounts, library IDs, reading progress, Bangumi bindings, and caches remain intact.

See [Installation & First Launch](/en/guide/installation) and [Upgrade & Data Directory Migration](/en/guide/upgrade-and-migration).

---

## 6. How do I troubleshoot `501 RANGE_NOT_SUPPORTED` or frequent rate-limiting on remote 115 / WebDAV libraries?

### Seeing `501 RANGE_NOT_SUPPORTED`

Online streaming reads and on-demand page indexing require the upstream storage server to support standard **HTTP `Range` (`206 Partial Content`)** byte-range requests. To protect your disk and bandwidth, whenever an upstream ignores `Range` and replies with a full-file `200 OK`, MangaAlpha aborts and returns `501 RANGE_NOT_SUPPORTED` rather than silently downloading a multi-GB archive:

- **WebDAV libraries (CloudDrive2 / OpenList / custom reverse proxy)**:
  1. Verify that your OpenList / Alist drive configuration has proxy relay enabled or forwards `Range` headers accurately;
  2. If a custom Nginx / CDN reverse proxy sits in front of WebDAV, verify it does not strip `Range` headers, rewrite responses for full-file caching, or block `206` responses.
- **115 Cloud Drive libraries**: Confirm that your token under **Admin → Storage Sources → 115 Open Platform Token** is healthy. If an isolated legacy file's direct link lacks range support, enable verbose diagnostics under **Admin → Overview** and export sanitized logs to inspect the exact upstream status code.

### Hitting `429` / `403` Rate Limits Frequently

1. **Lower request rate limits**:
   - **115 Cloud Drive**: In **Admin → Cache & Settings**, keep `api_rate_per_second` at the default **`1`** (req/s) and keep `downurl_ttl_seconds` at the default `1200` seconds to maximize link reuse;
   - **WebDAV**: In **Admin → Storage Sources**, edit your WebDAV account and set the rate limit to **`2 ~ 4` req/s** (the dual-channel token bucket smooths both `PROPFIND` scans and `FetchRange` page reads together).
2. **Ensure adequate Range & page cache space**: Confirm `range_cache_max_bytes` (default `10 GiB`) and `page_cache_max_bytes` (default `5 GiB`) are not set too low, which would force repeated remote fetches for the same archive chunks while turning pages.
3. **Check for competing external scanners**: Avoid running external mount tools, third-party sync apps, or media library scanners concurrently against the same 115 / cloud account.

See [Storage Sources & Union Libraries](/en/guide/storage-and-libraries) and [Cache & System Settings Dictionary](/en/manual/admin/settings).

---

## 7. How should I report bugs, E-Ink device compatibility issues, or scraping problems?

Starting with `v4.2.0`, use the **[Official Feedback Center](/en/feedback)** as the preferred channel:

1. Open [malpha.cc/en/feedback](/en/feedback), sign in with minimal-scope GitHub OAuth (used solely to verify identity and account age — zero repository permissions requested), and claim your personal feedback code;
2. Sign in to your MangaAlpha admin panel, go to **Cache & Settings → Official Feedback Center**, and paste the code to link your instance;
3. Describe the issue, optionally attach up to 3 screenshots (EXIF/GPS metadata is stripped automatically before upload) alongside the auto-packaged sanitized diagnostic log, and submit — logs and screenshots remain in private storage visible only to you when signed in and the maintainer;
4. Public feature ideas are welcome via [GitHub Feature Request](https://github.com/xJogger/MangaAlpha/issues/new?template=feature_request.yml); suspected security vulnerabilities should be reported privately through GitHub Security Advisories.
