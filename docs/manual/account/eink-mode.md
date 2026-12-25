---
title: "设备登记与原生电纸书"
description: "在 MangaAlpha 个人中心（/account）统一管理账号设备与客户端连接，了解服务端网页 /eink 壳退役说明，以及开放式 Android 墨水屏原生书架、封闭式 KOReader 插件与服务端算力卸载。"
---

# 设备登记与原生电纸书

<PageMetaBar role="所有已登录用户" entry="/account · 原生客户端" since="v3.7.0" />

面向电子墨水屏阅读器与多终端场景，MangaAlpha 在个人中心（`/account`）提供统一的设备与连接管理，并已全面转向**纯黑白、零闪烁的原生电纸书客户端体验**，同时由服务端提供实时抗摩尔纹与 16 阶抖动算力卸载能力。

::: info 服务端网页 `/eink` 壳已退役
早期的浏览器 `/eink` 零滚动 ES5 网页书架壳已正式退役。现在通过浏览器访问 `/eink`，服务端仅展示纯黑白静态引导页，用于指引前往官方原生客户端或一键返回标准书架 `/`，不再提供网页端电纸书书架浏览功能。
:::

---

## 一、按账号设备登记与统一连接管理（`#devices`）

1. 使用浏览器或官方客户端登录你的 MangaAlpha 账号。
2. 进入 `/account` 页面的「**我的设备与连接**」卡片：该卡片统一汇总当前账号的网页 / App 登录设备（`user_devices`）、活跃会话、API Key / OPDS 第三方客户端（直观标注 `🔑 Key：<名称> (<前缀>…)` 或 `🔐 账号密码 · OPDS`，支持内联改名、移除记录或一键吊销对应 Key）以及 Kobo 无线同步设备。
3. 当某台设备闲置或更换客户端时，可直接在列表中清理旧会话或吊销对应凭证，无需逐处翻找设置项。

<ThemedShot id="web-account-devices" caption="在账号设置（/account）的「我的设备与连接」统一卡片中管理网页与 App 登录设备、API Key / OPDS 客户端与 Kobo 同步设备。" />

---

## 二、开放式 Android 墨水屏：双 APK 共用原生电纸书书架与阅读器

对于文石（BOOX）、掌阅（iReader）、汉王、大我（Bigme）等开放式 Android 墨水屏设备，无需依赖老旧系统浏览器，官方提供两个可同机共存的正式签名安装包：

- **标准版 APK（`mangaalpha-arm64.apk`）**：面向 Android 8.0+ ARM64 设备。在「手机端设置」开启**电纸书模式**后，直接进入与墨水屏专版一致的**纯黑白零闪烁原生电纸书书架与阅读器**，**且保持本机内置服务端持续在线不断连**，随时可一键切回彩色标准模式。
- **独立墨水屏专版 APK（`mangaalpha-eink.apk`）**：约 20 MB、物理零 WebView 与零 AI 模型负担，向下兼容 **Android 6.0+（`minSdk 23`）** 及 `arm64-v8a` / `armeabi-v7a` 双架构，开箱即用纯黑白无动画原生书架与阅读器。

两个版本共用同一套原生电纸书体验与专项优化：

- **纯黑白零闪烁界面与独立黑夜模式**：全套书架、作品详情、分页设置叠层与阅读器均采用纯黑白直角无动画绘制，支持纯黑白日夜切换（与漫画画面反色开关完全独立解耦）。
- **独立配置命名空间（`android.reader.eink.*`）**：电纸书阅读配置保存在账号级 `android.reader.eink.global` 与 `android.reader.eink.series.<seriesID>` 命名空间，与彩色手机/平板模式的 `android.reader.*` 完全隔离互不污染。
- **硬件 EPD 全刷与实体键翻页**：支持硬件反射 EPD 全刷（覆盖 Onyx、Rockchip、NTX 与掌阅 SmartOS 水波纹，硬件不可用时自动回退 `250ms` 白黑双闪）、实体 `PageUp` / `PageDown` / 方向键 / 音量键翻页，以及条漫 `85%` 视口高度零惯性步进。
- **冷封面零隐式拆包**：列表与详情页严守零隐式拆包原则，未预热封面保持干净占位且在翻页时自动取消过期请求。

更多安装与设置细节请查阅 [官方 Android 客户端](/clients/android)。

---

## 三、封闭式墨水屏：官方 KOReader 插件

对于 Kindle、Kobo、PocketBook 等可安装 KOReader 的封闭式墨水屏设备，推荐使用官方独立插件 **`mangaalpha.koplugin`**：

- 提供纯黑白直角零动画 6-Tab 状态栏在线书架（彩墨屏自动彩色渲染封面）、作品详情与多书库版本切换；
- 支持 `mangaalpha.txt` 免打字配对即焚、NickelMenu / KUAL 一键直达、休眠漫画封面锁屏、纯 Lua HTTP / SOCKS5 代理与自动回退；
- 内置低内存流式漫画阅读器（含双页对开、自动裁白边、全屏局部放大、256B 净底色阶与分段刷新）及在线 EPUB 移交。

<ThemedShot id="koreader-bookshelf" caption="封闭式墨水屏安装官方 KOReader 插件（mangaalpha.koplugin）即可获得纯黑白直角、零动画的 6-Tab 状态栏原生在线书架。" />

详细安装与使用步骤请查阅 [官方 KOReader 插件](/clients/koreader)；若希望使用 Kobo 原生系统书架同步，请查阅 [Kobo 同步与发送到 Kobo](/manual/account/kobo-sync)。

---

## 四、服务端电纸书算力卸载（`/api/v1/eink/*` 与 `eink=1`）

为了减轻低功耗墨水屏设备的 CPU 与内存解码压力，MangaAlpha 服务端内置纯 Go（`CGO_ENABLED=0`）低内存流式图像处理引擎 `internal/einkimg`，通过 `/api/v1/eink/*` 算力卸载接口以及 `/api/v1`、`/opds/v1.2` 单页端点的 `eink=1` 参数为原生客户端提供实时画质增强：

- **抗摩尔纹与 16 阶墨水屏抖动**：按需在服务端完成仿 KCC 切边、盒式预降采样、高斯去网纹、BT.709 USM 锐化与 16 阶 Floyd-Steinberg 无损 8-bit 灰度抖动；
- **三档一键预设**：支持 `balanced`（均衡清晰）、`crisp_bw`（网点极致锐利 + 16 阶抖动）与 `fast`（极速省电），并由 `MAEINK01` 二进制信封缓存实现二次命中零解码直返；
- **安全边界与无损兜底**：管理员可在后台通过 `eink_server_offload_enabled`（默认开启）统一开关；单页遇超限或排队超时优雅回退原图，而 `/api/v1/books/{bookID}/pages/{pageNumber}/raw` 永久保留无损原图直出。

更多设备选型与双入口 OPDS 规范请参见 [墨水屏生态与双入口 OPDS 指南](/clients/eink-and-opds)。
