---
title: 官方 KOReader 插件
description: 官方通用 MangaAlpha KOReader 插件（mangaalpha.koplugin）v0.3.1 指南：协同 v4.11.0+ 阅读器一键「单页收藏」、HTTP 206 断点续传防截断与左翻方向自动识别、原生中英双语零延迟切换、四维倍率自适应抗摩尔纹与 Atkinson 16 阶抖动、白天/黑夜模式、纯 Lua HTTP/SOCKS5 代理、外部远程翻页、配对即焚与在线 EPUB 移交。
---

# 官方 KOReader 插件

<PageMetaBar role="所有用户" entry="工具 → MangaAlpha · Kobo NickelMenu / KUAL 直达" since="v0.1.0（最新 v0.3.1 · 协同服务端 v4.11.0+，兼容 v4.8.0+）" />

**`mangaalpha.koplugin`** 是 MangaAlpha 官方独立维护的通用 **KOReader** 纯 Lua 插件（基于 **AGPL-3.0** 协议独立发布），将 MangaAlpha 零动画纯黑白墨水屏书架与全屏流式漫画阅读体验带到 **Kindle / Kobo / PocketBook / Android 墨水屏** 等全部可运行 KOReader 的设备上。最新 **`v0.3.1`** 协同 **MangaAlpha `v4.11.0+`** 服务端在电纸书阅读器顶栏新增轻量 **「单页收藏」星标动作**（单页一键、双页按 RTL/LTR 弹左右页二选一，连老服静默降级不打扰），并合入全套地基稳定性加固（HTTP `206` 断点续传防缺头截断与孤儿 `.part` 清扫、服务端左翻漫画阅读方向自动注入、在线 EPUB 代理配置完整透传、显式回跳进度发件箱 CAS 保护与单调递增 `X-FK115-Progress-Order`），同时延续 `v0.3.0` 原生 **中文 / English** 零延迟切换与 `pipeline_rev=2` 四维服务端算力卸载，对 `v4.8.0+` 服务端保持 100% 向下兼容。

::: tip 下载与仓库直达（官方加速直链 + GitHub Releases 双源）
- **官方加速直链（国内/全球免代理直连）**：[`mangaalpha.koplugin.zip`](https://dl.malpha.cc/koplugin/latest/mangaalpha.koplugin.zip)（最新版本指针：[`latest.json`](https://dl.malpha.cc/koplugin/latest.json)）
- **GitHub Releases 官方源兜底**：[`mangaalpha.koplugin.zip`](https://github.com/mangaalpha/mangaalpha.koplugin/releases/latest/download/mangaalpha.koplugin.zip) · [全部历史版本 Releases](https://github.com/mangaalpha/mangaalpha.koplugin/releases)
- **校验清单与 `Ed25519` 离线签名**：[`SHA256SUMS`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS) + [`SHA256SUMS.sig`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS.sig)（绑定 `mangaalpha/mangaalpha.koplugin` 与目标版本 `tag`，支持离线验签与防降级重放校验）
- **开源仓库（AGPL-3.0）**：[github.com/mangaalpha/mangaalpha.koplugin](https://github.com/mangaalpha/mangaalpha.koplugin)
:::

---

## 1. 适用设备与兼容要求

插件按物理屏幕英寸、真实内存探测、驱动波形分流与 `FocusManager` 焦点矩阵自适应排布，不按单机型写死像素：

| 维度 | 支持范围与适配特性 |
| --- | --- |
| **KOReader 版本** | `v2025+` / `v2026+`（Linux / Kobo / Kindle / PocketBook / Android 官方发行版） |
| **屏幕尺寸与类型** | 6 寸入门机、7~8 寸主流黑白与彩墨屏（如 Kobo Aura ONE / Libra Colour）、10.3 寸大屏（如 Kindle Scribe / Kobo Elipsa 横竖屏） |
| **内存档位** | 自动探测 `< 384 MiB`（Ultra-Low 极限保命档，通过 160 MiB 零 Swap 实测）、`< 768 MiB`（512 MB 低内存档：8 MiB 预取 + 8 MiB 单页预算 + 双子进程）与 `>= 768 MiB`（高内存档：24 MiB 预取 + 16 MiB 单页预算 + 三子进程） |
| **交互方式** | 全触屏手势、设备实体翻页键、蓝牙翻页器、可选外部 HTTP 远程翻页（默认关闭，不自动开启 `:8080`）及无触屏实体按键机 |
| **服务端版本** | 连接 **`v4.11.0+`** 同步解锁电纸书阅读器「单页收藏」星标功能；连接 **`v4.10.0+`** 解锁 `pipeline_rev=2` 倍率自适应抗摩尔纹与 `Atkinson` 16 阶抖动四维卸载（旧服遇单页收藏 `404` 静默降级）；连接 **`v4.9.0`** 自动兼容关闭旧版去网纹防糊；连接 **`v4.8.0`** 及更老服务端 100% 向下兼容，自动无感降级至本机模式 |

---

## 2. 三步安装与免打字配对

### 第一步：下载并解压插件包

优先通过官方加速直链下载 [`mangaalpha.koplugin.zip`](https://dl.malpha.cc/koplugin/latest/mangaalpha.koplugin.zip)（或使用 [GitHub Releases 官方源](https://github.com/mangaalpha/mangaalpha.koplugin/releases/latest/download/mangaalpha.koplugin.zip) 兜底，建议核对同目录 [`SHA256SUMS`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS) 与 `Ed25519` 离线签名 [`SHA256SUMS.sig`](https://dl.malpha.cc/koplugin/latest/SHA256SUMS.sig)），将解压得到的 **`mangaalpha.koplugin/`** 整个文件夹拷入设备的 KOReader 插件目录：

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
- **第 3 行及以后（可选 `key=value`）**：
  - `insecure_tls=1`：内网使用自签 HTTPS 证书时首次免进设置直连；
  - `proxy_mode=auto`（可选 `off` / `auto` / `always`）、`proxy_url=socks5h://host:1080`（或 `http://host:port`）、`proxy_username=...`、`proxy_password=...`：一键导入纯 Lua HTTP/SOCKS5 网络代理（若填写了 `proxy_url` 未指定模式，默认激活 `auto` 自动回退）。

随后在 KOReader 顶部菜单点击 **工具 → MangaAlpha**，插件会自动识别并校验连通性，采用真原子写盘将凭据安全落盘到插件隐藏状态区，并 **立即自动焚毁** 明文 `mangaalpha.txt` 文件。

::: info 手动登录与首次配对代理入口
如果不方便连电脑传文件，首次打开插件也会弹出原生登录页，支持直接手动输入服务端地址与 `X-API-Key`，或用 MangaAlpha 账号密码一键换签个人 API Key（不保存明文密码）；首次配对页底部同时内置紧凑的 **「网络代理」** 入口与连通性探活，确保需经代理访问服务端的设备首次配对一步到位。
:::

### 第三步：一步直达快捷入口（可选，强烈推荐）

不想每次看漫画都「先点进 KOReader → 再拉开顶栏 → 再点工具 → 再点 MangaAlpha」？插件提供两种一步直达方式：

1. **Kobo NickelMenu 一键直达（内置安装）**：点击底部第 6 格 **设置 → 插件** 分页，点击「安装 Kobo NickelMenu 直达入口」，重启 Kobo 后即可在 Kobo 原生主界面的 NickelMenu 菜单中直接点击 **MangaAlpha** 一步进入书架；阅读完切到设置页点「退出 MangaAlpha」默认直接返回 Kobo 原生桌面，需要时也可在同页一键卸载。Kindle KUAL 等启动器可复用同一 `mangaalpha.autolaunch` 直达触发机制。
2. **KOReader 文件列表快捷入口**：在常用目录放入一个 0 字节空文件 **`MangaAlpha.mangaalpha`**，在 KOReader 文件管理器中点击该文件即可直接打开插件书架。

---

## 3. 1:1 纯在线墨水屏书架与多版本详情

插件严格保持 **纯黑白直角、零过渡动画、零本地扫库**，只展示你的 MangaAlpha 在线书库内容，绝不混入或改动设备本地电子书目录：

- **顶栏系统状态栏 + 底置 6-Tab 内嵌设置**：主屏顶部常驻紧凑状态栏（左侧当前时间、右侧 Wi-Fi 与电池电量）；底部采用 6 等宽导航（首页 / 书库 / 收藏 / 列表 / 历史 / 设置），把低频「搜索漫画」与加粗边框的「退出 MangaAlpha」统一收纳进第 6 格内嵌设置页顶部，逛书架零误触退出；书库筛选、排序、合并同名与首页模式全部自动持久记忆，下次打开无缝恢复。
- **全界面白天 / 黑夜模式与原生中英双语零延迟切换（`v0.2.0` / `v0.3.0`）**：在 **设置 → 显示** 中支持 **跟随宿主（默认） / 白天 / 黑夜** 三档极性切换（覆盖书架、详情、设置、弹窗与阅读器全部界面，内置异或防双反状态机与零拷贝原地 `invertRect` 封面/漫画正像补偿），并新增纯插件独立多语言切换 **「语言 / Language」（简体中文 / English）**——采用母语自命名、零拷贝即刻全刷生效且仅保存在本机 `device_prefs.language`（绝不污染 KOReader 宿主 `gettext` 也不被云同步覆盖）。
- **冷封面虚线占位与脏区合并刷新**：封面请求附带 `?placeholder=0&defer=1`，下载流式写入 `cache/covers/`（32 MiB 有界 LRU 缓存，绝不占用 `/tmp` 内存盘），并通过 `200ms / 450ms` 脏区合并刷新减少墨水屏闪烁。

<ThemedShot id="koreader-bookshelf" />

在彩色墨水屏（如 Kobo Libra Colour 等支持 `Device:hasColorScreen()` 的机型）上，插件自动切换彩色图像通道，保留清爽纯黑白控件边框的同时原色呈现全部封面与彩页：

<ThemedShot id="koreader-bookshelf-color" />

点进任意作品后进入多版本作品详情页，顶部浓缩展示完整标题、可点击展开的多行简介、多书库版本下拉切换（联合库自动汇总多源分卷），以及带进度角标（如 `2/8`、`未读`）的静态分卷网格：

<ThemedShot id="koreader-series-detail" />

---

## 4. 低内存高性能漫画阅读器

### 阅读器操控、一键「收藏本页」、无滑块跳页与底栏 5 键

点击阅读画面中央即可唤出上下控制栏：顶部左侧显示返回与当前卷名，右侧自 **`v0.3.1`** 起新增轻量的 **`☆ 收藏本页 / ★ 已收藏本页`** 星标按钮（对接 `v4.11.0+` 服务端）；底部采用 1:1 复刻安卓电纸书专版的 **无滑块水平跳页条**（日漫右翻模式自动镜像排布：`下一卷 | +1 | 第 X / Y 页 | -1 | 上一卷`），点击页码框可快速跳页；最下方提供高频 5 键操作栏（双页 / 旋转 / 裁白边 / 看大图 / 设置），全程零滑块防墨水屏误触：

- **电纸书阅读器单页收藏（`v0.3.1` 新增，协同服务端 `v4.11.0+`）**：
  - 打开漫画时在非交互预拉车道静默同步当前卷已收藏页码，绝不阻塞首屏出图；单页模式点击顶栏星标即可秒存当前页原图副本与缩略图至服务端（再点取消，失败自动回滚并防重复点击），横屏双页并排展示两页不同漫画时自动弹出纯黑白二选一弹窗「收藏左页 / 收藏右页」（严格遵循当前 RTL / LTR 阅读方向映射）；
  - 黑白电纸书书架页保持极简零瀑布流、零额外内存负担，已收藏的漫画页可在 Web 书单第 3 Tab「单页收藏」（`/page-favorites`）或标准版 Android 客户端瀑布流画廊中随时高清浏览与下载；连接 `v4.10.0` 及更早服务端时开书遇 `404` 静默降级不弹窗打扰，主动点击收藏时弹出双语提示需要服务端 `v4.11.0+`。
- **左翻漫画自动识别与稳定进度同步（`v0.3.1` 加固）**：阅读器自动注入服务端 `readingDirection` / `readingDirectionHint`（自动识别左翻漫画并在切卷后保持，用户显式系列/设备覆写仍优先）；显式回跳翻页强制更新离线发件箱并结合精确 CAS 与单调递增 `X-FK115-Progress-Order` 杜绝并发乱序覆盖。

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
- **每 1 页默认全刷 + 可选「分段刷新」与 `24×32` 智能残影全刷**：出厂默认采用干脆利落的 **每 1 页全刷**（`分段刷新` 默认关闭），彻底消除高反差漫画残影；若追求极速无黑闪，可在「常规」中按需开启「分段刷新」或切换至 `24×32` 空间残影感知策略（黑夜模式下自动参考宿主 `night_full_refresh_count` 降低白闪频率）。固定高度抽屉确保翻页与切换 Tab 时顶边纹丝不动、零叠影且当场秒刷。
- **协同 `v4.9.0+` / `v4.10.0+`：四维服务端算力卸载（`eink_offload_v1`）、软硬抖动互斥与三层云同步（`v0.2.0` / `v0.3.0`）**：
  - **四维算力卸载与双端 UI 统一**：阅读器 **Tab 3「色彩滤镜」顶部**与 Android 原生电纸书统一排布四维卸载控制块（**档位** `锐利黑白 / 平衡 / 极速 / 自定义 / 关闭`、**抗摩尔纹**、**服务端抖动** `Floyd / Atkinson / Bayer / 关`、**线条锐化**）以及统一的「双页首页单放」「全刷消残影频率」命名。连上 `v4.10.0+`（`pipeline_rev=2`）服务端时，`1:1` 细笔画纯黑锐利（实测最黑亮度 `0`、边缘锐度保留率 `94.85%`），同时自动执行 **`applied_ops.dithered` ↔ KOReader 硬件 `refreshdither` 软硬抖动互斥**防双抖动噪点；连上旧版 `v4.9.0`（`pipeline_rev < 2`）服务端时自动将 `descreen` 降为 `0` 防发糊；遇到更老服务端或关闭卸载时 100% 自动回退本机低内存管线。
  - **三层配置跨设备云同步**：通过 `koreader.reader.global` / `series.<id>` / `device.<id>` 自动同步阅读与界面偏好，同时严守本地隐私与设备隔离红线——`api_key`、网络代理配置与账密、`insecure_tls`、外部远程翻页开关与本机 `language` 永久仅存设备本地磁盘，绝不上云。
- **休眠漫画封面锁屏 + 阅读期 Wi-Fi 保活与防白屏重试**：支持在插件内休眠合盖时通过 KOReader 原生 `document_cover` 通道自动展示当前在看漫画封面，唤醒或退出插件即刻无痕还原宿主原屏保（绝不篡改 `lastfile` 历史）；亮屏阅读期间内置 `90s` 轻量心跳防止电纸书误关 Wi-Fi（合盖休眠即刻注销定时器零耗电），翻页遇断网自动走纯内网安全唤醒重连，并展示清晰的黑白加载/重连重试面板，告别哑巴白屏。

---

## 5. 网络代理、外部远程翻页与在线 EPUB 移交

### 纯 Lua HTTP / SOCKS5 网络代理与多网络自动回退（`v0.2.0` 新增）

在 **设置 → 账户**（或首次配对页、`mangaalpha.txt`）中可直接配置标准 **HTTP / SOCKS5 / SOCKS5H（远端域名解析）** 网络代理，全连接池所有流量（书架、详情、阅读、封面与保活）统一收口，并物理隔离宿主全局代理与 `30x` 自动重定向防止凭据直连泄漏：

- **关（默认）**：直连服务端，切换为「关」时保留已填代理地址不清空，方便随时再次启用；
- **自动（推荐多网络环境）**：通过零凭据 `/health` 强指纹探活（校验 `service == "mangaalpha"`，免疫公共网络认证页假 200 响应），局域网直连可达时直连，外出切换网络或直连不可达时自动无感回退至代理；
- **始终**：强制全部流量经代理发出，代理不可达时严格报错闭锁，绝不静默回退直连。

点击账户页内置的 **「测试连接 / 代理探活」** 即可直观查看当前命中直连还是代理路由与响应延迟。

### 可选外部远程翻页 / 遥控支持（兼容 Hugo 翻页器，零暗启 `:8080`）

在 **设置 → 插件** 中新增本机开关 **「允许外部远程翻页 / 遥控」**（**默认关闭**，永不上云）：

- 开启后，阅读器、书架、作品详情、内嵌设置与多页设置抽屉/弹窗响应标准 KOReader 远程事件（`GotoViewRel` 含 `GotoViewRel/0` 探活零副作用、`GotoView`、`GotoPage`、`FullRefresh`、`SetRotationMode`），兼容 [koreader_remote_turnpages](https://github.com/hugo1120/koreader_remote_turnpages) 等翻页控制软件；单页模态弹窗在栈顶时自动拦截防穿透，多步翻页触达卷首/卷尾自动中止。
- 插件**绝不自动启动** KOReader HTTP Inspector（`:8080`），也绝不改写宿主 `httpinspector.autostart` 设置；需要时可在 **设置 → 插件** 查看实时端口状态并手动点击 **「启动 / 停止 8080 远程服务」**（建议仅在受信任局域网使用）。

### 在线 EPUB 无缝移交原生排版引擎与 `206` 断点续传加固（`v0.3.1`）

点击书库中的在线文本 `.epub` 电子书时，插件会通过流式写盘（64 KiB 固定分块）下载至隐藏缓存目录，自动移交 KOReader 原生 `ReaderUI` 享受完整字体、排版、批注与字典体验；自 `v0.3.1` 起完整透传 HTTP/SOCKS5 网络代理至原生 EPUB 客户端（确保走代理设备在 EPUB 阅读期间进度同步与续读不断网），并强化 HTTP `206` 断点续传校验（严格核对 `Content-Range` 与前缀 `.part` 完整性，在途文件隔离为 `.<pid>.tmp` 并在启动与下载前自动清扫 `cache/epub_temp/` 陈旧孤儿文件）。阅读进度自动防抖回写 MangaAlpha 服务端，读完卷末自动提示续读下一卷，关闭图书直接返回 MangaAlpha 书架，绝不把临时文件塞进你的本地书库：

<ThemedShot id="koreader-epub-handoff" />

### 强制脱敏诊断日志一键上报

若遇到网络波动、特定归档解析异常或设备驱动兼容问题，插件内置 48 KiB 内存环形日志与异常捕获机制，在写入与上报前会大小写不敏感地强制擦除 `X-API-Key`、查询令牌与私网主机信息；你可以在插件 **设置 → 插件** 中点击一键上报诊断日志，或在服务端管理后台查看脱敏记录。

---

## 6. 开源协议、边界与致谢

- **独立协议隔离**：`mangaalpha.koplugin` 采用 **AGPL-3.0** 协议在独立仓库 [mangaalpha/mangaalpha.koplugin](https://github.com/mangaalpha/mangaalpha.koplugin) 分发，与 MIT 协议的 MangaAlpha 服务端严格物理隔离，双方仅通过标准 HTTP API 通信。
- **生态致谢与选型关系**：衷心感谢 [KOReader](https://github.com/koreader/koreader) 开源社区以及 [hugo1120/opdsforcomic.koplugin](https://github.com/hugo1120/opdsforcomic.koplugin) 在低内存解码与电纸书漫画阅读方面的优秀实践。如果你偏好标准 OPDS-PSE 协议或需要同时对接多个其他 OPDS 书源，依然可以继续在 KOReader 中使用 `opdsforcomic.koplugin` 接入 `/api/opds/v1.2`（详见 [墨水屏与双入口 OPDS](/clients/eink-and-opds)）。

## 相关页面

- [客户端选型指南](/guide/clients-choice)
- [墨水屏生态与双入口 OPDS](/clients/eink-and-opds)
- [官方 Android 客户端](/clients/android)
- [Kobo 同步与 /kobo-send 专题](/clients/kobo)
- [API Key 与 Bangumi 追踪](/manual/account/api-and-bangumi)
