---
title: "常见问题排查（FAQ）"
description: "集中解答 MangaAlpha 部署与日常使用中的高频问题：离线包空间占用与自动清理、扫库后无封面与零隐式拆包机制、Windows C 盘数据迁移、Cloudflare 100MB 上传限制、Docker 新旧镜像平滑切换以及 115 / WebDAV 限流与 Range 报错处理。"
---

# 常见问题排查（FAQ）

<PageMetaBar role="所有用户 / 管理员" entry="排障速查" since="v3.7.0" />

本页汇总了社区在部署、刮削、反向代理与网盘接入过程中最常遇到的典型疑问与标准处理方案。

---

## 1. 离线元数据包 / Bangumi 快照下载或上传后，会保留原压缩包占双倍空间吗？

**不会。** MangaAlpha 对所有托管导入通道均实现了流式解压或导入后即刻清理，磁盘上只保留最终生效的索引数据库（及轻量 Sidecar 检索索引），不会残留原始压缩包：

- **后台同步 Bangumi 离线快照（`.zip`）**：下载完成并构建本地 SQLite 索引库后，原始 `.zip` 临时包会立即自动删除。
- **元数据市场远程同步包**：`.zst` 与 `.gz` 数据源全程通过纯 Go HTTP 流式边下载边解压，原始压缩包根本不落盘；`.zip` 数据源在解压校验并原子切换生效后，临时压缩包也会立即自动删除。
- **网页端上传离线包**：上传过程暂存于 `<DataDir>/extmeta/tmp`（不占用系统 `/tmp` 或 Windows C 盘 `%TEMP%`），完成格式校验与原子发布后立即自动删除暂存文件；即使上传途中遭遇断电或容器重启，服务下次启动时也会自动兜底清扫 `<DataDir>/extmeta/tmp` 目录下的残余临时文件。
- **唯独「本机只读挂载（`localPath`）」例外**：该模式原位只读引用宿主机或容器内已有的外部 SQLite 文件，MangaAlpha **绝不删除或修改用户的原文件**。

更多细节请参阅 [多源元数据刮削链](/guide/metadata-scraping) 与 [元数据刮削中心](/manual/admin/metadata)。

---

## 2. 为什么刚扫完库很多漫画还没有封面，或者浏览书架时不会自动拆开压缩包取第 1 页？

这是 MangaAlpha **「零隐式拆包」核心架构铁律**的预期表现，而非故障。

- **设计初衷**：针对挂载了数万册漫画的 115 网盘、WebDAV（CloudDrive2 / OpenList）或大容量 NAS SMB 书库，如果在扫库、离线刮削或用户滑屏浏览书架时后台偷偷打开每一个 `.zip` / `.cbz` / `.rar` / `.pdf` 提取第 1 页当封面，会瞬间触发海量随机读取请求，导致网盘账号被风控限流、封禁接口或引发机械硬盘读写风暴。因此，刚扫完库且尚未读取或匹配封面时，书架默认只展示占位背景，仅当你真正点开某卷阅读时才顺带提取并缓存首卷封面。
- **如何在不手动逐本点开的情况下批量补齐封面？** 推荐以下两种按需组合方案：
  1. **优先走外部离线/在线元数据封面（零归档读取）**：在「管理后台 → 元数据刮削」运行 Bangumi 与扩展离线源刮削，并为扩展数据源开启外部封面导入（`import_covers_auto`）。命中的作品会直接拉取元数据封面或按需懒加载离线 SQLite 中的 `cover_blob`，全程无需触碰任何网盘归档字节。
  2. **兜底开启定时流水线「缺封面未匹配作品自动补首卷封面」**：对于冷门自整理或未命中外部封面的作品，可在「管理后台 → 书库管理」配置定时自动化流水线（或后台显式触发封面补全任务），勾选 **「缺封面未匹配作品自动补首卷封面」**。系统会在受控限速队列中仅为缺少封面且未绑定外部封面的作品提取首卷第 1 页，避免覆盖已绑定的精美单行本封面。

详见 [概述与零隐式拆包原则](/guide/overview) 与 [书库管理与定时流水线](/manual/admin/libraries)。

---

## 3. Windows 版如何把数据目录从 C 盘迁到其他盘？

自 `v3.7.0` 起，全新解压安装的 Windows 版在可写目录下默认已优先使用 `mangaalpha.exe` 同级的便携目录 `<exeDir>\data`。如果你是从早期版本一路升级的老用户，系统为了防止升级后“书库变空”，检测到 `%LOCALAPPDATA%\fake-komga-115\data\fake-komga-115.db` 存在时会继续沿用 C 盘旧目录。

将既有数据无损迁出 C 盘只需三步：

1. **彻底退出运行实例**：右键系统托盘中的 MangaAlpha 小鱼图标，点击「退出」，确认后台无残留 `mangaalpha.exe` 进程。
2. **整目录复制搬迁**：将 `mangaalpha.exe` 放到目标盘符文件夹（例如 `D:\MangaAlpha\mangaalpha.exe`），再把原 C 盘 `%LOCALAPPDATA%\fake-komga-115\data` 整个文件夹（务必连同可能存在的 `-wal`、`-shm` 文件及 `thumbnails`、`cache`、`extmeta` 等全部子目录）完整复制到该目录并命名为 `data`（即 `D:\MangaAlpha\data\fake-komga-115.db`）；也可在启动参数或环境变量中显式指定 `FK115_DATA_DIR=D:\MangaAlpha\data`。
3. **启动核验后再删旧盘**：双击启动 `mangaalpha.exe`，进入 `/admin` 管理后台「概览」核对当前生效的 **数据目录（`DataDir`）** 已指向新盘符，且书库、封面与阅读进度完全一致后，即可安全删除原 C 盘 `%LOCALAPPDATA%\fake-komga-115` 目录释放空间。

完整决策树参见 [命令行参数、环境变量与目录结构](/reference/cli-and-env) 与 [升级与数据目录迁移](/guide/upgrade-and-migration)。

---

## 4. 套了 Cloudflare CDN / Tunnel 后，上传超过 100MB 的离线库或 EPUB 会失败吗？

- **`v3.8+` 网页端已原生支持自动分片穿透**：Cloudflare 免费版橙色云朵代理与 Cloudflare Tunnel 对**单次 HTTP 请求体**设有固定的 `100 MB` 硬上限（超出直接由边缘节点返回 `413 Payload Too Large`）。自 **`v3.8+`** 起，MangaAlpha 网页端的「离线元数据上传」与「发送到 Kobo（`/kobo-send`）」在检测到待上传文件 **`> 20 MiB`** 时，会自动切换为 **`20 MiB` 分片流式上传**（支持单片网络抖动自动重试，服务端校验合并后原子落盘），无需升级 Cloudflare 付费套餐即可稳定上传数 GB 的离线 SQLite 元数据包或大容量漫画 EPUB。
- **若使用旧版或脚本单次直传**：`v3.7.0` 网页端或外部脚本直接调用单次 multipart 直传接口上传超过 `100 MB` 文件时，仍会受 Cloudflare 单请求 `100 MB` 限制拦截；此时可升级至 `v3.8+` 走网页端自动分片、改用管理后台「元数据市场远程同步」，或在服务器内网/宿主机拷贝后通过 `localPath` 只读挂载。
- **Cloudflare 部署必查两项配置**：
  1. **可信代理**：若源站直接接收来自 Cloudflare 边缘回源连接，请配置 `FK115_TRUSTED_PROXIES=default,cloudflare`（支持自动信任回环/私网段与 Cloudflare 官方 IPv4/IPv6 回源网段，并同时识别 `X-Forwarded-Proto` 与 `CF-Visitor`），确保登录限流读取真实访客 IP 且会话 Cookie 正确附带 `Secure` 标记。
  2. **严禁开启忽略源站头的 `Cache Everything`**：配置 Cloudflare Cache Rules 时必须遵守源站 `Cache-Control` 响应头，防止受权限与 NSFW 隔离保护的封面和漫画页被边缘节点公开缓存串图。

完整推荐清单请参阅 [公网反向代理与 HTTPS — Cloudflare 部署指南](/guide/reverse-proxy)。

---

## 5. 从旧 Docker 镜像 `blacktal/fake-komga-115` 切换到新镜像 `xjogger/mangaalpha` 会丢数据吗？

**完全不会丢数据，可零成本无缝切换。**

- **双仓库同源同步发布**：官方现推荐新部署统一使用品牌同名镜像 **`xjogger/mangaalpha`**；与此同时，历史镜像名 **`blacktal/fake-komga-115`** 会继续同步推送**字节级完全一致**的 `linux/amd64` 与 `linux/arm64` 多架构镜像，容器内部二进制入口、`FK115_*` 环境变量、UID `10001` 运行权限以及容器内默认数据路径 `/data` 没有任何变化。
- **老用户平滑切换要点**：修改 `docker run` 命令或 `docker-compose.yml` 将 `image:` 替换为 `xjogger/mangaalpha:v4.10.0` 时，**务必保持原有的宿主机目录或命名数据卷挂载不变**（例如原先挂载的是 `-v fake-komga-115-data:/data`，切镜像时继续保留 `fake-komga-115-data:/data` 挂载到 `/data`，切勿新建空白卷覆盖），并保持原有的本地漫画挂载路径一致。重建容器后即可 100% 保留账号、书库 ID、阅读进度、Bangumi 绑定与缓存。

详见 [安装与首次启动](/guide/installation) 与 [升级与数据目录迁移](/guide/upgrade-and-migration)。

---

## 6. 远程 115 / WebDAV 书库报 `501 RANGE_NOT_SUPPORTED` 或频繁限流如何处理？

### 出现 `501 RANGE_NOT_SUPPORTED`

MangaAlpha 在线流式阅读与建立归档页表索引依赖上游存储服务支持标准 **HTTP `Range`（`206 Partial Content`）** 字节范围请求；为保护服务器磁盘与带宽，当上游忽略 `Range` 直接返回整包 `200 OK` 时，系统会主动中止并返回 `501 RANGE_NOT_SUPPORTED`，绝不静默把数 GB 的整本压缩包拉到本地：

- **WebDAV 书库（CloudDrive2 / OpenList / 自建反代）**：
  1. 检查 OpenList / Alist 对应网盘驱动是否开启了「代理中转 / 本地代理」或正确透传 `Range` 请求头；
  2. 若 WebDAV 前方经过了自建 Nginx / CDN 反代，确认反代未剥离 `Range` 请求头、未开启强制整包缓存重写，且未拦截 `206` 响应。
- **115 网盘书库**：确认管理后台「存储源 → 115 开放平台令牌」状态有效；若个别历史异常文件直链不支持分段读取，可在「管理后台 → 概览」开启详细诊断后导出脱敏日志定位具体异常返回码。

### 频繁触发 `429` / `403` 风控限流

1. **调低请求速率上限**：
   - **115 网盘**：进入「管理后台 → 缓存与设置」，确认 `api_rate_per_second` 保持默认的 **`1`**（req/s），并将 `downurl_ttl_seconds` 保持在默认 `1200` 秒以充分复用短期下载链接；
   - **WebDAV**：进入「管理后台 → 存储源」，编辑对应 WebDAV 账号，将请求限速设置在 **`2 ~ 4` req/s**（双通道令牌桶会同时平滑目录扫描 `PROPFIND` 与翻页 `FetchRange` 并发）。
2. **保证 Range 分块缓存空间充足**：确认 `range_cache_max_bytes`（默认 `10 GiB`）与 `page_cache_max_bytes`（默认 `5 GiB`）未被设为过小值，避免翻页时重复向远端拉取相同归档块。
3. **排查外部工具并发扫盘**：避免在同一时段同时使用其他挂载工具（如外部刮削器、第三方同步盘或媒体库扫盘任务）对同一个 115 / 云盘账号发起高频全盘读取。

更多参数细节请参阅 [存储源与联合书库](/guide/storage-and-libraries) 与 [缓存与系统设置字典](/manual/admin/settings)。

---

## 7. 遇到 Bug、墨水屏适配或刮削问题该如何反馈？

自 `v4.2.0` 起，推荐优先通过 **[官方反馈中心](/feedback)** 上报问题：

1. 打开 [malpha.cc/feedback](/feedback) 使用 GitHub 最小权限登录（仅验证身份与账龄，绝不申请任何仓库权限），领取你的专属反馈码；
2. 登录你的 MangaAlpha 管理后台，进入「缓存与设置 → 官方反馈中心」粘贴绑定；
3. 填写问题描述，可选附上最多 3 张截图（上传前自动剥离 EXIF / GPS 等隐私元数据）与自动打包的脱敏诊断日志，点击提交即可——日志与截图保存在私有存储中，仅你本人登录官网与维护者可见；
4. 公开功能建议欢迎继续提交 [GitHub Feature Request](https://github.com/xJogger/MangaAlpha/issues/new?template=feature_request.yml)；疑似安全漏洞请走 GitHub 仓库的私下安全报告通道。
