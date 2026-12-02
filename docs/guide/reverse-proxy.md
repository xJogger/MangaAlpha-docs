---
title: "公网反向代理与 HTTPS"
description: "通过 Caddy、Nginx、Nginx Proxy Manager 或 Cloudflare Tunnel 安全发布 MangaAlpha，正确配置可信代理、SSE 长连接、大文件上传上限、缓存隔离与 Kobo 脱敏。"
---

# 公网反向代理与 HTTPS

<PageMetaBar role="管理员 / 运维" entry="FK115_HOST=127.0.0.1" since="v3.7.0" />

MangaAlpha 内置了管理员强鉴权、双层登录限流、Argon2id 并发限制与同源 CSRF 防护，但应用本身提供的是 HTTP 服务。**将服务暴露到公网时，必须通过 HTTPS 反向代理（或 Tailscale / ZeroTier / WireGuard 内网穿透）提供传输层加密**，切勿将明文 HTTP `25600` 端口直接暴露到公网。

## 一、公网部署前置安全清单

| 检查项 | 推荐配置 | 原因说明 |
| --- | --- | --- |
| **后端仅监听回环** | `--host 127.0.0.1` 或 Docker `127.0.0.1:25600:25600` | 防止公网绕过反代直接连接明文 HTTP 端口；反代同 Docker 网络可省 `ports` |
| **消除抢注窗口** | 首次启动前设置 `FK115_ADMIN_USERNAME` / `FK115_ADMIN_PASSWORD` | 服务一启动即完成初始化并永久锁定 `/setup` 与 `/api/v1/claim` |
| **配置可信代理** | `FK115_TRUSTED_PROXIES`（同机可收紧为 `127.0.0.1/32,::1/128`） | 默认信任回环与常见私网段（`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`、`fc00::/7`），传 `none` 禁用；仅对可信代理采信 `X-Forwarded-Proto` 与 `X-Forwarded-For` |
| **保留请求头** | `Host`（Nginx 用 `$http_host`）、`X-Real-IP`、`X-Forwarded-For`、`X-Forwarded-Proto` | 保留公网端口供同源 CSRF 校验，识别真实访客 IP 限流，并正确生成 HTTPS Cookie `Secure`、油猴脚本与 Kobo 链接 |
| **SSE 事件流配置** | `/api/v1/sse/` 关闭代理缓冲并设 `3600s` 超时 | 防止 Mihon / Koharia 或多标签页长连接频繁断连（应用已自带 `X-Accel-Buffering: no`） |
| **大文件上传体上限** | `/kobo-send` 不小于 `210MB`；离线 SQLite 上传最高 `10 GiB + 2 MiB` | `/admin/api/kobo-send/upload` 默认单本 `200 MiB`（含 multipart 开销）；`/admin/api/metadata/sources/upload` 上限 `10 GiB`（总请求体 `10739515392` 字节），需关闭 `proxy_request_buffering` |
| **严禁覆盖缓存头** | 禁用 CDN/反代的通用静态资源强制缓存（如 NPM `Cache Assets`） | 应用已为带哈希前端资产下发 `immutable`，而为受权限保护的封面与正文页下发 `private` 控制头；强行覆盖会导致跨账号串图或 NSFW 权限变更不生效 |
| **Kobo 路径超时与脱敏** | `/kobo/` 读/写超时设为 `300s`，并脱敏或关闭 `/kobo/` 访问日志 | 首次按需 KePub 转换大卷耗时较长（也可先点「预先转换」）；路径中的 `<token>` 等同凭据，不可明文落入公开日志 |

::: tip 更轻量的免公网暴露方案
如果仅自己或家人在外网阅读，不希望把域名暴露给公网扫描器，建议优先使用 **Tailscale**、**ZeroTier** 或 **WireGuard** 组网直连内网服务，无需开放公网端口或维护证书。
:::

---

## 二、Caddy（最简自动 HTTPS，推荐）

Caddy 自动申请与续期 Let's Encrypt 证书，默认支持 HTTP/2、自动透传 `X-Forwarded-*` 且原生支持 SSE 长连接：

```caddyfile
manga.example.com {
    reverse_proxy 127.0.0.1:25600 {
        # 对 SSE 事件流禁用缓冲、实时刷新
        flush_interval -1
    }

    # 确认域名长期仅走 HTTPS 后，可取消下面注释启用 HSTS
    # header Strict-Transport-Security "max-age=31536000; includeSubDomains"
}
```

- 若 Caddy 与 MangaAlpha 运行在同一 Docker Compose 网络下，将 `127.0.0.1:25600` 替换为容器名 `fake-komga-115:25600`。
- Caddy 默认不截断大请求体；如配置了 `request_body max_size`，请确保 `/kobo-send` 不低于 `210MB`（若需经公网向后台上传离线 SQLite，需设为 `10739515392` 字节以上）。
- 为防止访问日志明文记录 `/kobo/<token>` 同步令牌，可对 `/kobo/*` 路径配置 `log_skip` 或路径脱敏。

---

## 三、Nginx（经典生产配置）

::: warning Nginx `proxy_set_header` 继承陷阱
Nginx 子 `location` 块一旦声明任意一条 `proxy_set_header`（例如 `proxy_set_header Connection "";`），就会**丢弃继承自上层 `server` 块的全部 `proxy_set_header`**。下方配置已在每个 `location` 内完整补齐全部请求头。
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

    # 确认稳定仅用 HTTPS 后可开启 HSTS（局域网明文 HTTP 切勿开启）
    # add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    proxy_http_version 1.1;

    # 1. Komga SSE 实时事件流：关闭缓冲 + 长读超时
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

    # 2. 发送到 Kobo 上传接口：放宽单本默认 200 MiB（+1 MiB multipart 开销）限制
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

    # 3. 离线元数据大文件上传接口（按需取消注释以支持最高 10 GiB + 2 MiB 流式上传）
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

    # 4. Kobo 设备无线同步端点：足额读超时 + 避免访问日志泄露 URL Token
    location ^~ /kobo/ {
        proxy_pass         http://127.0.0.1:25600;
        proxy_set_header   Host              $http_host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_set_header   Connection        "";
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        # 令牌位于路径中；若需保留访问日志请先在 http 块通过 map 脱敏 /kobo/<token>
        access_log         off;
    }

    # 5. 主站、书架、内置阅读器与 Komga API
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

> 若后台调高了 `kobo_upload_max_book_mib`，请同步调大 `/admin/api/kobo-send/upload` 的 `client_max_body_size`。

---

## 四、Nginx Proxy Manager（NPM）

在 NPM 后台新建 **Proxy Host**：

1. **Details 标签页**：
   - **Domain Names**：`manga.example.com`
   - **Scheme**：`http`
   - **Forward Hostname / IP**：宿主机 IP 或同网络容器名 `fake-komga-115`
   - **Forward Port**：`25600`
   - 可开启 **Block Common Exploits**
   - **切勿勾选 Cache Assets**（避免覆盖服务端针对静态哈希资产的 `immutable` 与受保护封面的 `private` 缓存控制头）
2. **SSL 标签页**：申请 Let's Encrypt 证书，开启 **Force SSL** 与 **HTTP/2 Support**。
3. **Advanced 标签页 → Custom Nginx Configuration**：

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

## 五、Cloudflare Tunnel（`cloudflared`，无公网 IP 方案）

适用于家庭宽带或 NAS 无公网 IP、希望零端口暴露的场景：

1. 在 Cloudflare Zero Trust 创建 Tunnel，将域名指向 `HTTP` → `127.0.0.1:25600`（Docker 同网填 `fake-komga-115:25600`）。
2. 本地 `config.yml` 示例：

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

3. **使用注意**：
   - MangaAlpha 的 SSE 端点每 **25 秒**发送一次 `: keepalive` 心跳；不同 Cloudflare 套餐对单次请求体大小上限、代理读超时及长连接保活策略存在差异，请对照所用套餐官方限制核验（上传较大 EPUB 或 Kobo 首次按需转换大卷时，建议先在收藏夹/阅读列表点击「预先转换」）。
   - 如启用 Cloudflare 边缘缓存规则，**仅应依据源站 `Cache-Control` 缓存内容哈希静态资源（带 `?v=` 的 `/ui/*` 与 `/reader/assets/*`）**，切勿缓存 `/api/*`、`/admin/api/*` 与 `/kobo/*`。
   - 确保 `X-Forwarded-For` 透传并保持 `cloudflared` 运行在回环或私网段，以便登录限流识别真实访客 IP。

---

## 六、上线后 5 项快速自检

1. 访问 `https://manga.example.com/health` 确认返回 `{"status":"ok","service":"mangaalpha"}`。
2. 登录后检查浏览器 Cookies 中的 `fk115_session` 与 `KOMGA-SESSION`，确认均勾选 **`HttpOnly`**、**`SameSite=Lax`** 且 **`Secure`**（若缺少 `Secure`，说明未正确透传 `X-Forwarded-Proto: https` 或反代 IP 不在 `FK115_TRUSTED_PROXIES` 中）。
3. 在网页「账号设置（`/account`，详见 [API Key 与 Bangumi 追踪](/manual/account/api-and-bangumi)）」点击「一键安装油猴脚本」，确认生成地址为 `https://manga.example.com` 且包含 `// @connect manga.example.com`；使用 Kobo 同步时确认同步链接前缀为 `https://manga.example.com`（若反代未透传头信息，可在后台系统设置手动指定 `kobo_base_url`）。
4. 确认内容哈希静态资产（`/ui/app.js?v=...`）返回 `Cache-Control: public, max-age=31536000, immutable`，而受权限保护的封面（`private, max-age=300, must-revalidate` 或 `private, no-cache`）与正文页（`private, no-store`）未被反代强行改为公开缓存。
5. 从外部网络测试确认 `http://<服务器公网IP>:25600` **无法直接连入**。
