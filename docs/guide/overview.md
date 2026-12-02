---
title: "概述与设计原则"
description: "了解 MangaAlpha v3.7.0 的定位、整体数据流架构、零隐式拆包核心约束，以及当前尚未支持的边界清单。"
---

# 概述与设计原则

<PageMetaBar role="所有用户 / 管理员" entry="http://127.0.0.1:25600/" since="v3.7.0" />

**MangaAlpha**（原名 `fake-komga-115`）是一个 **100% 纯 Go（`CGO_ENABLED=0`）单文件自包含**的 Komga 兼容漫画书库与阅读服务端，并提供支持**远端连接与本机独立运行**的官方 Android 客户端。

服务端将 **115 网盘**、**服务器本地 / SMB 挂载目录** 与 **WebDAV（CloudDrive2 / OpenList / NAS）** 统一纳入同一书库模型，支持按层叠加的联合书库与多种阅读终端接入：

```text
内置网页书架 (/) · 电纸书壳 (/eink) · 阅读历史 (/history) · 阅读器 (/reader/*) · 官方 Android 客户端 · Kobo (/kobo/*, /kobo-send) · Mihon / Koharia · KOReader OPDS · AI Agent (/api/agent/v1)
                       ↓ (Session Cookie / HTTP Basic Auth / Bearer & X-API-Key / Kobo Token)
                                     MangaAlpha
               ├── 115 Open API ──────────────→ downurl + HTTP Range 分块按需流式解压
               ├── WebDAV (CloudDrive2/OpenList) ─→ PROPFIND + 令牌桶限速 + HTTP Range 按需解压
               └── 本地 / SMB 挂载目录 ────────→ 原生 io.ReaderAt 随机直读（免分块缓存 + 空挂载点保护）
```

<ThemedShot id="web-reader" caption="内置网页阅读器（/reader）：默认纯黑护眼画布与桌面双页右翻对开模式，仅在打开阅读时按需流式拉取页图并同步进度。" />

## 核心设计原则

### 1. 零隐式拆包与按需流式读取（核心铁律）

MangaAlpha 面向十万级大型远程网盘与 NAS 书库设计，从存储层到界面层严格遵守 **零隐式拆包** 约束：

- **禁止隐式读包阶段**：服务启动、目录扫描、离线元数据刮削、书架浏览、作品/单篇详情渲染以及 Kobo 同步清单计算过程中，仅读取目录树结构、文件元信息与已落库 SQLite 元数据，**绝不隐式打开或读取任何漫画归档内部字节**（本地磁盘与 SMB 挂载目录同样严守此限制）。
- **允许按需读包阶段**：仅当以下显式操作发生时，系统才按需通过 HTTP Range（或本地随机直读）读取对应归档的必要字节：
  1. 读者实际打开某一卷进行翻页阅读（同时按需建立页表索引、提取单页及 `ComicInfo.xml` 等内嵌信息）；
  2. 管理员在后台显式触发归档维护任务或批量首卷封面提取任务；
  3. 用户主动在收藏夹/阅读列表点击「预先转换」，或 Kobo 设备实际发起某本书的下载请求触发 KePub 转换。

得益于该边界，数万册网盘或 WebDAV 书库在首次入库扫描、全库离线刮削及日常翻阅书架时，不会产生不必要的网盘下载流量，也能避免触发云盘风控或 SMB 元数据风暴。

### 2. 多源存储与原生随机流式解码

- **纯 Go 归档引擎**：内置 ZIP（含非固实 ZipCrypto / WinZip AES-128/192/256）、RAR4/RAR5（含 `-p` / `-hp` 加密包）与 PDF（单图页直抽 + PDFium WebAssembly 复杂页渲染）读取能力，全过程保持流式定位，无需将整本归档下载至本地临时文件。
- **差异化传输路径**：115 与 WebDAV 复用带 `Range` 分块磁盘缓存与限速保护的远程流式接口；本地与 SMB 挂载直接使用 `*os.File`（`io.ReaderAt`）随机直读并跳过 Range 磁盘缓存，减少二次拷贝。
- **冷开书与大库优化**：ZIP 建索引延迟解析局部文件头 `DataOffset`；并发 `ListPages` 经 `singleflight` 合并去重；网页端大库合并浏览由 `groupedShelfCache`（32 MiB LRU）与 `WarmShelf` 后台预热支撑。

### 3. 纯离线优先的多源元数据中心

- **默认不刷上游 API**：大规模刮削优先读取本地 SQLite（内置 Bangumi 中文简介增强离线镜像与只读 Sidecar FTS5 + SHA-1 索引）及社区脱敏映射包，仅在管理员显式授权时才执行低速限流熔断的在线补全。
- **人工与 Agent 校准优先**：手动绑定、`match_origin = 'agent'` 以及各项字段 `*Lock` 均受后续自动刮削与离线增量同步严格保护。

### 4. 多用户强鉴权与只读源文件承诺

- 采用 **1 主管理员 + N 普通用户** 模型（`UserScope` 数据隔离与书库白名单 fail-closed），NSFW 内容按账号授权及个人视图开关双重隔离。
- 书库对所有存储源上的漫画源文件坚持**只读访问**，所有索引、元数据、封面缓存、Kobo 转换结果、密码本与阅读进度均独立保存在 MangaAlpha 自身的数据目录中。

---

## 归档与电子书支持边界

| 格式类别 | 主书库扫描与在线阅读 | Kobo 无线同步 / 推送 | 说明 |
| --- | --- | --- | --- |
| **ZIP / CBZ**（普通及非固实加密） | 支持 | 支持自动转为 KePub | 加密支持 ZipCrypto 与 WinZip AES-128/192/256 |
| **RAR4 / RAR5 / CBR**（非固实及加密） | 支持 | 支持自动转为 KePub | 支持 `-p` 与 `-hp` 加密；不支持固实或分卷 RAR |
| **PDF**（普通及空用户密码加密） | 支持 | 支持批量渲染转为 KePub | 单图直抽 + PDFium WebAssembly 双层渲染（长边上限 `2200px`） |
| **EPUB / `.kepub.epub`** | 不扫描入主书库 | 支持通过 `/kobo-send` 推送 | 上传后纯 Go 注入 `koboSpan` 转为 KePub 推送至 Kobo 设备 |

---

## 尚不支持清单

在规划书库与工作流前，请确认当前 `v3.7.0` 明确不支持以下能力：

- **归档格式限制**：不支持固实（Solid）RAR、分卷 RAR 以及 `7z` 压缩包；设置了非空打开密码的 PDF 会直接返回 `PDF_PASSWORD_NOT_SUPPORTED`。
- **主书库流式电子书**：主书库目录扫库依然不支持 `epub`、`mobi` 等流式排版电子书格式（仅支持通过个人端 [Kobo 无线同步与推送](/manual/account/kobo-sync) 的 `/kobo-send` 独立上传 `.epub` / `.kepub.epub` 推送至 Kobo）。
- **源文件写操作**：不支持在 MangaAlpha 内对远程网盘、WebDAV 或本地磁盘上的原始漫画文件执行上传、删除、移动或重命名操作。
- **公开自助注册**：不支持开放式自助注册，所有普通用户账号必须由主管理员在后台统一创建并授予书库访问权限。
- **无 Range 能力源的整包下载兜底**：当上游 115 `downurl` 或 WebDAV 服务端不支持 HTTP `Range` 请求时，系统不会静默触发整包下载，而是明确返回 `501 RANGE_NOT_SUPPORTED`。

---

## 下一步

- 准备部署服务端：查看 [安装与首次启动](/guide/installation)
- 规划网盘、NAS 与联合书库：查看 [存储源与联合书库](/guide/storage-and-libraries)
- 为不同设备挑选阅读端：查看 [客户端选型指南](/guide/clients-choice)
- 深入了解内部模块划分：查看 [系统架构](/reference/architecture)
