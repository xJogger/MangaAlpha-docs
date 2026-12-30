---
title: "多源元数据刮削链"
description: "配置 Bangumi 中文简介增强镜像、开放元数据市场（mangaalpha_meta_v2 / komga_sqlite_v1 / gallery_v1）、标签翻译词典、脱敏映射包与书库多源顺延链。"
---

# 多源元数据刮削链

<PageMetaBar role="管理员" entry="/admin (元数据刮削)" since="v3.2+ (v3.7.0 对齐)" />

MangaAlpha 采用 **纯离线优先 + 按书库多源顺延链 + 社区映射包兜底 + 人工/Agent 绑定保护** 的多源元数据架构。所有批量刮削阶段严守**零隐式拆包**边界，仅依据目录清洗名与数据库中已缓存元数据（如此前阅读或维护任务落库的 `ComicInfo.xml` 线索）进行匹配。

---

## 一、元数据来源体系

| 源类型 (`kind`) | 数据格式 (`schema`) | 核心用途与特性 |
| --- | --- | --- |
| **内置 / 同步 Bangumi 索引** (`bangumi_archive`) | Bangumi v6 离线快照 | 默认接入中文简介增强镜像 [`xJogger/bangumi-archive-zh`](https://github.com/xJogger/bangumi-archive-zh)（非 NSFW 外文简介全译中文，与官方 100% 同构），支持一键切回官方 `bangumi/Archive` 或自定义 `aux/latest.json` |
| **扩展离线 SQLite 图库** (`offline_sqlite`) | `mangaalpha_meta_v1` / `v2`<br>`komga_sqlite_v1`<br>`gallery_v1` | 纯 Go 流式解压（`.zst`/`.gz`/`.zip`，下载解压上限 `8 GiB`，Web 上传上限 `10 GiB`）或本机 `localPath` 只读挂载；旁建只读 FTS5 + SHA-1 Sidecar 索引实现 `< 5ms` 召回 |
| **标签翻译词典** (`tag_dictionary`) | `tag_translation_text_v1` | 支持 `db.text.json` 或 `.gz`（上限 `64 MiB`），提供 `zh`（纯中文）、`bilingual`（中英双语）与 `raw`（原文）三种显示模式 |
| **社区脱敏映射包** (`mapping_pack`) | `mangaalpha_mapping_v1` | `.ndjson` / `.ndjson.gz`（上限 `64 MiB`，兼容空包零报错），在书库所有离线源均未命中时自动兜底 |

### 1. 声明式元数据市场与三类 SQLite 格式

管理员可在「管理后台 → 元数据刮削」订阅标准 `mangaalpha-repo-v1` 清单（`repo.json`，体积上限 `4 MiB`，后台支持一键预填社区推荐仓库地址并确认后拉取），也可手工上传或通过本机路径只读挂载：

- **`mangaalpha_meta_v1` / `mangaalpha_meta_v2`**：`v2` 完全向后兼容 `v1` 单表，扩展支持 `status`、`title_sort`、`publisher`、`language`、`release_date`、`total_book_count`、`age_rating`、`reading_direction`、`links_json`、`sharing_labels_json`、`cover_blob` 以及用于分卷对齐的可选 `books` 分表。
- **`komga_sqlite_v1`**：原生直连导出的只读 Komga `database.sqlite`。若使用 Web 流式上传（`/admin/api/metadata/sources/upload`，上限 `10 GiB`，暂存写入 `<DataDir>/extmeta/tmp`）或本机挂载，复制或上传前请先停止 Komga 或执行 `PRAGMA wal_checkpoint(TRUNCATE);`；当检测到非空 `-wal` 文件时，源列表与概览会返回 `walWarning` 提示。
- **`gallery_v1`**：通用四表离线图库（`gallery`、`tag`、`gid_tid`、`gallery_meta`），自动提取 `artist:` / `group:` 归入作者列表，并严格执行**仅 `category` 忽略大小写等于 `"Non-H"` 时判为非 NSFW** 的安全规则。

::: tip 压缩包即用即清，绝不残留双倍空间
无论是后台下载的 **Bangumi 离线快照**（`.zip` 构建索引后自动清理临时包）、**元数据市场远程同步包**（`.zst` / `.gz` 全程经 HTTP 流式解压直接落盘目标文件而不保存原压缩包，`.zip` 导入校验后立即删除临时包），还是通过**网页流式上传的离线包**（暂存于 `<DataDir>/extmeta/tmp`，原子发布后立即自动删除暂存文件，进程异常重启时也会自动兜底清扫残余），**都不会在磁盘上残留原始压缩包占用双倍空间**。唯独「本机只读挂载（`localPath`）」采用原位只读引用外部 SQLite 文件，绝不删除或修改用户的原文件。
:::

### 2. Bangumi 实时检索与授权 NSFW 补全

- 在作品详情页支持通过 `api.bgm.tv/v0` 实时搜索或直接粘贴 Subject ID / `bgm.tv` 链接精准绑定，并支持切换至已就绪的扩展离线源检索绑定。
- 当当前用户（或按回退借用主管理员）已绑定 Bangumi OAuth / PAT 且开启 NSFW 显示时，可携带用户授权检索 `api.bgm.tv` 的 NSFW 条目与对应封面（严格落实 5 道防泄露防线；若 Bangumi NSFW 封面受权限限制不可用且存在已就绪扩展离线图库，可只读方式保底显示离线封面而不改写 Bangumi 绑定）。
- 提示：外部元数据请求与代理配置支持显式 `http` / `https` / `socks5` / `socks5h` 代理（**不影响 115 与 WebDAV 直连流量**），直连模式原生兼容标准透明代理 Fake-IP（`198.18.0.0/15`、`fc00::/18`）与双栈屏蔽占位，并自带防 SSRF / DNS Rebinding 校验。

---

## 二、书库多源顺延链与匹配策略

1. **按顶层书库配置 `#1 → #2 → ...` 顺延链**：
   每个顶层书库（含联合书库，系统自动跳过联合子库）可在后台设置独立的 `sourceIds` 优先级顺序；未单独配置时默认使用内置 Bangumi。
2. **目录名清洗与消歧**：
   内置清洗器结合 OpenCC `4,543` 组繁简与日文异体字折叠字表，处理双序多方括号、`x` 合著切分、中英边界、扫图组噪点以及 `台版 / 港版 / 番外篇` 子目录父级回溯。对于 `+` 或 `&` 连接的标题，仅在完整标题吻合或各部分同属同一部作品正式标题/别名时才自动匹配，防止合集串书。
3. **社区脱敏映射包兜底**：
   当顺延链上全部离线源均未命中时，自动按「`normKey + normAuthor` → 无作者冲突 `normKey` → `normRawKey + normAuthor` → 无作者冲突 `normRawKey`」四级顺序查询已启用的映射包（存在同标题不同作者冲突时拒绝猜测）。
4. **严格保护人工、Agent 与字段锁**：
   自动批量刮削（包括 `force` 模式）与离线库增量同步均严格跳过 `match_origin IN ('manual', 'agent')` 的系列及已加 `*Lock` 锁的字段。
5. **可选低速在线补全**：
   默认纯离线极速匹配；仅在全局设置与书库开关同时显式开启时，才对未命中条目执行单线程限速补全，遇到 `403` / `429` / `503` 自动触发指数退避熔断（`30s → 60s → 180s → 10m`）。

---

## 三、单卷匹配（v2 分册对齐）与解耦封面导入

### 单卷对齐瀑布流

当系列命中包含 `books` 分表的 `mangaalpha_meta_v1`/`v2` 或 `komga_sqlite_v1` 条目时，系统自动将分册元数据按以下三层瀑布流对齐写入 `book_metadata`（严格遵守 9 项分册字段锁并跳过 `manual` / `agent` 已锁定单册）：

1. **归一化文件名精确匹配**（剥离扩展名与常见方括号组名标签，做繁简/异体字折叠）；
2. **明确无歧义卷号匹配**（识别 `Vol.XX`、`第XX巻/卷` 与结构化 `number` / `number_sort`，隔离章节与卷号防串书）；
3. **归一化标题相似度**（仅当本地系列与上游系列均只有一册时允许一对一回退）。

系列层随后纯在 SQLite 内自动聚合 `series_books_metadata`（去重作者与标签、最早有效发行日、按卷序首个非空简介）供 Komga `booksMetadata` 与详情页使用。针对 Bangumi 绑定系列，单卷详情页还支持在系列关联单行本范围内手动搜索、绑定或解绑单卷。

### 解耦封面导入与按需懒缓存

- **SQLite `cover_blob` 零预解压**：同步 `mangaalpha_meta_v2` 或 `komga_sqlite_v1` 时，如果 `cover_url` 为空而存在 `cover_blob` / `thumbnail_series` / `thumbnail_book`，Sidecar 仅记录虚拟引用 `sqlite-blob://...`，绝不在同步期向磁盘提取海量图片。仅在读者浏览或管理员预览条目封面时，才按需校验 JPEG / PNG / WebP / GIF 魔数（上限 `16 MiB`）并以 `singleflight` 原子缓存。
- **远程封面与自动补封面**：远程外部封面拉取受并发 `2`、速率 `1 req/s`、单张 `10 MiB` 上限、5 分钟负缓存与指数退避熔断约束，原始字节零转码缓存在 `<DataDir>/thumbnails/extmeta/`，并按后台配置的封面清晰度三档预设（`420px / 600px 默认 / 800px`）在 `<DataDir>/thumbnails/derived/e<epoch>/` 按需派生高质量 JPEG 缩略图。
- **独立开关控制**：扩展源的 `import_covers_auto` 与定时流水线中的「缺封面未匹配作品自动补首卷封面」（自动跳过已绑定外部封面的作品）互相独立，按需启用而不互相覆盖。

---

## 四、社区脱敏映射包导出与移动蜂窝保护

- **脱敏导出**：管理后台提供「预览脱敏结果 → 下载 `.ndjson`」，导出时默认仅纳入 `manual` 与 `agent` 来源并排除 NSFW 与隐藏书库，同时强制拦截任何含 URL、本地路径、私有 IP、Token 或凭据关键字的记录。
- **蜂窝计量网络保护**：在 Android 本机内嵌服务模式下，检测到移动蜂窝网络时自动跳过定时离线包更新，手动触发远程离线包拉取会返回 `409 CELLULAR_CONFIRM_REQUIRED` 需二次确认（Web 上传与本机 `localPath` 不受拦截）。

深入后台配置与技术字段规范请参考 [元数据配置指南](/manual/admin/metadata) 与 [元数据数据源规范](/reference/metadata-spec)。
