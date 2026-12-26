---
title: "Kobo 无线同步与 /kobo-send 推送"
description: "在 MangaAlpha 个人中心（/account#kobo）配置 Kobo 设备无线书库同步（19 款 KCC 预设、x-kobo-devicemodel 自动识别、纯 Go KePub 转换与拆页映射），并使用 /kobo-send 推送 EPUB 电子书。"
---

# Kobo 无线同步与 `/kobo-send` 推送

<PageMetaBar role="所有已登录用户" entry="/account#kobo · /kobo-send" since="v3.7.0" />

MangaAlpha `v3.7.0+` 内置纯 Go Kobo 无线书库同步与个人电子书推送能力：你可以直接用 Kobo 原生系统浏览并下载书库漫画（ZIP / RAR / PDF 自动转 KePub，库内 `.epub` / `.kepub.epub` 默认原样流式直传），或通过 `/kobo-send` 推送个人电子书，并在 Kobo 与网页 / Android 客户端之间双向同步阅读进度与未读重置。

::: tip 常规 Kobo 同步只需修改一行配置
大多数已经激活登录过 Kobo 官方账号的设备，**只需要在 `Kobo eReader.conf` 中修改 `api_endpoint` 即可正常同步**，完全无需折腾固件补丁。如确有离线屏蔽官方网络检查需求，请另行阅读带有风险提示的 [实验进阶：Kobo 离线兼容与 `kobopatch`](/manual/account/kobo-offline-patch)。
:::

---

## 一、Kobo 原生无线书库同步（`/account#kobo`）

### 1. 创建设备与同步链接安全

1. 打开「账号设置 → 我的设备与连接 → Kobo 无线书库同步设备（`/account#kobo`）」（个人接口 `/admin/api/me/kobo/*`），展开默认收起的 **「新增 Kobo 设备」** 折叠栏创建一台 Kobo 设备（支持同一账号下管理多台设备）。
2. 服务端会生成类似 `https://<你的域名>/kobo/<token>` 的专属同步地址。
   - **安全隔离**：`kobo_devices.token_hash` 仅以 `SHA-256` 摘要形式存库；若发现链接泄露或更换设备，可随时在设备卡片点击 **「重新生成同步链接」** 轮换令牌，或停用/删除设备；停用账号会即时拒绝同步；
   - **头信息保护**：`/kobo/{token}/*` 全部响应固定携带 `Cache-Control: private, no-store` 与 `Referrer-Policy: no-referrer`。

### 2. 19 款 KCC 预设机型与自动识别

为让漫画图像精准适配不同代际 Kobo 墨水屏的分辨率、旋转与灰阶/彩墨特性：
- 创建或编辑设备时，可从内置的 **19 款黑白 / 彩墨 KCC（Kindle Comic Converter）预设机型** 中选择，或手动填写自定义宽高分辨率及转换选项（裁边、宽幅双页切分/旋转/保留、Gamma 调节、彩墨防彩虹纹等）。
- 当 Kobo 设备实际发起第一次同步请求后，服务端会自动解析请求头 **`x-kobo-devicemodel`** 识别真实机型名称，并在网页设备卡片提供 **「一键采用」** 推荐预设。

<ThemedShot id="web-account-kobo" caption="在 /account#kobo（「我的设备与连接」卡片下半部分）配置多台 Kobo 设备的机型预设、阅读方向、宽幅双页切分与同步筛选。" />

- **① Kobo 无线书库同步设备分区**：位于「我的设备与连接」统一卡片内，管理当前账号下的所有 Kobo 设备、轮换同步链接或展开底部「新增 Kobo 设备」折叠表单；卡片右上角同时提供前往「发送到 Kobo」（`/kobo-send`）的快捷入口。
- **② 转换与同步设置折叠栏**：展开单台设备的设置折叠栏，可选择 19 款内置 KCC 预设机型（如彩色墨水屏 `Kobo Libra Colour (1264 × 1680)`）或调整阅读方向、宽幅双页处理、Gamma、裁边、彩墨消彩虹纹与「仅同步未读/在读（读完自动移除）」。

### 3. 在 Kobo 上填入 `api_endpoint`

1. 确保 Kobo 已连接官方网络完成**首次激活与官方账号登录**。
2. 通过 USB 将 Kobo 连接电脑，在隐藏目录中找到配置文件：
   ```text
   .kobo/Kobo/Kobo eReader.conf
   ```
3. 找到 `[OneStoreServices]` 配置段，修改或添加 `api_endpoint`（保留设备原有的账号字段不要删除）：
   ```ini
   [OneStoreServices]
   api_endpoint=https://manga.example.com/kobo/<你的设备令牌>
   ```
4. 安全弹出 USB，在 Kobo 上点击「同步」。

::: warning 公网反代必查事项
- 同步地址前缀自动跟随反向代理透传的 `Host` 与 `X-Forwarded-Proto`（若反代未正确透传，也可由管理员在后台系统设置指定 `kobo_base_url`）。
- 首次下载大卷漫画会按需触发 KePub 转换，请确保反代 `/kobo/` 读/写超时不小于 `300s`，并在反代日志中关闭或脱敏 `/kobo/` 记录，避免泄漏路径中的令牌。详见 [公网反向代理与 HTTPS](/guide/reverse-proxy)。
:::

### 4. 勾选同步范围与「仅同步未读」

- **勾选同步内容与远端流量确认提示（`v4.10.0` 新增）**：前往个人 [收藏夹](/manual/bookshelf/collections-and-history)（`/collections`）或 **阅读列表（`/readlists`）**，在需要推送到 Kobo 的列表勾选 **「同步到 Kobo（`koboSync`）」**。若列表包含或新加入非本地/SMB 远端源作品（`115` / `webdav` / `gdrive` / `remote_ma` / `suwayomi` 及含远端成员的联合库），系统会自动弹出远端流量确认框（可勾选「以后不再提示」），纯本地/SMB 物理库不弹打扰。
- **仅同步未读/在读（`unreadOnly`）**：在 Kobo 设备配置中勾选此项后，一旦某卷漫画被标记为「已读完」，下次同步时会自动从 Kobo 设备移除，自动释放机身存储。
- **游标增量与重放**：`/kobo/{token}/v1/library/sync` 支持每次 **`100` 条** 的游标分页（`x-kobo-synctoken` / `x-kobo-sync: continue`），无游标时自动执行全量重放。
- **设备端「从我的书籍中移除」回写、防诈尸与一键恢复（v4.5.0 新增）**：在 Kobo 设备上长按移除已同步书籍时，服务端经 `DELETE /v1/library/{RevisionId}`（幂等 `204` 防卡同步队列）按单设备持久化屏蔽记录（`kobo_device_dismissed_items`），后续修改转换参数或触发全量同步均不会将已删书籍重新推回设备；把作品重新加入已开启 `koboSync` 的收藏夹或阅读列表时自动解封本次新增条目（绝不误伤存量已屏蔽卷），也可随时在 `/account#kobo` 设备卡片查看已移除数量并单本或全部一键恢复。
- **13 位短编号轻量化同步（`v4.7.1`）**：新入库单册直接使用 13 位短编号同步，存量旧书保持原有同步别名不变，已绑定的 Kobo 真机升级后 **0 重下**。

### 5. 纯 Go KePub 转换引擎与拆页进度双向映射

- **零隐式拆包与滑窗预转换（v4.4.0 升级）**：浏览列表与只读同步时绝不拆包；当用户往 Kobo 关联收藏夹/阅读列表加书、Kobo 上报读完当前卷（默认启用 `kobo_auto_preconvert_enabled`，按未读优先自动预转前 `10` 卷，严格控制在缓存上限 `50%` 以内且为首卷保底），或用户手动点击「预先转换」/ Kobo 实际下载某本漫画时，后台 `internal/kobo` 以纯 Go 将 ZIP / RAR 或 PDF（调用 `RenderPDFPages` 批量渲染）按设备参数处理并封装为 **EPUB3 固定版式（EPUB3FL / `pre-paginated`）** KePub，实现满屏无白边阅读，并向 Kobo 书架同步完整系列（Series）与卷号元数据。
- **队列与缓存**：后台默认按 **`1 QPS`**（`kobo_convert_qps=1`）队列处理预转换；设备在线下载触发转换时可**即时提权抢占**；成品缓存于 `<DataDir>/kobo-cache/`，按 **`10 GiB`**（`kobo_cache_max_gib=10`）LRU 自动淘汰。
- **拆页进度双向映射（`kobo_comic_page_maps`）**：若宽幅双页在转 KePub 时被切分为左右两页，转换引擎会将原始页码与 KePub 切分页的映射关系持久化至 `kobo_comic_page_maps`，在 Kobo、网页阅读器与 Android 客户端之间精确双向换算阅读百分比、章节位置以及 `book_read_progress_tombstones` 未读重置状态。

---

## 二、发送到 Kobo（`/kobo-send`）EPUB 推送与配额

由于主书库扫库不包含流式电子书，MangaAlpha 专门提供了个人 **`/kobo-send`** 上传推送通道（后端接口 `/admin/api/kobo-send`）：

1. **访问入口**：从 `/account` 页头导航或「Kobo 书库同步」卡片点击打开 `/kobo-send` 页面。
2. **上传与转换**：支持上传 **`.epub`** 与 **`.kepub.epub`** 文件，并可指定推送到**本人名下全部设备**或**指定 Kobo 设备**。服务端以纯 Go 解析 HTML 并注入 `koboSpan` 标签、提取书名/作者元数据与封面后规范打包为 KePub，原上传文件隔离保存于 `<DataDir>/kobo-uploads/`（新记录存相对路径，支持跨盘与容器搬家）。
3. **默认配额与清理**：
   - 默认单本上传上限：**`200 MiB`**（`kobo_upload_max_book_mib=200`；若走 Nginx / Caddy 反代，请确保 `/admin/api/kobo-send/upload` 请求体上限不小于 `210m`）；
   - 默认单用户总配额：**`5 GiB`**（`kobo_upload_user_quota_gib=5`）；
   - 在 `/kobo-send` 页面删除已上传电子书后，系统会在 Kobo 下次同步时自动从设备端下架移除该书目，并立即释放对应用户的上传配额。

---

## 三、相关系统配置参数（管理员后台）

| 配置键 | 当前默认值 | 作用范围与说明 |
| --- | --- | --- |
| `kobo_convert_qps` | `1` | 后台预转换队列每秒处理速率（实时下载可抢占） |
| `kobo_cache_max_gib` | `10`（`GiB`） | `<DataDir>/kobo-cache/` 定版 KePub LRU 缓存容量上限 |
| `kobo_auto_preconvert_enabled` | `true` | `v4.4.0` 起默认开启：加书或设备完读时后台自动预转未读前 `10` 卷（限缓存 `50%` 以内且首卷保底，可随时关闭） |
| `kobo_upload_max_book_mib` | `200`（`MiB`） | `/kobo-send` 单本 EPUB 上传大小上限 |
| `kobo_upload_user_quota_gib` | `5`（`GiB`） | `/kobo-send` 每位用户累计上传空间配额 |
| `kobo_base_url` | 空（自动由请求头推断） | 显式覆盖生成 Kobo 同步链接、封面与下载 URL 的外部 HTTPS 根地址 |
| `kobo_offline_compat_enabled` | `true` | Kobo 离线兼容模式开关（`v4.1.0` 起默认开启，可随时在后台关闭） |
| `kobo_compat_host` | 空（本机自给自足桩） | 开启离线兼容时的可选外部兼容主机（如 `https://kb.malpha.cc`） |

更多 Kobo 设备使用技巧与排障请参考 [Kobo 同步专题](/clients/kobo)。
