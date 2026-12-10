---
title: AI Agent API 参考 (/api/agent/v1)
description: MangaAlpha AI Agent 专用管理接口完整参考：一键设备授权流、Manifest 与 Guide 端点、扩展源发现与多源顺延刮削、批量绑定、蜂窝 409 与脱敏 GitHub Issue 反馈契约。
---

# AI Agent API 参考（`/api/agent/v1`）

<PageMetaBar role="主管理员与 AI Agent" entry="/api/agent/v1" since="v3.0.0" />

MangaAlpha 内置专为 AI Agent（Claude Code、Codex、Cursor、Antigravity、MCP Server 与自动化运维脚本）设计的书库治理接口 `/api/agent/v1/*`。所有管理端点均受管理员权限约束（普通用户与非管理员 Key 返回 `403`）。

与面向前端的完整 Komga 分页结构相比，`/api/agent/v1` 具备以下特性：

1. **自描述能力发现**：`GET /api/agent/v1/manifest` 一次性返回当前版本、支持的存储源、刮削模式、批量动作与完整端点目录。
2. **紧凑高信噪比 JSON**：`GET /api/agent/v1/series` 省略前端布局冗余字段，直接返回目录名、相对路径、Bangumi 匹配状态、置信度、作者与 NSFW 标记。
3. **管理员视角可见性**：即使前台开启隐藏 NSFW（`show_nsfw = false`），Agent 默认（`nsfw=all`）仍可审查与修正 NSFW 条目，并可通过 `include_hidden=true` 查看隐藏书库。
4. **单次 200 条批处理**：`POST /api/agent/v1/series/batch` 支持单次提交最多 `200` 条异构或同构操作。
5. **只读脱敏扩展源发现与多源顺延刮削**：开放扩展源与书库源链只读发现、白名单脱敏候选搜索、强制写入 `matchOrigin: "agent"` 的绑定/清除与多源刮削调度，不开放源增删或改写书库源链顺序。

## 1. 认证准备

### 方式一：AI Agent 一键授权流（推荐）

无需手输密码或手动复制 API Key：

1. 在「管理后台 → 元数据刮削」找到 **「使用 AI Agent 协助匹配未命中作品」** 卡片，点击 **「复制给 AI Agent」** 并粘贴给 AI Agent。
2. Agent 免鉴权读取公开只读指引：`GET /api/agent/v1/guide`（或 `GET /api/agent/v1/playbooks/bangumi-match`，不含私密书库数据）。
3. Agent 调用 `POST /api/agent/v1/auth/requests` 发起授权请求，返回 `10` 分钟有效的浏览器确认链接（`/agent-auth/<requestId>`）与 6 位核对码（例如 `K7M-92Q`）。
4. 管理员在浏览器打开链接、核对一致后点击 **「批准授权」**：
   - 支持轮询的 Agent 凭 `X-Poll-Token` 调用 `GET /api/agent/v1/auth/requests/<requestId>` **一次性自动取走密钥**（取走即销毁内存明文）；
   - 纯聊天型 Agent 也可直接从批准成功页复制密钥发回对话。
5. 签发的密钥记录在后台账号与 API Key 列表中，可随时吊销。

### 方式二：手动创建 API Key 与请求头

在 `/admin?tab=security`（支持 `?presetKey=<备注名>` 预填）创建 API Key，并在所有请求中携带以下任一认证头（亦兼容 HTTP Basic Auth）：

```http
Authorization: Bearer fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

或：

```http
X-API-Key: fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

## 2. 能力清单、Guide 与全局概览

| 端点 | 鉴权 | 说明 |
| --- | --- | --- |
| `GET /api/agent/v1/guide` | 免鉴权（公开指引） | 返回内置 Markdown 指引；带 `?format=json`（或 JSON Accept 头）返回 `guideMarkdown` 与统一 `feedback` 契约对象 |
| `GET /api/agent/v1/playbooks/bangumi-match` | 免鉴权（公开指引） | 返回 Bangumi 匹配操作指南与统一 `feedback` 契约对象（支持 `?format=json`） |
| `GET /api/agent/v1/manifest` | 需要管理员 API Key | 返回 API 版本、鉴权方式、`feedback` 契约、`providers`、`scrapeModes`、`metadataSourceKinds`、`batchActions`、`jobTypes` 与端点目录 |
| `GET /api/agent/v1/overview` | 需要管理员 API Key | 返回有效/隐藏书库数、系列/单册数、NSFW 数、`showNsfw` 开关、Bangumi 统计，以及 `extmeta` 就绪源、自定义源链、待重配书库、进行中任务与在线补全摘要 |

```bash
curl -fsS -H "Authorization: Bearer $FK115_API_KEY" \
  http://127.0.0.1:25600/api/agent/v1/overview
```

## 3. 书库管理与扫描

- `GET /api/agent/v1/libraries?include_hidden=true`：列出全部书库（默认包含隐藏书库，`hidden: true` 标识已隐藏）。
- `POST /api/agent/v1/libraries`：创建书库：
  - 115 网盘：`{"name": "日漫连载", "providerType": "115", "rootCid": "123456", "oneShot": false}`
  - 本地 / SMB：`{"name": "NAS 漫画", "providerType": "local", "rootPath": "/share/manga", "oneShot": false}`
  - WebDAV：`{"name": "CloudDrive2 书库", "providerType": "webdav", "webdavAccountId": "<id>", "rootPath": "/comics"}`
- `PATCH /api/agent/v1/libraries/{libraryID}`：修改书库名称、单本模式或隐藏状态（设为 `{"hidden": true}` 等价于 `enabled: false`，保留全量数据并立即取消该书库排队/运行中的任务）。
- `POST /api/agent/v1/libraries/{libraryID}/scan`：触发指定书库扫描（隐藏书库拒绝启动）。
- `POST /api/agent/v1/scans`：传入 `{"libraryId": ""}` 触发全部未隐藏书库扫描。
- `POST /api/agent/v1/ingest/notify`（`v4.2.0+`）：外部文件/目录落盘或删除增量刷新通知，按最长根路径前缀自动匹配启用的物理书库（支持本地 / SMB、WebDAV 与 115 路径/CID，支持 `delaySec`、`recursive`、`expectFiles`、`triggerScrape`），无需全库重扫即可局部刷新并异步触发联合库主键增量同步与离线微刮削。
- `POST /api/agent/v1/libraries/{libraryID}/ingest`（`v4.2.0+`）：向指定物理书库提交局部路径刷新/删除（隐藏库返回 `409 LIBRARY_HIDDEN`，联合库返回 `400 UNION_NOT_DIRECTLY_INGESTIBLE`，队列满返回 `429 QUEUE_FULL`）。
- `GET /api/agent/v1/ingest/{ingestID}`（`v4.2.0+`）：查询外部增量入库任务状态（`queued` / `running` / `retrying` / `waiting_scan` / `success` / `partial` / `failed` / `canceled`）与增删统计。
- `DELETE /api/agent/v1/libraries/{libraryID}`：仅删除书库索引记录，绝不删除源盘或网盘文件。

## 4. 系列检索、候选与多源/单卷绑定

### 系列分页检索与详情

- `GET /api/agent/v1/series` 支持参数：
  - `page`（从 `0` 开始）、`size`（默认 `50`，最大 `200`）
  - `search` / `q`：检索标题、原始目录名、别名或作者
  - `library_id`：限定书库 ID（可重复传参或逗号分隔）
  - `scrape_status`：`none` | `matched` | `unmatched`
  - `nsfw`：`all`（默认）| `only` | `exclude`
  - `include_hidden`：`true` | `false`（默认 `false`）
  - `publisher`、`genre`、`tag`、`author`、`status`、`sort`
- `GET /api/agent/v1/series/{seriesID}`：返回完整 `metadata`（含 `*Lock`、`isNsfw`、`nsfwLock`、`extSourceId`、`extEntryId`、`matchOrigin` 及稀疏多源绑定摘要 `metadataBindings`；上游外部封面 URL 与本地缓存路径不在外发字段中序列化）、阅读进度与单册文件列表。

### 候选检索与系列绑定（严格脱敏 DTO）

- `GET /api/agent/v1/series/{seriesID}/bangumi/candidates?q=<关键词或ID>`：检索 Bangumi 候选条目与目录名清洗结果 `parsed`。
- `GET /api/agent/v1/series/{seriesID}/metadata/candidates?sourceId=<sourceId>&q=<关键词>`：检索指定来源（默认 `bangumi`，或已启用的就绪 `offline_sqlite` 源）的候选条目。响应采用**白名单脱敏 DTO**（剥离图库 Token、上游封面/原始 URL、Komga 本地路径与 `rawFields`，仅保留清洁公开链接与 `hasCover` 标记）；隐藏书库系列返回 `404`。
- `GET /api/agent/v1/series/{seriesID}/metadata/bindings`：查看当前系列的 `bgmSubjectId`、`extSourceId`、`extEntryId`、`matchOrigin` 与 `bindings` 明细（默认含隐藏书库并标记 `libraryHidden: true`，传 `?include_hidden=false` 返回 `404`）。
- `PUT /api/agent/v1/series/{seriesID}/metadata/binding`：绑定扩展源条目 `{"sourceId": "<sourceId>", "entryId": "<entryId>"}`，服务端强制固定写入 `matchOrigin: "agent"` 并自动对齐卷级元数据；隐藏书库系列返回 `404`。
- `DELETE /api/agent/v1/series/{seriesID}/metadata/binding`：清除该系列的外部源绑定与自动对齐的卷级外源绑定，**严格保护手动/Agent 单卷绑定与既有 Bangumi 绑定不被误清**；隐藏书库系列返回 `404`。

### 单卷 Bangumi 关联绑定（v3.5.0+）

- `GET /api/agent/v1/books/{bookID}/bangumi/candidates`：返回 `seriesBound`、`seriesSubjectId`、`currentSubjectId` 与候选列表 `candidates`（按 `group` 分为 `tankobon` 单行本、`related` 关联书籍及一层子单行本、`parent` 所属系列条目，每项含 `subjectId`、`relationType`、`relationLabel`、`selected`、`isNsfw`、`nsfwKnown` 等）。传 `?live=1` 可从 Bangumi 实时刷新候选与官方分级；当前只能读取离线结果时 `liveUnavailable` 为 `true`。
- `PUT /api/agent/v1/books/{bookID}/bangumi/binding`：提交 `{"subjectId": 12345}`（可带 `?live=1` 在线复核），返回 `bookId`、`subjectId`、`isNsfw` 与 `matchOrigin: "agent"`。错误码包括 `409 BANGUMI_SERIES_UNBOUND`（所属系列未绑定）、`409 BANGUMI_NSFW_CONFLICT`（系列锁定为非 NSFW）、`400 UNRELATED_BANGUMI_SUBJECT`（无关条目）与 `502 BANGUMI_SUBJECT_UNVERIFIED`（无法核验关联或官方分级）。
- `DELETE /api/agent/v1/books/{bookID}/bangumi/binding`：清除当前卷 Bangumi 绑定与封面候选（保留其他源、自定义封面、字段锁与阅读进度），写入 `subjectId: 0` 与 `matchOrigin: "manual_unmatched"`，后续自动回填将跳过此卷。

## 5. 批量修正系列元数据（`POST /api/agent/v1/series/batch`）

单次最多提交 **`200`** 条操作，支持异构 `operations` 数组或同构 `seriesIds` 格式：

```bash
curl -fsS -X POST \
  -H "Authorization: Bearer $FK115_API_KEY" \
  -H "Content-Type: application/json" \
  http://127.0.0.1:25600/api/agent/v1/series/batch \
  -d '{
    "operations": [
      { "seriesId": "s_abc123", "action": "bind_bangumi", "subjectId": 539 },
      {
        "seriesId": "s_def456",
        "action": "patch_metadata",
        "patch": { "title": "水星领航员（完全版）", "titleLock": true, "isNsfw": false, "nsfwLock": true }
      },
      { "seriesId": "s_ghi789", "action": "bind_extmeta", "sourceId": "msrc_openmeta", "entryId": "101" },
      { "seriesId": "s_jkl012", "action": "auto_scrape" }
    ]
  }'
```

支持动作：`bind_bangumi`、`bind_extmeta`、`clear_extmeta`、`auto_scrape`、`patch_metadata`（局部修改标题、排序名、状态、方向、出版社、简介、分类、标签、封面来源 `auto`/`bangumi`/`book`、`isNsfw` 及 `*Lock`）、`clear_bangumi`。

> **人工与 Agent 绑定保护边界**：通过后台手动绑定写入 `match_origin = "manual"`，通过 Agent 绑定写入 `match_origin = "agent"`。所有批量自动刮削（含 `mode: "force"`）均自动跳过这两类系列并尊重 `*Lock` 字段锁。

## 6. 扩展数据源只读发现与多源顺延刮削

- `GET /api/agent/v1/metadata/sources?kind=...`：列出已配置数据源（`offline_sqlite` / `bangumi_archive` / `tag_dictionary` / `mapping_pack`）及 `builtinBangumi` 状态，返回白名单脱敏 DTO（**严禁暴露 `localPath` / `sidecarPath` / `dbPath`、上游凭据 URL 或原始错误文本**）。
- `GET /api/agent/v1/libraries/{libraryID}/metadata-sources`：查询书库多源顺延链 `sources`、`hasReadySource` 与 `chainState`（隐藏库默认返回 `200` 附 `hidden: true`，传 `?include_hidden=false` 返回 `404`）。
- `POST /api/agent/v1/metadata/scrape`：启动多源顺延批量刮削（返回 `202 Accepted`），默认 `mode: "incremental"`、`allowOnline: false`；省略书库参数时自动跳过隐藏库与联合子库，显式传入隐藏库或联合子库返回 `503 METADATA_UNAVAILABLE`（不存在返回 `404`），并发任务返回 `409 METADATA_BUSY`，无就绪离线源返回 `400 NO_READY_METADATA_SOURCES`。
- `GET /api/agent/v1/metadata/scrape-runs?limit=20` 与 `GET /api/agent/v1/metadata/scrape-runs/{runID}`：查看运行历史与当前在线补全状态 `onlineEnrich`。

## 7. Bangumi 离线库、蜂窝 `409`、任务取消与系统设置

- `POST /api/agent/v1/bangumi/scrape`：触发 Bangumi 刮削（`mode`: `incremental` | `retry_unmatched` | `force`）。
- `POST /api/agent/v1/bangumi/archive/update`：更新当前配置的 Bangumi 离线源（支持 `{"force": true}`）；**若当前处于移动蜂窝计量网络且未确认，返回 `409 Conflict`（`{"code": "CELLULAR_CONFIRM_REQUIRED", ...}`）**，经用户确认后可传 `"allowCellular": true` 或 `?allow_cellular=1` 单次放行。
- `GET` / `PUT /api/agent/v1/bangumi/archive/source` 与 `schedule`：切换 `zh_cn` / `official` / `custom` 源及 `weekly` / `monthly` 定时同步。
- `GET` / `PUT` / `DELETE /api/agent/v1/diagnostics` 与 `export`、`config`：管理与导出脱敏诊断事件。
- `GET /api/agent/v1/update`、`POST /api/agent/v1/update/check`、`PUT /api/agent/v1/update/config`：版本与更新检测管理。
- `GET /api/agent/v1/jobs?limit=20` 与 `POST /api/agent/v1/jobs/{jobType}/{runID}/cancel`：汇总查看任务并取消运行中任务（`jobType` 支持 `scan`、`bangumi`、`metadata`、`cover`，成功返回 `204 No Content`）。
- `GET` / `PATCH /api/agent/v1/settings`：读写系统全局设置（如 `{"showNsfw": false}`）。

## 8. 推荐治理工作流

1. 调 `GET /api/agent/v1/overview`、`metadata/sources` 与 `libraries/{libraryID}/metadata-sources` 检查就绪源与书库源链。
2. 对新增或未命中条目触发 `POST /api/agent/v1/metadata/scrape`（`{"mode": "retry_unmatched", "allowOnline": false}`）并轮询 `scrape-runs/{runID}` 或 `jobs`。
3. 拉取剩余未命中条目：`GET /api/agent/v1/series?scrape_status=unmatched&size=50&page=0`（需排除 NSFW 时附 `&nsfw=exclude`）。
4. 通过 `bangumi/candidates` 或 `metadata/candidates` 核实匹配 ID 后，调 `PUT .../metadata/binding` 或 `POST /api/agent/v1/series/batch` 批量提交。

## 9. AI Agent 反馈契约与脱敏禁忌（v4.2.0 优先官方反馈中心）

`GET /api/agent/v1/manifest`、`GET /api/agent/v1/guide?format=json` 与 `GET /api/agent/v1/playbooks/bangumi-match?format=json` 统一返回标准 `feedback` 对象：

```json
{
  "feedbackCenterUrl": "https://malpha.cc/feedback",
  "inAppFeedbackPath": "/admin?tab=settings#diagnostics",
  "newIssueUrl": "https://github.com/xJogger/MangaAlpha/issues/new",
  "bugUrl": "https://github.com/xJogger/MangaAlpha/issues/new?template=bug_report.yml",
  "featureUrl": "https://github.com/xJogger/MangaAlpha/issues/new?template=feature_request.yml",
  "securityUrl": "https://github.com/xJogger/MangaAlpha/security/advisories/new",
  "draftOnly": true,
  "diagnosticsEndpoint": "/api/agent/v1/diagnostics"
}
```

### 处理规则与强制脱敏禁忌清单

1. **Bug 报错优先走官方反馈中心（`feedbackCenterUrl` / `inAppFeedbackPath`）**：遇 `5xx`、数据不一致或契约异常时先**停止危险重试**，用只读接口核对状态后输出脱敏 Bug 草稿，优先引导用户在 [官方反馈中心](/feedback) 领取反馈码并在软件后台「缓存与设置 → 官方反馈中心」一键附脱敏日志与截图提交；若无法访问官网，再退回 GitHub `bugUrl` 模板。
2. **能力缺口走功能模板（`featureUrl`）**：若 `manifest` 无对应端点或参数，应如实告知用户，**严禁探测未文档化内部接口或谎称完成**，整理脱敏功能需求草稿。
3. **安全隐患走私下通道（`securityUrl`）**：涉及鉴权绕过或隐私泄露风险时，引导走仓库私下安全报告通道（见 [安全模型](/reference/security)），严禁在公开 Issue 披露。
4. **仅出草稿，严禁代发或索取反馈码（`draftOnly: true`）**：向用户输出模板链接与可复制的脱敏 Markdown 代码块，由用户人工核对后自行提交；**严禁 Agent 代为提交，也严禁索取或读取用户的 `MAFB-` 专属反馈码**。
5. **脱敏红线（严禁写入草稿）**：
   - `status.dir` 与任何本地绝对路径；
   - 真实域名、内网 IP 与端口映射；
   - Token、API Key、Session Cookie、账号密码、用户 `MAFB-` 反馈码与真实 `downurl`；
   - 115 账号信息、私人漫画书名或目录名；
   - 未经脱敏处理的原始错误堆栈。
   - **诊断上下文白名单**：如需附上诊断信息，**仅可从 `GET /api/agent/v1/diagnostics` 摘取事件的 `component`、`stage`、`status`、`code` 四个字段**并再次复核脱敏。

## 相关页面

- [元数据仓库与格式规范](/reference/metadata-spec)
- [安全模型与脱敏边界](/reference/security)
- [元数据刮削中心](/manual/admin/metadata)
- [后台任务与队列](/manual/admin/jobs)
