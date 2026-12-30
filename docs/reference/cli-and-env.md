---
title: 命令行参数、环境变量与目录结构
description: MangaAlpha 命令行参数、FK115_* 环境变量完整对照表、DataDir 数据目录树以及 Windows 默认便携数据目录决策树与跨平台路径说明。
---

# 命令行参数、环境变量与目录结构

<PageMetaBar role="运维与开发者" entry="CLI / 环境变量" since="v2.0.0" />

自 `v2.3.0` 起，GitHub Release 桌面与服务端二进制统一命名为 `mangaalpha`（Windows 为 `mangaalpha.exe`）；Docker 官方镜像现推荐统一使用 `xjogger/mangaalpha`（旧镜像名 `blacktal/fake-komga-115` 保持同源同步推送），容器入口、`FK115_*` 环境变量与默认数据目录结构均保持向后兼容不变。

## 命令行参数与环境变量对照表

服务监听地址与端口通过 `--host` 和 `--port`（或 `FK115_HOST`、`FK115_PORT`）分别指定。完整命令行参数与环境变量如下：

| 命令行参数 | 环境变量 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `--host` | `FK115_HOST` | `0.0.0.0` | HTTP 监听地址（公网部署配合反代建议设为 `127.0.0.1`） |
| `--port` | `FK115_PORT` | `25600` | HTTP 监听端口 |
| `--data-dir` | `FK115_DATA_DIR` | Windows：优先 `<exeDir>\data`（见下方决策树）<br>Linux / macOS：`./data`（服务部署建议传绝对路径）<br>Docker：`/data` | 主数据库、离线索引、封面、Kobo 缓存与日志根目录 |
| `--open-browser` | `FK115_OPEN_BROWSER` | Windows：`true`<br>其他平台：`false` | 启动后是否自动打开默认浏览器 |
| `--no-tray` | `FK115_NO_TRAY` | `false` | 仅 Windows 生效：禁用系统托盘图标，以无界面命令行 / Windows 服务模式运行 |
| `--trusted-proxies` | `FK115_TRUSTED_PROXIES` | 默认信任本机回环与常见私网段 | 逗号分隔的可信反向代理 IP / CIDR 或预设词（支持 `default` 本机回环与私网段、`cloudflare` 官方 IPv4/IPv6 回源网段，如 `default,cloudflare`；可信代理下同时兼容 `X-Forwarded-Proto` 与 `CF-Visitor`，传 `none` 可彻底禁用代理头采信） |
| `--version` | — | — | 打印当前服务端版本号并退出 |

### 补充环境变量

| 环境变量 | 适用场景与默认值 | 说明 |
| --- | --- | --- |
| `FK115_ADMIN_USERNAME` | 仅首次未初始化时生效 | 无人值守部署时预设主管理员用户名（需与 `FK115_ADMIN_PASSWORD` 配合），初始化完成后自动锁定 `/setup` 并忽略该变量 |
| `FK115_ADMIN_PASSWORD` | 仅首次未初始化时生效 | 无人值守部署时预设主管理员密码（初始化完成后可从运行配置中移除） |
| `FK115_IN_DOCKER` | 容器环境标识 | 配合 `/.dockerenv` 标识当前运行在 Docker 容器中，使管理后台自动退避禁用单文件原地自升级入口 |
| `FK115_SSRF_STRICT_FAKE_IP` | 默认 `false`（`v4.6.0` 新增） | 设为 `true` / `1` 时在全链路 SSRF 防护中一并阻断路由器透明代理 Fake-IP 网段（`198.18.0.0/15`、`fc00::/18`）；默认放行上述透明代理段以兼容常见家庭代理环境 |
| `TZ` | 例如 `Asia/Shanghai` | 指定服务端与容器时区，用于定时流水线、Bangumi 离线库定时更新与阅读历史自然日分组 |

### `watch-agent` 轻量文件监控子命令（`v4.5.1` 新增，`v4.6.0` 增强）

同一服务端二进制与官方 Docker 镜像亦内置面向跨机 SMB 存算分离场景的轻量文件监控模式：通过子命令 `mangaalpha watch-agent` 或环境变量 `FK115_MODE=watch-agent` 在程序入口第一行早分流（跳过主站数据库与 AI 模型加载，Linux 实测常驻约 `16 ~ 20 MiB`），支持通过命令行参数或环境变量配置并配合 `--healthcheck` 执行健康检查。完整 Docker Compose 与跨平台部署说明请参阅 [实时文件监控与 CloudDrive2 指南](/guide/realtime-watch)。

| 环境变量 | 对应参数与默认值 | 说明 |
| --- | --- | --- |
| `FK115_MODE` | 对应子命令 `watch-agent`（默认空） | 设为 `watch-agent` 时在程序入口第一行早分流启动轻量文件监控代理（跳过主站数据库与 AI 模型） |
| `FK115_WATCH_SERVER` | 对应 `--server`（必填） | MangaAlpha 主站根地址（`http://` 或 `https://`） |
| `FK115_WATCH_API_KEY` | 对应 `--api-key`（必填） | 主管理员 API Key（经 `Authorization: Bearer` 鉴权） |
| `FK115_WATCH_TARGETS` | 对应 `--watch <id>:<dir>` | 英文逗号分隔的监听目标列表（格式 `<libraryID>:<rootPath>`）；未显式传 `--watch` 时生效 |
| `FK115_WATCH_LIBRARY_ID` | 单库回退配置（需配合 `FK115_WATCH_ROOT`） | 未配置 `--watch` 与 `FK115_WATCH_TARGETS`（例如目录路径含逗号）时，指定单个目标物理书库 ID |
| `FK115_WATCH_ROOT` | 单库回退配置（需配合 `FK115_WATCH_LIBRARY_ID`） | 未配置 `--watch` 与 `FK115_WATCH_TARGETS`（例如目录路径含逗号）时，指定该物理书库的本地监听根目录 |
| `FK115_WATCH_LOG_FILE` | 对应 `--log-file`（默认空） | 可选运行日志输出文件路径（未设时输出至标准输出；Windows 无控制台报错时回退落盘至 `%LOCALAPPDATA%\fake-komga-115\watch-agent-error.log`） |
| `FK115_WATCH_HEARTBEAT_FILE` | 对应 `--heartbeat-file`（默认 `/tmp/fk115-watch-agent.alive`，Windows 为系统临时目录） | 可选健康检查心跳文件路径（供 `--healthcheck` 与 Docker `HEALTHCHECK` 校验鲜活度；异常降级时停止刷新） |

### 可信反向代理默认范围

当未显式覆盖 `--trusted-proxies` / `FK115_TRUSTED_PROXIES` 时，服务端默认信任以下地址段用于解析 `X-Forwarded-Proto` 与 `X-Forwarded-For`：

- 本机回环：`127.0.0.0/8`、`::1/128`
- 常见 Docker 与局域网私网段：`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`、`fc00::/7`

公网部署时若反代位于本机，建议收紧为 `FK115_TRUSTED_PROXIES=127.0.0.1/32,::1/128`；若接入 Cloudflare CDN（橙色云朵）或与内网反代串联，可设为 `FK115_TRUSTED_PROXIES=default,cloudflare`（仅允许 Cloudflare 直接回源时也可单填 `cloudflare`）；若无需任何反向代理，可设为 `none`。

## Windows 默认便携 `<exeDir>\data` 决策树（v3.7.0+）

在 Windows 平台上，当用户未显式指定 `--data-dir` 或 `FK115_DATA_DIR` 时，程序按以下顺序决定数据目录：

| 判定顺序 | 检测条件 | 采用路径与行为 |
| --- | --- | --- |
| **1. 便携主库已存在** | `<exeDir>\data\fake-komga-115.db` 已存在 | 目录可正常读写时直接使用 `<exeDir>\data`；若权限异常则明确报错退出（绝不静默切换空库） |
| **2. 存量旧版 C 盘主库** | `%LOCALAPPDATA%\fake-komga-115\data\fake-komga-115.db` 已存在 | 老用户升级或自更新时无损继续沿用该 C 盘旧目录 |
| **3. 全新安装自动探测** | 程序所在目录 `<exeDir>` 可写（且非临时构建路径） | 可写时创建并使用 `<exeDir>\data`（默认便携模式，免占 C 盘）；不可写（如 `C:\Program Files\`）时自动回退 `%LOCALAPPDATA%\fake-komga-115\data` |

- **自更新与重启锁定**：Windows 托盘版与 Linux / macOS 执行管理后台一键自升级重启时，程序会自动锁定并透传当前进程已解析的 `--data-dir` 路径，确保重启后不会切换目录。
- **Windows 迁出 C 盘方法**：老用户如需从 `%LOCALAPPDATA%\fake-komga-115\data` 迁出至 `<exeDir>\data`，先右键系统托盘退出全部运行实例，将旧数据目录（连同可能存在的 `-wal` / `-shm` 文件）整体复制到 `mangaalpha.exe` 同目录并命名为 `data`，重启后在 `/admin` 概览确认新的数据目录路径与数据无误即可。

## 数据目录结构（`<DataDir>`）

`<DataDir>` 包含全部运行期数据库、索引、缓存与配置状态，支持停止服务后整目录跨盘或跨容器无损搬家：

| 路径 | 用途说明 |
| --- | --- |
| `<DataDir>/fake-komga-115.db` | SQLite 主库（含运行期 `-wal` / `-shm` 边车文件） |
| `<DataDir>/mangaalpha.log` | Windows 桌面托盘版运行日志 |
| `<DataDir>/cache/` | 远程存储 `Range` 分块磁盘缓存与解压页图缓存根目录 |
| `<DataDir>/cache/pdf-pages/` | PDFium WebAssembly 渲染页磁盘缓存（与归档页共享容量淘汰） |
| `<DataDir>/thumbnails/originals/{series,books}/` | 本地归档提取的高清封面原图母本仓（最高 `1600px / Q92`，`v4.12.0` 新增） |
| `<DataDir>/thumbnails/derived/e<epoch>/` | 按 `cover_size_preset`（`420 / 600 / 800px`）生成的分代派生缩略图缓存目录（`v4.12.0` 新增） |
| `<DataDir>/thumbnails/extmeta/` | 外部元数据原字节封面母本与 SQLite BLOB 懒加载封面缓存 |
| `<DataDir>/book-covers/` | 手动上传自定义封面原字节持久化目录（受全部缓存清理入口硬隔离保护） |
| `<DataDir>/page-favorites/` | 单页收藏原图副本与独立 `640px / Q85` 缩略图持久化目录（受全部缓存清理与封面切档硬隔离保护） |
| `<DataDir>/extmeta/tmp/` | Web 离线元数据包流式上传暂存目录（发布后即清，启动自动兜底清扫残余） |
| `<DataDir>/kobo-cache/` | Kobo KePub 转换成品 LRU 缓存目录（默认上限 `10 GiB`） |
| `<DataDir>/kobo-uploads/` | `/kobo-send` 上传电子书存储目录（新记录保存 POSIX 相对路径） |
| `<DataDir>/diagnostics/` | 全平台脱敏诊断事件本地轮转存储目录 |
| `<DataDir>/*.db` / Sidecar | Bangumi 离线索引库、已导入扩展元数据 SQLite 及只读 FTS5 + SHA-1 Sidecar 索引 |

### 跨平台搬家与路径兼容加固（v3.7.0）

- **全仓相对解析**：`cache_entries`（按书清理与 LRU 淘汰）、`kobo_uploads`（读写、配额统计与删除；新记录保存 POSIX 相对路径并兼容历史绝对路径）以及管理端扩展元数据 Sidecar 封面预览均改为基于当前 `DataDir` 相对解析。
- **SQLite `file:` URI 转义**：所有数据库打开路径统一对 `#`、`%`、`?` 特殊字符执行转义，避免数据目录或外部库路径包含特殊字符时无法开库。
- **Linux ↔ Docker 互迁**：停止原实例并完整复制 `<DataDir>`（Docker 容器固定挂载至 `/data`，并确保 UID `10001` 对数据目录具备读写权限）；若库内存在 `local` 本地/SMB 书库，保持容器内挂载路径与原书库 `root_path` 一致即可保留原书库 ID 与阅读进度。

::: warning 敏感数据勿入版本库
`<DataDir>` 内的主库及配置包含 115 Token、WebDAV 密码、Bangumi 凭据、加密压缩包密码本及会话哈希等敏感数据，严禁提交至任何 Git 仓库或公开分享；备份请妥善保存。
:::

## 相关页面

- [管理后台概览](/manual/admin/overview)
- [系统设置与缓存字典](/manual/admin/settings)
- [系统架构与并发控制](/reference/architecture)
- [安全模型与脱敏边界](/reference/security)
- [v3.7.0 更新日志](/changelog/v3.7.0)
