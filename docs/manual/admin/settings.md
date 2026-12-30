---
title: 系统设置与缓存字典
description: MangaAlpha 缓存与系统设置全量参数字典，包含新库运行时默认参数、表单兜底对齐、显式 0 值语义、缓存目录分布以及配额清理规则。
---

# 系统设置与缓存字典

<PageMetaBar role="主管理员" entry="/admin" since="v2.0.0" />

「管理后台 → 缓存与设置」集中控制**省流模式全服策略**（置顶独立卡片，支持从 `/account` 一键直达）、软件版本更新检测与一键自升级、分类磁盘/数据库缓存清理，以及上游存储限流与 Kobo 配额参数。所有系统参数配置接口均受 `requireAdmin` 保护，仅主管理员可读写（普通用户访问返回 `403`）。

<ThemedShot id="admin-settings" caption="「缓存与设置」标签页顶部提供「省流模式全服策略」快捷卡片，下方依次展示版本更新与自升级状态、分类缓存统计及系统全局参数。" />

## 运行时默认参数全量字典

下表列出新建数据库或新部署实例的完整运行时默认参数与表单兜底对齐值：

| 参数键名 | 运行时默认值 | 单位 / 枚举值 | 所属模块与说明 |
| --- | --- | --- | --- |
| `api_rate_per_second` | `1` | `req/s`（整数） | 115 开放平台 API 请求频率上限 |
| `api_rate_burst` | `1` | 整数（`1..20`） | 115 开放平台 API 令牌桶突发并发请求上限（默认 `1` 最稳妥；风控稳定时调至 `2~3` 可加快翻页首图响应，修改后即时热生效） |
| `downurl_ttl_seconds` | `1200` | 秒（`20` 分钟） | 115 短期下载链接（`downurl`）服务端缓存有效时长 |
| `range_block_size` | `1048576` | 字节（`1 MiB`） | 115 / WebDAV HTTP Range 分块拉取与缓存的单片块大小 |
| `range_cache_max_bytes` | `10737418240` | 字节（`10240 MiB` / `10 GiB`） | Range 分块磁盘缓存最大占用上限 |
| `page_cache_max_bytes` | `5368709120` | 字节（`5120 MiB` / `5 GiB`） | 归档解压页图与 PDF 渲染页共享缓存最大占用上限 |
| `max_page_size` | `104857600` | 字节（`100 MiB`） | 允许解码/传输的单页图像体积上限 |
| `low_bandwidth_policy` | `"off"` | `off` \| `default_on` \| `force_on` | 全服省流策略：`off` 关闭 / `default_on` 默认开启允许个人关闭 / `force_on` 全服强制开启 |
| `default_cover_policy` | `"metadata_first"` | `metadata_first` \| `local_first` | 全局默认封面优先级：`metadata_first` 优先展示外源刮削封面 / `local_first` 优先展示已缓存的本地归档第 1 页封面（未提取时自动用外源封面兜底，零隐式拆包；切换即时推进 `shelf_revision.catalog` 破除跨端强缓存） |
| `cover_size_preset` | `"hd"` | `compact` \| `hd` \| `uhd` | 全站书架「封面缩略图清晰度」三档预设（`v4.12.0` 新增）：`compact` 紧凑省流（`420px / Q78`）、`hd` 高清（`600px / Q82`，默认）、`uhd` 超清（`800px / Q85`）；切档原子推进 `cover_preset_epoch` 与 `shelf_revision.catalog` 并异步清理旧代派生目录，绝不删除母本层 |
| `cover_preset_epoch` | `0` | 非负整数（自动递增） | 封面派生缩略图代际编号（`v4.12.0` 新增）：每次切换 `cover_size_preset` 自动 `+1`，对应派生子目录 `<DataDir>/thumbnails/derived/e<epoch>/`；升级初始值 `0` 时平滑兜底历史 `420px` Bangumi 缓存避免外网拉图风暴 |
| `eink_server_offload_enabled` | `true` | 布尔值（`true` \| `false`） | 是否允许电纸书客户端（官方 KOReader 插件与 Android 墨水屏专版）启用服务端 `eink_offload_v1` 实时单页仿 KCC 与抗摩尔纹算力卸载；关闭后客户端自动回落本地渲染，旧请求亦优雅返回原图不报错 |
| `kobo_convert_qps` | `1` | `QPS` | Kobo 后台 KePub 预转换队列速率上限（设备实时下载可即时提权抢占） |
| `kobo_cache_max_gib` | `10` | `GiB` | `<DataDir>/kobo-cache/` Kobo KePub 转换成品 LRU 缓存上限 |
| `kobo_upload_max_book_mib` | `200` | `MiB` | `/kobo-send` 上传单本 `.epub` / `.kepub.epub` 体积上限（含 `1 MiB` multipart 开销提示反代放宽） |
| `kobo_upload_user_quota_gib` | `5` | `GiB` | `/kobo-send` 单个用户上传文件累计占用配额上限 |
| `kobo_offline_compat_enabled` | `true` | 布尔值（`true` \| `false`） | 是否启用 Kobo 离线兼容模式（`v4.1.0` 起默认开启，提供本机自给自足桩或改写至外部兼容主机，老库首次升级自动切为开启并支持随时手动关闭） |
| `kobo_compat_host` | `""` | 字符串（URL 或空） | 开启 Kobo 离线兼容时的可选外部兼容主机（如 `https://kb.malpha.cc`）；留空则由本机 `/kobo/{token}` 自给自足桩承接辅助端点 |
| `kobo_base_url` | `""` | 字符串（URL 或空） | 显式指定 Kobo 同步响应中生成的外部基础 URL；留空时自动按请求 `Host` 与可信代理头推导（局域网直连被 Kobo 吞掉非标端口时自动补回） |
| `kobo_auto_preconvert_enabled` | `true` | 布尔值（`true` \| `false`） | 是否启用 Kobo 关联收藏夹/阅读列表未读前 `10` 卷后台滑窗自动预转换（`v4.4.0` 起默认开启，仅在加书或设备完读时触发、严守缓存 `50%` 预算与零隐式拆包，可随时关闭） |

### 表单兜底对齐与显式 `0` 值语义（v3.7.0）

- **前 6 项参数表单对齐**：自 `v3.7.0` 起，后台系统设置表单中的 `api_rate_per_second`（`1`）、`downurl_ttl_seconds`（`1200`）、`range_block_size`（`1 MiB`）、`range_cache_max_bytes`（`10240 MiB`）、`page_cache_max_bytes`（`5120 MiB`）与 `max_page_size`（`100 MiB`）兜底显示值已与新库真实运行默认值完全一致。
- **保留显式 `0` 值**：仅当字段为空或未配置时才套用上述默认值；若管理员**显式填入并保存 `0`**，系统会如实保留 `0` 配置而不会在展示或保存时覆盖为兜底正值。

## 全服省流策略（`low_bandwidth_policy`）

| 策略值 | 用户端控制权 | 命中省流时的服务端处理 |
| --- | --- | --- |
| `off`（默认） | 用户可在 `/account` 或阅读器自行开启个人省流 | 未开启用户按原图传输 |
| `default_on` | 新账号与未覆盖账号默认省流，用户仍可手动关闭 | 命中时经 CPU 与容器内存双感知受限并发工作池（`1~4` 槽、最大解码 `40,000,000` 像素；单核或 `<= 1024 MiB` 容器硬限 `1` 并发）重采样至最大宽度 `1280px`、JPEG 质量 `75%`（缓存 `5 分钟`，仅在体积更小时返回，附带 `X-FK115-Low-Bandwidth: 1`） |
| `force_on` | 全服强制开启，前端与 Android 原生阅读器锁定省流开关 | 强制启用重采样传输；无损保存/分享/查看仍可通过 `/api/v1/books/{bookID}/pages/{pageNumber}/raw` 端点获取原图 |

在非本机内嵌服务模式下，当未开启省流且单页加载耗时超过 `3.5s` 且原始大小不小于 `1.5 MiB` 时，网页阅读器与官方 Android 原生阅读器均会弹出为本卷临时开启省流的提示。

## 双层封面母本仓、三档清晰度与分层缓存清理（`v4.12.0` 新增）

自 `v4.12.0` 起，全站封面彻底拆分为 **原图母本层** 与 **分代派生缩略图层**，消除二次压糊与切档重扫：

- **高清母本仓与零转码入库**：本地归档提取（系列首卷与单卷）保存最高 **`1600px / Q92`** 高清母本至 `<DataDir>/thumbnails/originals/{series,books}/`（原图不超限且格式安全时原样留盘）；Bangumi、离线 `.sqlite` 导入、外部源 HTTP、手动上传自定义封面（`<DataDir>/book-covers/`）与远端套娃挂载封面均 **100% 原始字节零转码** 留盘。存量旧版平铺封面（`thumbnails/series/`、`book-thumbnails/`）无母本时平滑兜底可读，升级全程 **0 字节隐式拆包**。
- **三档清晰度与代际目录无损切档**：在「运行参数与缓存策略」中可在 **紧凑省流（`420px / Q78`）**、**高清（`600px / Q82`，默认）**、**超清（`800px / Q85`）** 之间随时切换。派生图落盘在 `<DataDir>/thumbnails/derived/e<epoch>/`，仅对 `<= 目标长边 && <= 256 KiB` 的标准 `image/jpeg` 启用零重编直通（永不放大，`png` / `webp` 统一派生高质量 JPEG 保证 OPDS / Kobo / 第三方客户端兼容）；切换档位事务内原子推进 `cover_preset_epoch` 与 `shelf_revision.catalog`（全端强缓存秒刷），后台异步回收旧代目录，**绝不删除任何母本层**。
- **Bangumi 升级保旧与切档拉新状态机**：
  - 刚升级至默认 `hd`（`600px`）且 `cover_preset_epoch == 0` 时，盘上已有老版 `420px` Bangumi 缓存直接平滑兜底返回，**零外网拉图风暴**；
  - 新条目或 `epoch > 0` 主动切过档位时，`compact` / `hd` 拉取官方 `common` 原字节，`uhd`（`800px`）跳过旧 `420`/`common` 按需拉取官方 `large` 原字节（缺失自动回退 `common`）并同步清理旧 `common` 母本及配套 `.public` 旁路文件（严格维持 NSFW 公开隔离）；从 `800px` 降档回 `600`/`420` 时直接复用盘上高清 `large` 母本本地重压，**零重复联网**。
- **分层缓存统计与清理（硬隔离保护单页收藏与自定义封面）**：
  - 后台缓存统计与清理卡片明确拆分 **派生缩略图缓存**（O(1) 原子计数 + 单次异步校准，零同步扫盘，仅清派生不伤母本）、**本地归档封面母本**（清理母本与派生，需二次确认）、**Bangumi 封面缓存**（需二次确认）与清理全部缓存（需二次确认）；
  - **100% 硬隔离保护**：所有缓存清理入口（含单类清理与全部清理）严禁触碰单页收藏目录 **`<DataDir>/page-favorites/`**（缩略图继续独立保持 `640px / Q85`，不受书架切档影响）与手动自定义封面目录 **`<DataDir>/book-covers/`**。

## 缓存目录分布、淘汰与配额说明

| 缓存/存储类型 | 所在目录（相对 `<DataDir>`） | 容量约束与淘汰策略 | 特殊行为与搬家兼容性 |
| --- | --- | --- | --- |
| Range 分块缓存 | `<DataDir>/cache/`（`cache_entries` 跟踪） | `range_cache_max_bytes`（默认 `10 GiB`）LRU | 落盘具备 `1.5s` 写盘宽限（`rangeWriteGrace`），写盘超时时不阻塞正在读流的请求；本地/SMB 书库直接跳过 Range 缓存 |
| 页图与 PDF 渲染缓存 | `<DataDir>/cache/` 与 `<DataDir>/cache/pdf-pages/` | 共享 `page_cache_max_bytes`（默认 `5 GiB`）统计与 LRU | PDFium 复杂页渲染长边上限 `2200px`；支持按单书清理与全局一键清理；`v3.7.0` 起全部基于当前 `DataDir` 相对解析，搬家后可继续准确淘汰 |
| 本地归档封面母本 | `<DataDir>/thumbnails/originals/{series,books}/` | 最高 `1600px / Q92`（原图不超限原样留盘），受 `series_thumbnails.size` O(1) 汇总 | 由后台「本地归档封面母本」独立管理并需二次确认；存量旧版平铺目录无母本时平滑兜底，零隐式拆包 |
| 分代派生缩略图缓存 | `<DataDir>/thumbnails/derived/e<epoch>/` | 按 `cover_size_preset`（`420 / 600 / 800px`）按需派生；O(1) 原子计数统计 | 切档自动推进 `epoch` 并异步清旧代目录；后台「派生缩略图缓存」支持一键仅清派生而不伤母本 |
| 外部封面缓存 | `<DataDir>/thumbnails/extmeta/` | 内部校验与 URL 版本化缓存 | 单张外部封面下载上限 `10 MiB`，原始字节零转码留盘；经 `/thumbnail` 输出时按当前 `cover_size_preset` 派生高质量 JPEG 缩略图 |
| 单页收藏与自定义封面（受保护） | `<DataDir>/page-favorites/` 与 `<DataDir>/book-covers/` | 永久持久化，受全部清理入口硬隔离保护 | 单页收藏独立保留原图与 `640px / Q85` 缩略图；手动自定义封面原字节留盘，任何缓存清理均不触碰 |
| Kobo KePub 缓存 | `<DataDir>/kobo-cache/` | `kobo_cache_max_gib`（默认 `10 GiB`）LRU 淘汰 | 缓存漫画与 PDF 转换后的 KePub 成品，可由管理界面清理或预转换 |
| `/kobo-send` 上传存储 | `<DataDir>/kobo-uploads/`（`kobo_uploads` 跟踪） | 单本 `200 MiB`，单用户配额 `5 GiB` | `v3.7.0` 新记录存 POSIX 相对路径并兼容历史绝对路径，支持跨盘搬家；用户删除已上传文件即刻释放配额 |
| 离线元数据上传暂存 | `<DataDir>/extmeta/tmp/` | Web 上传单文件上限 `10 GiB` | 请求结束自动清理，服务启动时自动清理异常中断残留文件 |
| 合并书架内存缓存 | 进程内存（`groupedShelfCache`） | 上限 `32 MiB` / 最多 `32` 条目 LRU | 仅缓存代表 `seriesID` 切片（受 `shelf_revision.catalog` 检验失效），单条超限则跳过不入缓存 |

## 相关页面

- [省流模式说明](/manual/account/low-bandwidth)
- [Kobo 无线书库同步与 /kobo-send](/clients/kobo)
- [后台任务与队列](/manual/admin/jobs)
- [命令行、环境变量与目录结构](/reference/cli-and-env)
- [系统架构与性能优化](/reference/architecture)
