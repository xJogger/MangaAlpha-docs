---
title: 安全模型、SSRF 边界与路径搬家安全
description: MangaAlpha 安全架构与权限边界：1+N 分权隔离、凭据存储、NSFW 防线、透明代理 Fake-IP 与 SSRF 防护、路径搬家安全、隐私脱敏原则及安全漏洞私下反馈渠道。
---

# 安全模型、SSRF 边界与路径搬家安全

<PageMetaBar role="管理员与安全审计" entry="安全模型" since="v2.0.0" />

MangaAlpha 默认服务于局域网与家庭/个人场景；如需暴露至公网，应配合 HTTPS 反向代理或 Tailscale / WireGuard 等内网穿透组网工具（参见 [反向代理指南](/guide/reverse-proxy)）。本页梳理服务端的鉴权边界、网络安全校验、搬家路径安全以及敏感数据保护原则。

## 1. 初始化锁定与 1 + N 分权模型

- **首次初始化强制设密**：新安装或从 `v1.x` 升级后首次启动，若数据库尚未完成主管理员初始化（`HasAdmin = false`），所有业务页面重定向至 `/setup`，接口返回 `401 SETUP_REQUIRED`（仅放行 `GET /health`、`/setup`、公开静态资源与 `POST /api/v1/claim`）。初始化完成后 `/setup` 与 `/api/v1/claim` **永久锁定**。公网无人值守部署可在首次启动前设置 `FK115_ADMIN_USERNAME` + `FK115_ADMIN_PASSWORD` 直接完成预设并锁定，消除抢注窗口。
- **1 主管理员 + N 普通用户**：禁止公开自助注册与普通用户自行改名。所有后台管理接口、存储源/元数据写操作、任务/诊断接口、明文加密密码本查看、Kobo 转换队列（`/admin/api/kobo/queue`）、系统参数配置及 `/api/agent/v1/*` 均由 `requireAdmin` 强制拦截返回 `403`。
- **严格隔离（`UserScope`）**：按用户分配书库白名单（空白名单 strict fail-closed 返回空结果），隔离每名用户的阅读进度、90 天进度重置墓碑、历史时间线、收藏夹、阅读列表、电纸书设备登记、Kobo 设备与上传配额、阅读器配置、API Key 及 Bangumi 追踪状态。
- **防切号错写、Beacon 三重锁与同源架构**：SPA 与内置网页阅读器写请求附带 `X-FK115-User-Id` 校验防同一浏览器切号后错写数据；`v4.4.0` 新增的关页进度同步端点 `POST /api/v1/books/{bookID}/read-progress/beacon?u=<uid>` 叠加**三重安全与一致性锁**（同源 CSRF 校验、强制 `?u` 与当前登录用户一致否则返回 `409` 防多号串写、`16 KiB` 载荷上限与 `book_progress_write_order` 单调写序防迟到旧请求倒灌）；内置书架与网页阅读器同源托管于同一端口，**已移除 `v1.x` 外部跨域 CORS 白名单**。

## 2. 密码、凭据哈希与传输防护

| 保护对象 | 存储与传输安全措施 |
| --- | --- |
| 用户密码 | 使用 `argon2id` 哈希存储，受并发信号量上限控制防止高并发 OOM DoS；对无效用户名执行等耗时校验防止用户名枚举 |
| 浏览器会话 Cookie | `fk115_session` 与兼容 Cookie `KOMGA-SESSION` 设为 `HttpOnly`、`SameSite=Lax`，可信反代 HTTPS 下自动启用 `Secure`，支持滑动续期；SQLite 仅存 `SHA-256(token)` |
| API Key | `Authorization: Bearer <key>` 与 `X-API-Key: <key>` 在 SQLite 仅存 `SHA-256(key)`；支持独立吊销，重置密码时自动吊销其他活跃会话与旧 API Key |
| Kobo 设备令牌 | `/kobo/{token}/...` 对应令牌在 `kobo_devices.token_hash` 仅存 `SHA-256` 摘要；账号停用即时拒访；路由响应固定 `Cache-Control: private, no-store` 与 `Referrer-Policy: no-referrer`；日志自动脱敏为 `/kobo/{token}` |
| HTTP Basic Auth | 内存维护短时凭据摘要缓存避免并发图片流重复哈希；与登录接口共同受 Per-IP + Per-Account 双层限流与渐进退避保护 |
| 可信代理与同源 CSRF | 通过 `FK115_TRUSTED_PROXIES` 白名单防止公网伪造 `X-Forwarded-For` / `X-Forwarded-Proto`；Cookie 与 Basic Auth 状态变更请求校验同源 `Origin` / `Sec-Fetch-Site` |
| 全局安全响应头 | 统一输出 `X-Content-Type-Options: nosniff`、`X-Frame-Options: SAMEORIGIN` 与 `Referrer-Policy: same-origin`（应用层不强制下发 HSTS，确保局域网 HTTP 可用）；未登录态与公开只读接口不暴露软件版本号或代号 |

## 3. NSFW 多防线内容隔离

1. **分级来源严谨**：Bangumi 依据官方 `nsfw == true` 字段判定；`gallery_v1` 严格仅当 `category` 忽略大小写等于 `"Non-H"` 时判为非 NSFW，其余全部默认标记 NSFW；`mangaalpha_meta_v2` 的 `age_rating >= 18` 与 `ComicInfo.xml` 成人分级同样标记 NSFW；未命中目录辅以 `InferPathNSFW` 成人关键词识别，并支持 `nsfwLock` 手动锁定；联合库任意物理源为 NSFW 时保守继承。
2. **双开关授权**：普通用户仅在管理员开启 `allow_nsfw = 1` 且用户个人开启 `show_nsfw = 1`（`EffectiveShowNSFW()`）时才可访问 NSFW 条目。
3. **Bangumi NSFW 授权 5 道防泄露防线**：
   - Bearer 授权凭据仅允许发往 `https://api.bgm.tv`；
   - HTTP 重定向自动剥离 `Authorization` 等敏感请求头；
   - 拉取封面或条目之前先校验当前用户 `UserScope` 与 NSFW 权限；
   - OAuth 刷新与主管理员凭据借用受严格隔离；
   - 相关响应头强制 `Cache-Control: private, no-store`。
4. **受保护封面双层缓存**：开启 NSFW 显示或未携带经核验用户作用域 `?u=<userId>&v=<coverVer>` 的真实封面请求返回 `private, no-cache` + `ETag`；占位回退图、`u` 不匹配请求与正文页图统一返回 `private, no-store`。

## 4. 透明代理 Fake-IP 兼容与 SSRF 边界

外部元数据市场拉取、离线包下载、低速在线补全与外部封面代理全部经过统一的防 SSRF HTTP 客户端：

- **协议限制**：仅允许 `http://` 与 `https://`，禁止 `file://`、`smb://`、`ftp://` 等非 HTTP 协议。
- **字面量 IP 与内网主机名严格拦截**：无论直连还是代理模式，均拦截 `localhost`、单段主机名、`*.local` / `*.internal` / `*.lan` / `*.home.arpa` 等内网后缀，以及任何指向回环（`127.0.0.0/8`、`::1`）、RFC1918 私网、ULA（`fc00::/7`）、链路本地（`169.254.0.0/16`、`fe80::/10`）、CGNAT（`100.64.0.0/10`）、未指定地址（`0.0.0.0` / `::`）、组播或 `198.18.0.0/15` 的字面量 IP URL。
- **直连模式 DNS Rebinding 防护与标准 Fake-IP 兼容（v3.2.1）**：针对合法公网域名的本地 DNS 解析结果，自动跳过屏蔽占位地址（`0.0.0.0` / `::`，绝不拨号，全部为占位时拒绝）；放行公网单播 IP 及路由器标准透明代理 Fake-IP 段（IPv4 **`198.18.0.0/15`**、IPv6 **`fc00::/18`**，双栈并存时优先拨号非 Fake-IPv6 地址）；若解析结果混入任何真实回环、RFC1918 私网、局域网 ULA（`fd00::/8`）、链路本地、CGNAT 或非法作用域 IPv6，立即整次拒绝阻断 DNS Rebinding 攻击。
- **显式代理与重定向收敛**：支持配置 `http` / `https` / `socks5` / `socks5h` 显式代理（兼容自定义非标 Fake-IP 或自建内网镜像，同样拦截字面量私网与内网主机名）；重定向最多 `5` 跳且逐跳复检目标安全性，跨域或 HTTPS 降级 HTTP 时自动剥离 `Authorization`、`Proxy-Authorization` 与 `Cookie`。

## 5. 路径安全与跨盘搬家加固

- **禁止软链接逃逸与路径穿越**：管理后台接入本机 `localPath` 外部 SQLite 源时严格校验绝对路径，禁止软链接逃逸与 `..` 路径穿越；外部封面缓存路径经哈希清洗与相对路径校验，严格锁定在 `<DataDir>/thumbnails/extmeta/` 目录内；离线压缩包提取校验 `8 GiB` / `10 GiB` 解压体积上限，提取 ZIP 时跳过 `__MACOSX/`。
- **全仓相对解析与 SQLite `file:` URI 转义（v3.7.0）**：`cache_entries`、`kobo_uploads`（新记录保存 POSIX 相对路径并兼容历史绝对路径）与扩展元数据 Sidecar 封面预览全部基于当前 `DataDir` 相对解析；全仓 SQLite `file:` URI 对 `#`、`%`、`?` 进行安全转义，避免路径包含特殊字符时无法开库；大文件离线上传暂存统一落盘 `<DataDir>/extmeta/tmp/`（启动自动清残余）。

## 6. 本地凭据边界与隐私脱敏原则

- **本地凭据边界**：115 Access/Refresh Token、短期 `downurl`、WebDAV 密码、Bangumi OAuth/PAT 与加密归档密码保存在本地 SQLite 中（权限 `0600`）。普通 GET 管理接口（如 `/admin/api/settings`）与诊断导出绝不返回凭据原文；加密归档明文密码本仅主管理员可查看与清空；服务端日志不记录 Token、密码、Cookie、API Key 或完整 `downurl`。
- **严禁提交或泄露的文件**：`data/` 目录（含 SQLite、Bangumi/扩展索引、Sidecar、`kobo-cache/`、`kobo-uploads/`、缓存、封面与日志）、`user_info*`、`.env*`、各类 Token/密钥/Kobo 同步链接、包含私人漫画目录名的调试输出以及 Android 签名私钥与密码。
- **全链路脱敏输出**：全平台诊断日志（`<DataDir>/diagnostics/`，含 `v4.4.0` 加固的双斜杠 `/kobo/` 令牌路径与公网 IPv6 地址掩码）、Agent 只读扩展源/候选 DTO、社区映射包导出（剥离控制字符、URL Scheme、本地盘符/UNC/Unix 路径、IPv4/IPv6、JWT 与凭据关键字，默认排除 NSFW 与隐藏书库）及 Agent Issue 草稿均强制执行脱敏规范。

## 7. 安全漏洞私下反馈渠道

请**不要**在公开 GitHub Issue 中提交可用 Token、真实 `downurl`、密码、本地路径或其他个人隐私信息。

- 发现常规 Bug 或需要新功能时，应先构建不含敏感数据的最小脱敏复现后再提交公开 Issue；
- **若问题涉及鉴权绕过、越权访问、信息泄露或隐私安全风险**：请务必通过 GitHub 仓库的 **私下安全漏洞报告渠道**（`https://github.com/xJogger/MangaAlpha/security/advisories/new`）联系仓库所有者，切勿在公开 Issue 中披露。通过 AI Agent 协助整理反馈时同样须严格遵循此规则。

## 相关页面

- [反向代理与公网部署](/guide/reverse-proxy)
- [多用户分权与管理](/manual/admin/users)
- [元数据仓库与格式规范](/reference/metadata-spec)
- [AI Agent API 参考](/reference/agent-api)
- [命令行、环境变量与目录结构](/reference/cli-and-env)
