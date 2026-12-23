---
title: 墨水屏选型、/eink 壳与 OPDS 指南
description: 开放式 Android 墨水屏、Kobo 与封闭式墨水屏（KOReader）设备接入选型建议，Web /eink 零滚动电纸书壳约束及双入口 OPDS v1.2 + OPDS-PSE 规范。
---

# 墨水屏选型、`/eink` 壳与 OPDS 指南

<PageMetaBar role="所有用户" entry="/eink · /api/opds/v1.2 · /opds/v1.2/catalog" since="v3.0.0" />

MangaAlpha 针对不同硬件形态与系统开放程度的墨水屏阅读器提供了对应接入路径：从原生 Android 电纸书客户端、零动画 ES5 网页壳 `/eink`、Kobo 原生无线书库同步，到面向 KOReader 与标准阅读器的双入口 OPDS v1.2。

## 墨水屏设备接入选型建议

| 设备类型 | 推荐接入方案 | 核心特点与同步能力 | 参考文档 |
| --- | --- | --- | --- |
| **开放式 Android 墨水屏** | **官方 Android 客户端（电纸书模式）** | 启动直达 `/eink` 分页书架 + 原生 Mihon 阅读器、硬件反射 EPD 全刷 + `250ms` 白黑双闪回退、零滚动分页设置叠层、点击页码/实体键翻页、条漫 `85%` 步进与独立 `android.reader.eink.*` 配置（备选也可使用 Koharia 无动画模式） | [官方 Android 客户端](/clients/android) |
| **Kobo 墨水屏阅读器** | **Kobo Store Sync + `/kobo-send`** | 原生系统书架同步，纯 Go 按机型分辨率生成定版 KePub（含裁边、拆页映射、防彩墨彩虹纹）与双向进度同步 | [Kobo 同步专题](/clients/kobo) |
| **封闭式墨水屏（可安装 KOReader，如 Kindle / Kobo / PocketBook）** | **官方 KOReader 插件（`mangaalpha.koplugin`）** | 顶栏状态栏 + 6-Tab 内嵌设置书架、白天/黑夜模式（防双反与封面反底片补偿）、纯 Lua HTTP/SOCKS5 网络代理与自动回退、协同 `v4.9.0+` 服务端算力卸载与云同步、可选外部远程翻页、免打字配对即焚、NickelMenu / KUAL 直达、休眠封面锁屏、Wi-Fi 保活与在线 EPUB 移交（标准 OPDS 备选 `opdsforcomic.koplugin`） | [官方 KOReader 插件](/clients/koreader) |
| **旧款内置浏览器 / 低性能墨水屏设备** | **Web `/eink` 零滚动电纸书壳** | 在 `/account` 将当前设备登记为电纸书后，访问 `/` 自动进入纯黑白 ES5 无动画分页界面，无需安装客户端 | 下文「Web `/eink` 壳设计约束」 |

## Web `/eink` 零滚动电纸书壳设计约束（v3.7.0）

为适配墨水屏刷新特性与低性能嵌入式浏览器，`/eink` 采用独立构建的 **纯黑白零滚动 ES5 页面**，与常规 SPA 书架隔离运行：

### 1. 自动设备识别与双向切换

- **按账号设备登记（`user_devices`）**：用户可在「个人账号设置（`/account`）」通过 `/admin/api/me/devices` 将当前浏览器或终端登记为电纸书设备（配合 `fk115_device_id` Cookie 识别）。
- **自动引导与切回**：已标记为电纸书的设备访问 `/` 时，服务端自动引导进入 `/eink`；普通浏览器可随时点击入口切回标准书架，官方 Android 客户端在 `/eink` 顶栏右上角可直接跳转至 `/__android/settings`「模式设置」。

### 2. 界面排版、网格容量与交互约束

- **精简导航结构与纯黑白日夜切换（`v4.9.0` 新增）**：底部采用贴近原生 App 的 **5 Tab 主导航栏（首页 / 书库 / 收藏 / 列表 / 历史）**，顶部固定 `36px` 精简单行顶栏并内置纯黑白（`#000000`/`#FFFFFF`）日夜切换（`localStorage` 记忆，与漫画反色解耦），全程无平滑滚动与过渡动画。
- **服务端实时算力卸载（`eink_offload_v1`，`v4.9.0` 新增）**：`/api/v1` 与 `/opds/v1.2` 单页接口支持 `eink=1` 实时仿 KCC 切边、抗摩尔纹、色阶与 16 级抖动卸载（`balanced / crisp_bw / fast` 预设，`/raw` 永久保留无损原图），供官方 KOReader 插件与 Android 墨水屏专版按需开启。
- **自适应 `4px` 净缝大封面网格**：按 `0.70` 竖版比例结合当前视口尺寸自动反推行列数与网格容量（手机竖屏 `3×4`、6 寸屏 `4×3`、8 寸屏 `5×4`、横屏 `8×3`），取消图片外框 `1px` 细边，原色等比居中展示并支持小图等比放大；每张卡片底部采用单行左右两端对齐展示作品标题与卷数/进度，支持底部页码直跳。
- **`/eink/libraries` 直接展示书架与短编号直链（`v4.7.1` 优化）**：点击「书库」直接显示当前可见漫画网格，支持在顶部切换所属书库、调整排序、启用 Bangumi 同名合并，以及在作品详情页切换多书库版本；`v4.7.1` 同步优化墨水屏端短编号阅读直链，历史长 ID 书签访问自动 `307` 跳转至规范短编号地址。
- **冷封面零拆包与取消保护**：`/eink` 请求缩略图时默认附带 `?placeholder=0` 与 `?defer=1`；尚在预热或无封面的条目统一渲染纯白 `1px` 虚线占位框，冷封面有限次自动重试并在用户翻页时立即取消残留请求，严守零隐式拆包铁律。

<ThemedShot id="eink-libraries" caption="电纸书书库页（/eink/libraries）在纯黑白零滚动界面中直接展示可见漫画网格，支持书库筛选与合并同名切换。" />

- **① 书库切换与排序控制栏**：在书架顶部紧凑排列「全部书库」与各可见书库切换标签、排序下拉框及「合并同名」勾选框。

<details>
<summary>展开查看：手机（360px）与平板（768px）尺寸下的 /eink 自适应网格对比</summary>

<ThemedShot id="eink-home-phone" caption="360px 窄屏手机尺寸下，/eink 首页自动调整为更紧凑的封面网格与底部 5 Tab 导航。" />

<ThemedShot id="eink-library-tablet" caption="768px 平板尺寸下，/eink/libraries 书库页按 0.70 竖版封面比例自动扩展为更多列的大封面网格。" />

</details>

## 双入口 OPDS v1.2 + OPDS-PSE

MangaAlpha 同时开放两个职责明确、完全遵循 `UserScope` 权限与 NSFW 隔离的 OPDS v1.2 入口，满足 KOReader 与标准 Komga OPDS 客户端的不同协议要求：

| 对比维度 | `/api/opds/v1.2`（KOReader 专用入口） | `/opds/v1.2/catalog`（标准 Komga OPDS 入口） |
| --- | --- | --- |
| **推荐客户端** | **KOReader** 搭配 [`opdsforcomic.koplugin`](https://github.com/hugo1120/opdsforcomic.koplugin/releases) | 各类标准 Komga OPDS v1.2 / OPDS-PSE 阅读客户端 |
| **`pse:lastRead` 页码基准** | **`0-based`**（从 `0` 开始计页） | **`1-based`**（从 `1` 开始计页） |
| **扫描与索引行为** | 零提前建索引，单章按需拉取 | 单册详情使用已落库页数；冷缓存通过独立阅读入口建索引 |
| **专属扩展能力** | 章节直读、前后章节导航、章末切换下一章与双向阅读进度同步 | 支持 OpenSearch 检索、OPDS-PSE 在线页流与 `?convert=jpeg` 按需转码 |
| **认证方式** | HTTP Basic Auth（账号密码） | HTTP Basic Auth（账号密码） |

::: tip KOReader 插件配置提示
在 KOReader 中安装 [`opdsforcomic.koplugin`](https://github.com/hugo1120/opdsforcomic.koplugin/releases) 后，进入 `OPDS catalog (Comic)` 新增目录，服务地址填写 `http://<服务器IP>:25600/api/opds/v1.2`（公网填入对应 HTTPS 反代地址），并填写自己的 MangaAlpha 用户名与密码即可浏览并同步进度。若接入后出现 404 或进度偏差，请核对是否误填了 `/opds/v1.2/catalog`。
:::

## 无损原图、转码与省流说明

- **省流模式联动**：当管理员开启全局省流策略（`default_on` 或 `force_on`）或用户在个人设置开启省流模式（`users.low_bandwidth_mode`）时，常规页图输出会经受限并发工作池重采样至最大宽度 `1280px`、JPEG 质量 `75%`（仅在输出体积确实更小时生效，响应附带 `X-FK115-Low-Bandwidth: 1`），显著减少墨水屏在公网下的翻页流量与等待时间。
- **按需转码与无损原图**：标准 OPDS 支持在页流链接使用 `?convert=jpeg` 参数按需转码兼容不支持 WebP/AVIF/JXL 的旧阅读器；如需无损原图保存或查看，服务端始终保留无损直出端点 `/api/v1/books/{bookID}/pages/{pageNumber}/raw`。
- **冷封面等待策略**：OPDS 缩略图请求不携带网页专用的 `defer=1` 参数；当触发外部封面冷抓取且 `4s` 前台等待预算超时时，会向客户端返回占位图并在后台以 `20s` 预算继续完成下载落盘，避免 OPDS 目录页整体阻塞超时。

## 相关页面

- [官方 KOReader 插件](/clients/koreader)
- [官方 Android 客户端](/clients/android)
- [Kobo 同步与 /kobo-send 专题](/clients/kobo)
- [电纸书模式账号设置](/manual/account/eink-mode)
- [省流模式说明](/manual/account/low-bandwidth)
- [第三方 Komga 客户端接入](/clients/third-party)
