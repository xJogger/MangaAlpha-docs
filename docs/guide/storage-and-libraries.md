---
title: "存储源与联合书库"
description: "接入本地磁盘 / SMB、115 网盘与 WebDAV（CloudDrive2 / OpenList / NAS），并通过 OverlayFS 风格分层叠加联合书库统一管理多副本与容灾回退。"
---

# 存储源与联合书库

<PageMetaBar role="管理员" entry="/admin (存储源 / 书库管理)" since="v3.0+" />

MangaAlpha 支持四类书库类型（`provider_type`）：物理存储源 **`local`**（本地 / SMB）、**`115`**（115 网盘）、**`webdav`**（WebDAV），以及逻辑合并书库 **`union`**（分层叠加联合库）。所有存储源均严格保持**只读访问**，严守零隐式拆包原则。

---

## 一、三类物理存储源接入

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

### 4. 目录组织规范：标准连载 vs 单篇（One-shot）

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

当同一套漫画分散存放在多个来源（例如：本地 SSD / NAS 存高清无修，115 或 WebDAV 存全量连载或备份）时，可创建一个 **联合书库（`union`）** 将多个物理子库按优先级叠合为单一逻辑书库。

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
