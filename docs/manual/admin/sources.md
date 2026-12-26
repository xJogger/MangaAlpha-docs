---
title: 存储源管理
description: MangaAlpha 全存储源接入规范：115 网盘、本地/SMB 直读、多账号 WebDAV、Google Drive 直连混合源、全物理源 Rclone Crypt 透明只读解密，以及同族 MangaAlpha / Suwayomi 远端套娃挂载与 CloudDrive2 实时订阅。
---

# 存储源管理

<PageMetaBar role="主管理员" entry="/admin" since="v2.0.0 (v4.10.0 扩展)" />

MangaAlpha 通过统一存储抽象层将 **115 网盘**、**服务器本地 / SMB 挂载目录**、**WebDAV（CloudDrive2 / OpenList / NAS）**、**Google Drive 直连混合源**（以上四类物理源均原生支持可选 **`Rclone Crypt` 透明只读解密层**），以及 **同族 `MangaAlpha` / `Suwayomi` 远端虚拟套娃挂载源** 汇入书库。无论接入哪种来源，服务端均严格遵守两项底层约束：

1. **全链路只读访问**：绝不向远程网盘、远端实例或本地磁盘执行上传、删除、移动或重命名操作，保证漫画源文件完整安全。
2. **零隐式拆包与冷阶段零拉页**：目录扫描与书架浏览阶段仅获取文件名、目录层级、文件大小与元数据摘要，绝不提前打开归档内部字节或向远端实例提前拉取页图；仅当读者实际翻页阅读、管理员显式触发维护任务或主动触发 Kobo KePub 转换时才按需读取。

## 存储源能力对照

| 存储源 | 类型标识 | 读取方式 | Range / 页缓存 | 核心保护机制 |
| --- | --- | --- | --- | --- |
| 115 网盘 | `115` | 115 Open API `downurl` + HTTP `Range` | 启用（按 `range_block_size` 分块） | 请求限速、`downurl` TTL 缓存、空根目录防误删、支持 `Rclone Crypt`、非 Range 返回 `501` |
| 本地 / SMB | `local` | `*os.File` 原生 `io.ReaderAt` 随机直读 | 自动跳过（开启 Crypt 时缓存密文块） | 复用 `DirEntry.Info()` 降 `stat` 开销、忽略垃圾文件、空挂载点防误删、支持 `Rclone Crypt` |
| WebDAV | `webdav` | `PROPFIND` + HTTP `Range` 流式读取 | 启用（按 `range_block_size` 分块） | 令牌桶限速、瞬断 / `429` / `5xx` 退避重试、重定向保留 Range、空根保护、支持 `Rclone Crypt` |
| Google Drive（`v4.10.0`） | `gdrive` | 扫库 `rclone` `drive` `ListR` + 读页 `fileId` `O(1)` Range | 启用（按 `range_block_size` 分块） | `drive.readonly` 最小权限、SQLite `TokenStore` 单飞刷新、双通道限速、`netguard` 贯通、跳过 Google 在线文档、支持 `Rclone Crypt` |
| 同族 MangaAlpha 挂载（`v4.10.0`） | `remote_ma` | 分页 `snapshot` 增量镜像 + SSE + 按需页代理 / `/file` 透传 | 启用（按需代理页入本地 LRU 缓存） | 上游全局开关 + `can_mount` 三层授权、下游仅管理员可见、禁止入联合库、进度纯本地、加密包密码代理透传上游零本地落盘、`X-MA-Instance-ID` / `X-MA-Mount-Chain <= 3` 防环 |
| Suwayomi 挂载（`v4.10.0`） | `suwayomi` | 单次 GraphQL 批量元数据 + 读时 `fetchChapterPages` + 低优流式 `.cbz` | 启用（按需代理页入本地 LRU 缓存） | 扫库/轮询禁调 `fetchChapterPages` 防封源、禁止入联合库、可授权下游子账号、多汉化组共存、Bangumi 识别为连载「话」、跨源重定向剥凭据 |

<ThemedShot id="admin-sources" caption="「存储源」标签页集中管理 115 开放平台令牌、本地/SMB 挂载说明以及多个 WebDAV 存储账号。" />

## 115 网盘接入与授权

### 1. 获取 115 开放平台令牌

1. 打开 [OpenList 授权工具](https://api.oplist.org/)，选择 115 网盘 OAuth2 授权方式扫码或登录授权。
2. 勾选「**使用 OpenList 提供的参数**」生成 `Refresh Token` 与 `Access Token`。
3. 登录 MangaAlpha 管理后台，进入「存储源 → 115 开放平台令牌」，粘贴 `Refresh Token`（`Access Token` 可选）并保存验证。
4. 详细授权步骤与参数说明可参考 [OpenList 115 授权文档](https://doc.oplist.org/guide/drivers/115_open)。

::: warning 凭据安全提示
115 Token 属于高敏凭据，仅保存在本地 SQLite 数据库中。切勿在公开 Issue、截图或日志中暴露 `Refresh Token`、`Access Token` 或短期 `downurl`；普通 GET 管理接口（如 `/admin/api/settings`）与诊断导出均不会返回凭据原文。
:::

### 2. 目录浏览与增量读取特点

- **书库 ID 稳定性**：完整保留 `v1.x` 的 `id.Library` / `id.Series` / `id.Book` 生成公式，从旧版原地升级或迁移时可保留全部书库 ID、阅读进度、归档索引与封面缓存。
- **分页增量遍历与空根保护**：浏览 115 目录并在后台建库扫描时自动分页遍历，若根目录异常返回空结果且库内已有书籍记录，系统拒绝提交清空操作。
- **Range 流式边界**：服务端按系统设置中的 `api_rate_per_second`（默认 `1 req/s`）、`downurl_ttl_seconds`（默认 `1200` 秒）与 `range_block_size`（默认 `1 MiB`）向 115 拉取数据；若上游 `downurl` 明确不支持 HTTP `Range`，服务端不会静默下载整包，而是直接返回 `501 RANGE_NOT_SUPPORTED`。

## 本地磁盘与 SMB 挂载目录接入

本地目录（`local`）无需预先配置存储源账号，可在创建书库时直接填写服务端可见的本地或挂载路径。

### 常见挂载路径示例

- **Linux 原生部署**：先在宿主机通过 `cifs` 等方式挂载 NAS 共享目录（例如 `/share/manga`），建库时填入 `/share/manga`。
- **Docker 部署**：在启动容器时将宿主机目录以只读方式（`:ro`）映射进容器（例如 `-v /share/manga:/manga:ro`），在管理后台建库时填写容器内路径 `/manga`。
- **Windows 部署**：支持直接填写本地盘符（如 `D:\Manga`）、映射网络驱动器盘符（如 `Z:\Manga`）或 UNC 网络路径（如 `\\nas\manga`）。
- **Android 本机内嵌服务模式**：支持通过系统 SAF（存储访问框架）选择器授权手机本地目录，详见 [官方 Android 客户端](/clients/android#saf-与-webdav-运行约束)。

### 性能优化与挂载保护

- **免缓存原生直读**：读取归档时直接调用 `*os.File` 的 `io.ReaderAt` 接口随机定位字节偏移，**自动跳过 Range 分块磁盘缓存**，避免把本地或内网 SMB 文件重复写入服务端缓存目录。
- **降低 SMB 元数据放大**：扫描目录时优先复用 `DirEntry.Info()` 已返回的 stat 信息，减少对 SMB 网络共享的重复属性查询，并自动过滤系统生成的常见垃圾文件。
- **空挂载点防误删保护**：当 SMB 共享掉线或 NAS 暂时离线导致根目录返回 `0` 项，而数据库中该书库已有书籍记录时，扫描器会立即中止并拒绝提交变更，防止书库索引与阅读进度被误清空。

## 多账号 WebDAV 接入（CloudDrive2 / OpenList / NAS）

MangaAlpha 支持同时配置多个独立的 WebDAV 账号，分别挂载不同的网盘聚合服务或 NAS WebDAV 端点。

### 常用服务默认根地址

| 服务名称 | 常见默认 WebDAV 根地址 | 说明 |
| --- | --- | --- |
| CloudDrive2 | `http://<服务器IP>:19798/dav` | 常用于挂载 115、阿里云盘等云盘为标准 WebDAV |
| OpenList | `http://<服务器IP>:5244/dav` | 支持多网盘统一 WebDAV 输出 |
| 群晖 / Nextcloud / 自建 NAS | 按服务端实际 WebDAV 端口与路径填写 | 内网 HTTPS 自签证书可勾选自签 TLS 选项 |

### 限流、瞬断退避与兼容性参数

- **令牌桶请求限速**：支持按 WebDAV 账号独立配置请求速率限制，**同一令牌桶同时约束目录遍历（`PROPFIND`）与按页字节拉取（`FetchRange`）**。挂载云盘代理服务时，建议将「请求限速」设置为 **`2 ~ 4 req/s`**，以平稳避免触发上游风控。
- **瞬断与 `429` / `5xx` 退避重试**：内置面对网络瞬断、上游限流（HTTP `429`）与临时服务端错误（`5xx`）的有限退避重试机制，提升大库扫描与远程翻页连续性。
- **重定向安全与 `Range` 保留**：处理 30x 跳转时保持 `Range` 请求头不丢失；若跳转跨主机，自动执行安全脱敏校验，不向外泄出原站认证凭据。
- **异常防御**：支持文件大小为 `0` 时的异常校准、根目录空条目防误删保护，以及不支持 `Range` 时返回 `501 RANGE_NOT_SUPPORTED`。
- **Android 同机协作提示**：若在 Android 手机本机同时运行 CloudDrive2 与 MangaAlpha 本机服务模式，建议将两个应用在系统电池管理中的后台权限均设为「无限制」，避免扫描大库或长时阅读被系统省电策略中断。

<ThemedShot id="admin-webdav-create" caption="点击「+ 新增 WebDAV 账号」打开配置弹窗，可填写连接地址、账号密码、请求限速与自签名 HTTPS 选项，并先测试连接后再保存。" />

## Google Drive 直连混合源（`gdrive`，`v4.10.0` 新增）

在「管理后台 → 存储源 → Google Drive 账号」支持同时配置多个 Google Drive 账号，内置纯 Go `rclone` 驱动（无需安装外部 `rclone` 二进制，零 `rclone.conf` 文件，启动零联网）：

- **双模式接入**：支持填写自建 Google Cloud `client_id` / `client_secret` 发起网页 OAuth 授权，或直接粘贴本机 `rclone authorize "drive"` 产出的 Token JSON；全程仅申请只读范围 `drive.readonly`，由单一 SQLite `TokenStore` 单飞刷新并永不回传凭证明文。
- **账号级出站代理开关（默认开启）**：新增/编辑 Google Drive 账号弹窗提供 **「使用『元数据刮削』页面配置的出站代理」** 选项（默认开启，账号卡片同步显示 `代理` / `直连` 状态徽章）：当「元数据刮削」页已配置出站代理时，网页 OAuth 换取/续期令牌、测试连接、目录浏览/扫描与看书流式读取均自动通过该代理连接；若未配置代理或手动取消勾选，则直接走直连（适合海外服务器或透明网关环境）。
- **读写分离管线**：扫库按需懒加载 `drive` `ListR` 批量列目录并跳过 Google 在线文档；翻页读取完全绕开目录树寻址，直接凭持久化的 `fileId`（支持 `X-Goog-Drive-Resource-Keys`）通过 `internal/netguard` 客户端与账号双通道令牌桶按 HTTP `Range` `O(1)` 流式读取。

## 全物理源通用 `Rclone Crypt` 透明只读解密（`v4.10.0` 新增）

任意物理书库（`local` / `115` / `webdav` / `gdrive` 及联合书库物理成员层）均可在「书库管理 → 新建 / 编辑书库」底部展开默认折叠的 **Rclone Crypt 透明解密** 配置：

- **编码与密码兼容**：支持标准 `base32` 与 OpenList Crypt `base64` / `base32768` 文件名编码，兼容明文、`rclone obscure` 与 OpenList `___Obfuscated___` 混淆密码（支持密码 2 / 盐值独立清空与安全保存）。
- **零拆包与零明文缓存**：扫库期仅在内存中解密目录名与文件名（自动执行 Unicode `NFC` 归一化修复 macOS `NFD` 浊音假名偏差），`rawSize <= 32` 的冷挂载文件延迟至首次冷读时先校准底层大小再换算明文长度；翻页在 `1 MiB` 密文块缓存之上纯内存执行 `DecryptDataSeek`，**本地磁盘缓存 100% 仅存密文**。虚拟挂载源（`remote_ma` / `suwayomi`）与文件监听在开启 `Crypt` 时自动互斥保护。

## 远端套娃挂载账号：`remote_ma` 与 `suwayomi`（`v4.10.0` 新增）

在「管理后台 → 存储源 → 远端挂载账号」可管理同族 `MangaAlpha` 实例与 `Suwayomi` 上游账号（支持保存前连通性测试与远端书库/分类实时拉取）。两类远端挂载源均定位为**二等公民只读虚拟库**（不可加入联合书库，不提供阅读进度回传）：

- **同族 `MangaAlpha`（`kind = mangaalpha`）**：填写上游服务地址及认证凭据（支持 `api_key` / `bearer` / `basic`）。上游遵循三层礼貌授权：系统设置全局总开关默认关闭（关闭时 `/api/v1/mount/*` 返回 `403 REMOTE_MOUNT_DISABLED`），开启后主管理员默认可导出物理书库，普通子账号须在上游「用户管理」中为对应书库显式勾选 `can_mount`（详见 [用户管理与权限](/manual/admin/users)），并在物理书库卡片底部只读反向展示。支持增量游标快照（`/api/v1/mount/libraries/{id}/snapshot?cursor=`）与 SSE 实时事件同步，**阅读进度严格仅保存在下游本地**（不回推上游）；**唯一写回例外**是打开加密归档时将密码经每账号 `10 次/分钟` 限流直接代理转发至上游 `/api/v1/books/{id}/unlock` 并刷新本地页数，下游本地 0 落盘密码；单册 `/api/v1/books/{id}/file` 支持流式透传上游原文件（`HEAD /file` 0 拉图）；下游 `remote_ma` 书库**仅限下游主管理员可见**，禁止分配给普通子账号防止越权二次分发。内置 `X-MA-Instance-ID` 禁止自挂载与 `X-MA-Mount-Chain`（`<= 3` 跳）防环路阻断。
- **`Suwayomi`（`kind = suwayomi`）**：支持 `none` / `basic` / `simple_login`（Cookie 自动重登） / `bearer`（GraphQL JWT 自动刷新）四种鉴权，建库时选择挂载指定 `category:<id>` 或 `all` 全部在库漫画。扫库与后台低频轮询仅拉取纯元数据 GraphQL，**绝不提前调用 `fetchChapterPages`**；同一话多汉化组以 `[<scanlator>] <chapterName>` 无损共存；仅在读者真正翻阅某话时才触发拉页并写入本地 LRU 缓存；单册 `/api/v1/books/{id}/file` 走低优限速车道实时流式封装无压缩 `zip.Store` `.cbz`（`HEAD /file` 0 拉图）；自建 `suwayomi` 书库允许管理员在下游「用户管理」分配给普通子账号。
- **源站锚定网络安全（`NewPinnedOriginClient`）**：支持管理员显式配置局域网 NAS / Tailscale 内网地址（可选自签 TLS），同时永久封死 `169.254.0.0/16`、`fe80::/10` 云元数据段，跨主机或降级重定向自动阻断控制面并剥离媒体流中的认证头。

## CloudDrive2 实时变动订阅（`v4.5.1` 新增）

在「存储源」页底部新增默认折叠的 **CloudDrive2 实时变动订阅** 卡片：填写 CloudDrive2 服务地址与勾选了 `Push Messages` 权限的 API Token 后，可测试连接、自动查看 CD2 挂载点，并将 CD2 虚拟路径前缀映射到 MangaAlpha 中的目标物理书库（支持 `115`、`local` 与 `webdav` 物理书库，自动排除联合库并在入库后联动刷新所属联合库）。Token 保存在独立机密键永不回显，修改主机地址时强制重新输入以防凭据泄漏。完整配置、反代参数与事件边界请参见 [CloudDrive2 实时变动订阅指南](/guide/realtime-watch#clouddrive2)。

## 相关页面

- [实时文件监控与 CloudDrive2 指南](/guide/realtime-watch)
- [书库管理与定时流水线](/manual/admin/libraries)
- [系统设置与缓存字典](/manual/admin/settings)
- [联合库与架构原理](/reference/architecture)
- [官方 Android 客户端](/clients/android)
