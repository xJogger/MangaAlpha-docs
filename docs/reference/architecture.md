---
title: 系统架构与性能优化
description: MangaAlpha 纯 Go 无 CGO 架构、核心 SQLite 表与 WAL 并发控制、双层 PDF 管线、冷开书加速、无 sqlite_stat1 索引护栏、groupedShelfCache 与静态资源预压缩体系。
---

# 系统架构与性能优化

<PageMetaBar role="开发者与架构师" entry="内部架构" since="v3.0.0" />

MangaAlpha 服务端与桌面端采用 **100% 纯 Go（`CGO_ENABLED=0`）** 自包含架构，无系统动态库运行时依赖。客户端覆盖浏览器 SPA、`/eink`、`/reader/*`、官方 Android 客户端、Kobo、第三方 Komga 客户端、KOReader OPDS 与 AI Agent。

## 1. 总体数据与请求流

<ThemedDiagram
  id="system-layers"
  light="/diagrams/system-layers-light.svg"
  dark="/diagrams/system-layers-dark.svg"
  :width="1140"
  :height="696"
  alt="MangaAlpha 四层纯 Go 系统架构全景图"
  caption="从多协议客户端生态（L1）、鉴权省流与热缓存网关（L2）、纯 Go 流式归档及离线 Sidecar 引擎（L3）到多源只读存储与 SQLite WAL 持久化层（L4）。"
/>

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

### 全站 13 位短编号与升级维护进度门禁（`v4.7.1`）

- **全站 13 位大写 TSID 短编号**：系列、单册、书库等核心资源统一采用 Komga 同款 13 位大写 TSID 短编号（网页阅读器地址栏直留 47 字符规范路径 `/reader/series/<短ID>/book/<短ID>`，旧长 ID 书签访问自动 `307` 重定向，Kobo 存量老书保留原别名零重下）。
- **大版本首次升级一键维护进度页**：当大版本升级首次启动需要执行结构或编号迁移时，服务端通过 `/api/maintenance/status` 驱动中文可视化维护进度页，迁移完成后自动放行并跳转进书架；日常重启秒开不弹维护页，日常在线更新离线元数据包继续后台无缝热切。

### 核心数据表族

- **鉴权与用户隔离**：`auth_admin`、`users`（含 `low_bandwidth_mode`）、`user_devices`（按账号电纸书设备注册）。
- **书库与联合库**：`libraries`、`union_layers`、`union_series_sources`、`union_book_sources`、`series`、`books`、`series_metadata`、`book_metadata`、`series_books_metadata`、`series_book_tags`。
- **索引、缓存与同步状态**：`zip_indexes`（含版本化归档页表与 PDF 索引）、`cache_entries`、`book_read_progress_tombstones`（90 天墓碑）、`book_progress_write_order`（单标签页写序保护防进度倒退）、`shelf_revision`（跟踪 `catalog` 与 `progress` 修订号及 `bulk_mode` 标志）。
- **多源元数据与封面**：`metadata_repos`、`metadata_sources`、`library_metadata_sources`、`series_source_bindings`、`bangumi_scrape_runs`（`ext_` 前缀标识多源任务）、`bgm_terms`、`book_cover_candidates`。
- **Kobo 同步与推送**：`kobo_devices`、`kobo_device_entitlements`、`kobo_uploads`、`kobo_comic_page_maps`。

### WAL 并发弹性与防锁库策略

- **WAL + `_txlock=immediate` 与固定连接 `WithTx`**：主库启用 WAL 模式并在 DSN 中配置 `_txlock=immediate`，写事务统一经 `WithTx` / `beginTx` 在固定 `*sql.Conn` 上执行，当 `tx.Commit()` 失败时显式在同一连接 `ROLLBACK`（失败则丢弃坏连接），确保并发写事务按 `busy_timeout` 安全排队且不泄漏脏连接。
- **30 秒忙锁等待、读路径解耦写锁与 `RetryOnBusy`**：默认 `busy_timeout` 为 **`30000ms`（30 秒）**；扫描写入/收尾、进度写入事务、批量封面任务与 FTS5 后台补建循环均接入有界退避 `RetryOnBusy` 整事务重试；漫画读页与 Range 读取包裹 `WithOptionalCacheWrites`，`cache.GetFresh` 的 `last_access_at` 采用内存节流异步批量落盘，避免后台写入阻塞前台翻页。
- **修复 `SQLITE_BUSY_SNAPSHOT (517)`**：升级 `modernc.org/sqlite` 至 `v1.42.2` 修复客户端取消请求（`499`）泄漏未关闭 `SELECT` 语句导致连接池残留旧 WAL 读快照的问题。
- **联合库超 1000 项分块让锁**：大增量联合库刷新（超过 `1000` 项目录变更）自动拆分为短事务分块批量写入，消除长时间写锁对前台翻页写入的阻塞。

## 4. 纯 Go 双层 PDF 管线

1. **按需尾部交叉引用定位**：扫描仅记录 `.pdf` 扩展名；显式阅读或维护时才从文件尾部定位交叉引用并复用 `zip_indexes` 版本化缓存；当交错排版的 `/Pages` 目录树跨越多个 `256 KiB` 分块时，仅读取尾部 `/Count` 并探测第 1 页，后续页在翻页/跳页时按子树按需定位。
2. **第一层（单图直抽快路径）**：单页单图扫描 PDF 优先按需直抽原始 JPEG（无需旋转时零重编码），或解码 `FlateDecode`（支持 `1/2/4/8`-bit `Indexed`、`DeviceGray`、PNG Predictor `10..15` 与 `8`-bit `DeviceRGB`）及 `CCITTFaxDecode` 直接输出无损 PNG；空白页按原页比例生成。
3. **第二层（PDFium WebAssembly 实例池）**：图文混排、矢量叠加、留白排版以及空用户密码的权限加密 PDF，由懒初始化的 `go-pdfium` + `wazero` 实例池经 `io.ReaderAt` 回调按页渲染，长边上限 **`2200px`**，结果落盘 `<DataDir>/cache/pdf-pages/`（与归档页图共享 `page_cache_max_bytes` 统计与淘汰）。支持 `RenderPDFPages` 批量复用跨页渲染供 Kobo 显式转换调用；非空打开密码 PDF 明确返回 `PDF_PASSWORD_NOT_SUPPORTED`。

## 5. 公网冷开书与冷封面预算优化

- **ZIP 延迟 `DataOffset` 解析与 `singleflight`**：ZIP 建索引阶段仅记录中心目录元数据（`ArchiveIndex`），延迟解析局部文件头 `DataOffset` 直到实际读页时再按需定位并缓存近期目录；同一版本/逻辑库/密码上下文的并发 `ListPages` 经 `singleflight` 合并去重。
- **Range 写盘宽限（`rangeWriteGrace`）**：Range 分块缓存落盘具备 **`1.5s`** 写盘宽限，慢速存储写盘超时时不阻塞当前活跃读流响应。
- **并行预加载、出站连接池与冷封面 `bgmSlotPool` 预算控制**：网页阅读器入口并行预加载所需数据并经 `ImageSingleflight` 去重；115、WebDAV、Bangumi 与外部封面共享或池化复用 `http.Transport`（`MaxIdleConnsPerHost >= 16`）并启用 Happy Eyeballs；网页端 `?defer=1` 请求前台最长等待 **`1.5s`**（`bgmSlotPool` 10 并发槽满载排队时约 **`60ms`** 快返并按 LIFO 优先当前视口），非 `defer=1` 客户端维持 **`4s`** 前台预算，后台统一以 **`20s`** 预算继续下载落盘至 `<DataDir>/thumbnails/bangumi/`：
  - 网页 SPA 携带 `?defer=1` 时前台超时返回 `503`（`Retry-After: 2`、`X-FK115-Cover-Status: warming`），前端以最多 `4` 并发的有界 `fetch` 队列重试原 URL（不追加 `_r=` 污染缓存键，`/eink` 携带 `?placeholder=0` 并在翻页或路由切换时自动中止过期重试）；
  - 非 `defer=1` 的第三方客户端不触发 `60ms` 排队快退，仅在 `4s` 超时时返回占位图（客户端主动取消时直接终止，不返回 `200` 占位图）；
  - Kobo 原生封面同步取图不受前台预算限制，且 `sync` 与 `HEAD /download` 严格不触发隐式拆包或后台转换；离线已核验非 NSFW 的 Bangumi 条目跳过冗余在线 JSON 预检，公开封面命中不再回写主库。

## 6. 大书库查询优化、LRU 缓存与启动预热（v3.7.0）

### 无 `sqlite_stat1` 索引护栏

针对缺少 `ANALYZE` 统计表 `sqlite_stat1` 的新建或刚升级大库，查询计划经过强制护栏加固（配合 `EXPLAIN QUERY PLAN` 回归测试）：

- 单系列 `BooksPage` 与 `SeriesDetailSummary` 强制走 `idx_books_series_eff_number`，并使用 `+b.library_id` 与 `NOT EXISTS (... +is_nsfw=1)` 避开低选择性扫描；
- `bookshelfVersions` 强制走 `idx_series_metadata_bgm_id` + `CROSS JOIN series` + `+gm.is_nsfw=0`，并以 `json_each` 驱动 `lastRead` 查询；
- `BooksWithExternalCover` 强制按 `book_cover_candidates` 主键 `book_id` 定位；
- **独立无内容 FTS5 倒排索引与扫库即搜（`v4.7.1` 升级）**：配合 OpenCC 4,543 组字表支持繁简与日文假名/异体字折叠检索及递归下降查询解析器（`(<q>) OR tag:(<q>)`、`AND`/`OR`/`NOT` 与 `sort=relevance`）；`v4.7.1` 起在扫库、局部刷新、单篇重分组、联合库合并刷新与批量刮削完成前自动排空全文索引队列，确保扫描完成即可立刻搜到新书；同时全端（115 / 本地 / SMB / WebDAV / 联合库）统一采用「入库 / 更新批次优先、同批按文件时间决胜」两级排序覆盖系列、单册最新与阅读列表，根治老文件时间沉底与 `1970`/`0001`/未来脏时间戳乱序。

### `groupedShelfCache`、`WarmShelf` 与单次扫描 CTE

- **`groupedShelfCache`（`32 MiB` / 最多 `32` 条目 LRU）**：按 `VisibilityCacheKey` + `libraryID` + 规范化排序键（`groupedShelfSort`）缓存已合并代表 `seriesID` 切片（单条超限跳过不入缓存），覆盖 `lastModifiedDate`、`createdDate`、`bgmRank`、`bgmScore`、`metadata.titleSort` 5 种常用排序的升/降序与全部分页尺寸/页码；失效由 `shelf_revision.catalog` 控制，并在 `SeriesByIDs` 回表前后执行二次修订校验。
- **单库总数缓存与单次扫描 CTE**：无额外筛选的单书库未合并列表通过 `cachedLibrarySeriesCount` 缓存总数（SQL 内复核顶层可见性）；带筛选条件或无法命中代表 ID 缓存的合并查询在 `querySeriesPage` 中通过 `WITH grouped AS MATERIALIZED` 配合 `_page AS MATERIALIZED` 与 `_total` 单次扫描完成分页与精确计数。
- **`WarmShelf` 防抖后台预热**：以 `1` 秒周期轮询 `shelf_revision`，自动跳过批量写入期（`!rev.bulk`）并在修订稳定 `1` 秒后触发预热，覆盖在读 `BooksPage`、全库常用排序（合并与未合并）、前 `16` 个已启用顶层书库（同步填充 `groupedShelfCache` 与 `cachedLibrarySeriesCount`）以及全库计数和筛选维表。

## 7. 静态资源预压缩与缓存控制体系

| 资源类别 | 缓存与传输头 | 说明 |
| --- | --- | --- |
| 带内容哈希内嵌静态资产<br>（`/ui/app.js?v=<hash>`、`/ui/app.css?v=<hash>`、`/ui/mangaalpha-icon*.png?v=<hash>`、`/ui/codename-subset.woff2?v=<hash>`、`/eink/assets/*?v=<hash>`、`/ui/eink-login.*?v=<hash>`、`/reader/assets/*`） | `Cache-Control: public, max-age=31536000, immutable` + `ETag` / `HEAD` / `304` | 服务端启动期执行内存 **Level-9 `gzip` 预压缩**（`app.js + app.css` 传输体积降至约 `177 KiB`），运行期零压缩 CPU 开销 |
| 受保护真实封面（带经核验 `?u=<userId>&v=<coverVer>` 且账号未开启 NSFW 显示） | `Cache-Control: private, max-age=86400, must-revalidate` + `ETag` | 24 小时内书架进出详情与官方 Android OkHttp 4.12 零重复下载，登录/登出下发 `Clear-Site-Data: "cache"` 即时隔离 |
| 未带作用域或开启 NSFW 显示的真实封面 | `Cache-Control: private, no-cache` + `ETag` | 命中 `304` 零字节且管理员收回权限后立即失效 |
| 带经核验 `?u=<userId>` 的非 `/raw` 正文页图 | `Cache-Control: private, max-age=3600` + `ETag`（区分省流态） | 同用户翻页回看命中浏览器与客户端缓存，用户不匹配自动降级 `no-store` |
| 未带作用域正文页图、`/raw` 原图、占位回退图、`/kobo/{token}/...` | `Cache-Control: private, no-store` | 严防共享缓存或浏览器磁盘越权残留 |

## 相关页面

- [命令行、环境变量与目录结构](/reference/cli-and-env)
- [安全模型与脱敏边界](/reference/security)
- [系统设置与缓存字典](/manual/admin/settings)
- [官方 Android 客户端](/clients/android)
- [Kobo 同步与 /kobo-send 专题](/clients/kobo)
