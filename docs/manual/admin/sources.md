---
title: 存储源管理
description: MangaAlpha 支持的三类只读存储源接入规范：115 网盘开放平台授权与流式读取、本地目录/SMB 挂载直读与保护、多账号 WebDAV 接入及瞬断退避参数。
---

# 存储源管理

<PageMetaBar role="主管理员" entry="/admin" since="v2.0.0" />

MangaAlpha 通过统一存储抽象层将 **115 网盘**、**服务器本地 / SMB 挂载目录** 与 **WebDAV（CloudDrive2 / OpenList / NAS）** 汇入书库。无论接入哪种来源，服务端均严格遵守两项底层约束：

1. **全链路只读访问**：绝不向远程网盘或本地磁盘执行上传、删除、移动或重命名操作，保证漫画源文件完整安全。
2. **零隐式拆包**：目录扫描与书架浏览阶段仅获取文件名、目录层级、文件大小与修改时间，绝不提前打开或下载漫画归档内部字节；仅当读者实际翻页阅读、管理员显式触发维护任务或主动触发 Kobo KePub 转换时才按需读取。

## 存储源能力对照

| 存储源 | 类型标识 | 读取方式 | Range 缓存 | 核心保护机制 |
| --- | --- | --- | --- | --- |
| 115 网盘 | `115` | 115 Open API `downurl` + HTTP `Range` | 启用（按 `range_block_size` 分块） | 请求限速、`downurl` TTL 缓存、空根目录防误删、非 Range 返回 `501` |
| 本地 / SMB | `local` | `*os.File` 原生 `io.ReaderAt` 随机直读 | 自动跳过（免分块写盘） | 复用 `DirEntry.Info()` 降 `stat` 开销、忽略垃圾文件、空挂载点防误删 |
| WebDAV | `webdav` | `PROPFIND` + HTTP `Range` 流式读取 | 启用（按 `range_block_size` 分块） | 令牌桶限速、瞬断 / `429` / `5xx` 退避重试、重定向保留 Range、空根保护 |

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

## CloudDrive2 实时变动订阅（`v4.5.1` 新增）

在「存储源」页底部新增默认折叠的 **CloudDrive2 实时变动订阅** 卡片：填写 CloudDrive2 服务地址与勾选了 `Push Messages` 权限的 API Token 后，可测试连接、自动查看 CD2 挂载点，并将 CD2 虚拟路径前缀映射到 MangaAlpha 中的目标物理书库（支持 `115`、`local` 与 `webdav` 物理书库，自动排除联合库并在入库后联动刷新所属联合库）。Token 保存在独立机密键永不回显，修改主机地址时强制重新输入以防凭据泄漏。完整配置、反代参数与事件边界请参见 [CloudDrive2 实时变动订阅指南](/guide/realtime-watch#clouddrive2)。

## 相关页面

- [实时文件监控与 CloudDrive2 指南](/guide/realtime-watch)
- [书库管理与定时流水线](/manual/admin/libraries)
- [系统设置与缓存字典](/manual/admin/settings)
- [联合库与架构原理](/reference/architecture)
- [官方 Android 客户端](/clients/android)
