---
title: AI Agent API Reference (/api/agent/v1)
description: Complete reference for MangaAlpha's AI Agent governance API — one-click device authorization flow, manifest and guide endpoints, redacted external source discovery, multi-source fallback scraping, batch bindings, cellular 409, and redacted GitHub issue feedback contract.
---

# AI Agent API Reference (`/api/agent/v1`)

<PageMetaBar role="Primary Admin & AI Agents" entry="/api/agent/v1" since="v3.0.0" />

MangaAlpha ships a dedicated library governance API at `/api/agent/v1/*` engineered for AI Agents (Claude Code, Codex, Cursor, Antigravity, MCP Servers, and automation scripts). Every management endpoint requires Primary Admin privileges (regular users and non-admin keys receive `403`).

Compared to the frontend-oriented Komga pagination API, `/api/agent/v1` offers:

1. **Self-Describing Capability Discovery**: `GET /api/agent/v1/manifest` returns the active version, supported storage providers, scrape modes, batch actions, and complete endpoint catalog in a single call.
2. **Compact, High-Signal JSON**: `GET /api/agent/v1/series` omits UI layout boilerplate and surfaces folder names, relative paths, Bangumi match status, confidence scores, authors, and NSFW flags directly.
3. **Administrator Visibility**: Even if the web UI hides NSFW entries (`show_nsfw = false`), Agent queries default to `nsfw=all` so administrators can audit and fix NSFW items, and accept `include_hidden=true` to inspect hidden libraries.
4. **200-Operation Batch Processing**: `POST /api/agent/v1/series/batch` accepts up to `200` homogeneous or heterogeneous actions per request.
5. **Read-Only Redacted Source Discovery & Multi-Source Scraping**: Exposes read-only discovery of external metadata sources and per-library priority chains, allowlist-redacted candidate searches, bindings/clears enforcing `matchOrigin: "agent"`, and multi-source scrape dispatch — without allowing Agents to add/delete sources or reorder library chains.

## 1. Authentication Setup

### Option A: One-Click AI Agent Authorization Flow (Recommended)

No manual password entry or manual API key copy-pasting required:

1. In **Admin → Metadata Scraping**, locate the **Use an AI Agent to Match Unmatched Series** card, click **Copy Prompt for AI Agent**, and paste it to your Agent.
2. The Agent reads the unauthenticated public guide at `GET /api/agent/v1/guide` (or `GET /api/agent/v1/playbooks/bangumi-match`, containing no private library data).
3. The Agent calls `POST /api/agent/v1/auth/requests`, receiving a 10-minute browser approval link (`/agent-auth/<requestId>`) and a 6-character verification code (e.g., `K7M-92Q`).
4. Open the link in your browser, confirm the code matches, and click **Approve**:
   - Polling-capable Agents call `GET /api/agent/v1/auth/requests/<requestId>` with `X-Poll-Token` to **claim the key once** (plaintext is immediately wiped from memory after pickup);
   - Chat-only Agents can receive the key copied from the approval confirmation screen.
5. Issued keys appear in the Admin account and API Key list and can be revoked anytime.

### Option B: Manual API Key & Request Headers

Create an API Key at `/admin?tab=security` (supports `?presetKey=<label>` prefill) and send either header on all requests (HTTP Basic Auth is also accepted):

```http
Authorization: Bearer fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

or:

```http
X-API-Key: fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

## 2. Manifest, Guide & Global Overview

| Endpoint | Auth | Description |
| --- | --- | --- |
| `GET /api/agent/v1/guide` | Public (No Auth) | Returns the built-in Markdown guide; pass `?format=json` (or JSON `Accept` header) for `guideMarkdown` plus the canonical `feedback` contract object |
| `GET /api/agent/v1/playbooks/bangumi-match` | Public (No Auth) | Returns the Bangumi matching playbook and canonical `feedback` contract object (supports `?format=json`) |
| `GET /api/agent/v1/manifest` | Admin API Key | Returns API version, auth schemes, `feedback` contract, `providers`, `scrapeModes`, `metadataSourceKinds`, `batchActions`, `jobTypes`, and endpoint directory |
| `GET /api/agent/v1/overview` | Admin API Key | Returns active/hidden library counts, series/book counts, NSFW totals, `showNsfw` state, Bangumi stats, plus `extmeta` ready sources, custom chains, libraries needing reconfiguration, active jobs, and online-enrichment summary |

```bash
curl -fsS -H "Authorization: Bearer $FK115_API_KEY" \
  http://127.0.0.1:25600/api/agent/v1/overview
```

## 3. Library Management & Scanning

- `GET /api/agent/v1/libraries?include_hidden=true`: List all libraries (includes hidden libraries by default, marked with `hidden: true`).
- `POST /api/agent/v1/libraries`: Create a library:
  - 115 Cloud Drive: `{"name": "Japanese Manga", "providerType": "115", "rootCid": "123456", "oneShot": false}`
  - Local / SMB: `{"name": "NAS Manga", "providerType": "local", "rootPath": "/share/manga", "oneShot": false}`
  - WebDAV: `{"name": "CloudDrive2 Library", "providerType": "webdav", "webdavAccountId": "<id>", "rootPath": "/comics"}`
- `PATCH /api/agent/v1/libraries/{libraryID}`: Update library name, one-shot mode, or hidden flag (`{"hidden": true}` is equivalent to `enabled: false`, preserving all indexed data while immediately canceling queued/running jobs for that library).
- `POST /api/agent/v1/libraries/{libraryID}/scan`: Trigger a scan for the target library (rejected on hidden libraries).
- `POST /api/agent/v1/scans`: Pass `{"libraryId": ""}` to scan all non-hidden libraries.
- `POST /api/agent/v1/ingest/notify` (`v4.2.0+`): External incremental file/directory arrival or deletion webhook; auto-matches the enabled physical library by longest root-path prefix (supporting Local/SMB, WebDAV, and 115 paths/CIDs, with `delaySec`, `recursive`, `expectFiles`, and `triggerScrape`), refreshing only affected paths and triggering async union primary-key delta sync + offline micro-scraping without full rescans.
- `POST /api/agent/v1/libraries/{libraryID}/ingest` (`v4.2.0+`): Submit a targeted path refresh/delete to a specific physical library (hidden libraries return `409 LIBRARY_HIDDEN`, union libraries return `400 UNION_NOT_DIRECTLY_INGESTIBLE`, full queue returns `429 QUEUE_FULL`).
- `GET /api/agent/v1/ingest/{ingestID}` (`v4.2.0+`): Check external incremental ingest job state (`queued`, `running`, `retrying`, `waiting_scan`, `success`, `partial`, `failed`, `canceled`) and add/delete counters.
- `DELETE /api/agent/v1/libraries/{libraryID}`: Removes only the library's index records — never deletes files on local disk or cloud storage.

## 4. Series Search, Candidates & Multi-Source / Book Bindings

### Paginated Series Search & Details

- `GET /api/agent/v1/series` query parameters:
  - `page` (`0`-based), `size` (default `50`, max `200`)
  - `search` / `q`: Match title, raw folder name, aliases, or authors
  - `library_id`: Filter by library ID (repeatable or comma-separated)
  - `scrape_status`: `none` | `matched` | `unmatched`
  - `nsfw`: `all` (default) | `only` | `exclude`
  - `include_hidden`: `true` | `false` (default `false`)
  - `publisher`, `genre`, `tag`, `author`, `status`, `sort`
- `GET /api/agent/v1/series/{seriesID}`: Returns full `metadata` (including `*Lock` flags, `isNsfw`, `nsfwLock`, `extSourceId`, `extEntryId`, `matchOrigin`, and sparse `metadataBindings`; upstream external cover URLs and local cache paths are never serialized), reading progress, and book file list.

### Candidate Search & Series Binding (Strict Redacted DTOs)

- `GET /api/agent/v1/series/{seriesID}/bangumi/candidates?q=<keyword-or-id>`: Search Bangumi candidates along with parsed folder-name cleanup tokens (`parsed`).
- `GET /api/agent/v1/series/{seriesID}/metadata/candidates?sourceId=<sourceId>&q=<keyword>`: Search candidates from a specific source (default `bangumi`, or any enabled ready `offline_sqlite` source). Responses use an **allowlist-redacted DTO** (stripping gallery tokens, upstream cover/raw URLs, Komga local paths, and `rawFields`, keeping only clean public links and a `hasCover` boolean). Returns `404` for hidden-library series.
- `GET /api/agent/v1/series/{seriesID}/metadata/bindings`: Inspect `bgmSubjectId`, `extSourceId`, `extEntryId`, `matchOrigin`, and `bindings` details (includes hidden libraries by default with `libraryHidden: true`; pass `?include_hidden=false` to get `404`).
- `PUT /api/agent/v1/series/{seriesID}/metadata/binding`: Bind an external source entry `{"sourceId": "<sourceId>", "entryId": "<entryId>"}`; the server enforces `matchOrigin: "agent"` and runs automatic book-level metadata alignment. Returns `404` for hidden-library series.
- `DELETE /api/agent/v1/series/{seriesID}/metadata/binding`: Clears the series external binding and auto-aligned book bindings while **strictly preserving manual/Agent book bindings and existing Bangumi bindings**. Returns `404` for hidden-library series.

### Per-Book Bangumi Binding (`v3.5.0+`)

- `GET /api/agent/v1/books/{bookID}/bangumi/candidates`: Returns `seriesBound`, `seriesSubjectId`, `currentSubjectId`, and `candidates` grouped into `tankobon`, `related` (related books plus one level of child tankobon), and `parent` (parent series subject), each carrying `subjectId`, `relationType`, `relationLabel`, `selected`, `isNsfw`, and `nsfwKnown`. Pass `?live=1` to refresh candidates and official ratings live from Bangumi (`liveUnavailable: true` when only offline results are available).
- `PUT /api/agent/v1/books/{bookID}/bangumi/binding`: Bind `{"subjectId": 12345}` (optional `?live=1` live verification), returning `bookId`, `subjectId`, `isNsfw`, and `matchOrigin: "agent"`. Error codes include `409 BANGUMI_SERIES_UNBOUND` (parent series unbound), `409 BANGUMI_NSFW_CONFLICT` (parent series locked non-NSFW), `400 UNRELATED_BANGUMI_SUBJECT` (unrelated subject), and `502 BANGUMI_SUBJECT_UNVERIFIED` (unable to verify relation or official rating).
- `DELETE /api/agent/v1/books/{bookID}/bangumi/binding`: Clears the volume's Bangumi binding and cover candidates (preserving other sources, custom covers, field locks, and reading progress), recording `subjectId: 0` and `matchOrigin: "manual_unmatched"` so future auto-backfill skips this volume.

## 5. Batch Series Metadata Operations (`POST /api/agent/v1/series/batch`)

Submit up to **`200`** operations per call using either the heterogeneous `operations` array or homogeneous `seriesIds` format:

```bash
curl -fsS -X POST \
  -H "Authorization: Bearer $FK115_API_KEY" \
  -H "Content-Type: application/json" \
  http://127.0.0.1:25600/api/agent/v1/series/batch \
  -d '{
    "operations": [
      { "seriesId": "s_abc123", "action": "bind_bangumi", "subjectId": 539 },
      {
        "seriesId": "s_def456",
        "action": "patch_metadata",
        "patch": { "title": "ARIA (Masterpiece Edition)", "titleLock": true, "isNsfw": false, "nsfwLock": true }
      },
      { "seriesId": "s_ghi789", "action": "bind_extmeta", "sourceId": "msrc_openmeta", "entryId": "101" },
      { "seriesId": "s_jkl012", "action": "auto_scrape" }
    ]
  }'
```

Supported actions: `bind_bangumi`, `bind_extmeta`, `clear_extmeta`, `auto_scrape`, `patch_metadata` (partial updates to title, sort title, status, reading direction, publisher, summary, genres, tags, cover source `auto`/`bangumi`/`book`, `isNsfw`, and `*Lock` flags), and `clear_bangumi`.

> **Protection Boundary for Manual & Agent Bindings**: Manual Admin bindings write `match_origin = "manual"`, and Agent bindings write `match_origin = "agent"`. All batch auto-scrapes (including `mode: "force"`) automatically skip both classes and respect `*Lock` field locks.

## 6. Read-Only Source Discovery & Multi-Source Fallback Scraping

- `GET /api/agent/v1/metadata/sources?kind=...`: Lists configured sources (`offline_sqlite` / `bangumi_archive` / `tag_dictionary` / `mapping_pack`) and `builtinBangumi` status as an allowlist-redacted DTO (**never exposes `localPath`, `sidecarPath`, `dbPath`, upstream credentialed URLs, or raw error text**).
- `GET /api/agent/v1/libraries/{libraryID}/metadata-sources`: Inspects a library's fallback chain `sources`, `hasReadySource`, and `chainState` (hidden libraries default to `200` with `hidden: true`; pass `?include_hidden=false` for `404`).
- `POST /api/agent/v1/metadata/scrape`: Launches a multi-source fallback batch scrape (`202 Accepted`), defaulting to `mode: "incremental"` and `allowOnline: false`. Omitting library IDs automatically skips hidden and union child libraries; explicitly passing a hidden or union child library returns `503 METADATA_UNAVAILABLE` (`404` if nonexistent), concurrent runs return `409 METADATA_BUSY`, and missing ready offline sources return `400 NO_READY_METADATA_SOURCES`.
- `GET /api/agent/v1/metadata/scrape-runs?limit=20` and `GET /api/agent/v1/metadata/scrape-runs/{runID}`: Inspect run history and live `onlineEnrich` state.

## 7. Bangumi Offline DB, Cellular `409`, Job Cancellation & Settings

- `POST /api/agent/v1/bangumi/scrape`: Trigger a Bangumi scrape (`mode`: `incremental` | `retry_unmatched` | `force`).
- `POST /api/agent/v1/bangumi/archive/update`: Update the configured Bangumi offline source (accepts `{"force": true}`). **When running over a metered cellular network without confirmation, returns `409 Conflict` (`{"code": "CELLULAR_CONFIRM_REQUIRED", ...}`)**; after user approval, retry once with `"allowCellular": true` or `?allow_cellular=1`.
- `GET` / `PUT /api/agent/v1/bangumi/archive/source` and `schedule`: Switch between `zh_cn`, `official`, and `custom` sources and `weekly` / `monthly` sync schedules.
- `GET` / `PUT` / `DELETE /api/agent/v1/diagnostics` plus `export` and `config`: Manage and export redacted diagnostic events.
- `GET /api/agent/v1/update`, `POST /api/agent/v1/update/check`, `PUT /api/agent/v1/update/config`: Version and update-check management.
- `GET /api/agent/v1/jobs?limit=20` and `POST /api/agent/v1/jobs/{jobType}/{runID}/cancel`: List unified jobs and cancel running ones (`jobType` supports `scan`, `bangumi`, `metadata`, `cover`; returns `204 No Content`).
- `GET` / `PATCH /api/agent/v1/settings`: Read or update global system settings (e.g., `{"showNsfw": false}`).

## 8. Recommended Governance Workflow

1. Call `GET /api/agent/v1/overview`, `metadata/sources`, and `libraries/{libraryID}/metadata-sources` to inspect ready sources and per-library chains.
2. Run `POST /api/agent/v1/metadata/scrape` (`{"mode": "retry_unmatched", "allowOnline": false}`) for new or unmatched titles and poll `scrape-runs/{runID}` or `jobs`.
3. Fetch remaining unmatched series: `GET /api/agent/v1/series?scrape_status=unmatched&size=50&page=0` (append `&nsfw=exclude` if excluding NSFW).
4. Verify target IDs via `bangumi/candidates` or `metadata/candidates`, then apply fixes with `PUT .../metadata/binding` or `POST /api/agent/v1/series/batch`.

## 9. AI Agent Feedback Contract & Redaction Prohibitions (`v4.2.0` Feedback Center First)

`GET /api/agent/v1/manifest`, `GET /api/agent/v1/guide?format=json`, and `GET /api/agent/v1/playbooks/bangumi-match?format=json` all return the canonical `feedback` contract object:

```json
{
  "feedbackCenterUrl": "https://malpha.cc/feedback",
  "inAppFeedbackPath": "/admin?tab=settings#diagnostics",
  "newIssueUrl": "https://github.com/xJogger/MangaAlpha/issues/new",
  "bugUrl": "https://github.com/xJogger/MangaAlpha/issues/new?template=bug_report.yml",
  "featureUrl": "https://github.com/xJogger/MangaAlpha/issues/new?template=feature_request.yml",
  "securityUrl": "https://github.com/xJogger/MangaAlpha/security/advisories/new",
  "draftOnly": true,
  "diagnosticsEndpoint": "/api/agent/v1/diagnostics"
}
```

### Handling Rules & Mandatory Redaction Prohibitions

1. **Route Bugs to the Official Feedback Center First (`feedbackCenterUrl` / `inAppFeedbackPath`)**: Upon `5xx` errors, data inconsistencies, or contract anomalies, **stop risky retries immediately**, verify state via read-only calls, and produce a redacted bug draft directing the user to obtain a feedback code at the [Official Feedback Center](/en/feedback) and submit with redacted logs/screenshots from **Admin → Settings → Official Feedback Center**; fall back to GitHub `bugUrl` only if the site is unreachable.
2. **Route Capability Gaps to the Feature Template (`featureUrl`)**: If `manifest` lacks a needed endpoint or parameter, inform the user honestly — **never probe undocumented internal endpoints or falsely claim completion** — and prepare a redacted feature-request draft.
3. **Route Security Risks Privately (`securityUrl`)**: For auth bypasses or privacy leaks, direct the user to the private security advisory channel (see [Security Model](/en/reference/security)) and never disclose in public issues.
4. **Draft-Only — Never Submit on Behalf of the User or Request Feedback Codes (`draftOnly: true`)**: Present the template URL and a copy-ready redacted Markdown code block so the user can review and submit manually. **Agents must never submit feedback directly, and must never ask for or read the user's `MAFB-` feedback code.**
5. **Redaction Hard Lines (Never Include in Any Draft)**:
   - `status.dir` or any local absolute file path;
   - Real domain names, private LAN IPs, or port mappings;
   - Tokens, API keys, session cookies, passwords, user `MAFB-` feedback codes, or real `downurl` links;
   - 115 account info, private manga titles, or private folder names;
   - Unredacted raw stack traces.
   - **Diagnostic Context Allowlist**: When attaching diagnostic context, **extract strictly only the four fields `component`, `stage`, `status`, and `code` from `GET /api/agent/v1/diagnostics`** and re-verify redaction before output.

## Related Pages

- [Metadata Repository & Schema Spec](/en/reference/metadata-spec)
- [Security Model, SSRF & Migration Safety](/en/reference/security)
- [Metadata Scraping Center](/en/manual/admin/metadata)
- [Background Jobs & Conversion Queue](/en/manual/admin/jobs)
