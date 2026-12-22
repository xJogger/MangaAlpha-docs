---
title: 官方 KOReader 插件
description: 官方通用 MangaAlpha KOReader 插件（mangaalpha.koplugin）安装、mangaalpha.txt 免打字配对即焚、Kobo NickelMenu 与 Kindle KUAL 一键直达、6-Tab 状态栏书架、全屏放大裁边、休眠漫画封面锁屏、阅读期 Wi-Fi 保活与在线 EPUB 移交指南。
---

# 官方 KOReader 插件

<PageMetaBar role="所有用户" entry="工具 → MangaAlpha · Kobo NickelMenu / KUAL 直达" since="v0.1.0（适配服务端 v4.8.0+）" />

**`mangaalpha.koplugin`** 是 MangaAlpha 官方独立维护的通用 **KOReader** 纯 Lua 插件（基于 **AGPL-3.0** 协议独立发布），将 MangaAlpha 零动画纯黑白墨水屏书架与全屏流式漫画阅读体验带到 **Kindle / Kobo / PocketBook / Android 墨水屏** 等全部可运行 KOReader 的设备上，服务端 `v4.8.0+` 开箱即用。

::: tip 下载与仓库直达
- **永久固定最新包直链**：[`mangaalpha.koplugin.zip`](https://github.com/mangaalpha/mangaalpha.koplugin/releases/latest/download/mangaalpha.koplugin.zip)
- **全部历史版本与 `SHA256SUMS`**：[mangaalpha/mangaalpha.koplugin Releases](https://github.com/mangaalpha/mangaalpha.koplugin/releases)
- **开源仓库（AGPL-3.0）**：[github.com/mangaalpha/mangaalpha.koplugin](https://github.com/mangaalpha/mangaalpha.koplugin)
:::

---

## 1. 适用设备与兼容要求

插件按物理屏幕英寸、真实内存探测、驱动波形分流与 `FocusManager` 焦点矩阵自适应排布，不按单机型写死像素：

| 维度 | 支持范围与适配特性 |
| --- | --- |
| **KOReader 版本** | `v2025+` / `v2026+`（Linux / Kobo / Kindle / PocketBook / Android 官方发行版） |
| **屏幕尺寸与类型** | 6 寸入门机、7~8 寸主流黑白与彩墨屏（如 Kobo Aura ONE / Libra Colour）、10.3 寸大屏（如 Kindle Scribe / Kobo Elipsa 横竖屏） |
| **内存档位** | 自动探测 `< 768 MiB`（512 MB 低内存模式：8 MiB 预取缓冲 + 8 MiB 单页预算 + 双子进程）与 `>= 768 MiB`（高内存模式：24 MiB 预取 + 16 MiB 单页预算 + 三子进程） |
| **交互方式** | 全触屏手势、设备实体翻页键、蓝牙翻页遥控器及无触屏实体按键机 |
| **服务端版本** | MangaAlpha **`v4.8.0+`** 开箱即用（本地真原子配置优先，旧版服务端自动静默降级） |

---

## 2. 三步安装与免打字配对

### 第一步：下载并解压插件包

下载 [`mangaalpha.koplugin.zip`](https://github.com/mangaalpha/mangaalpha.koplugin/releases/latest/download/mangaalpha.koplugin.zip)（可选核对 `SHA256SUMS`），将解压得到的 **`mangaalpha.koplugin/`** 整个文件夹拷入设备的 KOReader 插件目录：

| 设备平台 | KOReader 插件目录路径 |
| --- | --- |
| **Kobo** | `.adds/koreader/plugins/mangaalpha.koplugin/` |
| **Kindle（MTP / USB）** | `extensions/koreader/plugins/mangaalpha.koplugin/` 或 `koreader/plugins/mangaalpha.koplugin/` |
| **PocketBook** | `applications/koreader/plugins/mangaalpha.koplugin/` |
| **Android 墨水屏 / 平板** | `/sdcard/koreader/plugins/mangaalpha.koplugin/` |

### 第二步：零打字 `mangaalpha.txt` 配对即焚（推荐）

在墨水屏软键盘上逐字输入长链接和 API Key 非常痛苦。推荐直接在电脑连接 USB / MTP 时，在设备用户存储根目录（或插件目录 `mangaalpha.koplugin/` 内）新建纯文本文件 **`mangaalpha.txt`**（系统兼容 Windows 误加后缀的 `mangaalpha.txt.txt`）：

```text
https://manga.example.com
fk_你的个人APIKey
```

- **第 1 行**：你的 MangaAlpha 服务端地址（局域网写法如 `http://<服务器IP>:25600`，公网反代如 `https://manga.example.com`）。
- **第 2 行**：在网页端 [个人账号设置 → API Key](/manual/account/api-and-bangumi) 生成的个人 `X-API-Key`。
- **第 3 行（可选）**：若在内网使用自签 HTTPS 证书，可追加一行 `insecure_tls=1`，首次即可免进设置直连。

随后在 KOReader 顶部菜单点击 **工具 → MangaAlpha**，插件会自动识别并校验连通性，采用真原子写盘将凭据安全落盘到插件隐藏状态区，并 **立即自动焚毁** 明文 `mangaalpha.txt` 文件。

::: info 手动登录备选
如果不方便连电脑传文件，首次打开插件也会弹出原生登录页，支持直接手动输入服务端地址与 `X-API-Key`，或用 MangaAlpha 账号密码一键换签个人 API Key（不保存明文密码）。
:::

### 第三步：一步直达快捷入口（可选，强烈推荐）

不想每次看漫画都「先点进 KOReader → 再拉开顶栏 → 再点工具 → 再点 MangaAlpha」？插件提供两种一步直达方式：

1. **Kobo NickelMenu 一键直达（内置安装）**：点击底部第 6 格 **设置 → 插件** 分页，点击「安装 Kobo NickelMenu 直达入口」，重启 Kobo 后即可在 Kobo 原生主界面的 NickelMenu 菜单中直接点击 **MangaAlpha** 一步进入书架；阅读完切到设置页点「退出 MangaAlpha」默认直接返回 Kobo 原生桌面，需要时也可在同页一键卸载。Kindle KUAL 等启动器可复用同一 `mangaalpha.autolaunch` 直达触发机制。
2. **KOReader 文件列表快捷入口**：在常用目录放入一个 0 字节空文件 **`MangaAlpha.mangaalpha`**，在 KOReader 文件管理器中点击该文件即可直接打开插件书架。

---

## 3. 1:1 纯在线墨水屏书架与多版本详情

插件严格保持 **纯黑白直角、零过渡动画、零本地扫库**，只展示你的 MangaAlpha 在线书库内容，绝不混入或改动设备本地电子书目录：

- **顶栏系统状态栏 + 底置 6-Tab 内嵌设置**：主屏顶部常驻紧凑状态栏（左侧当前时间、右侧 Wi-Fi 与电池电量）；底部采用 6 等宽导航（首页 / 书库 / 收藏 / 列表 / 历史 / 设置），把低频「搜索漫画」与加粗边框的「退出 MangaAlpha」统一收纳进第 6 格内嵌设置页顶部，逛书架零误触退出；书库筛选、排序、合并同名与首页模式全部自动持久记忆，下次打开无缝恢复。
- **冷封面虚线占位与脏区合并刷新**：封面请求附带 `?placeholder=0&defer=1`，下载流式写入 `cache/covers/`（32 MiB 有界 LRU 缓存，绝不占用 `/tmp` 内存盘），并通过 `200ms / 450ms` 脏区合并刷新减少墨水屏闪烁。

<ThemedShot id="koreader-bookshelf" />

在彩色墨水屏（如 Kobo Libra Colour 等支持 `Device:hasColorScreen()` 的机型）上，插件自动切换彩色图像通道，保留清爽纯黑白控件边框的同时原色呈现全部封面与彩页：

<ThemedShot id="koreader-bookshelf-color" />

点进任意作品后进入多版本作品详情页，顶部浓缩展示完整标题、可点击展开的多行简介、多书库版本下拉切换（联合库自动汇总多源分卷），以及带进度角标（如 `2/8`、`未读`）的静态分卷网格：

<ThemedShot id="koreader-series-detail" />

---

## 4. 低内存高性能漫画阅读器

### 阅读器操控、无滑块跳页与底栏 5 键

点击阅读画面中央即可唤出上下控制栏：顶部显示返回与当前卷名；底部采用 1:1 复刻安卓电纸书专版的 **无滑块水平跳页条**（日漫右翻模式自动镜像排布：`下一卷 | +1 | 第 X / Y 页 | -1 | 上一卷`），点击页码框可快速跳页；最下方提供高频 5 键操作栏（双页 / 旋转 / 裁白边 / 看大图 / 设置），全程零滑块防墨水屏误触：

<ThemedShot id="koreader-reader-chrome" />

### 全套阅读模式与四象限原图放大

- **预算内全屏等比放大与保守贴边裁白边**：裁切白边后若画面小于屏幕分辨率，会在安全内存预算内自动等比放大贴满视口，彻底消除四周多余白框；保守贴边算法在紧贴画框的同时 100% 保留画框外的印刷小页码，且默认隐藏常驻底部页码（点中区唤出上下栏即可随时查看，也可在「常规」中开启常驻页码）。
- **单页默认原清直出 + 冷门格式服务端转码兜底**：单页默认向服务端拉取 300 PPI 级别原清图（`low_bw=0`），若遇到 `AVIF / HEIC / JXL` 等本地解码器不支持的冷门格式，自动无感回退请求服务端转码为标准 JPEG，兼顾清晰度与全格式兼容。
- **单页适配与宽幅跨页自动切半**：遇到横向跨页大图自动识别长宽比，按 RTL（日漫右→左）或 LTR（美漫/韩漫左→右）顺次拆成两半阅读。
- **10 寸横屏双页对开拼版（含 Cover First）**：在 10.3 寸大屏横屏模式下支持自动双页并排拼合，且封面第 1 页自动独占单页，还原纸质单行本对开比例：

<ThemedShot id="koreader-reader-spread" />

- **超长条漫 85% 分段翻页**：针对墨水屏砍掉卡顿残影的连续拖拽滚动，遇到超长纵向条漫时按 85% 屏高带 15% 重叠区自动分段翻页，气泡对话不截断。
- **四象限零拷贝放大与 `/raw` 局部原图**：点击底栏「看大图」即可在四角象限间快速切换局部放大阅读（含 12% 重叠带），并支持按需拉取服务端 `/raw` 端点执行局部裁剪高清解码，小字旁白清晰锐利。
- **低内存魔数图像管线**：在独立后台子进程中拉取页图，按文件魔数分流直调原生 `libturbojpeg`（完整支持印刷级 Adobe APP14 YCCK/CMYK 彩色封面与正文）与 `libwebp`（Android 单体发行包自动降级兼容 `ffi/webp`），严格守住 512 MB 机型的内存预算。

### 零滚动 3-Tab 阅读设置、256B LUT 净底与智能残影全刷

点击底栏「设置」弹出 1:1 复刻电纸书专版的零滚动自动分页 **3-Tab 底部抽屉**（阅读模式 / 常规 / 色彩滤镜），支持 **当前系列 / 全局默认** 双作用域切换与一键重置本系列覆盖：

<ThemedShot id="koreader-reader-settings" />

- **256B LUT 净底与色阶增强**：内置黑白屏强对比净底色阶（有效去除扫描漫画灰底黄底）与反色模式；彩墨屏启用亮度等比缩放算法，调对比度不偏色、不发灰。
- **每 1 页默认全刷 + 可选「分段刷新」与 `24×32` 智能残影全刷**：出厂默认采用干脆利落的 **每 1 页全刷**（`分段刷新` 默认关闭），彻底消除高反差漫画残影；若追求极速无黑闪，可在「常规」中按需开启「分段刷新」或切换至 `24×32` 空间残影感知策略。固定高度抽屉确保翻页与切换 Tab 时顶边纹丝不动、零叠影且当场秒刷。
- **休眠漫画封面锁屏 + 阅读期 Wi-Fi 保活与防白屏重试**：支持在插件内休眠合盖时通过 KOReader 原生 `document_cover` 通道自动展示当前在看漫画封面，唤醒或退出插件即刻无痕还原宿主原屏保（绝不篡改 `lastfile` 历史）；亮屏阅读期间内置 `90s` 轻量心跳防止电纸书误关 Wi-Fi（合盖休眠即刻注销定时器零耗电），翻页遇断网自动走纯内网安全唤醒重连，并展示清晰的黑白加载/重连重试面板，告别哑巴白屏。

---

## 5. 在线流式 EPUB 移交与诊断上报

### 在线 EPUB 无缝移交原生排版引擎

点击书库中的在线文本 `.epub` 电子书时，插件会通过流式写盘（64 KiB 固定分块）下载至隐藏缓存目录，自动移交 KOReader 原生 `ReaderUI` 享受完整字体、排版、批注与字典体验；阅读进度自动防抖回写 MangaAlpha 服务端，读完卷末自动提示续读下一卷，关闭图书直接返回 MangaAlpha 书架，绝不把临时文件塞进你的本地书库：

<ThemedShot id="koreader-epub-handoff" />

### 强制脱敏诊断日志一键上报

若遇到网络波动、特定归档解析异常或设备驱动兼容问题，插件内置 48 KiB 内存环形日志与异常捕获机制，在写入与上报前会大小写不敏感地强制擦除 `X-API-Key`、查询令牌与私网主机信息；你可以在插件 **设置 → 插件** 中点击一键上报诊断日志，或在服务端管理后台查看脱敏记录。

---

## 6. 开源协议、边界与致谢

- **独立协议隔离**：`mangaalpha.koplugin` 采用 **AGPL-3.0** 协议在独立仓库 [mangaalpha/mangaalpha.koplugin](https://github.com/mangaalpha/mangaalpha.koplugin) 分发，与 MIT 协议的 MangaAlpha 服务端严格物理隔离，双方仅通过标准 HTTP API 通信。
- **生态致谢与选型关系**：衷心感谢 [KOReader](https://github.com/koreader/koreader) 开源社区以及 [hugo1120/opdsforcomic.koplugin](https://github.com/hugo1120/opdsforcomic.koplugin) 在低内存解码与电纸书漫画阅读方面的优秀实践。如果你偏好标准 OPDS-PSE 协议或需要同时对接多个其他 OPDS 书源，依然可以继续在 KOReader 中使用 `opdsforcomic.koplugin` 接入 `/api/opds/v1.2`（详见 [墨水屏与双入口 OPDS](/clients/eink-and-opds)）。

## 相关页面

- [客户端选型指南](/guide/clients-choice)
- [墨水屏选型、/eink 壳与 OPDS 指南](/clients/eink-and-opds)
- [官方 Android 客户端](/clients/android)
- [Kobo 同步与 /kobo-send 专题](/clients/kobo)
- [API Key 与 Bangumi 追踪](/manual/account/api-and-bangumi)
