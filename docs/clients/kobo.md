---
title: Kobo 同步与 /kobo-send 专题
description: MangaAlpha v3.7.0 Kobo 原生 Store Sync 协议、纯 Go KePub 漫画/PDF 转换引擎、19 款 KCC 预设机型识别、/kobo-send EPUB 推送与缓存配额说明。
---

# Kobo 同步与 `/kobo-send` 专题

<PageMetaBar role="所有用户" entry="/account#kobo · /kobo-send" since="v3.7.0" />

MangaAlpha `v3.7.0` 内置原生 Kobo Store Sync 兼容服务与纯 Go KePub 转换引擎（`internal/kobo`），无需额外安装第三方转码脚本或外部 KCC 进程，即可将收藏夹、阅读列表中的漫画/PDF 与个人上传的 EPUB 无线推送至 Kobo 设备，并实现双向页级进度同步。

## 1. 设备绑定与 Store Sync 同步协议

### 按账号管理 Kobo 设备

用户可在个人页面「[账号设置 → Kobo 书库同步](/manual/account/kobo-sync)」（`/account#kobo`）创建与管理名下多台 Kobo 设备：

- **令牌安全存储**：每台设备生成独立的同步链接 `/kobo/{token}`，数据库表 `kobo_devices` 仅保存同步令牌的 `SHA-256` 摘要，不存明文；用户可随时点击重新生成链接以轮换令牌，停用账号时会即时拒绝关联令牌访问。
- **隐私与缓存安全响应**：所有 `/kobo/{token}/...` 路由响应固定携带 `Cache-Control: private, no-store` 与 `Referrer-Policy: no-referrer`，服务端请求与错误日志会自动将路径中的真实密钥脱敏为 `/kobo/{token}`。
- **外部地址与反向代理配置**：公网部署通过 HTTPS 反向代理时，需正确透传 `Host` 与 `X-Forwarded-Proto`，或在管理员系统设置中显式填写 `kobo_base_url`（默认 `""` 自动推导），确保下发给设备的封面与下载链接为有效的 `https://...` 地址；由于大卷按需转换耗时较长，建议反代对 `/kobo/` 设置至少 `300s` 读/写超时并关闭包含路径令牌的访问日志（详见 [反向代理指南](/guide/reverse-proxy)）。

### 同步范围与游标分页协议

- **书单同步开关（`koboSync`）与远端流量确认提示（`v4.10.0` 新增）**：在网页端任意「收藏夹」或「阅读列表」开启「同步到 Kobo（`koboSync`）」或向已开启同步的书单添加作品/单册时，若涉及任意非本地/SMB 远端存储源（`115` / `webdav` / `gdrive` / `remote_ma` / `suwayomi` 或含远端物理层的联合库），界面会弹出远端流量确认框提示同步与转换将触发远端拉取（支持勾选「以后不再提示」）；纯本地/SMB 书库静默通过不打扰。
- **仅同步未读/在读**：支持为设备开启「仅同步未读/在读（完读自动移除）」，已标记完读的卷会在后续同步时自动从设备书架清理。
- **游标增量同步、系列元数据聚合、设备端删书防诈尸与 13 位短编号轻量化**：`/kobo/{token}/v1/library/sync` 遵循 Kobo Store Sync 协议，采用 **`100` 条游标分页**（通过 `x-kobo-synctoken` 游标与 `x-kobo-sync: continue` 响应头分段拉取），并在未携带游标时支持稳定的全量重放；`v4.4.0` 补齐 Kobo 书架系列（Series）与卷号元数据，使 Kobo 原生「系列」标签准确聚合多卷漫画；`v4.5.0` 补齐 `DELETE /v1/library/{RevisionId}` 幂等 `204` 回写与按单设备持久化屏蔽记录（`kobo_device_dismissed_items`），在 Kobo 上移除书籍后改转换参数或全量重同步均不再诈尸重推，重加同步书单自动解封新增条目，并可在 `/account#kobo` 查看与单本/全部恢复；`v4.7.1` 起新入库单册直接使用 13 位短编号同步，存量旧书保持原有同步别名不变，**已绑定的 Kobo 真机升级后 0 重下**。

## 2. 预设机型与设备自动识别

MangaAlpha 内置 **19 款黑白与彩色墨水屏 KCC 预设机型**，同时支持手动自定义屏幕分辨率：

- **自动识别请求头**：当 Kobo 设备连接 MangaAlpha 发起同步请求时，服务端解析请求头 `x-kobo-devicemodel` 自动识别当前设备的机型型号。
- **一键采用**：在 `/account#kobo` 设备配置面板中可直接查看识别到的机型并点击一键采用对应的屏幕分辨率与彩墨/黑白参数，避免手动查表填错像素尺寸。

## 3. 纯 Go KePub 转换引擎与双向进度映射

MangaAlpha 继续严守「零隐式拆包」承诺：在浏览收藏夹、只读同步或计算同步清单阶段绝不解压漫画归档；仅当用户主动点击「预先转换」、往 Kobo 同步书单加书/Kobo 上报完读触发后台滑窗预转换（可关闭），或 Kobo 设备实际触发下载时，才由 `internal/kobo` 以纯 Go 转换为定版 KePub（固定布局）。

### 漫画归档（ZIP / RAR）与 PDF 转换管线

- **输入来源与 EPUB3FL 满屏无白边（v4.4.0+）**：库内 `.epub` / `.kepub.epub` 默认原样流式直传 Kobo（保留原书固定版式与原图画质，开启省流同步时支持按图压缩重打包）；普通及可解锁的 ZIP / RAR 漫画归档与 PDF 文件（调用 `RenderPDFPages` 批量复用跨页渲染输出图像）自动转换为 **EPUB3 固定版式（EPUB3 Fixed-Layout / `pre-paginated`）** KePub，消除转换后漫画四周的白边，实现满屏铺满阅读。
- **图像处理能力**：按目标 Kobo 设备的黑白/彩墨与屏幕分辨率执行自动裁边、宽幅双页处理（切分、旋转或保留宽幅）、Gamma 调节、针对彩墨屏幕的防彩虹纹处理，以及 `v4.9.0` 新增的可选抗摩尔纹去网纹（`0..100`）与 16 级墨水屏抖动（`floyd16` / `bayer16`，黑白屏生效；默认关闭态与旧版 `ProfileHash` 逐字节一致零缓存失效）。
- **双向拆页进度映射（`kobo_comic_page_maps`）**：当宽幅双页被切分为两张单页后，Kobo 内的翻页页码与原漫画归档页码不再是 1:1 对应。服务端将每一页的切分映射持久化在 `kobo_comic_page_maps` 表中，确保 Kobo 设备与网页/Android 阅读器之间双向同步阅读百分比、章节位置及 `book_read_progress_tombstones` 未读重置墓碑时均能精确对齐。
- **原图封面独立通道**：Kobo 原生封面同步取图不受网页/第三方客户端缩略图的 `4s` 前台 / `20s` 后台预算约束。

## 4. `/kobo-send` EPUB 无线推送

对于独立下载的纯文字或排版电子书，无需经过漫画书库扫库即可无线发送到 Kobo：

- **独立入口**：从「账号设置（`/account`）」页头或「Kobo 书库同步」卡片打开 `/kobo-send` 页面（对应接口 `/admin/api/kobo-send/*`，按当前登录用户的 `UserScope` 隔离）。
- **自动封装 `koboSpan`**：支持上传 `.epub` 与 `.kepub.epub` 文件，并选择推送至本人名下的全部或指定 Kobo 设备。服务端以纯 Go 解析规范包结构、自动提取元数据与封面，并为正文 HTML 注入 `koboSpan` 标签转为标准 KePub 格式。
- **删除联动**：在 `/kobo-send` 页面删除已上传的电子书后，会在该设备下一次同步时自动从 Kobo 移除，并立即释放对应用户的上传配额。

<ThemedShot id="web-kobo-send" caption="「发送到 Kobo」（/kobo-send）支持直接上传 EPUB/KePub 电子书并管理已推送书目与个人空间配额。" />

- **① 个人上传配额进度条**：显示当前账号已使用的上传空间与 `5 GiB` 默认总配额比例（上方同时标示单本 `200 MiB` 上限）。
- **② EPUB / KePub 上传与设备选择表单**：选择或拖入 `.epub` / `.kepub.epub` 文件、勾选「自动转为 KePub 格式（推荐）」，并指定推送至本人名下全部或单台 Kobo 设备。

<details>
<summary>展开查看：手机端「发送到 Kobo」上传视图</summary>

<ThemedShot id="web-kobo-send-mobile" caption="手机端适配的 /kobo-send 页面可直接选择手机本地 EPUB 文件并推送到 Kobo。" />

</details>

## 5. 转换队列、缓存目录与配额

相关后台队列监控位于管理后台（`/admin/api/kobo/queue`，仅主管理员可访问），核心运行时参数由「[系统设置与缓存字典](/manual/admin/settings)」统一控制：

| 组件 / 参数 | 默认配置 | 存储路径 / 行为说明 |
| --- | --- | --- |
| 未读前 10 卷滑窗自动预转换（`kobo_auto_preconvert_enabled`） | `true`（默认开启，`v4.4.0+`） | 往 Kobo 关联收藏夹/阅读列表加书或设备上报完读时，后台自动按未读优先预转前 `10` 卷（严格控制在缓存上限 `50%` 以内且为首卷保底；绝不在只读同步或列表浏览时触发） |
| 后台转换队列速率（`kobo_convert_qps`） | `1` QPS | 手动「预先转换」与自动滑窗预转换统一进入后台限速队列平滑推进 |
| 设备下载实时提权抢占 | 自动启用 | 设备实际下载未缓存漫画时即时提权抢占预转换队列优先级，减少设备超时 |
| KePub 转换成品缓存 | `kobo_cache_max_gib = 10`（`10 GiB`） | 缓存在 `<DataDir>/kobo-cache/`，按 LRU 上限自动淘汰 |
| `/kobo-send` 单本上传上限 | `kobo_upload_max_book_mib = 200`（`200 MiB`） | 上传文件隔离存放于 `<DataDir>/kobo-uploads/`（`v3.7.0` 存 POSIX 相对路径支持搬家） |
| `/kobo-send` 单用户总配额 | `kobo_upload_user_quota_gib = 5`（`5 GiB`） | 按账号独立统计与限制，删除上传条目即时释放配额 |

## 6. 进阶：`kobopatch` 与未登录设备离线兼容

如果 Kobo 设备尚未完成或无法维持官方线上账号会话，自 `v4.1.0` 起系统已默认开启 `kobo_offline_compat_enabled`（默认 `true`，并支持选填 `kobo_compat_host` 外部兼容主机，未匹配辅助接口自动返回 `200 OK`；封面全分支统一输出 JPEG；`v4.7.1` 起新入库单册进一步轻量化为 13 位短编号同步，老书保持原别名零重下）。如需配合固件补丁向导进行进阶离线配置，请先阅读专项文档：

- **[Kobo 离线兼容与 kobopatch 进阶指南](/manual/account/kobo-offline-patch)**

## 相关页面

- [官方 KOReader 插件（支持 Kobo NickelMenu 一键直达）](/clients/koreader)
- [Kobo 同步账号配置](/manual/account/kobo-sync)
- [Kobo 离线兼容与 kobopatch 进阶指南](/manual/account/kobo-offline-patch)
- [系统设置与缓存字典](/manual/admin/settings)
- [后台任务与队列](/manual/admin/jobs)
- [反向代理与公网部署](/guide/reverse-proxy)
