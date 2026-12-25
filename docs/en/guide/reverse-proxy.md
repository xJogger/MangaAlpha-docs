---
title: "Public Reverse Proxy & HTTPS"
description: "Safely publish MangaAlpha behind Caddy, Nginx, Nginx Proxy Manager, Cloudflare Tunnel, or Cloudflare CDN (orange cloud), configuring trusted proxy presets, automatic chunked uploads, SSE streams, cache isolation, and Kobo token redaction."
---

# Public Reverse Proxy & HTTPS

<PageMetaBar role="Admins / Ops" entry="FK115_HOST=127.0.0.1" since="v3.7.0" />

MangaAlpha ships with strong administrator authentication, dual-layer login rate limiting, Argon2id concurrency limiting, and same-origin CSRF protection, but the server itself speaks plain HTTP. **Whenever you expose MangaAlpha to the public internet, you must terminate TLS behind an HTTPS reverse proxy (or use a private mesh VPN such as Tailscale, ZeroTier, or WireGuard).** Never expose plaintext HTTP port `25600` directly to the internet.

## 1. Pre-Deployment Security Checklist

| Check | Recommended Configuration | Rationale |
| --- | --- | --- |
| **Bind backend to loopback** | `--host 127.0.0.1` or Docker `127.0.0.1:25600:25600` | Prevents external traffic from bypassing the reverse proxy to hit plaintext HTTP; omit `ports` entirely if the proxy shares the same Docker network |
| **Eliminate claim race window** | Set `FK115_ADMIN_USERNAME` / `FK115_ADMIN_PASSWORD` before first boot | Completes initialization immediately on boot and permanently locks `/setup` and `/api/v1/claim` |
| **Configure trusted proxies** | `FK115_TRUSTED_PROXIES` (tighten to `127.0.0.1/32,::1/128` for same-host proxy; use `default,cloudflare` behind Cloudflare) | Trusts loopback and common private subnets by default (`default` preset); supports the `cloudflare` preset for official Cloudflare IPv4/IPv6 origin ranges, or `none` to disable. Under trusted proxies, honors `X-Forwarded-Proto`, `CF-Visitor`, and `X-Forwarded-For` |
| **Preserve forwarding headers** | `Host` (`$http_host` in Nginx), `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto` | Preserves the public port for same-origin CSRF checks, resolves real client IPs for rate limiting, and generates HTTPS `Secure` cookies, userscripts, and Kobo links properly |
| **Configure SSE event stream** | Disable proxy buffering on `/api/v1/sse/` and set a `3600s` timeout | Prevents frequent disconnects in Mihon/Koharia or multi-tab sessions (the server already sends `X-Accel-Buffering: no` and 25s heartbeats) |
| **Large uploads & auto-chunking** | Web uploads `> 20 MiB` automatically use `20 MiB` chunked uploads; still raise Nginx `client_max_body_size` for single-request direct uploads | Web offline metadata uploads and `/kobo-send` automatically stream in `20 MiB` chunks with per-chunk retry, bypassing Cloudflare's `100 MB` per-request limit; single-request direct endpoints remain supported (`/kobo-send` defaults to `200 MiB`, offline metadata up to `10 GiB + 2 MiB`) |
| **Never override cache headers** | Disable generic asset caching in CDNs/proxies (e.g., NPM **Cache Assets**) | MangaAlpha sets `immutable` on hashed frontend assets and `private` on permission-protected covers and pages; overriding headers causes cross-account image leaks or stale NSFW visibility |
| **Kobo timeouts & log redaction** | Set `300s` read/send timeout on `/kobo/` and redact or disable `/kobo/` access logs | First-time on-demand KePub conversion of large volumes can take time (or use **Pre-convert** beforehand); the `<token>` in the URL path acts as a credential and must not be logged in plaintext |

::: tip Lighter Alternative Without Public Port Exposure
If only you or your family read remotely and you prefer not to expose a public domain to internet scanners, consider **Tailscale**, **ZeroTier**, or **WireGuard** to reach your home server directly without opening public ports or maintaining certificates.
:::

---

## 2. Caddy (Simplest Automatic HTTPS, Recommended)

Caddy automatically obtains and renews Let's Encrypt certificates, enables HTTP/2 by default, forwards `X-Forwarded-*` headers automatically, and handles SSE streams cleanly:

```caddyfile
manga.example.com {
    reverse_proxy 127.0.0.1:25600 {
        # Disable buffering and flush immediately for SSE streams
        flush_interval -1
    }

    # Uncomment to enable HSTS once HTTPS is verified for long-term use
    # header Strict-Transport-Security "max-age=31536000; includeSubDomains"
}
```

- If Caddy and MangaAlpha share a Docker Compose network, replace `127.0.0.1:25600` with the container name `mangaalpha:25600` (or `fake-komga-115:25600` if keeping a legacy container name).
- Caddy does not truncate large request bodies by default. Web uploads `> 20 MiB` automatically use `20 MiB` chunked uploads; if you configure `request_body max_size` and want to keep single-request direct uploads working, ensure `/kobo-send` allows at least `210MB` (and at least `10739515392` bytes for single-request offline SQLite uploads).
- To keep `/kobo/<token>` sync tokens out of access logs, configure `log_skip` or path redaction for `/kobo/*`.

---

## 3. Nginx (Classic Production Configuration)

::: warning Nginx `proxy_set_header` Inheritance Pitfall
In Nginx, declaring even a single `proxy_set_header` inside a child `location` block (such as `proxy_set_header Connection "";`) **drops all `proxy_set_header` directives inherited from the parent `server` block**. The configuration below repeats the full header set in every `location` block.
:::

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name manga.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name manga.example.com;

    ssl_certificate     /etc/letsencrypt/live/manga.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/manga.example.com/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;
    ssl_session_cache   shared:SSL:10m;
    ssl_session_timeout 1d;

    # Enable HSTS only after confirming stable HTTPS-only access (never enable on plaintext LAN HTTP)
    # add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    proxy_http_version 1.1;

    # 1. Komga SSE real-time event stream: disable buffering + long read timeout
    location /api/v1/sse/ {
        proxy_pass         http://127.0.0.1:25600;
        proxy_set_header   Host              $http_host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_set_header   Connection        "";
        proxy_buffering    off;
        proxy_cache        off;
        chunked_transfer_encoding on;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }

    # 2. Send-to-Kobo direct upload endpoint: allow default 200 MiB book (+1 MiB multipart overhead)
    location = /admin/api/kobo-send/upload {
        proxy_pass         http://127.0.0.1:25600;
        proxy_set_header   Host              $http_host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_set_header   Connection        "";
        proxy_request_buffering off;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        client_max_body_size 210m;
    }

    # 3. Offline metadata large-file direct upload endpoint (uncomment to allow up to 10 GiB + 2 MiB streaming)
    # location = /admin/api/metadata/sources/upload {
    #     proxy_pass         http://127.0.0.1:25600;
    #     proxy_set_header   Host              $http_host;
    #     proxy_set_header   X-Real-IP         $remote_addr;
    #     proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
    #     proxy_set_header   X-Forwarded-Proto $scheme;
    #     proxy_set_header   Connection        "";
    #     proxy_request_buffering off;
    #     proxy_read_timeout 3600s;
    #     proxy_send_timeout 3600s;
    #     client_max_body_size 10739515392;
    # }

    # 4. Kobo wireless sync endpoint: generous timeouts + prevent URL token leakage in access logs
    location ^~ /kobo/ {
        proxy_pass         http://127.0.0.1:25600;
        proxy_set_header   Host              $http_host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_set_header   Connection        "";
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        # Token is embedded in the URL path; if you need access logs, redact /kobo/<token> via map in http {}
        access_log         off;
    }

    # 5. Main site, bookshelf, built-in reader, and Komga API
    location / {
        proxy_pass         http://127.0.0.1:25600;
        proxy_set_header   Host              $http_host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_set_header   Connection        "";
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        client_max_body_size 20m;
    }
}
```

> Web UI **Offline Metadata Upload** and **Send to Kobo** automatically use `20 MiB` chunked streaming uploads for files `> 20 MiB` (each chunk fits within the default `20m` limit on `/`). Keeping the single-request `client_max_body_size` overrides above ensures compatibility with older clients or CLI upload scripts. If you raise `kobo_upload_max_book_mib` in admin settings, increase `client_max_body_size` on `/admin/api/kobo-send/upload` accordingly for direct uploads.

---

## 4. Nginx Proxy Manager (NPM)

Create a new **Proxy Host** in the NPM dashboard:

1. **Details tab**:
   - **Domain Names**: `manga.example.com`
   - **Scheme**: `http`
   - **Forward Hostname / IP**: Host IP or shared-network container name `mangaalpha` (or `fake-komga-115` for legacy container names)
   - **Forward Port**: `25600`
   - Optionally enable **Block Common Exploits**
   - **Do NOT check Cache Assets** (to avoid overriding the server's `immutable` headers on hashed assets and `private` headers on protected covers)
2. **SSL tab**: Request a Let's Encrypt certificate and enable **Force SSL** and **HTTP/2 Support**.
3. **Advanced tab → Custom Nginx Configuration**:

```nginx
proxy_read_timeout 300s;
proxy_send_timeout 300s;

location /api/v1/sse/ {
    proxy_pass http://$server:$port;
    proxy_http_version 1.1;
    proxy_set_header Host $http_host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 3600s;
}

location = /admin/api/kobo-send/upload {
    proxy_pass http://$server:$port;
    proxy_http_version 1.1;
    proxy_set_header Host $http_host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";
    proxy_request_buffering off;
    proxy_read_timeout 300s;
    client_max_body_size 210m;
}

location ^~ /kobo/ {
    proxy_pass http://$server:$port;
    proxy_http_version 1.1;
    proxy_set_header Host $http_host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    access_log off;
}
```

---

## 5. Cloudflare Tunnel & Cloudflare CDN (Orange Cloud) Guide

Whether you use **Cloudflare Tunnel (`cloudflared`)** on a home broadband / NAS setup without a public IP, or enable **Cloudflare CDN proxying (DNS orange cloud)** in front of Caddy / Nginx / your origin server, MangaAlpha works reliably out of the box with the following setup.

### 1. Recommended Settings Checklist (Must Read)

| Dimension | Recommended Setting | Key Reason & Pitfall Avoidance |
| --- | --- | --- |
| **SSL/TLS encryption mode** | **`Full (strict)`** | When proxying via orange cloud, install a valid TLS certificate or Cloudflare Origin CA certificate on the origin and use `Full (strict)`. Never choose `Flexible`, which causes HTTPS redirect loops or loses secure context. Pure local HTTP via Tunnel is unaffected |
| **Cache Rules (edge caching)** | **Respect origin `Cache-Control`** (never `Cache Everything`) | The origin already returns `public, max-age=31536000, immutable` for hashed static assets and `private` for permission- and NSFW-scoped covers and pages. **Never enable `Cache Everything` ignoring origin headers**, or edge nodes may publicly cache cross-account or NSFW covers |
| **Trusted proxies env var** | `FK115_TRUSTED_PROXIES=default,cloudflare` | `default` covers loopback and private ranges while `cloudflare` includes all official Cloudflare IPv4/IPv6 origin ranges. Once matched, MangaAlpha parses both `X-Forwarded-Proto` and **`CF-Visitor`** (detecting edge HTTPS) and extracts the real client IP from the forwarding chain for login rate limiting |
| **Large uploads (`> 20 MiB`)** | Built-in **`20 MiB` automatic chunked upload** (no extra config) | Cloudflare Free plan and Tunnel enforce a `100 MB` cap per HTTP request. MangaAlpha's web UI automatically splits offline metadata and `/kobo-send` uploads `> 20 MiB` into `20 MiB` streaming chunks with per-chunk retry, passing cleanly through the `100 MB` limit |
| **SSE keepalive** | Keep defaults (built-in **25-second** heartbeat) | `/api/v1/sse/` emits `: keepalive` frames every `25s`, well under Cloudflare's `100s` idle edge timeout |
| **Avoiding Kobo large-volume timeouts** | Click **Pre-convert** before syncing large volumes | Cloudflare waits up to roughly **`100s`** for the origin's first byte before returning `524`. For multi-hundred-MB volumes or complex PDFs, click **Pre-convert** in your web collection or readlist to build the KePub cache in the background so Kobo downloads complete in seconds |

### 2. Scenario A: Cloudflare Tunnel (`cloudflared`, No Public IP / Zero Open Ports)

1. Create a Tunnel in the Cloudflare Zero Trust dashboard and point your public hostname to `HTTP` → `127.0.0.1:25600` (or `http://mangaalpha:25600` on the same Docker network).
2. Example local `config.yml`:

```yaml
tunnel: <YOUR-TUNNEL-ID>
credentials-file: /etc/cloudflared/<YOUR-TUNNEL-ID>.json

ingress:
  - hostname: manga.example.com
    service: http://127.0.0.1:25600
    originRequest:
      noTLSVerify: false
      keepAliveTimeout: 90s
  - service: http_status:404
```

3. When `cloudflared` runs on loopback or a Docker private network, it already falls under the `default` trusted proxy preset. Setting `FK115_TRUSTED_PROXIES=default,cloudflare` explicitly is still good practice.

### 3. Scenario B: Cloudflare CDN (Orange Cloud) + Origin Nginx / Caddy

1. Enable **Proxy status (Proxied / orange cloud)** on your DNS record in Cloudflare, and set **SSL/TLS → Overview** to **`Full (strict)`**.
2. Set `FK115_TRUSTED_PROXIES` on MangaAlpha according to your topology:
   - **Cloudflare directly to MangaAlpha (or via L4 passthrough)**: You must set `FK115_TRUSTED_PROXIES=cloudflare` (or `default,cloudflare`) so the server trusts Cloudflare origin IPs and recognizes `CF-Visitor: {"scheme":"https"}` and `X-Forwarded-For`.
   - **Cloudflare → same-host Caddy / Nginx → MangaAlpha**: The local proxy appends to `X-Forwarded-For`. With `FK115_TRUSTED_PROXIES=default,cloudflare`, MangaAlpha strips both the local proxy and Cloudflare edge IPs from right to left to identify the rightmost non-proxy client IP, preventing spoofed headers from bypassing login rate limits.
3. If you create custom rules under **Caching → Cache Rules**, ensure **Respect origin** is selected, or explicitly set **Bypass cache** on `/api/*`, `/admin/*`, and `/kobo/*`.

---

## 6. 5-Point Post-Launch Verification

1. Visit `https://manga.example.com/health` and confirm it returns `{"status":"ok","service":"mangaalpha"}`.
2. Sign in and inspect browser cookies `fk115_session` and `KOMGA-SESSION`: both must have **`HttpOnly`**, **`SameSite=Lax`**, and **`Secure`** set. If `Secure` is missing, `X-Forwarded-Proto: https` / `CF-Visitor` is not forwarded properly or the proxy/origin IP is not covered by `FK115_TRUSTED_PROXIES`.
3. Open **Account Settings (`/account`)** (see [API Keys & Bangumi Tracking](/en/manual/account/api-and-bangumi)) and click one-click Userscript install to verify it targets `https://manga.example.com` and includes `// @connect manga.example.com`. If using Kobo sync, verify the generated sync URL uses `https://manga.example.com` (if your proxy does not forward origin headers, you can override `kobo_base_url` in Admin Settings).
4. Verify that content-hashed static assets (`/ui/app.js?v=...`) return `Cache-Control: public, max-age=31536000, immutable`, while permission-protected covers (`private, max-age=300, must-revalidate` or `private, no-cache`) and manga pages (`private, no-store`) are not rewritten to public cache headers by the proxy.
5. Test from an external network to confirm `http://<server-public-ip>:25600` is **not directly reachable**.
