---
title: 历史版本里程碑归档（v3.0.0 — v3.6.3）
description: MangaAlpha 自 v3.0.0「长夜」至 v3.6.3 的关键版本里程碑与发布说明归档。
---

# 历史版本里程碑归档（`v3.0.0` — `v3.6.3`）

<PageMetaBar role="所有用户" entry="历史版本" since="v3.0.0" />

本页汇总 MangaAlpha 自 `v3.0.0`「长夜」至 `v3.6.3` 的核心演进里程碑（最新正式版请查阅 [v4.10.0 更新日志](/changelog/v4.10.0)，近期版本见 [v4.9.0 更新日志](/changelog/v4.9.0)、[v4.8.0 更新日志](/changelog/v4.8.0)、[v4.7.2 更新日志](/changelog/v4.7.2)、[v4.7.1 更新日志](/changelog/v4.7.1)、[v4.6.0 更新日志](/changelog/v4.6.0)、[v4.5.1 更新日志](/changelog/v4.5.1)、[v4.5.0 更新日志](/changelog/v4.5.0)、[v4.4.3 更新日志](/changelog/v4.4.3)、[v4.4.2 更新日志](/changelog/v4.4.2)、[v4.4.1 更新日志](/changelog/v4.4.1)、[v4.4.0 更新日志](/changelog/v4.4.0)、[v4.3.0 更新日志](/changelog/v4.3.0)、[v4.2.0 更新日志](/changelog/v4.2.0)、[v4.1.0 更新日志](/changelog/v4.1.0)、[v4.0.0 更新日志](/changelog/v4.0.0)、[v3.9.0 更新日志](/changelog/v3.9.0)、[v3.8.4 更新日志](/changelog/v3.8.4)、[v3.8.3 更新日志](/changelog/v3.8.3)、[v3.8.2 更新日志](/changelog/v3.8.2)、[v3.8.1 更新日志](/changelog/v3.8.1)、[v3.8.0 更新日志](/changelog/v3.8.0) 与 [v3.7.0 更新日志](/changelog/v3.7.0)）。完整发行包、`SHA256SUMS` 与逐版本细节可在 [GitHub Releases 列表](https://github.com/xJogger/MangaAlpha/releases) 查阅。

## `v3.6.3` — 详情页加速与双层安全封面缓存

针对公网访问场景全面优化网页端漫画详情页（`/series/{id}` 与 `/book/{id}`）的加载速度与带宽占用，同时保持多用户权限与 NSFW 内容隔离：

- **静态前端 `ETag` / `304` 与双层安全封面缓存**：嵌入式前端静态资源（`/ui/app.js`、`/ui/app.css` 等）与 SPA 入口补齐内容哈希 `ETag` 与 `If-None-Match` 条件校验；系列与单卷真实封面引入双层缓存：携带服务端核验作用域 `?u=<userId>&v=<coverVer>`（且非 NSFW 显示账号）返回 `private, max-age=300, must-revalidate` + `ETag`，未带作用域或开启 NSFW 显示账号返回 `private, no-cache` + `ETag`，占位图与正文页保持 `private, no-store`。
- **离线导入封面 `420px` 缩略图派生**：从离线元数据导入的大尺寸原始封面经 `/thumbnail` 输出时，按需派生并缓存最长边 `420px` 的 JPEG 缩略图（受有界并发与单飞去重保护，不修改原文件）。
- **消除详情页串行 RTT 瀑布流**：站内跳转复用有效会话状态（保留 `X-FK115-User-Id` `409` 校验），冷启动优先读取本地显示偏好并在后台同步，并行预拉封面，维护任务列表改为非阻塞加载。
- **大系列详情分页与维护统计懒加载**：`/admin/api/series/{id}/detail` 支持 `booksLimit` / `booksOffset` / `booksOnly` / `includeMaint` / `maintOnly`；网页详情首屏仅拉取前 `60` 卷及服务端计算的总卷数、总大小与 `startTarget` 续读目标。
- **升级说明**：支持从 `v3.6.2` 原地覆盖升级，无新增数据库迁移；Android 正式包 **`versionCode=3060399`**。

## `v3.6.2` — 元数据自动方向、抗摩尔纹重采样与 `/load-status`

补齐元数据驱动的自动翻页方向，为 Android 原生阅读器接入高质量降采样与实时加载进度提示：

- **元数据自动左翻 / 右翻与 Koharia 联动**：系列阅读方向 `readingDirection` 支持 5 档语义（`""`、`RIGHT_TO_LEFT`、`LEFT_TO_RIGHT`、`VERTICAL`、`WEBTOON`）及 `readingDirectionLock` 锁定字段（兼容 `null` 清空与 Koharia 自动方向识别，响应头附带 `X-FK115-Reading-Direction-Explicit: 1`）；首次升级幂等重置历史未锁定的伪默认 `LEFT_TO_RIGHT` 并纯本地基于已落库 Bangumi 强信号自动回填方向；阅读器统一按「单系列手动覆盖 > 服务端显式方向 > 全局默认 / 自动条漫」三级优先级生效。
- **Android 原生阅读器 `stb_image_resize2` 抗摩尔纹重采样**：引入官方 MIT `stb_image_resize2.h` v2.51（`libmangaresample.so`，满足 16 KB ELF 页对齐与 `zipalign -P 16`），支持 4 档缩放采样：**Mitchell（默认）/ 区域平均 / Catmull-Rom / Lanczos3**，放大手势无缝交接 SSIV 原图区域解码。
- **Android 原生阅读器 `/load-status` 实时进度**：开书与慢加载页接入 `/api/v1/books/{id}/load-status[?page=N]` 轮询与 OkHttp 字节进度回调，实时展示数据来源、阶段与已下载字节/百分比。
- **升级说明**：支持从 `v3.6.1` 原地升级；Android 正式包 **`versionCode=3060299`**。

## `v3.6.1` — 阅读器稳定性与 SQLite `517` 锁根治

专注修复网页与官方 Android 原生阅读器的核心阅读稳定性问题，以及高并发取消请求触发的读快照锁冲突：

- **网页阅读器防切标签重载与防进度倒退**：切回标签页静默比对设置不卸载视图；消费一次性 `START` 定位状态；视口实时跟踪页码并在离页时串行落库，新增 `book_progress_write_order` 单标签页写序保护防止迟到写入覆盖新进度；修复无痕模式下页图请求推断进度写入。
- **Android 原生阅读器黑屏与通道分离修复**：条漫加载提示改为视口内浮动定位，分页模式补齐相邻页保活与 `STRETCH` 除零 / OOM 兜底，失败重试先驱逐坏缓存并校验 `Content-Length`；拆分为高优可见页与低优后台预取通道，翻页立即取消过时预取；前台可见页瞬态 `502`/`503` 静默自动重试 1 次。
- **卷末过渡页恢复点击翻页与「阅读下一卷」按钮**：解除过渡页对点击翻页与音量键的屏蔽，新增「阅读下一卷」「阅读上一卷」操作按钮。
- **服务端预取限流与 SQLite `517` 锁根治**：升级 `modernc.org/sqlite` 至 `v1.42.2` 修复客户端取消请求（`499`）泄漏 `SELECT` 残留 WAL 读快照导致 `SQLITE_BUSY_SNAPSHOT (517)` 的问题；跳过客户端显式预取的二次预取；关键写入事务接入 `RetryOnBusy` 整事务重试。
- **升级说明**：支持从 `v3.6.0` 原地升级；新增增量表 `book_progress_write_order`；Android 正式包 **`versionCode=3060199`**。

## `v3.6.0` — 官方 Android 双模式客户端、单篇详情与 Bangumi 卷话追踪

- **官方 Android 双模式客户端与 Mihon 原生阅读器**：引入远端连接模式与本机内嵌服务双架构，集成基于 Mihon `v0.21.3` 适配的 Compose 原生阅读器（支持分页、条漫、裁边、双页拆分/配对、色彩滤镜与加密包解锁，设置保存于 `android.reader.*`），支持应用内 `SHA256SUMS` 校验覆盖更新。
- **Komga `booksMetadata` 聚合与单篇一体化详情**：新增 `series_books_metadata` 与 `series_book_tags` 汇总分卷作者、标签、最早有效发行日与按卷序首个非空简介；单册单篇（One-shot）在原 `/series/{id}` 提供系列与单卷一体化详情及同事务编辑。
- **网页书架与后台改进**：书架将高级筛选收进可展开区域；新增书库改为弹窗填写；多源刮削运行记录统一收口至任务页。
- **Agent 扩展元数据查询、绑定与刮削**：`/api/agent/v1` 新增扩展数据源与书库源链只读发现、脱敏候选与绑定查询、批量更新及多源顺延刮削调度（写入 `match_origin = 'agent'`）。
- **Bangumi 单向卷与话进度同步**：在至少一卷或一话标记已读完（`completed = true`）后，分别计算并向前更新 Bangumi 收藏的卷进度（`vol_status`）与话进度（`ep_status`）。

## `v3.5.0` — 纯 Go 双层 PDF 阅读、单文件自升级与 Bangumi v6

- **默认纯 Go 双层 PDF 阅读与按需流式读取**：全存储源（115 / 本地与 SMB / WebDAV）支持扫描 `.pdf`；尾部交叉引用按需定位并支持交错 `/Pages` 树懒定位；单图扫描页优先直抽原始 JPEG / `FlateDecode` / `CCITTFaxDecode`，复杂页与空用户密码加密 PDF 由内嵌 `go-pdfium` + `wazero` 实例池渲染（长边上限 `2200px`，落盘 `cache/pdf-pages`），继续维持 `CGO_ENABLED=0` 纯 Go 构建（体积增加约 `15 MB`），随包分发 `docs/licenses/pdf/` 许可声明。
- **单文件服务端自升级**：支持独立二进制、Unix `symlink_current` 目录与 Windows 托盘版一键检测、校验 `SHA256SUMS`、可选备份 `fake-komga-115.db` 后原子自升级重启；自动识别 Docker（`/.dockerenv` / `FK115_IN_DOCKER`）及只读目录并退避禁用。
- **Bangumi 离线索引 v6、番外匹配与单卷绑定**：离线索引升级至 v6 关系结构（含单行本与番外关联），支持旧版自动升级与差量回填；单卷详情页新增系列范围 `tankobon` / `related` / `parent` 搜索、绑定与解绑。
- **联合库 One-shot 原地重分组与并发加固**：支持编辑联合库 One-shot 规则或 `_oneshots` 目录名后原地重分组并无损保留进度与元数据；批量栏改为「全选」原子批量提交；默认 `busy_timeout` 提至 `30000ms`；超过 `1000` 项变更的联合库刷新自动分块短事务写入；`scanner.Manager` 纳入 `trigger_type='union_refresh'` 串行去重队列；任务页展示存储源徽章与「合并刷新」徽章。
- **升级说明**：支持原地升级（新增 `metadata_sources.import_covers_auto` 等迁移）；Android 正式包 **`versionCode=3050099`**。

## 早期 `v3` 关键基础里程碑与历史脉络

以下里程碑均来自仓库文档中记录的核心架构演进节点（完整早期 Release 记录请以 [GitHub Releases](https://github.com/xJogger/MangaAlpha/releases) 为准）：

- **`v3.2.1` — 防 SSRF 网络客户端与透明代理 Fake-IP 兼容**：针对元数据市场、离线包下载、在线补全与外部封面代理引入统一防 SSRF 客户端，拦截内网字面量与主机名并阻断 DNS Rebinding，同时原生兼容路由器标准透明代理 Fake-IP（`198.18.0.0/15`、`fc00::/18`）并跳过 `0.0.0.0` / `::` 屏蔽占位地址。
- **`v3.2` — 声明式元数据市场与离线 Sidecar 引擎**：新增 `mangaalpha-repo-v1`（`repo.json`）元数据市场订阅、纯 Go 流式解压（`.zst` / `.gz` / `.zip`）、只读 Sidecar（FTS5 + SHA-1 指纹召回）引擎（支持 `mangaalpha_meta_v1`、`gallery_v1`、`tag_translation_text_v1` 与社区脱敏映射包 `mangaalpha_mapping_v1`）以及每顶层书库多源顺延链。
- **`v3.0.0`「长夜」— v3 现代多源与多用户分权架构基座**：确立纯 Go 无 CGO 多存储源统一书库（115 / 本地与 SMB / WebDAV / 分层联合库）、1 主管理员 + N 普通用户 `UserScope` 权限隔离、内置简体中文阅读器（基于 `Suwayomi-WebUI` 纯 REST 宿主适配与浏览器端自动裁切白边）、Bangumi 离线索引中心与 AI Agent 管理接口（`/api/agent/v1`）。
- **`v2.3.0` — 品牌与发布产物统一**：GitHub Release 服务端归档与二进制名称统一为 `mangaalpha`（`mangaalpha.exe`），Docker 镜像 `blacktal/fake-komga-115`、`FK115_*` 环境变量与既有默认数据路径保持兼容不变。
- **`v1.x → v2` 不兼容升级节点**：引入管理员强制设密、移除外部 CORS 跨域白名单并改用内置同源书架与阅读器，同时 100% 保留原有 `v1.x` 的 115 书库 ID、系列记录、阅读进度、归档索引与封面缓存。

## 相关页面

- [v4.10.0 正式版更新日志](/changelog/v4.10.0)
- [v4.9.0 正式版更新日志](/changelog/v4.9.0)
- [v4.8.0 正式版更新日志](/changelog/v4.8.0)
- [v4.7.2 正式版更新日志](/changelog/v4.7.2)
- [v4.7.1 正式版更新日志](/changelog/v4.7.1)
- [v4.6.0 正式版更新日志](/changelog/v4.6.0)
- [v4.5.1 正式版更新日志](/changelog/v4.5.1)
- [v4.5.0 正式版更新日志](/changelog/v4.5.0)
- [v4.4.3 正式版更新日志](/changelog/v4.4.3)
- [v4.4.2 正式版更新日志](/changelog/v4.4.2)
- [v4.4.1 正式版更新日志](/changelog/v4.4.1)
- [v4.4.0 正式版更新日志](/changelog/v4.4.0)
- [v4.3.0 正式版更新日志](/changelog/v4.3.0)
- [v4.2.0 正式版更新日志](/changelog/v4.2.0)
- [v4.1.0 正式版更新日志](/changelog/v4.1.0)
- [v4.0.0 正式版更新日志](/changelog/v4.0.0)
- [v3.9.0 正式版更新日志](/changelog/v3.9.0)
- [v3.8.4 正式版更新日志](/changelog/v3.8.4)
- [v3.8.3 正式版更新日志](/changelog/v3.8.3)
- [v3.8.2 正式版更新日志](/changelog/v3.8.2)
- [v3.8.1 正式版更新日志](/changelog/v3.8.1)
- [v3.8.0 正式版更新日志](/changelog/v3.8.0)
- [v3.7.0 正式版更新日志](/changelog/v3.7.0)
- [升级与迁移](/guide/upgrade-and-migration)
- [系统架构与性能优化](/reference/architecture)
- [元数据仓库与格式规范](/reference/metadata-spec)
