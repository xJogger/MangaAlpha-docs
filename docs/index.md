---
layout: home
title: "MangaAlpha"
titleTemplate: "自托管多源漫画服务器与阅读生态"
description: "100% 纯 Go 单文件自包含的 Komga 兼容多源漫画服务器，支持本地/SMB、115 网盘、WebDAV 与联合书库，提供网页书架、官方 Android 原生电纸书、官方 KOReader 插件、Kobo 无线同步与 AI Agent 接口。"

hero:
  name: "MangaAlpha"
  text: "自托管多源漫画服务器与阅读生态"
  tagline: "纯 Go 单文件自包含服务端 · 统一接入本地 / SMB、115 网盘、WebDAV 与分层联合书库 · 严守零隐式拆包 · 覆盖网页阅读器、官方 Android 双版（同源内置原生电纸书书架）、官方 KOReader 插件与 Kobo 无线同步"
  image:
    light: /mangaalpha-icon.png
    dark: /mangaalpha-icon-dark.png
    alt: MangaAlpha
  actions:
    - theme: brand
      text: 快速开始
      link: /guide/overview
    - theme: alt
      text: 下载 v4.10.0
      link: https://github.com/xJogger/MangaAlpha/releases/tag/v4.10.0
    - theme: alt
      text: GitHub 仓库
      link: https://github.com/xJogger/MangaAlpha

features:
  - title: 多源存储与联合书库
    details: 将本地磁盘 / SMB 挂载、115 网盘与 WebDAV（CloudDrive2 / OpenList / NAS）汇入同一书库，支持 OverlayFS 风格分层叠加联合库、同名上层覆盖、容灾回退，以及进度与收藏/锁定元数据全量无损回写底层源库。
    link: /guide/storage-and-libraries
    linkText: 了解存储与联合库
  - title: 零隐式拆包与冷开书加速
    details: 启动、扫库、离线刮削与书架浏览绝不隐式读取归档内部字节；内置 ZIP 延迟偏移索引、PDFium WebAssembly 双层渲染、groupedShelfCache 合并缓存预热与三态省流重采样。
    link: /guide/overview
    linkText: 查看设计原则
  - title: 多源元数据与 Bangumi 生态
    details: 默认接入 Bangumi 中文简介增强离线镜像与 OAuth 单向追踪，支持声明式元数据市场、Komga DB / mangaalpha_meta_v2 / gallery_v1 只读 Sidecar、中文标签词典与脱敏映射包。
    link: /guide/metadata-scraping
    linkText: 配置元数据刮削
  - title: 全形态电纸书、KOReader 与 Kobo
    details: 提供独立 AGPL-3.0 官方 KOReader 插件（6-Tab 状态栏书架、mangaalpha.txt 免打字配对、NickelMenu 直达、休眠漫画封面锁屏与低内存全屏放大/双页/净底阅读器）；同时提供双 APK 共用零闪烁原生电纸书书架、服务端 eink=1 算力卸载、Kobo 原生无线同步与双入口 OPDS。
    link: /clients/koreader
    linkText: 查看 KOReader 与电纸书
  - title: 官方 Android 双版与原生电纸书
    details: 提供标准版（Android 8.0+，网页壳 + Mihon 原生阅读器，可在设置切换本机服务或原生电纸书模式且不断连内置服务）与 20 MB 零模型独立墨水屏专版（Android 6.0+ 零 WebView），双版共用纯黑白零闪烁原生电纸书书架、抗撞网滤镜、异形气泡贴纸与硬件 EPD 全刷。
    link: /clients/android
    linkText: 查看客户端指南
  - title: 多用户分权与 AI Agent 接口
    details: 采用 1 主管理员 + N 普通用户强鉴权，支持书库白名单、NSFW 默认隔离与加密包密码本隔离；面向 AI 助手开放高信噪比 /api/agent/v1 治理与外部增量入库接口，并内置官方反馈中心一键附脱敏日志与截图上报。
    link: /reference/agent-api
    linkText: 查阅 Agent API
---

## 界面预览

网页书架、阅读历史与内置双页阅读器均支持浅色 / 深色双主题联动（可点击页面右上角主题开关实时对比，点击截图可灯箱放大）。

<ThemedShot id="showcase-bookshelf" caption="桌面端网页书架首页（/）与手机端阅读历史时间线（/history）：统一展示跨源联合书库、继续阅读进度与按自然日折叠的阅读记录。" />

---

## 5 分钟快速体验

**下载或拉起容器 → 打开网页初始化主管理员 → 添加存储源与书库 → 开始阅读**

### Docker 部署（推荐容器用户）

官方镜像为 **`xjogger/mangaalpha`**（支持 `linux/amd64` 与 `linux/arm64`；历史镜像 `blacktal/fake-komga-115` 保持同源同步推送，老用户切换镜像时保留原有 `-v fake-komga-115-data:/data` 挂载不变即可无损过渡）。若需读取宿主机本地磁盘或已挂载的 SMB 目录，以 `:ro` 只读挂载即可：

```bash
docker run -d \
  --name mangaalpha \
  --restart unless-stopped \
  -p 25600:25600 \
  -v mangaalpha-data:/data \
  -v /share/manga:/manga:ro \
  -e TZ=Asia/Shanghai \
  xjogger/mangaalpha:v4.10.0
```

### 二进制直接运行（Windows / Linux / macOS）

从 [v4.10.0 Releases](https://github.com/xJogger/MangaAlpha/releases/tag/v4.10.0) 下载对应平台归档并解压：

::: code-group

```bash [Linux / macOS]
chmod +x mangaalpha
./mangaalpha
# 首次打开 http://127.0.0.1:25600/ 完成管理员初始化
```

```powershell [Windows]
# 解压 mangaalpha_v4.10.0_windows_amd64.zip 后双击运行 mangaalpha.exe
# 默认优先使用同目录 <exeDir>\data 存放数据库与缓存，自动打开浏览器并常驻系统托盘
# 若需无托盘命令行运行：
.\mangaalpha.exe --no-tray
```

:::

::: tip 公网访问安全提示
MangaAlpha 默认监听 HTTP `25600` 端口。若需从公网访问，请务必按照 [公网反向代理与 HTTPS 指南](/guide/reverse-proxy) 配置 TLS 反向代理（或使用 Tailscale / WireGuard 组网），切勿将明文端口直接暴露到公网。
:::

---

## 文档导航

| 模块 | 核心内容 | 直达入口 |
| --- | --- | --- |
| **新手起步与部署** | 设计边界与零隐式拆包原则、多平台安装、反代配置、存储源与刮削入门 | [概述与原则](/guide/overview) · [安装指南](/guide/installation) · [反向代理](/guide/reverse-proxy) · [常见问题](/guide/faq) |
| **网页书架与阅读器** | 书架筛选与同名合并、多版本与单篇详情、收藏与历史、内置网页阅读器 | [首页与浏览](/manual/bookshelf/home-and-browse) · [作品详情](/manual/bookshelf/series-and-books) · [网页阅读器](/manual/bookshelf/web-reader) |
| **个人中心与墨水屏** | 账号偏好与 NSFW 边界、三态省流、Bangumi 追踪、设备连接管理与 Kobo 无线同步 | [个人中心](/manual/account/profile-and-nsfw) · [设备登记与原生电纸书](/manual/account/eink-mode) · [Kobo 同步](/manual/account/kobo-sync) |
| **客户端与多端生态** | 官方 Android 双版（含原生电纸书）、官方 KOReader 插件、Kobo 同步与第三方 Komga 客户端 | [官方 Android 客户端](/clients/android) · [官方 KOReader 插件](/clients/koreader) · [Kobo 专题](/clients/kobo) · [墨水屏生态与双入口 OPDS](/clients/eink-and-opds) |
| **后台管理与技术参考** | CLI 参数与环境变量、系统架构、安全模型、元数据市场规范与 AI Agent 接口 | [CLI 与环境变量](/reference/cli-and-env) · [系统架构](/reference/architecture) · [Agent API](/reference/agent-api) |
| **版本说明与社区反馈** | `v4.10.0` 完整变更与迁移说明、历史大版本演进与官方反馈中心 | [v4.10.0 发布说明](/changelog/v4.10.0) · [版本更新历史](/changelog/history) · [官方反馈中心](/feedback) |
