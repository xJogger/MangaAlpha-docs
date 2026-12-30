---
title: 元数据刮削中心
description: MangaAlpha 多源元数据刮削中心使用说明：Bangumi 离线索引配置与中文镜像切换、声明式元数据市场、外部 SQLite 导入与定时更新、蜂窝网络保护及书库顺延链。
---

# 元数据刮削中心

<PageMetaBar role="主管理员" entry="/admin" since="v3.0.0" />

MangaAlpha 内置多源元数据刮削中心（`internal/bangumi` 与 `internal/extmeta`），在严格遵守「零隐式拆包」与「纯离线优先」原则的前提下，实现大规模书库的本地毫秒级自动匹配、多源顺延补全与跨用户脱敏共享。

## 1. Bangumi 离线索引库与多源切换

### 默认中文简介增强镜像

在「管理后台 → 元数据刮削」中，管理员可一键下载、校验并构建 Bangumi 离线索引库（v6 关系结构，包含系列与单行本/番外关联）：

- **中文简介增强镜像（默认，`zh_cn`）**：默认接入 [`xJogger/bangumi-archive-zh`](https://github.com/xJogger/bangumi-archive-zh)，与官方快照保持 100% 同构，并将全站非 NSFW 外文简介翻译为简体中文。
- **官方原版（`official`）与自定义源（`custom`）**：支持随时切回 [`bangumi/Archive`](https://github.com/bangumi/Archive) 官方原版，或填入自定义兼容的 `aux/latest.json` 地址。
- **定时检查与增量同步**：支持按服务器本机时区配置**每周**或**每月**定时检查新快照；更新后会自动执行本地增量 diff 回填（同步未锁定的元数据字段，固定绑定的单行本仅刷新简介、发行日期与 ISBN，遵守字段锁与非空保护并保留已有绑定与封面）。
- **第 5 代纯 Go 离线刮削引擎（`v4.11.0` 升级至 `MASM v3` + `PHON v3`）**：在原有 OpenCC `4,543` 组繁简与日文异体字折叠与多规则清洗基础上，结合混合标题解析器、`1B` 权威跨语种别名字典、`PHON v3` 音素骨架伴生索引与第 5 代纯 Go 量化微模型（`MASM v3`，含 Micro-GateScan 与 25.4 万条动态 64-bit `POPCNT` 双塔 Bi-Encoder），搭配零拆包子卷探针、`2A` 同名刹车与 **`Tier 2F` 无作者防盲绑刹车**（`0 / 500` 误绑，高歧义同名作品保留 Top-3 候选摘要供手动刮削弹窗一键确认）。

### 独立专用网络代理与 AI Agent 辅助入口

- **AI Agent 辅助匹配卡片**：位于页面顶部「新手引导」下方，无需在服务端配置大模型密钥，即可一键复制内置提示词交由 Claude Code / Codex / Cursor / Antigravity 等 AI Agent 协助核实并批量绑定未命中作品。
- **NSFW 分级说明与网络代理并排卡片**：在「元数据刮削」页并排展示 NSFW 识别统计与独立专用网络代理设置（支持 `http`、`https`、`socks5` 或 `socks5h`）。该代理统一作用于 Bangumi 离线库/API、元数据市场清单与离线包下载、外部封面抓取、GitHub 版本更新检测，以及 `v4.10.0` 起开启「使用『元数据刮削』页面配置的出站代理」（默认开启，可按账号取消切直连）的 Google Drive 账号，**完全不影响 115 网盘与 WebDAV 存储源的直连流量**；代理连通性测试自 `v4.5.0` 起同时探测 `api.bgm.tv`、`raw.githubusercontent.com` 与无重定向 `GitHub 发布页`（零 API 配额消耗）；直连模式下原生兼容路由器标准透明代理 Fake-IP（`198.18.0.0/15`、`fc00::/18`）。

<ThemedShot id="admin-bangumi" caption="「元数据刮削」标签页集中提供刮削统计、新手引导、AI Agent 辅助匹配提示词、NSFW 分级与独立网络代理设置，以及 Bangumi 离线索引库与开放元数据市场管理。" />

## 2. 声明式元数据市场（`mangaalpha-repo-v1`）

除内置 Bangumi 外，系统支持订阅遵循 `mangaalpha-repo-v1`（`repo.json`）规范的开放元数据市场：

- **快捷订阅社区仓库**：管理后台提供「填入社区推荐仓库地址」按钮，预填 `https://raw.githubusercontent.com/BlackMuseCode/mangaalpha-metadata-repo/main/repo.json` 并经管理员确认后拉取清单（上限 `4 MiB`）。
- **支持的源类型（`kind`）**：
  - `bangumi_archive`：Bangumi 离线档案快照；
  - `offline_sqlite`：支持 `mangaalpha_meta_v1`、`mangaalpha_meta_v2`、`komga_sqlite_v1` 与 `gallery_v1` 四表离线图库；
  - `tag_dictionary`：标签中文翻译词典（`tag_translation_text_v1`，支持纯中文 `zh`、双语 `bilingual` 与原文 `raw` 三种显示模式；自 `v4.10.0` 起同时驱动外部图库 `EhTagTranslation` 画师/社团日文译名解析）；
  - `mapping_pack`：社区脱敏映射包（`mangaalpha_mapping_v1`）。

### `EhTagTranslation` 画师/社团日文译名与三闸零碰 Bangumi 刷新（`v4.10.0` 新增）

针对 `gallery_v1` 等外部社区图库源解析出的罗马音 `artist:` / `group:` 标签，系统内置三级解析与后台原地刷新能力：

1. **三级安全解析回退**：优先查询已启用的 `TagDictionary`（`artist` / `group` 命名空间，自动剥离 Markdown 链接与 HTML 标签）转换为日文/原名；未装词典或词典未收录时，自动解析 `title_jpn` 头部 `[社团 (日文画师)]` 结构（智能跳过 `(C104)` 等展会括号与 `[DL版]` / `[Digital]` 版式后缀）；仍无结果时兜底保留原罗马音，绝不清空作者。
2. **后台三闸零侵入 Bangumi 原地刷新**：在管理后台针对指定外部源触发「刷新画师/社团日文译名」（`POST /metadata/sources/{sourceID}/refresh-authors`，分批短事务同步更新 `series_metadata.authors_json` 与 `series_authors` 搜索索引）时，SQL 与事务层强制执行三道隔离闸门——**严禁触碰任何 Bangumi 已匹配作品（`COALESCE(bgm_subject_id, 0) > 0`）、更高优先级来源作品，以及人工绑定/锁定作者字段（`authors_lock = 1` 或 `match_origin = 'manual'`）**。

仓库与数据源的完整 Schema 定义参见 [元数据仓库与格式规范](/reference/metadata-spec)。

## 3. 外部 SQLite 离线包导入与定时同步

### 接入方式

| 接入方式 | 支持格式与容量上限 | 关键特性与约束 |
| --- | --- | --- |
| **Web 流式上传** | `.sqlite`、`.sqlite3`、`.db`、`.zip`、`.gz`、`.zst`，单文件上限 **`10 GiB`**（multipart 总上限 `10 GiB + 2 MiB`） | 暂存落盘 `<DataDir>/extmeta/tmp`（不再占用系统 `/tmp` 或 C 盘 `%TEMP%`）；校验文件头与表结构后原子发布或替换 |
| **本机只读挂载（`localPath`）** | 宿主机/容器内可读 SQLite 路径 | 禁止软链接逃逸与 `..` 穿越；存在 `-wal` 时尝试读取并在探测到未合并 WAL 时给出 `walWarning` 提示先执行 `PRAGMA wal_checkpoint(TRUNCATE);`；无 `-wal` 时以 `immutable=1` 只读打开 |
| **市场远程同步** | 压缩包纯 Go 流式解压上限 **`8 GiB`**（词典/映射包上限 `64 MiB`） | 支持 `weekly` / `monthly` 自动检查；经防 SSRF HTTP 客户端拉取；支持 `releaseApiUrl` + `assetName` 追踪滚动 Tag 更新，`v4.5.0` 起 `releaseApiUrl` 遇 `403`/`429` 或瞬断自动回退 `downloadUrl` 探测与下载 |

所有接入的外部 SQLite 上游文件均以 `mode=ro&_pragma=query_only(1)` 只读打开，并在旁自动构建伴随只读 Sidecar（包含 FTS5 全文检索虚表与封面 SHA-1 指纹索引；`v4.5.0` 为数百万行级 `gallery_v1` 离线图库新增精确标题命中短路机制，显著提升大库自动匹配吞吐）。

::: tip 磁盘空间与压缩包自动清理机制
系统对所有下载或上传的离线压缩包均内置自动清理机制，**不会在磁盘上残留原始压缩包占用双倍空间**：
- **Bangumi 离线快照（`.zip`）**：下载并完成本地 SQLite 索引构建后，自动删除原始 `.zip` 临时文件；
- **元数据市场远程同步**：`.zst` / `.gz` 全程采用 HTTP 流式边下边解压，原始压缩流不落盘；`.zip` 离线包在解压校验并原子切换生效后立即自动删除临时包；
- **Web 流式上传**：上传流暂存于 `<DataDir>/extmeta/tmp`，完成校验与原子替换后立即自动清理暂存文件；若遇断电或进程异常中断，下次启动时也会自动兜底清扫 `<DataDir>/extmeta/tmp` 残余；
- **本机只读挂载（`localPath`）例外**：直接原位只读引用用户指定的外部 SQLite 路径，绝不删除、移动或修改原文件（仅在 `<DataDir>` 内维护轻量只读 Sidecar 索引）。
:::

### 蜂窝计量网络保护（移动端内嵌服务）

当在官方 Android 客户端的「服务器 + 阅读器模式」下运行内嵌 Go 服务，且设备处于移动蜂窝计量网络时，`mobile.SetNetworkMetered` 会向服务端的 `internal/netguard` 实时同步计量状态，对远程离线包下载（含 Bangumi 离线库、外部 SQLite、标签词典与映射包）执行保护：

- **手动触发二次确认**：未显式授权时返回 `409 Conflict`（错误码 `CELLULAR_CONFIRM_REQUIRED`），前端弹出流量确认框，确认后携 `allowCellular: true`（或 `?allow_cellular=1`）放行当次下载。
- **定时自动同步跳过**：周期性定时更新检测到蜂窝网络时直接跳过（记为 `skipped` / `skipped_metered`）；多包映射同步在拉取每个子包前都会复检网络状态。
- **本地操作不受限制**：Web 流式上传与 `localPath` 本机挂载不消耗外网流量，不受蜂窝守卫拦截。

## 4. 书库多源顺延链与批量刮削（位于「书库管理」）

自 `v3.8.2` 起，**书库多源顺延链配置**与**批量自动刮削触发入口**已整合至 [书库管理](/manual/admin/libraries)（`/admin?tab=libraries`），数据源准备与日常书库运维分工更清晰：

### 多源顺延链（`#1 → #2 → ...`）

在「书库管理」点击任意顶层书库（含联合书库；联合子库自动跳过）的 **「顺延链」** 按钮即可单独配置刮削优先级顺序：

1. 未单独配置时，默认使用内置 Bangumi 源；
2. 配置多源链后，批量刮削对每部作品按 `#1 → #2 → ...` 优先级合并系列与分卷元数据及封面；
3. 若全部离线源均未命中，系统自动由已启用的**社区脱敏映射包**按四级双键（含作者消歧）规则兜底匹配；
4. 仅当存在支持在线查询的源且显式勾选「允许低速在线补全」时，才对仍未命中的条目执行单线程限速防封熔断的在线补全。

### 三模式刮削与绑定保护

- **刮削入口、手动默认源与模式**：在「书库管理」可直接点击 **「扫库」**（扫描 + 纯离线增量刮削 + 可选补封面），或在 **「单独操作 ▾」** 菜单中按需运行 `incremental`（增量匹配，日常推荐）、`retry_unmatched`（重试未命中）与 `force`（全量重匹配，顺延链变更时使用）。在作品详情页打开「手动刮削」弹窗时，`v4.5.0` 起自动按当前书库绑定的顺延链分组排序并默认选中第 1 个就绪来源。后台任务统一持久化在 `bangumi_scrape_runs`（多源刮削任务以 `ext_` 前缀标识）。
- **人工与 Agent 绑定不可覆盖**：通过管理后台手工绑定写入 `match_origin = 'manual'`，通过 AI Agent 绑定写入 `match_origin = 'agent'`。**所有批量刮削与离线增量同步（含 `force` 模式）均自动跳过这两类绑定**，同时严格遵守所有系列与单册 `*Lock` 字段锁。
- **单卷与分册对齐**：命中含 `books` 分表的 `mangaalpha_meta_v1`/`v2` 或 `komga_sqlite_v1` 时自动通过三层瀑布流（文件名 → 无歧义卷号 → 标题/单册回退）对齐单卷并遵守 9 项分册字段锁；系列已绑定 Bangumi 后，还可在单卷详情页手动搜索并绑定所属系列的 `tankobon`（单行本）或关联条目。

## 5. 解耦封面、离线 `.sqlite` 导出与社区映射包

- **解耦封面、双层原图母本与三档派生缩略图（`v4.12.0` 升级）**：管理员可按需控制是否自动抓取外部封面，也可借助流水线仅对缺封面且未绑定外源封面的作品自动补首卷封面。外部 SQLite 中的 `cover_blob` 采用虚拟引用 `sqlite-blob://...` 懒加载，同步阶段绝不预解压到磁盘；Bangumi、外部 HTTP 与离线导入封面均 **100% 原始字节零转码** 留存母本，并经 `/thumbnail` 按后台「封面缩略图清晰度」三档预设（`420px / 600px 默认 / 800px`）在 `<DataDir>/thumbnails/derived/e<epoch>/` 按需派生高质量 JPEG 缩略图。Bangumi 封面内置升级保旧与切档拉新状态机：升级初始默认 `600px`（`epoch == 0`）时平滑复用既有 `420px` 缓存零外网拉图风暴，主动切至 `800px` 超清档按需拉取官方 `large` 原图（缺失回退 `common`）并降档零重复联网，详见 [系统设置与缓存字典](/manual/admin/settings)。
- **现有书库导出离线 `.sqlite` 元数据源（`v4.12.0` 新增「封面清晰度」选项）**：可将已精修的物理书库（自动排除隐藏书库与虚拟联合库）流式导出为标准 `mangaalpha_meta_v2` `.sqlite` 离线源或一键注册为本机置顶刮削源，全程 **零隐式拆包、零外网请求**。`v4.12.0` 在导出卡片中新增 **`封面清晰度`（`coverQuality`）** 选项：
  - **`当前缩略图`（`derived`，默认）**：高速复用当前派生缩略图缓存，导出的 `.sqlite` 包体积更紧凑；
  - **`原始高清母本`（`original`）**：优先直读盘上高清原图母本并自动回退派生缓存，严守单图 `16 MiB` 安全上限；
  - 当封面模式选为不含封面（`coverMode === 'none'`）时，清晰度选择器自动联动禁用；在 Android 标准版中导出走原生流式 `downloadPost` 直写系统 `Download/MangaAlpha` 零内存暴涨。
- **社区映射包预览与导出**：在「元数据刮削」底部的 **「社区脱敏映射包导出」** 折叠卡片（默认收起，点击即可展开）中，可选择导出范围与绑定来源（默认勾选 `manual` 与 `agent`，默认排除 NSFW 与隐藏书库），点击「预览脱敏结果」核对拦截统计与前 30 条样本后再下载 `.ndjson` 文件，方便向社区仓库提交贡献。

## 相关页面

- [元数据仓库与格式规范](/reference/metadata-spec)
- [AI Agent API 参考](/reference/agent-api)
- [书库管理与定时流水线](/manual/admin/libraries)
- [后台任务与队列](/manual/admin/jobs)
- [安全模型与 SSRF 边界](/reference/security)
