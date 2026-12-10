---
title: 第三方 Komga 客户端接入指南
description: Koharia（Android）、Mihon（Android）、KMReader（iOS / macOS）以及兼容 Komga REST v1/v2 的第三方客户端（Komikku、Panels、Aidoku、Paperback 等）接入 MangaAlpha 的地址、认证、方向联动与兼容性说明。
---

# 第三方 Komga 客户端接入指南

<PageMetaBar role="所有用户" entry="/api/v1 · /api/v2" since="v2.0.0" />

MangaAlpha 原生兼容 Komga REST API（`/api/v1/*` 与 `/api/v2/*`）及 Komga SSE 事件流，可作为服务端直接接入经过验证的 **Koharia（Android）**、**Mihon（Android，Komga 扩展）**、**KMReader（iOS / macOS）**，以及支持标准 Komga REST v1/v2 协议的第三方客户端（如 Komikku、Panels、Aidoku、Paperback 等）。

::: tip 客户端选型建议
在 Android 手机、平板与开放式 Android 墨水屏设备上，优先推荐使用内置 1:1 Mihon 原生阅读器与完整 Bangumi 多版本书架的 [官方 Android 客户端](/clients/android)；Kobo 与 KOReader 用户请分别参考 [Kobo 同步专题](/clients/kobo) 与 [OPDS 接入指南](/clients/eink-and-opds)。
:::

## 接入地址与认证方式

### 1. 服务器地址格式

在第三方客户端新增「Komga」源或服务器时，直接填写 MangaAlpha 根地址（不要追加 `/opds` 或 `/api` 后缀）：

- **局域网直连**：`http://<服务器IP>:25600`
- **公网 HTTPS（推荐）**：`https://<你的域名>`（参见 [反向代理配置](/guide/reverse-proxy)）

### 2. 认证方式

| 认证方式 | 适用客户端与配置方法 | 安全与性能特性 |
| --- | --- | --- |
| **HTTP Basic Auth** | 在客户端配置中直接填写 MangaAlpha 用户名与密码（适用 Mihon Komga 扩展、Koharia 及绝大多数第三方 Komga 客户端） | 服务端在内存维护短时凭据摘要缓存，避免高并发图片拉取反复触发 `argon2id` 哈希开销；同时内置 Per-IP + Per-Account 防爆破限流 |
| **`X-API-Key` / `Bearer` Token** | 在个人「[账号设置](/manual/account/api-and-bangumi)」创建个人 API Key，于支持 API Key 请求头的客户端填入 `X-API-Key: <API_KEY>` 或 `Authorization: Bearer <API_KEY>` | 数据库仅存储 `SHA-256` 摘要，支持按设备独立备注与随时吊销；重置密码时自动吊销旧 Key |

## 核心协议兼容特性

MangaAlpha 针对第三方客户端的使用习惯实现了以下 Komga 兼容能力：

- **5 档阅读方向自动联动（`readingDirection`，v3.6.2+）**：
  - 兼容标准 Komga 系列的 5 档方向语义：`""`（未设置，跟随阅读器默认，Komga API 同步支持传 `null` 清空）、`RIGHT_TO_LEFT`（日漫右翻）、`LEFT_TO_RIGHT`（左翻）、`VERTICAL`（纵向分页）与 `WEBTOON`（条漫），并保留 `readingDirectionLock` 锁定字段。
  - Bangumi 离线刮削与回填会依据已落库强信号（如日漫/港台单行本、国漫/条漫/欧美等）自动写入对应方向，兼容 **Koharia** 等客户端的自动阅读方向识别，并附带 `X-FK115-Reading-Direction-Explicit: 1` 响应头。
- **系列分卷元数据聚合（`booksMetadata`，v3.6.0+）**：系列响应自动汇总旗下各分卷作者、标签、最早有效发行日及按卷序首个非空简介；系列标签检索同时支持匹配分卷标签。
- **检索与排序**：内置递归下降查询解析器，支持 `(<q>) OR tag:(<q>)`、`AND` / `OR` / `NOT` 布尔表达式、`sort=relevance` 相关度排序、分页作者接口以及 OpenCC `4,543` 组繁简/日文异体字折叠检索。
- **增量同步与实时事件流**：支持 90 天阅读进度重置墓碑（`book_read_progress_tombstones`）、HTTP `gzip` 传输压缩，以及 Komga SSE 实时事件流（同时挂载 `/sse/v1/events` 与 `/api/v1/sse/v1/events`，每 `25` 秒发送 `: keepalive` 心跳）。
- **单篇（One-shot）兼容**：单册单篇继续保留独立的系列 ID、单卷 ID 与既有的 Komga REST 访问语义和权限校验。

## 常见客户端接入要点

### Mihon（Android，及同源扩展架构客户端）

1. 在 Mihon 中安装 **Komga** 扩展；
2. 填入 MangaAlpha 服务地址与个人账号密码（HTTP Basic Auth）；
3. 如使用公网 HTTPS 反向代理，建议在反代层配置正确透传 `Host` 与 `X-Forwarded-Proto`，且勿对 `/api/*` 启用 CDN/反代边缘缓存；
4. 若管理员调整了你的书库白名单或个人开启/关闭了 NSFW 显示，可在 Mihon 中手动刷新目录或清空客户端图片缓存使其重新拉取。

### Koharia（Android）

1. 在 [Koharia](https://github.com/Mister-album/Koharia) 新增 Komga 服务器，填入地址（如 `http://<服务器IP>:25600`）与账号密码或个人 API Key；
2. 充分利用 `readingDirection` 联动自动匹配日漫右翻与条漫方向；若在墨水屏设备上运行 Koharia，可配合启用其无动画模式；
3. 若公网经 Nginx / Caddy / NPM 反向代理接入，请按 [反向代理配置](/guide/reverse-proxy) 对 `/api/v1/sse/` 关闭缓冲并设置长读超时（如 `3600s`），避免 SSE 长连接频繁断线。

### KMReader（iOS / macOS，v4.1.0+）

1. 在 Apple 设备安装 **KMReader** 后新增 Komga 服务器，直接填入 MangaAlpha 根地址（如 `https://<你的域名>` 或 `http://<服务器IP>:25600`）与账号密码；
2. `v4.1.0` 已完整打通 KMReader 的免登录前置检查、默认「自动创建 API Key」与会话握手、`On Deck` / 新入库 / 最近更新看板、根路径 `/sse/v1/events`、以及 `isNot` 与 `releaseDate` 筛选条件；
3. ::: tip 同域名切换后端提醒
   若之前在同一域名或地址下连接过其他 Komga 实例（例如从原版 Komga 切换至 MangaAlpha），建议在 KMReader 中**先删除旧服务器连接再重新添加**，以免客户端残留的旧本地缓存与书目 ID 串库或导致增量同步异常。
   :::

### 其他标准 Komga REST v1/v2 客户端

支持标准 Komga REST v1/v2 规范的客户端（如 Komikku、Panels、Aidoku、Paperback 等）均使用同一根地址、`UserScope` 权限隔离及 Basic Auth / `X-API-Key` 认证方式接入，无需开启额外兼容开关。

## 只读、零隐式拆包与网页端差异说明

- **书库只读与权限严格隔离**：第三方客户端仅可读取授权书库白名单内的作品，无法执行任何会修改网盘/本地磁盘源文件的操作；空白名单账号采用 strict fail-closed 策略返回空列表；普通用户的 NSFW 内容仅在管理员允许且自己在网页 `/account` 开启显示后才下发。
- **冷封面与零隐式拆包**：浏览列表时严守零隐式拆包原则；第三方客户端访问未就绪的外部冷封面时（不带网页端 `defer=1` 参数），受 `4s` 前台等待预算限制，超时后立即返回占位图（后台继续以 `20s` 预算完成下载落盘），避免过早回退占位图或长时间阻塞书架加载。
- **页图省流与 `/raw` 原图**：若账号启用了省流模式或全服强制省流，常规页图接口返回压缩重采样图像；如需原图，可请求 `/api/v1/books/{bookID}/pages/{pageNumber}/raw`。
- **网页端 Bangumi 合并与客户端展示差异**：网页书架与官方 Android 客户端内置书架支持按 Bangumi ID 合并同名及跨书库多版本展示；而标准 Komga v1/v2 API 与 OPDS 接口始终按底层**原系列 ID** 独立展示并保存进度，以保证第三方客户端数据结构稳定与进度对齐准确。

## 相关页面

- [官方 Android 客户端](/clients/android)
- [墨水屏选型、/eink 壳与 OPDS](/clients/eink-and-opds)
- [API Key 与 Bangumi 追踪](/manual/account/api-and-bangumi)
- [反向代理与公网部署](/guide/reverse-proxy)
- [系统架构与并发控制](/reference/architecture)
