---
title: 系统架构与性能优化
description: MangaAlpha 纯 Go 无 CGO 架构、核心 SQLite 表与 WAL 并发控制、双层 PDF 管线、冷开书加速、无 sqlite_stat1 索引护栏、groupedShelfCache 与静态资源预压缩体系。
---

# 系统架构与性能优化

<PageMetaBar role="开发者与架构师" entry="内部架构" since="v3.0.0" />

MangaAlpha 服务端与桌面端采用 **100% 纯 Go（`CGO_ENABLED=0`）** 自包含架构，无系统动态库运行时依赖。客户端覆盖浏览器 SPA、`/eink`、`/reader/*`、官方 Android 客户端、Kobo、第三方 Komga 客户端、KOReader OPDS 与 AI Agent。

## 1. 总体数据与请求流

```text
浏览器（/ · /eink · /history · /reader/* · /kobo-send · /account · /admin） · 官方 Android · Kobo · Mihon / Koharia · KOReader (OPDS) · AI Agent
       │  Session Cookie / HTTP Basic Auth / Bearer & X-API-Key / Kobo Token
       ▼
internal/httpserver (authMiddleware + UserScope RBAC + SPA + /eink + /reader + /kobo/* + /kobo-send + /admin/api + /api/agent/v1 + /api/v1,/v2 + OPDS)
       ├── SQLite 主库（WAL + _txlock=immediate；多用户、书库/联合库、FTS5、进度/墓碑、Kobo 同步与页映射）─ internal/database
       ├── 繁简与日文异体字折叠字表（OpenCC 4,543 组） ─────────────────── internal/cjk
       ├── Bangumi 离线索引库 + 实时授权客户端 + 代理 + 单向追踪器 ──────── internal/bangumi
       ├── 多源元数据市场、纯 Go 流式解压、只读 Sidecar、映射包与 SSRF 防护 ─ internal/extmeta
       ├── 蜂窝计量网络守卫（控制远程离线包手动确认与定时跳过） ─────────── internal/netguard
       ├── 多源递归扫描器（含 115 / 本地与 SMB / WebDAV 空根目录保护） ──── internal/scanner
       ├── 单库与联合库自动化定时流水线 ────────────────────────────────── internal/pipeline
       ├── 统一归档读取器（ZIP / RAR / PDF 按页流式与批量渲染） ────────── internal/archive
       │     ├── 115 Open API（downurl + Range 分块缓存） ─────────────── internal/oneonefive + internal/cache
       │     ├── WebDAV（令牌桶限速 + HTTP Range + 分块缓存） ─────────── internal/webdav + internal/cache
       │     └── Local / SMB FS（*os.File 原生直读，跳过 Range 缓存） ─── internal/localfs
       ├── Kobo 同步规划、纯 Go KePub 转换引擎、QPS 队列与 LRU 缓存 ────── internal/kobo
       ├── 系列封面（外部源 / Bangumi 懒加载缓存与首卷回退） ────────────── internal/thumbnail
       ├── 单部/系列归档维护、全平台脱敏诊断与 24h 跨平台更新检测 ───────── internal/maintenance + diagnostics + updater
       └── Android 客户端本机模式（gomobile bind + SAF + 蜂窝桥接 + 局域网）─ mobile + android
```

### 核心铁律：零隐式拆包与按需流式

**扫库只读目录与文件名，初始元数据与封面只从离线数据库与已缓存数据获取；严禁在启动、扫库、离线元数据刮削、书架/详情浏览或 Kobo 同步清单计算过程中隐式打开或读取任何漫画归档内部字节（包括本地与 SMB 挂载书库）。** 归档内部信息（页表索引、`ComicInfo.xml`、归档首图封面、KePub 转换等）仅在读者实际打开阅读、管理员显式触发维护任务、用户主动触发 Kobo 转换或显式开启可选定时项时才按需读取并缓存。

## 2. 纯 Go（`CGO_ENABLED=0`）技术栈

| 组件 | 上游项目 / 选型 | 用途 |
| --- | --- | --- |
| SQLite 引擎 | `modernc.org/sqlite`（`v1.42.2`） | 纯 Go 无 CGO SQLite 运行时与 FTS5 支撑 |
| Zstandard 解压 | `klauspost/compress/zstd` | 纯 Go 流式解压外部离线 SQLite 元数据包 |
| RAR 解码 | `nwaples/rardecode` | 纯 Go RAR4 / RAR5（含 `-p` / `-hp` 加密包）按页流式读取 |
| HTTP 路由 | `go-chi/chi` | REST、Komga API、OPDS、Kobo 与管理接口路由 |
| PDF 复杂渲染 | `go-pdfium` + `wazero` + PDFium | WebAssembly 沙箱内纯 Go 渲染图文/矢量/权限加密 PDF 页面 |
| CJK 折叠字表 | OpenCC 开源词典（4,543 组） | 繁简与日文异体字统一检索归一化 |

## 3. 核心 SQLite 表与 WAL 并发防锁库

### 核心数据表族

- **鉴权与用户隔离**：`auth_admin`、`users`（含 `low_bandwidth_mode`）、`user_devices`（按账号电纸书设备注册）。
- **书库与联合库**：`libraries`、`union_layers`、`union_series_sources`、`union_book_sources`、`series`、`books`、`series_metadata`、`book_metadata`、`series_books_metadata`、`series_book_tags`。
- **索引、缓存与同步状态**：`zip_indexes`（含版本化归档页表与 PDF 索引）、`cache_entries`、`book_read_progress_tombstones`（90 天墓碑）、`book_progress_write_order`（单标签页写序保护防进度倒退）、`shelf_revision`（跟踪 `catalog` 与 `progress` 修订号及 `bulk_mode` 标志）。
- **多源元数据与封面**：`metadata_repos`、`metadata_sources`、`library_metadata_sources`、`series_source_bindings`、`bangumi_scrape_runs`（`ext_` 前缀标识多源任务）、`bgm_terms`、`book_cover_candidates`。
- **Kobo 同步与推送**：`kobo_devices`、`kobo_device_entitlements`、`kobo_uploads`、`kobo_comic_page_maps`。

### WAL 并发弹性与防锁库策略

- **WAL + `_txlock=immediate`**：主库启用 WAL 模式并在 DSN 中配置 `_txlock=immediate`，确保并发写事务在竞争时（如后台 FTS5 回填与联合库刷新并行）按 `busy_timeout` 排队等待而非立即抛出 `SQLITE_BUSY`。
- **30 秒忙锁等待与 `RetryOnBusy`**：默认 `busy_timeout` 为 **`30000ms`（30 秒）**；扫描写入/收尾、进度写入事务、批量封面任务与 FTS5 后台补建循环均接入有界退避 `RetryOnBusy` 整事务重试；关键读页缓存落盘遇忙时降级记日志并正常返回已渲染图片。
- **修复 `SQLITE_BUSY_SNAPSHOT (517)`**：升级 `modernc.org/sqlite` 至 `v1.42.2` 修复客户端取消请求（`499`）泄漏未关闭 `SELECT` 语句导致连接池残留旧 WAL 读快照的问题。
- **联合库超 1000 项分块让锁**：大增量联合库刷新（超过 `1000` 项目录变更）自动拆分为短事务分块批量写入，消除长时间写锁对前台翻页写入的阻塞。

## 4. 纯 Go 双层 PDF 管线

1. **按需尾部交叉引用定位**：扫描仅记录 `.pdf` 扩展名；显式阅读或维护时才从文件尾部定位交叉引用并复用 `zip_indexes` 版本化缓存；当交错排版的 `/Pages` 目录树跨越多个 `256 KiB` 分块时，仅读取尾部 `/Count` 并探测第 1 页，后续页在翻页/跳页时按子树按需定位。
2. **第一层（单图直抽快路径）**：单页单图扫描 PDF 优先按需直抽原始 JPEG（无需旋转时零重编码），或解码 `FlateDecode`（支持 `1/2/4/8`-bit `Indexed`、`DeviceGray`、PNG Predictor `10..15` 与 `8`-bit `DeviceRGB`）及 `CCITTFaxDecode` 直接输出无损 PNG；空白页按原页比例生成。
3. **第二层（PDFium WebAssembly 实例池）**：图文混排、矢量叠加、留白排版以及空用户密码的权限加密 PDF，由懒初始化的 `go-pdfium` + `wazero` 实例池经 `io.ReaderAt` 回调按页渲染，长边上限 **`2200px`**，结果落盘 `<DataDir>/cache/pdf-pages/`（与归档页图共享 `page_cache_max_bytes` 统计与淘汰）。支持 `RenderPDFPages` 批量复用跨页渲染供 Kobo 显式转换调用；非空打开密码 PDF 明确返回 `PDF_PASSWORD_NOT_SUPPORTED`。

## 5. 公网冷开书与冷封面预算优化

- **ZIP 延迟 `DataOffset` 解析与 `singleflight`**：ZIP 建索引阶段仅记录中心目录元数据（`ArchiveIndex`），延迟解析局部文件头 `DataOffset` 直到实际读页时再按需定位并缓存近期目录；同一版本/逻辑库/密码上下文的并发 `ListPages` 经 `singleflight` 合并去重。
- **Range 写盘宽限（`rangeWriteGrace`）**：Range 分块缓存落盘具备 **`1.5s`** 写盘宽限，慢速存储写盘超时时不阻塞当前活跃读流响应。
- **并行预加载与 `waitForThumbnail` 预算控制**：网页阅读器入口并行预加载所需数据；网页、Komga 与 OPDS 缩略图接口受 `waitForThumbnail` 约束，前台 HTTP 最长等待 **`4s`**，后台以 **`20s`** 预算继续下载落盘：
  - 网页 SPA 携带 `?defer=1` 时前台超时返回 `503`（`Retry-After: 2`、`X-FK115-Cover-Status: warming`），前端最多自动重试 `3` 次破缓存后回退占位图（`/eink` 携带 `?placeholder=0` 并在翻页时自动取消过期重试）；
  - 非 `defer=1` 的第三方客户端在超时时直接返回占位图；
  - Kobo 原生封面同步取图不受 `4s`/`20s` 预算限制；Bangumi 匿名封面可见性校验使用独立限速器，避免被刮削排队阻塞。

## 6. 大书库查询优化、LRU 缓存与启动预热（v3.7.0）

### 无 `sqlite_stat1` 索引护栏

针对缺少 `ANALYZE` 统计表 `sqlite_stat1` 的新建或刚升级大库，查询计划经过强制护栏加固（配合 `EXPLAIN QUERY PLAN` 回归测试）：

- 单系列 `BooksPage` 与 `SeriesDetailSummary` 强制走 `idx_books_series_eff_number`，并使用 `+b.library_id` 与 `NOT EXISTS (... +is_nsfw=1)` 避开低选择性扫描；
- `bookshelfVersions` 强制走 `idx_series_metadata_bgm_id` + `CROSS JOIN series` + `+gm.is_nsfw=0`，并以 `json_each` 驱动 `lastRead` 查询；
- `BooksWithExternalCover` 强制按 `book_cover_candidates` 主键 `book_id` 定位；
- 独立无内容 FTS5 倒排索引配合 OpenCC 4,543 组字表在后台非阻塞分批构建，支撑递归下降查询解析器（`(<q>) OR tag:(<q>)`、`AND`/`OR`/`NOT` 与 `sort=relevance`）。

### `groupedShelfCache`、`WarmShelf` 与单次扫描 CTE

- **`groupedShelfCache`（`32 MiB` / 最多 `32` 条目 LRU）**：按 `VisibilityCacheKey` + `libraryID` + 规范化排序键（`groupedShelfSort`）缓存已合并代表 `seriesID` 切片（单条超限跳过不入缓存），覆盖 `lastModifiedDate`、`createdDate`、`bgmRank`、`bgmScore`、`metadata.titleSort` 5 种常用排序的升/降序与全部分页尺寸/页码；失效由 `shelf_revision.catalog` 控制，并在 `SeriesByIDs` 回表前后执行二次修订校验。
- **单库总数缓存与单次扫描 CTE**：无额外筛选的单书库未合并列表通过 `cachedLibrarySeriesCount` 缓存总数（SQL 内复核顶层可见性）；带筛选条件或无法命中代表 ID 缓存的合并查询在 `querySeriesPage` 中通过 `WITH grouped AS MATERIALIZED` 配合 `_page AS MATERIALIZED` 与 `_total` 单次扫描完成分页与精确计数。
- **`WarmShelf` 防抖后台预热**：以 `1` 秒周期轮询 `shelf_revision`，自动跳过批量写入期（`!rev.bulk`）并在修订稳定 `1` 秒后触发预热，覆盖在读 `BooksPage`、全库常用排序（合并与未合并）、前 `16` 个已启用顶层书库（同步填充 `groupedShelfCache` 与 `cachedLibrarySeriesCount`）以及全库计数和筛选维表。

## 7. 静态资源预压缩与缓存控制体系

| 资源类别 | 缓存与传输头 | 说明 |
| --- | --- | --- |
| 带内容哈希内嵌静态资产<br>（`/ui/app.js?v=<hash>`、`/ui/app.css?v=<hash>`、`/ui/mangaalpha-icon*.png?v=<hash>`、`/ui/codename-subset.woff2?v=<hash>`、`/eink/assets/*?v=<hash>`、`/ui/eink-login.*?v=<hash>`、`/reader/assets/*`） | `Cache-Control: public, max-age=31536000, immutable` + `ETag` / `HEAD` / `304` | 服务端启动期执行内存 **Level-9 `gzip` 预压缩**（`app.js + app.css` 传输体积降至约 `177 KiB`），运行期零压缩 CPU 开销 |
| 受保护真实封面（带经核验 `?u=<userId>&v=<coverVer>` 且账号未开启 NSFW 显示） | `Cache-Control: private, max-age=300, must-revalidate` + `ETag` | 书架进入详情与官方 Android OkHttp 4.12 零重复下载，切号/登出即时隔离 |
| 未带作用域或开启 NSFW 显示的真实封面 | `Cache-Control: private, no-cache` + `ETag` | 命中 `304` 零字节且管理员收回权限后立即失效 |
| 正文页图、占位回退图、`u` 不匹配请求、`/kobo/{token}/...` | `Cache-Control: private, no-store` | 严防共享缓存或浏览器磁盘越权残留 |

## 相关页面

- [命令行、环境变量与目录结构](/reference/cli-and-env)
- [安全模型与脱敏边界](/reference/security)
- [系统设置与缓存字典](/manual/admin/settings)
- [官方 Android 客户端](/clients/android)
- [Kobo 同步与 /kobo-send 专题](/clients/kobo)
