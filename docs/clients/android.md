---
title: 官方 Android 客户端
description: MangaAlpha 官方 Android 客户端（io.github.xjogger.mangaalpha）完整指南：双架构三选一引导、v3.7.0 远端壳层加速、1:1 Mihon v0.21.3 原生阅读器、电纸书专项优化与本机服务约束。
---

# 官方 Android 客户端

<PageMetaBar role="所有用户" entry="Android 客户端 (io.github.xjogger.mangaalpha)" since="v3.6.0" />

MangaAlpha 官方 Android 客户端自 `v4.3.0` 起按设备形态提供两个独立共存的签名版本（同签名证书、不同包名，可同机并存）：

- **标准版（`mangaalpha-arm64.apk`，`io.github.xjogger.mangaalpha`）**：面向 **Android 8.0+（`minSdk 26`）ARM64** 手机与平板（`v4.12.0` 正式版 `versionCode=4120000`）。全新安装默认直入远端连接网页书架（手机端内置底部固定 5-Tab 导航，书单页内置第 3 Tab「单页收藏」瀑布流画廊，`v4.12.0` 打通网页壳全链路通用安全下载通道）+ 原生阅读器（含顶栏一键「收藏本页」星标、跨端阅读进度冲突紧凑横幅、零 AI 普通局部放大镜、三档放大模式与顶栏固定页面操作入口），支持 24 小时非计费网络后台无感更新检查，可在「手机端设置」随时切换至**本机内嵌服务模式**或**电纸书模式**；旧版服务器模式原地覆盖升级自动保留原运行模式。
- **独立墨水屏专版（`mangaalpha-eink.apk`，`io.github.xjogger.mangaalpha.eink`）**：面向开放式 Android 墨水屏设备，向下兼容 **Android 6.0+（`minSdk 23`）** 及 **`arm64-v8a` + `armeabi-v7a` 双架构**（`v4.12.0` 正式版 `versionCode=4120000`）。**物理级零 WebView、零内嵌 Go 服务、零 AI 模型体积负担**，全套书架、详情与设置采用纯黑白（`#000000`/`#FFFFFF`）无动画分页原生界面（`v4.9.0` 新增与漫画反色独立解耦的纯黑白黑夜模式与可选 `eink_offload_v1` 服务端实时算力卸载；`v4.11.0` 共享阅读器顶栏零动画纯黑白「收藏本页」星标按钮，书架继续保持极简零瀑布流；`v4.12.0` 与标准版共用 `Download/MangaAlpha` 共享下载底盘收口 EPUB 落盘）与高对比纯黑白图标，内置 Google `GTS Root R1/R4` 与 Let's Encrypt `ISRG Root X1/X2` 根证书及按源 TOFU 自签证书钉扎、VeraDroid 硬件全刷、免 ADB 硬件水波纹探测、纯黑白异形气泡贴纸及 24 小时自动检查独立自更新。
- **获取安装包与覆盖升级（官方加速直链 + GitHub Releases 双源）**：同风味、同签名且 `versionCode` 更高的 APK 可直接覆盖升级并保留全部数据与设置（卸载会清除应用内部数据）；正式包均校验 `16 KB` ELF 页对齐：
  - **标准版（`mangaalpha-arm64.apk`）**：[官方加速直链（免代理直连）](https://dl.malpha.cc/releases/latest/mangaalpha-arm64.apk) · [GitHub Releases 官方源兜底](https://github.com/xJogger/MangaAlpha/releases/latest)
  - **独立墨水屏专版（`mangaalpha-eink.apk`）**：[官方加速直链（免代理直连）](https://dl.malpha.cc/releases/latest/mangaalpha-eink.apk) · [GitHub Releases 官方源兜底](https://github.com/xJogger/MangaAlpha/releases/latest)
  - **校验清单与离线 `Ed25519` 签名**：[`SHA256SUMS`](https://dl.malpha.cc/releases/latest/SHA256SUMS) 与 [`SHA256SUMS.sig`](https://dl.malpha.cc/releases/latest/SHA256SUMS.sig)（`v4.10.0+` 起提供，绑定仓库与精确版本号防止跨版本降级重放）

## 运行架构与模式切换（v4.3.0 精简）

标准版客户端区分 **远端连接** 与 **本机内嵌服务** 两种运行架构。`v4.3.0` 起新装默认直入远端连接阅读器模式，以下全部模式均可随时在「手机端设置」切换（独立墨水屏专版固定采用纯黑白原生远端连接，无 WebView 与本机服务负担）：

| 启动模式 | 所属架构 | 适用设备与场景 | 核心行为 |
| --- | --- | --- | --- |
| **电纸书模式（原生电纸书书架）** | 远端直连 / 可保持本机服务不断连 | 开放式 Android 墨水屏 | 直接进入与独立墨水屏专版同源的纯黑白零闪烁原生电纸书书架与 Mihon 原生阅读器（不再依赖已退役的 Web `/eink` 壳）；若原本处于本机内嵌服务模式，切换后保持后台 `ReaderService` 不断连，并可在电纸书设置页随时一键切回标准彩色模式 |
| **阅读器模式（连接远程服务器）** | 远端连接 | 手机与平板 | 不启本地 Go 服务与常驻通知；接入家庭 NAS/反代地址（支持局域网 HTTP 与公网 HTTPS），使用全屏 WebView 书架与内置 Mihon 原生阅读器 |
| **服务器 + 阅读器模式（本机内嵌服务）** | 本机内嵌服务 | 需在手机独立托管或离线阅读 | 通过 `gomobile bind` 运行内嵌纯 Go 服务（`internal/app.App`），支持管理手机 SAF 目录、115 网盘与 WebDAV 书库，可按需开启局域网共享 |

- **远端连接同步机制**：电纸书模式与阅读器模式均通过 Komga REST 按当前账号双向同步阅读进度、收藏夹、阅读列表、省流偏好与原生阅读器设置；标准版电纸书设置页提供一键「切回标准彩色模式 / 手机端设置」入口，无需再通过网页 URL 参数绕行。
- **本机内嵌服务监听与局域网共享**：默认仅监听 `127.0.0.1`（内部凭据隔离回环访问）；完成管理员密码初始化后，可在「手机端设置」开启「局域网访问」，额外监听 `0.0.0.0:<端口>`（默认 `25600`）。即使端口冲突，本机回环服务仍可用；锁屏或切后台时借助前台服务保活，可从通知或后台停止（不随系统开机自启）。

## `v3.7.0` 远端壳层首开书架加速

为消除公网远端模式下首次打开书架长时间转圈，`v3.7.0` 对壳层网络与同步链路进行了系统重构：

- **OkHttp 4.12 与白名单磁盘缓存**：`OriginWebRequests` 由 `HttpURLConnection` 升级至 OkHttp 4.12，启用 HTTP/2 多路复用、进程级共享连接池、自动透明 Gzip 与 **`48 MiB`** 严格路径白名单磁盘缓存。
- **带作用域缩略图安全缓存**：对携带 `?u=<userId>&v=<coverVer>` 的缩略图请求遵从服务端 `private, max-age=86400, must-revalidate` 与 `Vary: Cookie` 安全缓存（本机及非版本化静态资源支持内存条件请求将 `304` 透明还原为 `200`）；在用户**登出、切换账号或切换服务器时立即清空磁盘缓存**，HTML 文档与私有 JSON / SSE 接口强制绕过缓存。
- **启动鉴权与偏好去重**：`ReaderPreferences` 缓存 `session.key -> userId` 映射，并对 `MainActivity` 启动期 `onResume` / `onPageFinished` 触发的偏好同步执行去重，消除重复请求阻塞。
- **全屏视口、老旧 WebView（Chromium 80+）加固与原生兜底页（v4.2.0+）**：移除原有 `44dp` 原生顶栏，网页铺满视口并适配系统状态栏与安全区；注入桥接脚本 `reader-return.js` 保持严格 ES5。`v4.2.0` 全面消除书架 SPA 与样式中的 Chromium 80 不兼容语法；`WebViewCompat` 优先从 User-Agent 解析真实 `Chrome/<major>` 主版本（对华为 ArkWeb 等非标准内核 fail-open 不误报），仅在真正缺失/损坏 WebView、内核 `< 80` 或 SPA 挂载失败时展示友好降级页（提供重试、进入「手机端设置」或直接切换原生电纸书模式），内核 `< 95` 时在网页阅读器设置入口提示优先使用内置原生阅读器或升级系统 WebView。

## 1:1 Mihon `v0.21.3` 原生阅读器

内置原生阅读器基于 Mihon `v0.21.3` 的 Jetpack Compose Material 3 界面与分页/条漫渲染引擎适配构建：

- **Mihon 经典浅/深色 30-token 配色**：常规模式默认采用 Mihon `v0.21.3` 经典浅色 / 深色 **30-token** 调色板（`ReaderMihonLightColors` / `ReaderMihonDarkColors`），提供半透明滑入式上下栏、圆角胶囊水平进度条、可选左侧或右侧竖向步进滑块、描边页码与点击区引导。切卷过渡页随背景色（纯黑 / 深灰 / 纯白 / 自动采样边缘色）、电纸书模式与反色状态自动适配，提供「阅读下一卷」「阅读上一卷」操作按钮及点击/音量键翻页。
- **6 种阅读模式与 6 种缩放方式**：
  - 阅读模式：默认、从左向右、从右向左、纵向分页、无缝条漫、连续纵向（严格按「单系列手动覆盖 > 服务端显式方向 > 全局默认/自动条漫」优先级生效）。
  - 缩放方式：适应屏幕、拉伸填满、适应宽度、适应高度、原始大小、智能适应；起始位置支持自动、靠左、靠右或居中；支持横屏缩放、点击优先平移、自动裁切白边、宽幅双页拆分与旋转适配、平板/横屏双页并排（含首页单页切换）。
- **三端统一倍率自适应抗撞网、NeeView 全套滤镜与第 5 代 AI 原位异形气泡贴纸（`v4.10.0` / `v4.11.0`）**：升级为与网页端、服务端 Go 共享黄金向量（13 组 `scaleAdaptiveCases` + 7 组栅格 `<= 2 LSB / PSNR >= 59.7 dB`）的**三层正交漫画滤镜引擎**——空间层支持 6 种重采样核（`Mitchell`/`Lanczos3`/`Spline36`/`Catmull-Rom`/`Area`/`Bilinear`）与倍率自适应抗摩尔纹/USM 锐化（`r >= 0.85` 零模糊直通，条漫分片锁定 `dstW/srcW` 水平缩放比防接缝）→ 颜色层色阶/亮对比/饱和度/色相/反色/单色（Android 13+ 走 AGSL 硬件加速、全版本兜底纯 C++17 零 STL 1D/33³ 四面体 3D LUT，`v4.4.0` 加固 `NaN/±Inf` 防护）→ 视口层，颜色调整零二次拉流；`v4.11.0` 将零隐式拉流的漫画气泡放大镜进一步升级至第 5 代 **`arch=5 W8A8`** 单源同构推理内核（与 Web `bubble_core.wasm` 保持 `0 LSB` 确定性盒滤波与算法一致）：
  - **标准版（建议 4 GiB 及以上内存）**：内置 `v4.11.0` Android 黄金档 **`v5-Unified-22` `384×384×5` `arch=5 W8A8` `1.48 MiB`** 离线三头模型（体积较前代 `2.19 MiB` 净省 `-32.4%`），搭载 `15×1 / 1×15` `StripDW`、`0-LSB` 跨端 SiLU 与 `2~4` 线程 `pthread` 并行推理核，沿真实气泡墨线原位透明抠图浮起放大；`< 4 GiB` 或系统标记 `isLowRamDevice` 的老旧设备自动关闭神经模式保障稳定性；Android 13+ 采用双层阴影/前景分离与 AGSL 去白边着色器确保滤镜绝不误染阴影，点击贴纸可循环切换倍率，亦可随时切回「经典卡片」；
  - **独立墨水屏专版（`>= 512 MiB` 内存即可运行）**：保持物理零模型体积（`0 B`），自动启用 `0ms` 纯黑白「白护城河 + 黑描边」异形贴纸，无灰阶渐变与残影。
- **双风味阅读器顶栏「收藏本页」星标与跨端进度冲突横幅（`v4.11.0` 新增）**：标准版与纯黑白墨水屏模式共享顶栏星标收藏按钮（单页一键切换、双页按 RTL/LTR 弹出左右页选择表，无痕模式自动隐藏零请求；墨水屏模式采用零动画纯黑白反白高亮与纯黑白选择层）；同账号其他设备推进更新进度时顶部自动弹出紧凑冲突横幅支持一键同步，并统一修复离线进度队列回放的 `stale` 判定。
- **`/load-status` 实时进度与通道优化**：开书与慢加载单页接入 `/api/v1/books/{id}/load-status[?page=N]` 轮询与 OkHttp 真实字节进度回调，实时展示数据来源、当前阶段与已下载字节/百分比；拆分为高优可见页与低优后台预取通道，翻页或拖动进度条立即取消过时预取；前台可见页遇到瞬态 `502`/`503` 时后台静默自动重试 1 次。
- **色彩滤镜、亮度与解码支持**：支持 `-75% ~ 100%` 自定义亮度（负值使用暗色遮罩）、RGBA 四通道滤镜（6 种混合模式）、灰度与反色（打开「色彩滤镜」页签时自动取消背景遮罩以便实时预览）。原生解码支持 JPEG、PNG、GIF、WebP、AVIF、HEIF 与 JXL 并支持分块渲染，加密归档可弹窗输入解锁密码。
- **长按 `/raw` 无损操作与省流联动**：长按页面弹出操作表（保存到相册、分享图片、复制到剪贴板、管理员设为本卷封面），保存、分享与复制**始终请求 `/api/v1/books/{id}/pages/{page}/raw` 获取无损原图**。阅读器设置联动账号省流开关（`1280px` / JPEG 75%；全服强制省流时锁定）；在远端连接模式下，当单页加载耗时超过 `3.5s` 且大小不小于 `1.5 MiB` 时，提示为当前卷临时开启省流模式。非电纸书模式下可随时切回内置网页阅读器；常规模式原生设置保存在账号级 `android.reader.*`（`android.reader.global` / `android.reader.series.<seriesID>`）命名空间。

<ThemedShot id="android-reader-bars" caption="Android 原生阅读器采用 Mihon v0.21.3 经典浅/深色 30-token 配色，提供顶部返回/切回网页入口，以及底部胶囊页码条与 4 项常用工具栏。" />

<details>
<summary>展开查看：阅读模式与缩放设置面板 / 快捷切换面板</summary>

<ThemedShot id="android-reader-settings" caption="完整阅读设置面板提供「阅读模式」「常规」「色彩滤镜」三页签，可配置阅读方向、屏幕旋转、6 种缩放类型与起始位置。" />

<ThemedShot id="android-reader-quick-settings" caption="点击底部翻页模式图标可唤起快捷切换面板，在阅读中随时覆写当前作品的翻页模式或跳回全局默认设置。" />

</details>

<details>
<summary>展开查看：长按单页操作面板（保存到相册 / 分享 / 复制 / 设为封面）</summary>

<ThemedShot id="android-reader-page-actions" caption="长按单页弹出操作面板（跨页时可先选定具体页码），保存、分享与复制操作均直接请求 /raw 无损原图。" />

</details>

## 电纸书模式专项优化（v3.7.0）

针对墨水屏高延迟、易残影与旧版 WebView 限制，电纸书模式做了独立且彻底的改造：

- **双风味同源原生电纸书、免掉登录会话镜像与本机服务保活（`v4.10.0` 升级）**：标准版 APK 与独立墨水屏专版共享同一套零 WebView 纯黑白原生电纸书书架（`EinkBookshelfActivity` 及详情、设置、封面与 EPUB 导出模块）。标准版 `PlatformCookieStore` 实现 `CookieManager` 与本地镜像双写互备并在登出时同步清理，彩色 WebView 与原生电纸书互切零掉登录；在「本机内嵌服务」模式下开启电纸书模式仅解绑不关停 `ReaderService`（`127.0.0.1` 保持持续在线，未初始化时展示逃生入口，设置页支持一键切回标准彩色模式或打开手机端设置）。
- **独立设置隔离（`android.reader.eink.*`）与 Tab 3 服务端四维算力卸载对齐**：电纸书模式拥有独立的默认配置，所有设置保存在服务端 `android.reader.eink.global` 与 `android.reader.eink.series.<seriesID>` 命名空间，**绝不与普通手机/平板模式互写污染**；全屏阅读弹出控制栏时保持系统栏稳定，不触发系统动画。阅读器设置抽屉 **Tab 3「色彩滤镜」顶部**与官方 KOReader 插件统一排布服务端 `eink_offload_v1` 四维控制块（档位：锐利黑白 / 平衡 / 极速；抗摩尔纹；服务端抖动：Floyd / Atkinson / Bayer / 关；线条锐化），并针对旧服务端（`pipeline_rev < 2`）自动兼容防糊降级。
- **纯黑白无动画、零滚动分页与跨服彻底清理**：自动切换纯黑白无动画主题（`ReaderEinkColors`）；阅读设置、快捷设置与页面操作面板统一采用**同 Activity 无动画零滚动自适应分页叠层**（按实测块高分页，底部提供静态 `上一页 / 第 X / Y 页 / 下一页`，支持返回键/背景点击/关闭按钮退出，在极短视口与大字号下无裁剪）；所有数值滑块均替换为静态步进按钮并执行 `250ms` 合并写回；独立墨水屏专版在切换远端服务器或账号时彻底清空旧内存书架、封面缓存、路由栈与账号状态（`v4.4.0` 加固）。
- **纯点击页码栏与数字跳页弹窗**：底部与侧边页码导航替换为纯点击步进控件（`-1 / 第 X / Y 页 / +1`，遵循 RTL 阅读方向），点击页码区域弹出同窗口数字跳页弹窗。
- **硬件反射 EPD 全刷、掌阅水波纹与免 ADB 硬件探测（v4.1.0+）**：`EinkRefreshHelper` 在运行时通过反射探测并调用设备硬件全刷接口（覆盖 Onyx `EpdController` / `ViewUpdateHelper`、Rockchip `requestEpdMode`、NTX 及通用 `EinkManager` 等）；若硬件接口不可用或调用失败，自动回退为 **`250ms` 白黑双闪**（`125ms` 纯白 + `125ms` 纯黑）软件消残影；默认每 `5` 次翻页全刷一次（可在设置中自定义 `1–10` 页）。具备 `EPDCDevice` 的掌阅 iReader SmartOS 4+ 设备支持全局 `水波纹翻页`（`关闭 / 慢 / 标准 / 快`，默认 `标准` 档位，`v4.1.0` 补发刷新提级指令修复关闭全刷后约 15 页退化问题）。电纸书模式同时内置一键只读「记录基线 / 探测并上报墨水屏硬件信息」（零隐私白名单采集），上报后随服务端诊断日志一并导出，便于无真机场景下适配更多墨水屏机型。
- **实体键翻页与条漫 `85%` 步进**：支持 `PageUp` / `PageDown`、方向键与音量键翻页（电纸书模式下默认启用音量键翻页并支持上下反转，原生电纸书书架同样支持实体键翻页）；条漫模式下禁用平滑滚动与滑动惯性，上滑/下滑手势与点击翻页热区统一按 **`85%` 视口高度**步进（接近切卷过渡页时精确补齐剩余距离），消除拖动残影。

## 界面语言切换（`语言 / Language`）

自 `v4.10.0` 起，双风味客户端原生支持 **简体中文**（默认）与 **English** 两档显式界面语言切换（采用母语自命名并持久化于应用内部 `SharedPreferences`），无需重启系统或修改手机系统语言：

- **标准版（`mangaalpha-arm64.apk`）**：在「手机端设置」顶部第一张卡片提供 **`语言 / Language`** 切换按钮（`简体中文` / `English`），切换后不仅立即重绘原生设置页，还与内嵌 WebView 书架（`fk115_ui_lang`）以及本机内嵌服务常驻通知栏（`ReaderService`）**双向实时零延迟同步**——无论在网页顶栏还是手机端设置中切换，两端始终保持一致。
- **原生电纸书书架（独立墨水屏专版 & 标准版电纸书模式）**：底部 5 主标签切为精简短词 **`Home | Library | Saved | Lists | History`**（设置顶栏 5 子页为 **`Account | Display | Offload | Device | Update`**）；在 **设置 → `显示 / Display`** 页内置 **`语言 / Language`** 切换行，全界面经纯 Kotlin `CompositionLocal` 零闪烁瞬时刷新，不依赖 WebView、绝不污染系统全局 `Locale`，并在 `1.30x` 超大字号窄屏下通过零溢出与自适应分页门禁验证。

## 通用安全下载通道与双端共享下载底盘（`v4.12.0` 新增）

自 `v4.12.0` 起，Android 双风味客户端在 `android/app/src/main` 抽离共享下载内核（`DownloadFileNameResolver`、`PublicDownloadStore`、`AppDownloadEngine`），彻底打通标准版网页壳的全部下载与导出出口，并收口标准版与独立墨水屏专版的 EPUB 导出落盘路径：

- **标准版网页壳全场景下载与导出直通**：完整覆盖单页收藏灯箱「下载原图」、EPUB 下载、脱敏诊断报告与重复漫画排查日志（`.txt`）、流式批量 `ComicInfo.xml`（`.zip`）、离线元数据源（`.sqlite`）、脱敏映射包（`.ndjson`）以及管理员 `pprof` 排障快照。前端独立分片 `03-android-download-bridge.js` 与原生 6 方法 `WebViewDownloadBridge` 协同：
  - 同源 `<a download>` 点击直走单次原生 `downloadGet`，消除 `OriginWebRequests` 双重 `GET` 请求，同时保留 `WebView.setDownloadListener` 作为未知 `Content-Disposition: attachment` 兜底安全网；
  - 大型 `POST` 导出（如 `.sqlite` 离线源与映射包）经原生 `downloadPost` 流式直写磁盘零内存暴涨，严格校验导出路径白名单与同源 `Origin`；
  - 内存 `Blob` 导出按 `384 KiB` 原始分片（`<= 512 KiB` Base64）流式写盘，页面重载与退出时自动清扫孤儿 `.part` 临时文件（桌面与普通手机浏览器行为 100% 保持不变）。
- **统一原子落盘系统 `Download/MangaAlpha` 与安全边界**：所有下载文件统一原子落盘至系统 **`Download/MangaAlpha`** 目录，支持 RFC 5987 UTF-8 中文文件名解码、按 UTF-8 `<= 180` 字节安全截断防止超长路径报错、同名自动 `(1)` 递增编号、非 `2xx` 响应绝不保存错误 HTML/JSON、继承 `ServerHttp` TOFU 自签证书钉扎与同源重定向隔离、`Semaphore(2)` 有界并发以及 `<= 10 Hz` 进度节流（保首尾帧）。
- **低打扰通知、无权限优雅降级与安全打开**：采用低打扰静默通知渠道（`IMPORTANCE_LOW`）显示下载进度，Android 13+ 无通知权限时不弹权限框打扰并自动静默降级为 Toast；下载完成后主线程弹出双语提示 `已保存到 Download/MangaAlpha/{文件名}`，点击通知经 `content://` + `FLAG_GRANT_READ_URI_PERMISSION` 安全打开查看（Android 6–9 经 `FileProvider` `<external-path>` 零崩溃，绝不回退 `file://` URI）；诊断日志严格脱敏仅记录扩展名与字节数，绝不写入漫画标题。

## 手机端设置、应用内更新与脱敏诊断

- **多入口直达「手机端设置」**：应用内的 `/account`、`/admin`、`/login`、`/setup` 顶栏、原生电纸书设置页、断连状态页以及桌面长按应用图标快捷方式均可打开「手机端设置」；本机模式下还可通过常驻通知进入（MIUI / HyperOS 等系统下拉或长按折叠通知即可展开设置与停止按钮）。
- **应用内更新、`dl.malpha.cc` 自动验签回退与蜂窝流量二次确认**：
  - 两种运行架构均可在「手机端设置」（或独立墨水屏专版「设置 → 更新」）检查新版本、查看更新说明与下载进度（远端模式由原生层请求，本机模式可复用内嵌服务的更新检测与元数据代理）；仅版本发现阶段在 GitHub 不可达时回退 `https://malpha.cc/releases/latest.json`，**裸 `malpha.cc` 永不提供任何二进制 APK 或校验文件下载**。
  - **自动镜像回退与强制 `Ed25519` 离线验签（`v4.10.0+`）**：安装包下载优先请求 GitHub Releases；当国内直连超时、连接重置、TLS 阻断或返回 `403`/`429`/`5xx` 时，自动回退至 `https://dl.malpha.cc/releases/<tag>/`。走镜像通道时，客户端通过内嵌纯标准库（零第三方依赖、原生兼容 `minSdk 23` Android 6.0）RFC 8032 `Ed25519` 验签器与编译内置公钥，**强制校验 `SHA256SUMS.sig`（绑定 `xJogger/MangaAlpha` 仓库与精确目标版本 `tag`，彻底杜绝跨版本降级重放）+ APK `SHA-256`**；凡缺签、公钥不匹配或版本重放一律 Fail-Closed 阻断安装。
  - 移动蜂窝计量网络下自动跳过非手动后台更新检查；用户手动点击下载更新 APK 前弹出流量确认框；校验通过后，自 `v4.1.0` 起优先经标准 `ACTION_VIEW` + `FileProvider` 兼容系统已设定的 **Shizuku / 第三方安装器**（如 InstallerX；未设默认时提供应用内选择框绕过国产 ROM 截胡，异常静默回退内置系统 `PackageInstaller`）。
  - 本机内嵌服务模式同时通过 `mobile.SetNetworkMetered` 将计量网络状态实时桥接至 Go 服务（`internal/netguard`），使 Bangumi 与扩展元数据远程离线包同步在蜂窝网络下要求二次确认（`409 CELLULAR_CONFIRM_REQUIRED`）并在定时自动同步时跳过。
- **脱敏诊断日志与导出**：在「手机端设置 → 脱敏诊断日志与导出」可导出或分享排障报告（本机模式支持开启详细模式）。日志按白名单在本地限量轮转，不自动上传，导出时自动过滤凭据、下载链接、原始地址与私人文件路径。

## SAF 与 WebDAV 运行约束

- **SAF 手机目录只读随机读取**：在「管理后台 → 书库 → 本地」点击「选择手机目录」授权后，应用仅保存系统选择器授予的目录 URI（若权限被系统撤销，重新选择同一目录即可恢复）。扫描仅列举文件与目录大小/修改时间；实际阅读或维护时通过系统文件描述符执行随机读（支持文档 ID 缓存、`EXTRA_LOADING` 瞬态重试、按真实文件描述符校准大小与 ZIP/RAR 魔数回退）。**无法随机读的文件提供方不会触发整包复制**，建议改用支持随机读的本机目录或 WebDAV。
- **WebDAV 与后台保活**：WebDAV 支持瞬断及 `429` / `5xx` 有限退避重试、重定向保留 Range 并跨主机脱敏，以及文件大小为零时的校准。若在手机同机运行 CloudDrive2 扫描大库或长时阅读，请将 CloudDrive2 与 MangaAlpha 的系统电池后台权限设为「无限制」。
- **存储位置**：本机数据库、封面、Range 与页面缓存保存在应用私有目录，SQLite 临时文件写入应用私有缓存目录，可按手机可用空间在系统设置中调小缓存上限。

## 相关页面

- [墨水屏生态与双入口 OPDS](/clients/eink-and-opds)
- [设备登记与原生电纸书](/manual/account/eink-mode)
- [省流模式说明](/manual/account/low-bandwidth)
- [存储源管理](/manual/admin/sources)
- [v4.12.0 更新日志](/changelog/v4.12.0)
- [v4.11.0 更新日志](/changelog/v4.11.0)
- [v4.10.0 更新日志](/changelog/v4.10.0)
- [v4.9.0 更新日志](/changelog/v4.9.0)
- [v4.8.0 更新日志](/changelog/v4.8.0)
- [v4.7.2 更新日志](/changelog/v4.7.2)
- [v4.6.0 更新日志](/changelog/v4.6.0)
- [v4.5.1 更新日志](/changelog/v4.5.1)
- [v4.5.0 更新日志](/changelog/v4.5.0)
- [v4.4.3 更新日志](/changelog/v4.4.3)
- [v4.4.2 更新日志](/changelog/v4.4.2)
- [v4.4.1 更新日志](/changelog/v4.4.1)
- [v4.4.0 更新日志](/changelog/v4.4.0)
- [v4.3.0 更新日志](/changelog/v4.3.0)
- [v4.2.0 更新日志](/changelog/v4.2.0)
- [v4.1.0 更新日志](/changelog/v4.1.0)
- [v4.0.0 更新日志](/changelog/v4.0.0)
- [v3.9.0 更新日志](/changelog/v3.9.0)
- [v3.8.4 更新日志](/changelog/v3.8.4)
- [v3.8.3 更新日志](/changelog/v3.8.3)
- [v3.8.2 更新日志](/changelog/v3.8.2)
- [v3.8.0 更新日志](/changelog/v3.8.0)
- [v3.7.0 更新日志](/changelog/v3.7.0)
