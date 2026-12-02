---
title: "客户端选型指南"
description: "对比 MangaAlpha Web 标准书架、Web /eink 电纸书壳、官方 Android 三模式客户端、Kobo 无线同步、KOReader OPDS-PSE 与第三方 Komga 客户端，快速匹配最适合你的阅读方案。"
---

# 客户端选型指南

<PageMetaBar role="所有用户" entry="/ · /eink · /kobo-send · OPDS" since="v3.7.0" />

MangaAlpha 同时提供内置网页端、电纸书专用壳、官方 Android 客户端、Kobo 原生无线同步以及标准 Komga / OPDS 接口。以下决策矩阵帮助你按手头设备选择最合适的接入方式。

---

## 全客户端能力对比表

| 方案 | 适用设备 | 运行架构 | 书架与阅读器体验 | 离线 / 本机库 | 同步与核心特点 |
| --- | --- | --- | --- | --- | --- |
| **Web 标准书架 + 网页阅读器**<br>（`/` + `/reader/*`） | 电脑桌面、平板、手机浏览器 | 零安装浏览器直连 | 响应式书架（同名合并/多版本/历史时间线）+ Suwayomi-WebUI `r3592` 网页阅读器，支持纯前端自动裁白边、PDF 双层渲染 | 依赖服务端在线访问 | 会话 Cookie 同步；支持双分页/无限滚动、加密包解锁、省流开关与慢载提示 |
| **Web 电纸书壳**<br>（`/eink`） | 开放式墨水屏浏览器、老旧低性能终端 | 零安装浏览器直连 | 纯黑白零动画 ES5 零滚动分页网格、底部 5 Tab、冷封面纯白虚线框、实体键翻页 | 依赖服务端在线访问 | 在 `/account` 登记设备开启，访问 `/` 自动跳转 `/eink`，随时可 `/?standard=1` 切回标准版 |
| **官方 Android — 电纸书模式**<br>（连接远程服务器） | 开放式 Android 8.0+ ARM64 墨水屏（文石/汉王/海信等） | 远端连接（无常驻服务） | 优先进入 `/eink`（兼容旧服务端 404 回退 `/`）+ 固定使用内置 Mihon 原生阅读器纯黑白 `ReaderEinkColors` 主题 | 在线串流阅读 | 硬件反射 EPD 全刷 + `250ms` 白黑双闪回退、独立 `android.reader.eink.*` 配置、音量/翻页键翻页、条漫 `85%` 步进 |
| **官方 Android — 阅读器模式**<br>（连接远程服务器） | Android 8.0+ ARM64 手机与平板 | 远端连接（无常驻服务） | 全屏 WebView 标准书架 + 内置 Mihon `v0.21.3` 原生阅读器（6 种方向、抗摩尔纹 `stb_image_resize2`、双页拼合、色彩滤镜） | 在线串流阅读 | Komga REST 同步；支持 `/raw` 无损保存/分享、慢加载省流提示、可切换内置网页阅读器 |
| **官方 Android — 服务器 + 阅读器模式** | Android 8.0+ ARM64 手机与平板 | 本机 `gomobile bind` 内嵌纯 Go 服务端 | 完整书架与原生阅读器（同时支持网页端访问与可选局域网共享） | **支持离线**（SAF 手机目录 / 115 / WebDAV） | 自带独立完整后台与存储管理；蜂窝网络下对离线元数据包实施下载保护 |
| **Kobo 无线书库同步 + `/kobo-send`** | Kobo 原生系统墨水屏（黑白 / 彩墨） | 远端直连 Kobo 原生系统 | 直接使用 Kobo 原生书架与原生阅读器；支持 19 款 KCC 预设与彩墨优化 | **支持**（同步后本地阅读） | 仅改 `Kobo eReader.conf` `api_endpoint`；纯 Go 转 KePub + 拆页进度双向映射；支持按收藏/阅读列表同步与 EPUB 推送 |
| **KOReader（OPDS-PSE）** | 封闭式墨水屏（如已装 KOReader 的 Kindle / Kobo 等） | 第三方插件直连 | 使用 KOReader 原生排版与墨水屏刷新 | 支持插件逐章缓存 | 接入 `/api/opds/v1.2`（搭配 `opdsforcomic.koplugin`），支持 `0`-based `pse:lastRead`、章节直读与双向进度同步 |
| **第三方 Komga 客户端**<br>（Koharia / Mihon 等） | Android / 跨平台习惯第三方客户端的用户 | HTTP Basic / API Key | 沿用第三方客户端原生书架与阅读器 | 视客户端本身支持情况 | 完整兼容 Komga `/api/v1`、`/api/v2`、Komga SSE、90 天进度重置墓碑与标准 OPDS v1.2（`/opds/v1.2/catalog`） |

---

## 按设备场景快速推荐

1. **Windows / macOS / Linux 电脑阅读**：直接使用浏览器打开标准书架（`/`），桌面端默认提供右翻双页对开与宽幅图独占。详见 [首页与书架浏览](/manual/bookshelf/home-and-browse) 与 [内置网页阅读器](/manual/bookshelf/web-reader)。
2. **Android 手机与平板**：首选安装官方签名包 `mangaalpha-arm64.apk` 并选择「阅读器模式（连接远程服务器）」；若希望把漫画存放在手机内存或脱离家庭网络离线带走管理，可选择「服务器 + 阅读器模式（本机内嵌服务）」。详见 [官方 Android 客户端](/clients/android)。
3. **开放式 Android 墨水屏**：安装官方 `mangaalpha-arm64.apk` 并选择「电纸书模式（连接远程服务器）」，可一次性获得 `/eink` 零滚动黑白书架、硬件 EPD 全刷与独立阅读器配置；若设备无法安装 APK，也可直接用自带浏览器登录并在 [电纸书模式](/manual/account/eink-mode) 登记设备使用 `/eink`。
4. **Kobo 原生墨水屏**：在 [Kobo 无线同步与推送](/manual/account/kobo-sync) 生成同步链接并填入 `Kobo eReader.conf`，搭配收藏夹/阅读列表 `koboSync` 即可使用，无需折腾额外插件。
5. **已安装 KOReader 的封闭电纸书**：使用 `opdsforcomic.koplugin` 连接 `/api/opds/v1.2`。详见 [电纸书与 OPDS 接入](/clients/eink-and-opds) 与 [第三方客户端接入](/clients/third-party)。
