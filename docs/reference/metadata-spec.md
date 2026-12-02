---
title: 元数据仓库与格式规范
description: MangaAlpha 开放元数据数据源规范：mangaalpha-repo-v1 声明式索引、mangaalpha_meta_v1/v2、komga_sqlite_v1、gallery_v1、标签词典、脱敏映射包与防 SSRF 限流熔断机制。
---

# 元数据仓库与格式规范

<PageMetaBar role="数据源维护者与开发者" entry="metadata-spec" since="v3.2.0" />

本文档定义 MangaAlpha 外部元数据市场、离线索引库、标签翻译词典、社区脱敏映射包与归档内嵌元数据的开放技术规范与安全保护机制，面向数据源维护者、词典/映射贡献者及第三方工具开发者。

## 1. 设计原则

1. **纯离线优先**：大规模批量刮削默认仅读取本地 SQLite（及随库构建的只读 Sidecar FTS5 + SHA-1 索引）与本地社区映射包，避免触发上游站点 API 限流或封禁。
2. **多源顺延链（Per-Library Priority Chain）**：每个顶层书库（含联合书库，自动跳过联合子库）可独立配置 `sourceIds` 优先级顺序（未配置时默认使用内置 Bangumi）；按 `#1 → #2 → ...` 顺序尝试匹配，全部离线源未命中时由已启用的社区映射包兜底。
3. **仅按需低速在线补全**：仅当管理员显式开启全局允许与书库级低速在线补全开关时，才对未命中条目执行单线程限速补全，并内置指数退避熔断保护。
4. **隐私与社区共建**：所有导出至社区的映射包必须经过严格脱敏校验（剥离本地路径、私有 IP、Token 与 URL），默认严格排除 NSFW 条目。

## 2. 声明式仓库清单规范：`mangaalpha-repo-v1`

管理后台提供「填入社区推荐仓库地址」快捷预填功能，默认指向独立社区市场仓库 **`BlackMuseCode/mangaalpha-metadata-repo`**：

- 默认清单地址：`https://raw.githubusercontent.com/BlackMuseCode/mangaalpha-metadata-repo/main/repo.json`（需管理员确认后才会订阅拉取）
- **体积上限**：`4 MiB`（`4194304` 字节）
- **编码与类型**：UTF-8 JSON，`Content-Type: application/json`

### 顶层字段

| 字段名 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `schema` | `string` | 是 | 固定为 `"mangaalpha-repo-v1"` |
| `name` | `string` | 否 | 仓库显示名称 |
| `description` | `string` | 否 | 仓库简介 |
| `homepage` | `string` | 否 | 仓库主页 URL（仅允许 `http://` 或 `https://`） |
| `version` | `string` | 否 | 清单版本号（如 `"2026.11.25.1"`，优先于 `updatedAt` 展示） |
| `updatedAt` | `string` | 否 | 清单更新时间（建议 RFC3339） |
| `sources` | `RepoSource[]` | 是 | 数据源声明数组 |

### `sources[]` 字段定义

| 字段名 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | `string` | 是 | 源唯一 ID；仅允许 `[a-zA-Z0-9._-]`，长度 `1..128`，禁止 `.` / `..` 及仓库内重复 |
| `kind` | `string` | 是 | 源类型：`bangumi_archive` / `offline_sqlite` / `tag_dictionary` / `mapping_pack` |
| `schema` | `string` | 否 | 数据格式标识，如 `mangaalpha_meta_v1`、`mangaalpha_meta_v2`、`komga_sqlite_v1`、`gallery_v1`、`tag_translation_text_v1`、`mangaalpha_mapping_v1`（`offline_sqlite` 留空时自动探测） |
| `name` | `string` | 是 | 源显示名称 |
| `description` | `string` | 否 | 源描述信息 |
| `manifestUrl` | `string` | 否 | 清单地址（如 `bangumi_archive` 的 `aux/latest.json`，需 `http/https`） |
| `downloadUrl` | `string` | 否 | 离线包直链 URL（支持 `.zst`/`.zstd`、`.gz`/`.gzip`、`.zip` 或裸文件，需 `http/https`） |
| `releaseApiUrl` | `string` | 否 | GitHub Release API（或同构 JSON）端点，用于滚动 Tag（如 `nightly`）基于 `updated_at` 与 `size` 检测更新 |
| `assetName` | `string` | 否 | 配合 `releaseApiUrl` 匹配指定发布资产文件名 |
| `compression` | `string` | 否 | 压缩格式：`auto`（或留空，按 URL 后缀识别）、`zst`/`zstd`、`gz`/`gzip`、`zip`、`none`/`raw` |
| `sizeHintBytes` | `int64` | 否 | 预估文件大小（字节，非负整数） |
| `defaultTagDictId` | `string` | 否 | 默认关联的 `tag_dictionary` 源 `id` |
| `nsfwRule` | `string` | 否 | NSFW 判定规则提示（如 `non_h_safe`、`non_h_exempt`） |
| `autoUpdateDefault` | `string \| bool` | 否 | 默认自动更新周期：`"manual"` / `"weekly"` / `"monthly"`（向后兼容旧布尔值 `true` → `"weekly"`、`false` → `"manual"`） |
| `homepage` | `string` | 否 | 源项目主页 URL（需 `http/https`） |
| `contributeUrl` | `string` | 否 | 映射贡献 / PR / Issue 链接 URL（需 `http/https`） |
| `default` | `bool` | 否 | 是否标记为默认推荐源 |

### 清单示例

```json
{
  "schema": "mangaalpha-repo-v1",
  "version": "2026.11.25.1",
  "name": "社区开放元数据仓库",
  "description": "提供离线索引库、标签中文词典与脱敏映射包",
  "homepage": "https://github.com/BlackMuseCode/mangaalpha-metadata-repo",
  "updatedAt": "2026-11-25T00:00:00Z",
  "sources": [
    {
      "id": "bgm-zh",
      "kind": "bangumi_archive",
      "name": "Bangumi 中文简介增强镜像",
      "manifestUrl": "https://example.invalid/bgm/latest.json",
      "autoUpdateDefault": "weekly",
      "default": true
    },
    {
      "id": "open-meta-v1",
      "kind": "offline_sqlite",
      "schema": "mangaalpha_meta_v1",
      "name": "社区开放漫画离线库",
      "downloadUrl": "https://example.invalid/open-meta.sqlite.zst",
      "releaseApiUrl": "https://api.example.invalid/repos/org/repo/releases/latest",
      "assetName": "open-meta.sqlite.zst",
      "compression": "zst",
      "sizeHintBytes": 52428800,
      "defaultTagDictId": "zh-tags-v1",
      "nsfwRule": "non_h_safe"
    },
    {
      "id": "zh-tags-v1",
      "kind": "tag_dictionary",
      "schema": "tag_translation_text_v1",
      "name": "标签中文翻译词典",
      "downloadUrl": "https://example.invalid/db.text.json.gz",
      "compression": "gz"
    },
    {
      "id": "community-mappings-v1",
      "kind": "mapping_pack",
      "schema": "mangaalpha_mapping_v1",
      "name": "社区脱敏映射包",
      "downloadUrl": "https://example.invalid/mappings.ndjson.gz",
      "compression": "gz",
      "contributeUrl": "https://github.com/BlackMuseCode/mangaalpha-metadata-repo/pulls"
    }
  ]
}
```

## 3. 官方 SQLite 标准：`mangaalpha_meta_v1` 与 `v2`

### `mangaalpha_meta_v1` 建表 SQL

```sql
CREATE TABLE entries (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  title_alt TEXT DEFAULT '',
  authors TEXT DEFAULT '[]',
  summary TEXT DEFAULT '',
  tags TEXT DEFAULT '[]',
  category TEXT DEFAULT '',
  cover_url TEXT DEFAULT '',
  rating REAL DEFAULT 0,
  is_nsfw INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER DEFAULT 0,
  extra_json TEXT DEFAULT '{}'
);
```

- `authors` / `tags` 推荐使用 JSON 字符串数组（也兼容 `,`、`;`、`|`、`\n` 分隔文本，读取时自动清洗去重）。
- `cover_url` 若包含 40 位十六进制 SHA-1 摘要，Sidecar 自动提取写入 `thumb_sha1` 索引。
- **纯 Go 流式解压与只读 Sidecar**：下载同步支持 `.zst`/`.zstd`、`gzip`、`.zip`（自动提取首个 `.sqlite`/`.sqlite3`/`.db` 并跳过 `__MACOSX/`）及裸 `.sqlite`，解压受 **`8 GiB`**（Web 上传 **`10 GiB`**）上限保护；严格以 `mode=ro&_pragma=query_only(1)`（无 `-wal` 时加 `immutable=1`）只读打开上游库，并在旁构建 Sidecar 索引（`ext_meta`、`ext_entries`、`ext_entry_keys`、`ext_fts` FTS5 虚表），实现小于 `5ms` 的标题召回、多别名检索与 SHA-1 指纹反查。

### 向后兼容扩展：`mangaalpha_meta_v2`

检测到 `entries` 存在扩展列/`cover_blob`、`books` 分表，或 `meta`/`ext_meta` 表中 `key='schema'` 为 `'mangaalpha_meta_v2'` 时自动识别为 `mangaalpha_meta_v2`：

#### 可选 `entries` 扩展列

| 列名 | 类型 | 说明 |
| --- | --- | --- |
| `status` | `TEXT` | 连载状态（如 `ONGOING`、`ENDED`、`HIATUS`、`ABANDONED`） |
| `title_sort` | `TEXT` | 排序标题（参与 Sidecar 别名精确检索与 FTS5） |
| `publisher` | `TEXT` | 出版社 / 发行方 |
| `language` | `TEXT` | 语言代码（如 `zh`、`ja`、`en`） |
| `release_date` | `TEXT` | 出版/发布日期（建议 `YYYY-MM-DD`） |
| `total_book_count` | `INTEGER` | 计划总卷数 |
| `age_rating` | `INTEGER` | 年龄分级；`>= 18` 时自动保守标记 `is_nsfw = true` |
| `reading_direction` | `TEXT` | 阅读方向（`RIGHT_TO_LEFT`、`LEFT_TO_RIGHT`、`VERTICAL`、`WEBTOON`） |
| `links_json` | `TEXT` | 外部链接 JSON 数组，格式 `[{"label":"Bangumi","url":"https://..."}]` |
| `sharing_labels_json` | `TEXT` | 共享标签 JSON 数组或分隔文本（含成人关键词时标记 NSFW） |
| `cover_blob` | `BLOB` | 系列封面二进制图片（JPEG/PNG/WebP/GIF，上限 `16 MiB`） |

当 `entries.cover_url` 为空且存在非空 `cover_blob` 时，Sidecar 仅编码虚拟引用 `sqlite-blob://<sourceID>/open-entry/<entryID>`，首次访问封面时再按需懒加载、校验魔数并原子落盘缓存。

#### 可选 `books` 分表结构

```sql
CREATE TABLE books (
  series_entry_id TEXT NOT NULL,
  book_key TEXT NOT NULL,
  file_name TEXT DEFAULT '',
  number TEXT DEFAULT '',
  number_sort REAL,
  title TEXT DEFAULT '',
  summary TEXT DEFAULT '',
  release_date TEXT DEFAULT '',
  authors_json TEXT DEFAULT '[]',
  tags_json TEXT DEFAULT '[]',
  isbn TEXT DEFAULT '',
  links_json TEXT DEFAULT '[]',
  cover_url TEXT DEFAULT '',
  cover_blob BLOB,
  PRIMARY KEY (series_entry_id, book_key)
);
```

- 命中含 `books` 分表的条目时，通过三层瀑布流（① 归一化文件名精确匹配 → ② 明确无歧义卷号匹配 → ③ 归一化标题相似度；仅双方各有一册时允许一对一回退）对齐写入 `book_metadata`，严格遵守 9 个分册字段锁（`TitleLock`、`SummaryLock`、`NumberLock`、`NumberSortLock`、`ReleaseDateLock`、`ISBNLock`、`AuthorsLock`、`TagsLock`、`LinksLock`），并跳过 `match_origin IN ('manual', 'agent')` 的已锁定单册。
- `books.cover_blob` 编码为 `sqlite-blob://<sourceID>/open-book/<recordID>`（独立转义复合键并校验父条目归属，歧义拒绝读取）；写入非 Bangumi 外部源时保留系列已有 `bgm_subject_id`。

## 4. Komga 离线数据库直连规范：`komga_sqlite_v1`

`ProbeSQLiteFile` 检测到包含 `SERIES`、`SERIES_METADATA`、`BOOK`、`BOOK_METADATA` 等核心表时自动识别为 `komga_sqlite_v1`，支持两种只读接入方式：

- **Web 流式上传（`POST /admin/api/metadata/sources/upload`）**：
  - 受 `requireAdmin`、同源 CSRF 与 `X-FK115-User-Id` 保护；`multipart/form-data` 支持 `name`、`sourceId`、`description`、`kind`、`enabled`、`tagDictSourceId`、`tagDisplayMode`、`autoUpdate` 与 `file` 字段，接受 `.sqlite` / `.sqlite3` / `.db` / `.zip` / `.gz` / `.zst`（单文件上限 **`10 GiB`**，总请求体上限 **`10 GiB + 2 MiB`**，Nginx `client_max_body_size` / Caddy `request_body max_size` 可设为 `10739515392` 字节）。
  - 暂存直接落盘 `<DataDir>/extmeta/tmp`（请求结束后清理，启动自动清理残余），校验 SQLite 头、表结构与 Sidecar 索引后才发布新源（`201 Created`）或替换已有源（`200 OK`）。
- **本机只读挂载（`localPath`）与 WAL Checkpoint 注意事项**：
  - 禁止软链接逃逸与 `..` 路径穿越；复制或上传 Komga 数据库前应先停止 Komga 或在其所在端执行 `PRAGMA wal_checkpoint(TRUNCATE);`；
  - 本机源在 `-wal` 与 `-shm` 均可读时尝试读取 WAL 并复核表结构，失败或边车缺失时以 `immutable=1` 读取主文件（回退期间隐藏 NSFW 的账号暂无法读取该源 BLOB 封面以防未合并分级变更泄漏）；发现非空 `-wal` 时列表与概览接口返回 `walWarning`、`walWarningBytes` 与 `walWarningMessage`。
- **全量映射与 BLOB 懒缓存**：同步映射系列/分册全部元数据（保留已有 `bgm_subject_id`）及按三层瀑布流对齐单册；系列/分册封面仅保存虚拟引用 `sqlite-blob://<sourceID>/komga-series/<thumbnailID>` 与 `sqlite-blob://<sourceID>/komga-book/<thumbnailID>`，按需懒加载校验 JPEG/PNG/WebP/GIF 魔数（上限 `16 MiB`）并以 `singleflight` 缓存到 `<DataDir>/thumbnails/extmeta/`。

## 5. 通用四表图库 SQLite 规范：`gallery_v1`

检测 `sqlite_master` 存在 `gallery` 表或显式指定 `schemaType = "gallery_v1"` 时启用：

```sql
CREATE TABLE gallery (
  gid INTEGER PRIMARY KEY,
  token TEXT,
  title TEXT,
  title_jpn TEXT,
  category TEXT,
  thumb TEXT,
  uploader TEXT,
  posted INTEGER,
  filecount INTEGER,
  filesize INTEGER,
  expunged INTEGER,
  removed INTEGER,
  replaced INTEGER,
  rating REAL,
  root_gid INTEGER
);

CREATE TABLE tag (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE gid_tid (gid INTEGER NOT NULL, tid INTEGER NOT NULL, PRIMARY KEY (gid, tid));
CREATE TABLE gallery_meta (key TEXT PRIMARY KEY, value TEXT);
```

- **标签与作者拆分**：`artist:<name>` 与 `group:<name>` 自动提取去重写入 `authors`，其余 `namespace:tag` 保留至 `tags` 并支持词典翻译。
- **严格 NSFW 判定**：**仅当 `gallery.category` 去空白并忽略大小写后严格等于 `"Non-H"` 时判为 `isNsfw = false`**；其余全部分类（含 `Manga`、`Doujinshi`、`Artist CG`、`Game CG`、`Image Set`、`Cosplay`、`Western`、`Misc` 或空值）一律标记 `isNsfw = true`。

## 6. 标签翻译词典：`tag_translation_text_v1`

支持纯文本 `db.text.json` 或 Gzip 压缩 `db.text.json.gz`，解压上限 **`64 MiB`**：

```json
{
  "data": [
    {
      "namespace": "female",
      "data": {
        "glasses": { "name": "眼镜" }
      }
    }
  ]
}
```

- 带命名空间标签按 `namespace` + 小写 `tag` 精确查表；裸标签从非 `rows` 命名空间汇总表兜底查找。
- 支持三种显示模式（`tagDisplayMode`）：`zh`（默认，命中返回中文译名）、`bilingual`（译名不同时返回 `中文 (原文)`）、`raw`（始终原文）。

## 7. 社区脱敏映射包：`mangaalpha_mapping_v1`

基于 `.ndjson` 或 `.ndjson.gz`（流式上限 **`64 MiB`**；空映射包可零报错同步为 `0` 条记录，但不会单独满足「存在已就绪离线源」校验）：

```json
{"schema":"mangaalpha_mapping_v1","key":"水星领航员","rawKey":"[天野梢] ARIA Vol.01","author":"天野梢","targetSource":"bangumi","targetId":"539","isNsfw":false,"origin":"manual"}
```

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `schema` | `string` | 是 | 固定 `"mangaalpha_mapping_v1"` |
| `key` | `string` | 是 | 清洗归一后的核心作品名（`ExactTitleKey`） |
| `rawKey` | `string` | 否 | 原始目录名或副标题键（`SearchKey` + `ExactTitleKey`） |
| `author` | `string` | 否 | 作者名，用于同标题消歧 |
| `targetSource` | `string` | 是 | `"bangumi"`、`"gallery_v1"` 或 `"mangaalpha_meta_v1"` |
| `targetId` | `string` | 是 | 目标条目 ID |
| `isNsfw` | `bool` | 否 | 是否 NSFW；导出默认严格排除 |
| `origin` | `string` | 否 | `"manual"`、`"agent"`、`"auto"` |

- **四级双键匹配优先级**：① `normKey + normAuthor` → ② `normKey`（无作者冲突）→ ③ `normRawKey + normAuthor` → ④ `normRawKey`（无作者冲突）。同作品名存在不同作者冲突映射时拒绝盲目猜测。
- **脱敏红线规则（导入与导出均强制丢弃命中记录）**：含控制字符；含 URL Scheme（`http://`、`https://`、`ftp://`、`dav://`、`davs://`、`smb://`、`file://`、`socks5://`、`magnet:?` 等）；含 Windows 盘符/UNC 或常见 Unix 系统路径；含 IPv4/IPv6 字面量；含 JWT 或凭据关键字（`fk115_`、`Bearer `、`access_token`、`refresh_token`、`downurl`、`password=`、`api_key=`、`ghp_`、`github_pat_` 等）。
- **社区 PR 贡献流程**：管理后台选择书库与绑定来源（默认 `manual` + `agent`、不勾选 NSFW）→ 点击「预览脱敏结果」并抽检前 30 条样本 → 下载 `.ndjson` → Fork `BlackMuseCode/mangaalpha-metadata-repo` 提交 PR。

## 8. 包内嵌入式元数据线索（`ComicInfo.xml` / `galleryinfo.txt`）

严守零隐式拆包铁律：批量刮削仅复用数据库中已缓存的首卷 `book_metadata`（单文件安全上限 `512 KiB`，自动剥离 UTF-8 BOM）：

- **`ComicInfo.xml`**：标准 `encoding/xml` 解析天然防 XXE；提取 `<Title>`、`<Series>`、`<Summary>`、`<Genre>`、`<Tags>` 及聚合作者（`<Writer>`、`<Penciller>`、`<Inker>`、`<Colorist>`、`<Letterer>`、`<CoverArtist>`、`<Editor>`、`<Translator>`）；从 `<Web>`（仅 `http/https`）提取条目 ID；`<AgeRating>` 为 `Adults Only 18+`、`18+`、`R18`、`R18+`、`X`、`Explicit` 时标记 NSFW。
- **`galleryinfo.txt`**：支持 `Title`、`Japanese Title`/`title_jpn`、`Series`、`Artist`/`Author`/`Group`/`Circle`、`Tags`/`Tag`、`Category`（`Non-H` 判定 NSFW）、`URL`/`Source`、`GID`/`Gallery ID` 与多行 `Uploader Comment`/`Comment`/`Summary`。

## 9. 防 SSRF、封面限流熔断与蜂窝网络保护

- **防 SSRF 网络客户端**：统一限制 `http`/`https`、拦截私网/回环/CGNAT/Fake-IP 字面量及内网主机名、直连 DNS Rebinding 检测（跳过 `0.0.0.0`/`::`，放行 `198.18.0.0/15` 与 `fc00::/18` Fake-IP）、重定向限 5 跳并跨域剥离敏感头（详见 [安全模型](/reference/security)）。
- **封面抓取限流与校验**：并发上限 `2`、令牌桶默认 `1 req/s`（burst `2`）、`singleflight` 去重；单张封面上限 `10 MiB`，校验 JPEG/PNG/WebP/GIF 魔数；缓存路径严格锁定在 `<DataDir>/thumbnails/extmeta/`。
- **负缓存与熔断器**：`404` 或非图片魔数写入 **`5 分钟`** 负缓存；上游返回 `403` / `429` / `503` 时开启熔断器并指数退避冷却 **`30s → 60s → 180s → 10m`（封顶）**，恢复 `200 OK` 后复位。
- **蜂窝计量网络守卫**：Android 内嵌服务下手动同步返回 `409 CELLULAR_CONFIRM_REQUIRED` 需二次确认（`allowCellular: true` / `?allow_cellular=1`），定时任务自动跳过，多包同步逐包复检；本地上传与 `localPath` 不受限制。

## 相关页面

- [元数据刮削中心](/manual/admin/metadata)
- [AI Agent API 参考](/reference/agent-api)
- [安全模型与 SSRF 边界](/reference/security)
- [内容元数据与刮削指南](/guide/metadata-scraping)
