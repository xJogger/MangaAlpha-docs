---
title: "存储源与联合书库"
description: "接入本地磁盘 / SMB、115 网盘、WebDAV、Google Drive（全物理源支持 Rclone Crypt 透明只读解密），通过 OverlayFS 分层联合书库统一管理多物理副本与容灾回退，并支持同族 MangaAlpha / Suwayomi 远端只读套娃挂载书库。"
---

# 存储源与联合书库

<PageMetaBar role="管理员" entry="/admin (存储源 / 书库管理)" since="v3.0+ (v4.10.0 扩展)" />

MangaAlpha 支持三类共七种书库类型（`provider_type`）：四类物理存储源 **`local`**（本地 / SMB）、**`115`**（115 网盘）、**`webdav`**（WebDAV）与 **`gdrive`**（Google Drive，四类物理源均可选叠加 **`Rclone Crypt` 透明只读解密层**）；两类远端虚拟套娃挂载源 **`remote_ma`**（同族 MangaAlpha 实例）与 **`suwayomi`**（Suwayomi GraphQL 分类）；以及逻辑合并书库 **`union`**（仅限叠加物理存储源的分层联合库）。所有存储源均严格保持**只读访问**，严守零隐式拆包与冷阶段零拉页原则。

---

## 一、四类物理存储源接入与 `Rclone Crypt` 透明解密

### 1. 本地磁盘与 SMB 挂载目录（`local`）

无需在后台预配存储账号，直接在「管理后台 → 书库管理」新增书库并填写路径即可：

- **Linux / NAS**：建议在宿主机通过 `cifs` 挂载 SMB 共享（例如 `/share/manga`）。
- **Windows**：支持盘符挂载路径（如 `Z:\Manga`）或 UNC 网络路径（如 `\\nas\manga`）。
- **Docker**：通过 `-v /宿主机路径:/容器路径:ro` 只读映射进容器后填写容器内路径。
- **Android 本机内嵌服务**：在「管理后台 → 书库 → 本地」点击「选择手机目录」通过系统 SAF 授权目录 URI（若授权被撤销，重选同一目录即可恢复）。

**读取与防护特性**：
- **原生随机直读**：直接通过 `*os.File`（`io.ReaderAt`）随机读取本地与 SMB 文件，**自动跳过 Range 分块磁盘缓存**，避免二次落盘。
- **SMB 性能优化**：扫库时优先复用 `DirEntry.Info()` 减少 SMB 多余 `stat` 调用，并自动忽略系统垃圾文件。
- **空挂载点防误删保护**：若扫描根目录返回 `0` 项且库中已有书籍记录，系统会拒绝提交本次扫描，防止 SMB 掉线或容器未挂载时误清空已有书库与进度。

### 2. 115 网盘（`115`）

1. 打开 [OpenList 授权工具](https://api.oplist.org/)，选择 **115 网盘** OAuth2 授权登录，勾选「使用 OpenList 提供的参数」获取 `Refresh Token` 与 `Access Token`（可选），详见 [OpenList 115 授权说明](https://doc.oplist.org/guide/drivers/115_open)。
2. 进入「管理后台 → 存储源 → 115 开放平台令牌」，粘贴并保存验证 Token（切勿公开分享或提交至仓库）。
3. 在「书库管理」新建 `115` 书库，选择或填入网盘目录 CID 并启动扫描。

**读取与兼容特性**：
- 基于 115 Open API 遍历目录，阅读时按需获取短期 `downurl`（默认缓存 TTL `1200` 秒，API 请求速率默认 `1` req/s）并结合 HTTP `Range` 分块磁盘缓存按页流式解压。
- 若上游 `downurl` 不支持 HTTP `Range`，明确报错 `501 RANGE_NOT_SUPPORTED` 而不会静默整包下载。
- 从 `v1.x` 原地升级可 **100% 保留原有书库 ID、系列记录、阅读进度、归档索引与封面缓存**。

### 3. WebDAV（CloudDrive2 / OpenList / NAS，`webdav`）

支持在「管理后台 → 存储源」配置多个 WebDAV 账号，随后在「书库管理」选择账号并指定远程目录路径：

| 常见服务端 | 默认 WebDAV 根地址示例 | 推荐请求限速 |
| --- | --- | --- |
| **CloudDrive2** | `http://<IP>:19798/dav` | `2 ~ 4` req/s |
| **OpenList** | `http://<IP>:5244/dav` | `2 ~ 4` req/s |
| **群晖 / Nextcloud / 标准 NAS** | 按服务端实际 WebDAV 地址填写 | 视盘阵性能调整（支持 `0` 不限速或自定义值） |

**稳定性与防风控特性**：
- **双通道令牌桶限速**：同一 WebDAV 账号的限速配置同时约束目录遍历（`PROPFIND`）与按需读页（`FetchRange`），挂载云盘时平稳防风控。
- **瞬断与空根目录保护**：内置瞬断及 `429` / `5xx` 有限退避重试、重定向保留 `Range` 头并对跨主机跳转脱敏、文件大小为 `0` 时的校准，以及空根目录防清空保护；可选启用自签 TLS 证书兼容。

### 4. Google Drive 直连混合源（`gdrive`，`v4.10.0` 新增）

支持在「管理后台 → 存储源」通过两种方式接入 Google Drive（均采用最小只读权限 `drive.readonly`，零 `rclone.conf` 外部文件、启动零联网）：

1. **自建 Google Cloud OAuth 网页授权**：填写自有 `client_id` / `client_secret` 后在后台一键完成网页授权；
2. **直接粘贴 `rclone authorize "drive"` Token JSON**：复用本地 `rclone` 授权产出的 Token JSON，凭据经单一 SQLite `TokenStore` 单飞刷新，管理接口永不回传明文。

**读写分离、出站代理开关与零拆包特性**：
- **账号级出站代理开关（默认开启）**：新增或编辑 Google Drive 账号弹窗均提供 **「使用『元数据刮削』页面配置的出站代理」** 勾选框（默认开启，账号列表同步标注 `代理` / `直连` 徽章）：若「元数据刮削」页已配置出站代理，则网页 OAuth 换取/续期令牌、测试连接、目录浏览/扫描与看书流式读取全链路自动经该代理连接；若未配置代理或手动取消勾选，则使用直连（适合海外服务器或透明网关环境）；
- **扫库 `ListR` 批量列目录**：扫库时按需懒加载纯 Go `rclone` `drive` `ListR` 遍历目录，自动跳过 Google 在线文档并具备空根目录防删空保护；
- **翻页 `fileId` `O(1)` 直读**：阅读阶段完全绕开目录树寻址，直接凭持久化 `fileId`（支持 `X-Goog-Drive-Resource-Keys`）经 `netguard` 安全客户端与账号双通道令牌桶执行 HTTP `Range` 分块流式直读。

### 5. 全物理源通用 `Rclone Crypt` 透明只读解密（`v4.10.0` 新增）

在新建或编辑任意物理书库（`local` / `115` / `webdav` / `gdrive` 及联合库物理子库）时，可展开默认折叠的 **「Rclone Crypt 透明解密」** 开关，无需外挂 FUSE 或解密代理即可直接阅读加密归档库：

- **编码与密码全兼容**：原生支持原版 rclone `base32` 以及 OpenList Crypt `base64` / `base32768` 文件名编码，自动识别明文密码、`rclone obscure` 与 OpenList `___Obfuscated___` 混淆密码；
- **扫库零字节解密与零明文落盘**：扫库仅在内存中解密目录/文件名并做 Unicode `NFC` 归一化（解决 macOS `NFD` 浊音假名刮削偏差），对冷挂载上报 `rawSize <= 32` 的条目延迟至首次冷读时先校准底层大小再换算明文大小；翻页时在 `1 MiB` 密文块缓存之上纯内存流式解密（`DecryptDataSeek`），**本地缓存盘 100% 仅存密文，零明文泄露**。加密与未加密物理库可自由混编进同一联合书库。

### 6. 远端套娃挂载书库：`remote_ma` 与 `suwayomi`（`v4.10.0` 新增）

无需重复下载原文件，可在「管理后台 → 存储源 → 远端挂载账号」接入两类**二等公民只读虚拟书库源**：

- **同族 `MangaAlpha` 挂载（`remote_ma`）**：通过 `X-API-Key` / Bearer / Basic 挂载另一台 MangaAlpha 实例的指定物理书库。上游遵循**三层礼貌授权**：先在系统设置开启全局总开关（默认关闭，关闭时 `/api/v1/mount/*` 硬返回 `403 REMOTE_MOUNT_DISABLED`；开启后主管理员即可导出自身物理书库）→ 在「用户管理」为普通子账号按库双勾选「允许访问」与「允许远端挂载（`can_mount`，默认关）」→ 在「书库管理」物理书库卡片底部只读反向透视可见与可挂载名单。挂载后经分页增量快照（`/api/v1/mount/libraries/{id}/snapshot?cursor=`）与 SSE 实时事件镜像上游已刮削目录与元数据（默认跳过下游重复刮削），下游翻页按需代理并写入本地 LRU 缓存；内置 `X-MA-Instance-ID` 禁止自挂载与 `X-MA-Mount-Chain`（`<= 3` 跳）防环路阻断。
- **`Suwayomi` GraphQL 分类挂载（`suwayomi`）**：支持 `none` / `basic` / `simple_login` / `bearer` 鉴权，按 `category:<id>` 或 `all` 单次 GraphQL 批量拉取在库漫画与章节元数据（**扫库与轮询阶段绝不调用 `fetchChapterPages`**，防触发上游图源封 IP）；同一话多汉化组自动以 `[<scanlator>] <chapterName>` 无损共存；仅在读者真正打开某话时按需拉取页列表与页图；Bangumi 追踪器自动识别 Suwayomi 裸数字章节为连载「话」（`ep`）而非单行本「卷」。
- **二等公民只读边界与防二次分发**：
  - **阅读进度严格本地保存（零回传）**：对上游绝不回写阅读进度，也不提供进度回推开关；**唯一允许的上游写回例外**是阅读 `remote_ma` 加密归档时，在下游输入解压密码直接代理转发至上游 `/api/v1/books/{id}/unlock`（受每账号每分钟 10 次限流）并刷新本地页数，**下游本地绝不落盘保存上游压缩包密码**（不支持文字流式 EPUB）；
  - **防越权二次分发**：同族 `remote_ma` 书库在下游**仅限下游主管理员可见**（不可分配给下游普通子账号，即使开启全部书库、搜索、OPDS 或 Kobo 也严格拦截）；自建 `suwayomi` 书库则允许管理员在下游「用户管理」按需分配给普通子账号；
  - **单册流式下载（`/file`）**：支持按需调用 `/api/v1/books/{id}/file` 流式下载单卷——`remote_ma` 直接流式透传上游原文件，`suwayomi` 走后台低优限速车道按页实时封装无压缩 `zip.Store` `.cbz` 流式输出；`HEAD /file` 与冷扫库期间绝不触发任何远端拉图；
  - **禁止编入联合书库与安全约束**：所有远端挂载账号均经 `netguard` 源站锚定客户端通信（允许管理员显式配置私网 NAS/Tailscale 地址，但永久封死 `169.254.0.0/16` 与 `fe80::/10` 元数据段且跨源重定向自动剥离认证头）；虚拟挂载源**不可加入 `union` 联合书库**，且不可叠加 `Rclone Crypt`、实时目录监听、单篇重组或物理重复文件扫描。

### 7. 目录组织规范：标准连载 vs 单篇（One-shot）

建议按「一部多卷连载对应一个独立子目录」组织主书库，并通过专用 `_oneshots` 子目录或整库单篇模式（`oneShot`）管理独立短篇与画集：

<ThemedDiagram
  id="storage-layout"
  light="/diagrams/storage-layout-light.svg"
  dark="/diagrams/storage-layout-dark.svg"
  :width="1180"
  :height="520"
  alt="标准多卷连载目录布局与单篇（One-shot）目录布局对比图"
  caption="左：一作品一文件夹的标准连载布局（支持台版 / 单行本 / 番外篇子目录自动回溯）；右：三种灵活的单篇（One-shot）识别布局。"
/>

---

## 二、OverlayFS 风格分层叠加联合库（`union`）

当同一套漫画分散存放在多个物理来源（例如：本地 SSD / NAS 存高清无修，115、WebDAV 或 Google Drive 存全量连载或备份，含加密与未加密物理库）时，可创建一个 **联合书库（`union`）** 将多个**物理成员子库**按优先级叠合为单一逻辑书库（远端虚拟挂载库 `remote_ma` / `suwayomi` 为只读二等公民，不参与联合书库叠合）。

<ThemedDiagram
  id="union-overlay"
  light="/diagrams/union-overlay-light.svg"
  dark="/diagrams/union-overlay-dark.svg"
  :width="1140"
  :height="540"
  alt="OverlayFS 风格分层叠加联合书库原理图"
  caption="多层物理子库按归一化相对路径叠合：同名分卷上层优先覆盖，缺卷跨层自动互补，优先层异常透明回退，阅读进度双向回写底层单册。"
/>

### 核心工作原理

1. **按归一化相对路径对齐**：各物理子库均以各自的 `root_path` / `root_cid` 为基准计算归一化相对路径，跨层对齐同一作品目录与分卷文件（持久化于 `union_layers`、`union_series_sources`、`union_book_sources`）。
2. **卷级互补叠加与同名上层覆盖**：
   - **互补叠加**：同一部作品在不同层包含不同分卷时，在联合库中合并展示为完整的单部作品；
   - **同名上层覆盖与透明容灾**：不同层存在同相对路径的分卷时，优先使用高优先级层的文件；若高优先级层临时读取失败（如网盘限流或挂载暂断），自动按层序向下层副本透明回退。
3. **物理子库隔离与串行合并刷新**：
   - 被纳入联合库的物理子库对前台书架、Komga 客户端与 OPDS 自动隐藏，避免书架重复出现两套相同作品；
   - 手动扫描任意物理子库结束后，系统自动将联合刷新纳入 `scanner.Manager` 串行队列（`trigger_type='union_refresh'`）静默刷新所属联合库；若多个子库同时排队扫描，合并刷新会自动合并延迟到最后一个子库完成后仅执行一次；
   - 超过 `1000` 项变更的大增量刷新会自动拆分为短事务分块批量写入，避免长事务锁库。
4. **进度双向回写与全量无损拆解（v4.4.0 加固）**：
   - 读者在联合库内产生的阅读进度、完读状态与进度重置墓碑会自动双向同步回对应的底层物理单册；PDF 索引与渲染缓存按物理副本分别保存；
   - 删除联合库、移出成员源库、更新收藏夹/阅读列表或迁移系列归属时，系统自动将用户在联合库下维护的**收藏夹、阅读列表、人工锁定元数据字段（绝不覆盖独立源库已有锁）、手动/Agent 刮削绑定、单篇/单行本（One-shot）覆盖以及手动/导入封面**完整无损回写到对应底层源库，确保拆库或调层零数据丢失。
5. **One-shot 重分组与 NSFW 继承**：
   - 修改联合库的 One-shot 规则或 `_oneshots` 目录名时，支持原地重分组并迁移既有阅读进度、元数据与 NSFW 标记；
   - 若同一作品在任意物理源被标记为 NSFW，联合库作品保守继承 `is_nsfw = 1`。

---

## 三、书库日常管理与一键隐藏

- **定时自动化流水线**：可在后台按服务器本机时区配置每日/每周定时串行任务：「扫库（联合库可仅勾选指定子库）→ 联合库合并刷新 → 多源元数据增量刮削 → 缺封面未匹配作品自动补首卷封面」。
- **实时文件监控与 CloudDrive2 订阅（`v4.5.1` 新增）**：真本地磁盘（Linux / Windows / Unraid `shfs` / `mergerfs`）支持内核级低耗实时监控，跨机 SMB 可在 NAS 宿主机部署同镜像轻量 `watch-agent`（常驻约 `16 ~ 20 MiB`），CloudDrive2 云盘挂载支持 `gRPC-Web PushMessage` 主动订阅；详见 [实时文件监控与 CloudDrive2 指南](/guide/realtime-watch)。
- **一键隐藏书库（`enabled = 0`）**：无需删除数据即可临时下线某个书库。隐藏后保留全部系列、元数据、阅读进度与封面缓存，同时在前台书架、Komga API、OPDS、阅读直链（统一返回 `404`）及扫库/刮削任务中彻底隔离，隐藏瞬间自动取消该库正在进行的任务。

详细后台表单与操作步骤请参见 [存储源配置](/manual/admin/sources)、[书库管理](/manual/admin/libraries)、[实时文件监控与 CloudDrive2](/guide/realtime-watch) 与 [定时任务与流水线](/manual/admin/jobs)。
