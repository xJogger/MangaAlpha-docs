---
title: Security Model, SSRF & Migration Safety
description: MangaAlpha security architecture and permission boundaries — 1+N role isolation, credential storage, NSFW defenses, transparent-proxy Fake-IP and SSRF protection, path migration safety, redaction rules, and private vulnerability reporting.
---

# Security Model, SSRF & Migration Safety

<PageMetaBar role="Administrators & Security Auditors" entry="Security Model" since="v2.0.0" />

MangaAlpha is designed primarily for LAN, home, and personal self-hosting. If you expose it to the public internet, always place it behind an HTTPS reverse proxy or a private mesh VPN such as Tailscale or WireGuard (see [Reverse Proxy & HTTPS](/en/guide/reverse-proxy)). This page documents authentication boundaries, network security checks, migration path hardening, and sensitive-data protection rules.

## 1. Initial Setup Lock & 1 + N Role Separation

- **Mandatory First-Run Password Setup**: On a fresh install or first startup after upgrading from `v1.x`, while no Primary Admin exists (`HasAdmin = false`), all UI routes redirect to `/setup` and API endpoints return `401 SETUP_REQUIRED` (only `GET /health`, `/setup`, public static assets, and `POST /api/v1/claim` remain accessible). Once completed, `/setup` and `/api/v1/claim` are **permanently locked**. For unattended public deployments, set `FK115_ADMIN_USERNAME` and `FK115_ADMIN_PASSWORD` before first launch to pre-initialize and lock setup immediately with zero race window.
- **1 Primary Admin + N Regular Users**: Public self-registration and self-renaming by regular users are disabled. All admin endpoints, storage/metadata write actions, job/diagnostic APIs, plaintext archive password vault views, Kobo conversion queue endpoints (`/admin/api/kobo/queue`), system settings, and `/api/agent/v1/*` are strictly gated by `requireAdmin` (returning `403` for non-admins).
- **Strict Per-User Isolation (`UserScope`)**: Every user has an explicit library whitelist (empty whitelists fail closed with empty results). Reading progress, 90-day progress reset tombstones, reading history timelines, collections, readlists, E-Ink device registrations, Kobo devices and upload quotas, reader preferences, API keys, and Bangumi tracking states are all isolated per user.
- **Cross-Account Write Guard, Triple-Locked Beacon & Same-Origin Architecture**: SPA and web reader write requests attach `X-FK115-User-Id` to block accidental cross-account writes after switching accounts in the same browser. The `v4.4.0` page-unload progress endpoint `POST /api/v1/books/{bookID}/read-progress/beacon?u=<uid>` enforces **three security & consistency locks** (same-origin CSRF check, mandatory `?u` match against the active session returning `409` on mismatch, plus a `16 KiB` payload cap and `book_progress_write_order` monotonic sequence guard against delayed out-of-order writes). The web bookshelf and reader are served same-origin on a single port; the legacy `v1.x` external CORS whitelist has been removed.

## 2. Password, Credential Hashing & Transport Protection

| Protected Asset | Storage & Transport Controls |
| --- | --- |
| User Passwords | Hashed with `argon2id`, guarded by a concurrency semaphore to prevent OOM DoS; invalid usernames execute constant-work dummy verification to block username enumeration |
| Browser Session Cookies | `fk115_session` and compatibility cookie `KOMGA-SESSION` set `HttpOnly`, `SameSite=Lax`, and auto-enable `Secure` behind trusted HTTPS proxies with sliding renewal; SQLite stores only `SHA-256(token)` |
| API Keys | `Authorization: Bearer <key>` and `X-API-Key: <key>` store only `SHA-256(key)` in SQLite; independently revocable, and password resets automatically revoke other active sessions and legacy API keys |
| Kobo Device Tokens | `/kobo/{token}/...` stores only the `SHA-256` hash in `kobo_devices.token_hash`; disabling an account rejects tokens immediately; all responses set `Cache-Control: private, no-store` and `Referrer-Policy: no-referrer`; logs auto-redact to `/kobo/{token}` |
| HTTP Basic Auth | Short-lived in-memory digest cache prevents repeated `argon2id` hashing on concurrent image streams; protected alongside login by per-IP + per-account rate limiting and progressive backoff |
| Trusted Proxies & Same-Origin CSRF | `FK115_TRUSTED_PROXIES` whitelist prevents forged `X-Forwarded-For` / `X-Forwarded-Proto` from public clients; state-changing Cookie and Basic Auth requests enforce same-origin `Origin` / `Sec-Fetch-Site` checks |
| Global Security Headers | Every response sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, and `Referrer-Policy: same-origin` (HSTS is intentionally left to the reverse proxy so LAN HTTP continues working); unauthenticated and public read-only endpoints never leak server version numbers or codenames |

## 3. Multi-Layer NSFW Content Isolation

1. **Strict Classification Sources**: Bangumi classifies via its official `nsfw == true` flag; `gallery_v1` treats an entry as non-NSFW **strictly only when `category` equals `"Non-H"` (case-insensitive)** and marks everything else NSFW by default; `mangaalpha_meta_v2` `age_rating >= 18` and `ComicInfo.xml` adult ratings also mark NSFW; unmatched folders fall back to `InferPathNSFW` keyword heuristics with manual `nsfwLock` support; union series inherit NSFW conservatively if any physical source is NSFW.
2. **Dual-Switch Authorization**: Regular users can access NSFW entries only when **both** the administrator enables `allow_nsfw = 1` **and** the user opts in via `show_nsfw = 1` (`EffectiveShowNSFW()`).
3. **5-Layer Bangumi NSFW Authorization Leak Barriers**:
   - Bearer credentials are permitted solely toward `https://api.bgm.tv`;
   - HTTP redirects strip `Authorization` and other sensitive headers automatically;
   - Every cover or subject fetch validates the caller's `UserScope` and NSFW permission beforehand;
   - OAuth token refreshes and Primary Admin credential borrowing stay strictly isolated;
   - All related responses enforce `Cache-Control: private, no-store`.
4. **Two-Tier Protected Cover Caching**: Real cover requests with NSFW display enabled or without a verified `?u=<userId>&v=<coverVer>` scope return `private, no-cache` + `ETag`; fallback placeholders, mismatched `u` requests, and unscoped content pages always return `private, no-store`.

## 4. Transparent Proxy Fake-IP Compatibility & SSRF Boundaries

External metadata repository fetches, offline package downloads, low-rate online enrichment, and external cover proxying all run through a unified SSRF-hardened HTTP client:

- **Scheme Restriction**: Allows only `http://` and `https://`; blocks `file://`, `smb://`, `ftp://`, and all non-HTTP schemes.
- **Literal IP & Internal Hostname Blocklist**: In both direct and proxy modes, blocks `localhost`, single-label hostnames, internal suffixes (`*.local`, `*.internal`, `*.lan`, `*.home.arpa`), and any literal IP URL targeting loopback (`127.0.0.0/8`, `::1`), RFC1918 private networks, ULA (`fc00::/7`), link-local (`169.254.0.0/16`, `fe80::/10`), CGNAT (`100.64.0.0/10`), unspecified (`0.0.0.0` / `::`), multicast, or `198.18.0.0/15`.
- **Direct-Mode DNS Rebinding Defense & Standard Fake-IP Support (`v3.2.1`)**: When resolving legitimate public domain names locally, sinkhole placeholder addresses (`0.0.0.0` / `::`) are skipped and never dialed (rejecting if all results are placeholders). Public unicast IPs and standard router transparent-proxy Fake-IP ranges (IPv4 **`198.18.0.0/15`**, IPv6 **`fc00::/18`** — preferring non-Fake-IPv6 when dual-stack results coexist; optionally blocked via `FK115_SSRF_STRICT_FAKE_IP=true`) are allowed. If resolution returns any real loopback, RFC1918 private IP, LAN ULA (`fd00::/8`), link-local, CGNAT, or invalid-scope IPv6 address, the entire attempt is aborted to defeat DNS Rebinding attacks.
- **Explicit Proxies & Redirect Convergence**: Supports explicit `http`, `https`, `socks5`, and `socks5h` proxies (for non-standard Fake-IP setups or private mirrors, while still blocking literal private IPs and internal hostnames). Redirects cap at `5` hops with per-hop safety re-verification, automatically stripping `Authorization`, `Proxy-Authorization`, and `Cookie` on cross-origin jumps or HTTPS-to-HTTP downgrades.

## 5. Path Security & Cross-Disk Migration Hardening

- **Symlink-Escape & Path-Traversal Prevention**: Local `localPath` external SQLite mounts require validated absolute paths and block symlink escapes and `..` traversal. External cover cache paths undergo hash sanitization and relative containment checks locked inside `<DataDir>/thumbnails/extmeta/`. Offline archive extraction enforces `8 GiB` / `10 GiB` decompression size caps and skips `__MACOSX/` entries in ZIP files.
- **Relative `DataDir` Resolution & SQLite `file:` URI Escaping (`v3.7.0`)**: `cache_entries`, `kobo_uploads` (new rows store POSIX relative paths while remaining compatible with legacy absolute paths), and external metadata sidecar cover previews all resolve relative to the current `DataDir`. All SQLite `file:` URIs escape `#`, `%`, and `?` so paths with special characters never fail to open. Large web offline uploads stage inside `<DataDir>/extmeta/tmp/` with automatic cleanup on completion and startup.

## 6. Local Credential Boundaries & Privacy Redaction Principles

- **Local Credential Storage**: 115 Access/Refresh tokens, short-lived `downurl` links, WebDAV passwords, Bangumi OAuth/PAT credentials, and archive unlock passwords stay in local SQLite (`0600` permissions). Routine Admin `GET` APIs (such as `/admin/api/settings`) and diagnostic exports never return raw secrets; plaintext archive passwords are viewable and clearable only by the Primary Admin; server logs never record tokens, passwords, cookies, API keys, or full `downurl` links.
- **Files Never to Commit or Share**: `data/` (SQLite DBs, Bangumi/external indexes, sidecars, `kobo-cache/`, `kobo-uploads/`, caches, covers, logs), `user_info*`, `.env*`, tokens/keys/Kobo sync URLs, debug outputs containing private manga folder names, and Android signing keystores or passwords.
- **End-to-End Redacted Output**: Cross-platform diagnostic logs (`<DataDir>/diagnostics/`, including `v4.4.0` hardening for double-slash `/kobo/` token paths and public IPv6 masking), read-only AI Agent source/candidate DTOs, community mapping exports (stripping control chars, URL schemes, local drive/UNC/Unix paths, IPv4/IPv6 literals, JWTs, and credential keywords while excluding NSFW and hidden libraries by default), and AI Agent issue drafts all pass mandatory redaction.

## 7. Private Security Vulnerability Reporting

Please **never** post active tokens, real `downurl` links, passwords, local file paths, or personal data in public GitHub issues.

- For regular bugs or feature requests, construct a minimal redacted reproduction with all sensitive data removed before opening a public issue.
- **For authentication bypasses, privilege escalation, information disclosure, or privacy risks**: report privately via GitHub's **Private Security Advisory** channel at `https://github.com/xJogger/MangaAlpha/security/advisories/new` instead of opening a public issue. AI Agents drafting feedback on your behalf must strictly follow this same rule.

## Related Pages

- [Reverse Proxy & HTTPS](/en/guide/reverse-proxy)
- [User Management & Permissions](/en/manual/admin/users)
- [Metadata Repository & Schema Spec](/en/reference/metadata-spec)
- [AI Agent API & Feedback Contract](/en/reference/agent-api)
- [CLI Flags, Environment Variables & Directory Layout](/en/reference/cli-and-env)
