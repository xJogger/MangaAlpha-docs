---
title: 墨水屏生态与双入口 OPDS 指南
description: 开放式 Android 墨水屏（双 APK 原生电纸书书架）、封闭式墨水屏（官方 KOReader 插件）与 Kobo 无线同步选型建议，服务端网页 /eink 退役说明、/api/v1/eink/* 实时算力卸载及双入口 OPDS v1.2 + OPDS-PSE 规范。
---

# 墨水屏生态与双入口 OPDS 指南

<PageMetaBar role="所有用户" entry="/api/v1/eink/* · /api/opds/v1.2 · /opds/v1.2/catalog" since="v3.0.0" />

MangaAlpha 针对不同硬件形态与系统开放程度的墨水屏阅读器提供了对应原生接入方案：覆盖开放式 Android 墨水屏双 APK 原生电纸书书架与阅读器、封闭式墨水屏官方 KOReader 插件、Kobo 原生无线书库同步、服务端实时算力卸载，以及面向第三方阅读器的双入口 OPDS v1.2。

::: info 服务端网页 `/eink` 壳已退役
早期的浏览器 `/eink` 零滚动 ES5 网页书架壳已正式退役。访问 `/eink` 现在仅展示纯黑白静态引导页，用于引导用户安装官方原生客户端或返回标准书架 `/`。请按下方硬件形态选择对应的原生客户端或 OPDS 接入方式。
:::

## 墨水屏设备接入选型建议

| 设备类型 | 推荐接入方案 | 核心特点与同步能力 | 参考文档 |
| --- | --- | --- | --- |
| **开放式 Android 墨水屏** | **官方 Android 标准版 APK / 墨水屏专版 APK** | 两版共用同一套纯黑白零闪烁原生电纸书书架与阅读器；**标准版**开启电纸书模式直接进入原生书架且保持本机内置服务端不断连，支持随时切回彩色模式；**墨水屏专版**约 20 MB、零 WebView 零模型、兼容 Android 6.0+；均支持硬件反射 EPD 全刷、`250ms` 白黑双闪回退、零滚动分页设置、实体键翻页与独立 `android.reader.eink.*` 配置 | [官方 Android 客户端](/clients/android) |
| **封闭式墨水屏（Kindle / Kobo / PocketBook 等）** | **官方 KOReader 插件（`mangaalpha.koplugin`）** | 顶栏状态栏 + 6-Tab 内嵌设置书架、白天/黑夜模式（防双反与封面反底片补偿）、纯 Lua HTTP/SOCKS5 网络代理与自动回退、协同服务端 `eink=1` 算力卸载与云同步、免打字配对即焚、NickelMenu / KUAL 直达、休眠封面锁屏与在线 EPUB 移交（标准 OPDS 备选 `opdsforcomic.koplugin`） | [官方 KOReader 插件](/clients/koreader) |
| **Kobo 原生系统书架** | **Kobo Store Sync + `/kobo-send`** | 原生系统书架同步，纯 Go 按机型分辨率生成定版 KePub（含裁边、拆页映射、抗摩尔纹、16 阶抖动与防彩墨彩虹纹）与双向进度同步 | [Kobo 同步专题](/clients/kobo) |
| **其他标准 OPDS 阅读器** | **双入口 OPDS v1.2 + OPDS-PSE** | 完整遵循 `UserScope` 权限与 NSFW 隔离，支持 OpenSearch 检索、在线页流、按需 JPEG 转码与双向进度同步 | 下文「双入口 OPDS v1.2 + OPDS-PSE」 |

## 原生电纸书客户端与设备管理

### 1. 开放式 Android 墨水屏：双 APK 共用原生电纸书体验

- **同一套纯黑白零闪烁原生架构**：官方 Android **标准版 APK**（`mangaalpha-arm64.apk`）与**独立墨水屏专版 APK**（`mangaalpha-eink.apk`，约 20 MB 零模型）底层共用同一套纯黑白直角、零动画的原生电纸书书架与阅读器，彻底摆脱老旧系统浏览器 WebView 的兼容与残影限制。
- **标准版无感切换且不断连**：在手机/平板或高性能开放式墨水屏上使用标准版时，开启电纸书模式会直接切入原生纯黑白电纸书书架；若正在运行本机内置服务端，切换模式期间**本机内置服务端保持在线不断连**，并可随时在设置中切回彩色标准模式。
- **专版极致轻量**：面向低内存与旧版 Android 6.0+（`minSdk 23`）墨水屏设备，墨水屏专版物理剔除 WebView、内嵌 Go 服务端与 AI 模型体积，支持 `arm64-v8a` / `armeabi-v7a` 双架构与纯黑白日夜切换（与漫画反色解耦）。

### 2. 封闭式墨水屏：官方 KOReader 插件（`mangaalpha.koplugin`）

在无法运行 Android 应用的 Kindle、Kobo、PocketBook 等封闭式墨水屏设备上，安装官方 **`mangaalpha.koplugin`** 即可直连 MangaAlpha 服务器，在纯黑白低内存界面中完成浏览、搜索、进度双向同步与流式阅读。

<ThemedShot id="koreader-bookshelf" caption="官方 KOReader 插件（mangaalpha.koplugin）在 7.8 寸黑白墨水屏上的纯黑白直角 6-Tab 状态栏在线书架，无需浏览器即可流畅浏览并协同服务端算力卸载。" />

<ThemedShot id="koreader-reader-chrome" caption="KOReader 插件流式漫画阅读器支持底置 5 键控制栏、RTL 水平跳页条与服务端 eink=1 实时算力卸载。" />

### 3. `/account` 统一设备与连接管理

所有网页会话、官方 Android 客户端、API Key / OPDS 第三方客户端与 Kobo 无线同步设备，均可在个人中心 `/account` 的「**我的设备与连接**」统一面板中查看、改名、清理或吊销；详见 [设备登记与原生电纸书](/manual/account/eink-mode)。

## 服务端实时算力卸载（`/api/v1/eink/*` 与 `eink=1`）

自 `v4.9.0` 起（并在 **`v4.10.0` 升级至 `pipeline_rev: 2` / `einkimg-v2`**），MangaAlpha 服务端内置纯 Go（`CGO_ENABLED=0`）低内存流式图像引擎 `internal/einkimg`，通过 `/api/v1/eink/*` 接口以及 `/api/v1`、`/opds/v1.2` 单页端点的 `eink=1` 查询参数，为官方 Android 原生电纸书客户端与 KOReader 插件提供实时画质卸载：

- **倍率自适应抗摩尔纹与 16 阶抖动（新增 `atkinson16`）**：`v4.10.0` 废除常规阅读缩放比（`r >= 0.13`）下的盒式预缩小，补齐 6 种重采样核（`Mitchell` / `Lanczos3` / `Spline36` / `Catmull-Rom` / `Area` / `Bilinear`）并引入统一倍率自适应算法 `ResolveScaleAdaptiveSpatial`（`r >= 0.85` 自动零模糊直通，`1:1` 细笔画纯黑锐利），在 `< 900 KiB` 环形滑窗预算内支持 16 阶 `floyd16`、全新 `< 40 KiB` 3 行缓冲 **`atkinson16`** 与 `bayer16` 误差扩散抖动，按需输出无损 8-bit 灰度非隔行 PNG（彩墨设备显式传 `gray=0` 与可选 `anti_rainbow=1` 保色去彩虹纹）；
- **三档预设与 `einkimg-v2` 自动缓存隔离**：保持 `ver: 1` 向下兼容并新增 `pipeline_rev: 2`，提供 `balanced`（均衡清晰 8-bit 灰度：Mitchell + 适度自适应去网纹与 USM 锐化、无抖动）、`crisp_bw`（网点极致锐利 + 自适应抗撞网 + 16 阶抖动）与 `fast`（极速省电）三档预设及四维高级微调；使用 `MAEINK01` 二进制信封页缓存实现二次命中零解码直返，升级 `einkimg-v2` 后自动隔离淘汰旧版模糊缓存条目；
- **并发护栏与优雅回退**：全局单页转码池同时感知 CPU 核数与宿主机 / 容器 cgroup 内存上限（单核或 `<= 1024 MiB` 窄容器硬限 `1` 并发防 OOM）；后台总开关 `eink_server_offload_enabled` 默认开启，遇开关关闭、像素超限或排队超时自动回退原图并标记 `private, no-store` 防缓存投毒；`/raw` 端点始终保留无损原图。

## 双入口 OPDS v1.2 + OPDS-PSE

MangaAlpha 同时开放两个职责明确、完全遵循 `UserScope` 权限与 NSFW 隔离的 OPDS v1.2 入口，满足 KOReader 与标准 Komga OPDS 客户端的不同协议要求：

| 对比维度 | `/api/opds/v1.2`（KOReader 专用入口） | `/opds/v1.2/catalog`（标准 Komga OPDS 入口） |
| --- | --- | --- |
| **推荐客户端** | **KOReader** 搭配 [`opdsforcomic.koplugin`](https://github.com/hugo1120/opdsforcomic.koplugin/releases)（备选标准 OPDS 方案） | 各类标准 Komga OPDS v1.2 / OPDS-PSE 阅读客户端 |
| **`pse:lastRead` 页码基准** | **`0-based`**（从 `0` 开始计页） | **`1-based`**（从 `1` 开始计页） |
| **扫描与索引行为** | 零提前建索引，单章按需拉取 | 单册详情使用已落库页数；冷缓存通过独立阅读入口建索引 |
| **专属扩展能力** | 章节直读、前后章节导航、章末切换下一章与双向阅读进度同步 | 支持 OpenSearch 检索、OPDS-PSE 在线页流与 `?convert=jpeg` 按需转码 |
| **认证方式** | HTTP Basic Auth（账号密码） | HTTP Basic Auth（账号密码） |

::: tip KOReader 标准 OPDS 备选配置提示
在 KOReader 中优先推荐使用官方原生插件 [`mangaalpha.koplugin`](/clients/koreader)。如果你偏好标准 OPDS-PSE 协议，也可安装 [`opdsforcomic.koplugin`](https://github.com/hugo1120/opdsforcomic.koplugin/releases)，进入 `OPDS catalog (Comic)` 新增目录，服务地址填写 `http://<服务器IP>:25600/api/opds/v1.2`（公网填入对应 HTTPS 反代地址），并填写自己的 MangaAlpha 用户名与密码即可浏览并同步进度。若接入后出现 404 或进度偏差，请核对是否误填了 `/opds/v1.2/catalog`。
:::

## 无损原图、转码与省流说明

- **省流模式联动**：当管理员开启全局省流策略（`default_on` 或 `force_on`）或用户在个人设置开启省流模式（`users.low_bandwidth_mode`）时，常规页图输出会经受限并发工作池重采样至最大宽度 `1280px`、JPEG 质量 `75%`（仅在输出体积确实更小时生效，响应附带 `X-FK115-Low-Bandwidth: 1`），显著减少墨水屏在公网下的翻页流量与等待时间。
- **按需转码与无损原图**：标准 OPDS 支持在页流链接使用 `?convert=jpeg` 参数按需转码兼容不支持 WebP/AVIF/JXL 的旧阅读器；如需无损原图保存或查看，服务端始终保留无损直出端点 `/api/v1/books/{bookID}/pages/{pageNumber}/raw`。
- **冷封面等待策略**：OPDS 缩略图请求不携带网页专用的 `defer=1` 参数；当触发外部封面冷抓取且 `4s` 前台等待预算超时时，会向客户端返回占位图并在后台以 `20s` 预算继续完成下载落盘，避免 OPDS 目录页整体阻塞超时。

## 相关页面

- [官方 KOReader 插件](/clients/koreader)
- [官方 Android 客户端](/clients/android)
- [Kobo 同步与 /kobo-send 专题](/clients/kobo)
- [设备登记与原生电纸书](/manual/account/eink-mode)
- [省流模式说明](/manual/account/low-bandwidth)
- [第三方 Komga 客户端接入](/clients/third-party)
