---
title: "客户端选型指南"
description: "对比 MangaAlpha Web 标准书架、Web /eink 电纸书壳、官方 Android 三模式客户端、官方 KOReader 插件、Kobo 无线同步与第三方 Komga 客户端，快速匹配最适合你的阅读方案。"
---

# 客户端选型指南

<PageMetaBar role="所有用户" entry="/ · /eink · /kobo-send · OPDS" since="v3.7.0" />

MangaAlpha 同时提供内置网页端、电纸书专用壳、官方 Android 客户端、Kobo 原生无线同步以及标准 Komga / OPDS 接口。以下决策矩阵帮助你按手头设备选择最合适的接入方式。

---

## 全客户端能力对比表

| 方案 | 适用设备 | 运行形态 | 书架与阅读器体验 | 离线能力 | 同步与核心特点 |
| --- | --- | --- | --- | --- | --- |
| **Web 标准书架 + 阅读器**<br>（`/` + `/reader/*`） | 桌面、平板、手机浏览器 | 零安装直连 | 响应式书架（同名合并 / 多版本 / 历史）+ Suwayomi-WebUI `r3592` 阅读器，支持前端裁白边与 PDF 双层渲染 | 在线访问 | Cookie 会话同步；双分页 / 无限滚动、加密包解锁、省流开关与慢载提示 |
| **Web 电纸书壳**<br>（`/eink`） | 墨水屏浏览器、低性能终端 | 零安装直连 | 纯黑白零动画 ES5 零滚动分页网格、底部 5 Tab、冷封面纯白虚线框、实体键翻页 | 在线访问 | 在 `/account` 登记设备开启，访问 `/` 自动进 `/eink`，可由 `/?standard=1` 切回 |
| **官方 Android · 电纸书**<br>（远程连接） | Android 8.0+ ARM64 墨水屏（文石/汉王/海信） | 远端直连（免常驻） | 优先进入 `/eink`（旧端 404 回退 `/`）+ 内置 Mihon 原生阅读器纯黑白 `ReaderEinkColors` 主题 | 在线串流 | 硬件反射 EPD 全刷 + `250ms` 双闪回退、独立 `android.reader.eink.*`、实体键翻页、条漫 `85%` 步进 |
| **官方 Android · 阅读器**<br>（远程连接） | Android 8.0+ ARM64 手机与平板 | 远端直连（免常驻） | 全屏标准书架 + 内置 Mihon `v0.21.3` 原生阅读器（6 种方向、抗摩尔纹 `stb_image_resize2`、双页拼合、滤镜） | 在线串流 | Komga REST 同步；支持 `/raw` 原图保存/分享、慢载省流提示，可切网页阅读器 |
| **官方 Android · 本机服务** | Android 8.0+ ARM64 手机与平板 | `gomobile bind` 内嵌纯 Go 服务端 | 完整书架与原生阅读器（兼支持网页访问与可选局域网共享） | **支持离线**（SAF / 115 / WebDAV） | 自带独立后台与存储管理；移动蜂窝网络下对远程离线元数据包实施下载保护 |
| **Kobo 无线同步 + `/kobo-send`** | Kobo 原生墨水屏（黑白 / 彩墨） | Kobo 原生系统直连 | 直接使用 Kobo 原生书架与阅读器；内置 19 款 KCC 预设与彩墨优化 | **支持**（同步后离线读） | 仅改 `Kobo eReader.conf` `api_endpoint`；纯 Go 转 KePub + 拆页进度双向映射、收藏同步与 EPUB 推送 |
| **官方 KOReader 插件**<br>（`mangaalpha.koplugin`） | 已装 KOReader 的 Kindle / Kobo / PocketBook / Android 墨水屏 | 纯 Lua 独立插件（AGPL-3.0） | 顶部状态栏 + 6-Tab 书架、白天/黑夜模式（防双反与零拷贝封面补偿）、协同 `v4.9.0+` 服务端算力卸载与三层云同步、256B LUT 净底、宽图切半 / 10 寸双页、四象限原图与休眠漫画封面锁屏 | 在线串流（EPUB 流式缓存移交原生 `ReaderUI`） | 纯 Lua HTTP/SOCKS5 网络代理与自动回退、可选外部远程翻页、`mangaalpha.txt` 配对即焚、NickelMenu / KUAL 一键直达、Wi-Fi 保活与脱敏诊断上报（备选 `opdsforcomic.koplugin`） |
| **第三方 Komga 客户端**<br>（Koharia（Android） / Mihon（Android） / KMReader（iOS / macOS）等） | Android / iOS / macOS 等第三方客户端 | Basic Auth / API Key | 沿用第三方客户端原生书架与阅读器 | 视客户端支持 | 完整兼容 Komga `/api/v1`、`/api/v2`、Komga SSE（含根路径 `/sse/v1/events`）、On Deck、90 天进度重置墓碑与标准 OPDS（`/opds/v1.2/catalog`） |

---

## 按设备场景快速推荐

1. **Windows / macOS / Linux 电脑阅读**：直接使用浏览器打开标准书架（`/`），桌面端默认提供右翻双页对开与宽幅图独占。详见 [首页与书架浏览](/manual/bookshelf/home-and-browse) 与 [内置网页阅读器](/manual/bookshelf/web-reader)。
2. **Android 手机与平板**：首选安装官方签名包 `mangaalpha-arm64.apk` 并选择「阅读器模式（连接远程服务器）」；若希望把漫画存放在手机内存或脱离家庭网络离线带走管理，可选择「服务器 + 阅读器模式（本机内嵌服务）」。详见 [官方 Android 客户端](/clients/android)。
3. **开放式 Android 墨水屏**：安装官方 `mangaalpha-arm64.apk` 并选择「电纸书模式（连接远程服务器）」，可一次性获得 `/eink` 零滚动黑白书架、硬件 EPD 全刷与独立阅读器配置；若设备无法安装 APK，也可直接用自带浏览器登录并在 [电纸书模式](/manual/account/eink-mode) 登记设备使用 `/eink`。
4. **Kobo 原生墨水屏**：在 [Kobo 无线同步与推送](/manual/account/kobo-sync) 生成同步链接并填入 `Kobo eReader.conf`，搭配收藏夹/阅读列表 `koboSync` 即可使用，无需折腾额外插件。
5. **已安装 KOReader 的封闭电纸书（Kindle / Kobo / PocketBook 等）**：首选安装官方 [**`mangaalpha.koplugin`**](/clients/koreader) 获得 1:1 墨水屏书架、免打字配对、NickelMenu 直达与全套低内存阅读器；若偏好标准 OPDS-PSE 协议，也可使用 `opdsforcomic.koplugin` 连接 `/api/opds/v1.2`。详见 [官方 KOReader 插件](/clients/koreader) 与 [电纸书与 OPDS 接入](/clients/eink-and-opds)。
