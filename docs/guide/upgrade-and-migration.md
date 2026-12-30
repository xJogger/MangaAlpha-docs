---
title: "升级与数据目录迁移"
description: "原地无损升级 MangaAlpha、使用内置单文件自升级、Windows 老用户将 C 盘数据迁出至便携目录，以及 Linux 与 Docker 之间整目录搬家。"
---

# 升级与数据目录迁移

<PageMetaBar role="管理员 / 运维" entry="管理后台更新 / 数据目录迁移" since="v3.7.0" />

MangaAlpha 支持从 `v4.6.0` 及更早 `v3` / `v4` 版本**直接原地覆盖升级**：首次启动会自动执行幂等 SQLite 迁移，全程**绝不打开或读取漫画归档内部字节**，无需重新扫描书库。

::: tip `v4.8.0` 升级维护进度页（真实行进度 + 故障红牌 + 零写锁导日志）与历史缓存兼容说明
- **大库升级重任务动态内存与平滑真实行进度**：从 `v4.7.2` 或更早版本升级到 `v4.8.0` 时，重任务（启动升级、FTS5 重建、索引整理）自动借用独立大内存连接加速并在结束后立即释放归还系统；维护等待页（`/api/maintenance/status`）取消整页闪屏改为每秒平滑展示各子阶段真实已处理/总行数，遇错即刻红牌停刷，且管理员可在升级写锁期间 `< 300ms` 秒速导出脱敏诊断日志；历史封面与索引 100% 原地保留，日常重启零感知秒开；日常在线更新离线元数据包走后台无缝热切不弹维护页。
- **全站 13 位短编号与客户端平滑过渡**：
  - 老长 ID 书签访问会自动返回 `307` 跳转至新短编号地址，既有在线与离线阅读进度自动兼容保留；
  - **KMReader 用户**：服务端升级后重同步一次目录即可无痛切换至 13 位短编号，彻底解决 iOS / macOS 缓存文件名超 `255` 字节报错；
  - **Mihon / Komikku 用户**：升级后若发现旧收藏需重新关联，使用插件自带的一键同源迁移即可无损过渡；
  - **Kobo 用户**：新入库单册直接使用 13 位短编号同步，老书保持原有同步别名不变，**已绑定 Kobo 真机 0 重下**。
- **`v4.12.0` 双层封面升级保旧（零拆包、零外网风暴）**：原地升级至 `v4.12.0` 默认开启 `hd`（`600px / Q82`）封面清晰度预设且初始 `cover_preset_epoch = 0`；既有老版平铺封面与 `420px` Bangumi 缓存直接平滑兜底可读，首次启动 **0 字节隐式拆包、0 外网拉图风暴**；如需升级本地旧封面为高清母本，可按需在书库管理中勾选「重新提取本库封面（丢弃旧缓存）」。
:::

::: warning 升级前务必备份
无论是哪种部署方式，执行跨版本升级前请先停止服务并完整备份数据目录（核心是 `fake-komga-115.db` 以及同级可能存在的 `-wal`、`-shm` 文件）。备份中包含存储源令牌与加密密码本等敏感凭据，请妥善保管并切勿上传至公开位置。
:::

---

## 一、从 `v1.x` 升级的特别说明

`v2+` / `v3+` 相对 `v1.x` 属于**不兼容升级**：
- 首次启动后需要设置主管理员用户名与密码（并在第三方客户端补填认证凭据）；
- 移除了 `v1` 的外部跨域（CORS）白名单（内置书架与阅读器同源托管）；
- NSFW 系列默认隐藏，可按账号权限与个人开关控制。

升级步骤：停用 `v1` 并完整备份原数据目录 → 以**同一个数据目录**启动新版，系统将自动迁移 SQLite 并 **100% 保留原有 115 书库 ID、阅读进度、归档索引与封面缓存**，无需重扫。

---

## 二、单文件无感自升级（Windows / Linux / macOS）

服务端每 **24 小时**自动检查一次 GitHub Releases 更新（复用服务端网络代理配置），管理员也可在「管理后台」手动检查或配置版本忽略策略。

当检测到新版官方 Release 时，管理员可点击一键自升级：
1. 自动下载对应平台的压缩包并核验 `SHA256SUMS` 校验和；
2. 按可选项预先备份 `fake-komga-115.db`；
3. 原子替换可执行文件并平滑重启（重启进程会自动锁定透传当前已解析的 `--data-dir`）：
   - **Windows 托盘版**：自动处理运行中 `.exe` 的重命名替换并拉起新版本实例；
   - **Unix `symlink_current` 布局**：下载暂存文件写入 `releases/` 同挂载点，避免跨盘移动触发 `EXDEV` 错误，并在根目录原子替换 `current` 软链接。

::: info Docker 与只读目录自动退避
服务端会自动检测 Docker 容器环境（`/.dockerenv` 或 `FK115_IN_DOCKER`）及不可写的程序目录，在此类受限环境中会自动隐藏或禁用自升级按钮并提示原因，避免覆写容器只读镜像层。
:::

---

## 三、手动替换二进制、Docker 与 Android 升级

### Linux systemd 手动升级示例

```bash
systemctl --user stop fake-komga-115
cp -a /path/to/data /path/to/backup/mangaalpha-before-upgrade
# 替换新版本 mangaalpha 二进制（保持原有的 --data-dir 参数不变）
systemctl --user start fake-komga-115
```

### Docker 升级与新镜像 `xjogger/mangaalpha` 平滑切换

保留 `/data` 持久化卷（以及映射进容器的漫画目录），拉取目标版本镜像标签（推荐官方品牌镜像 **`xjogger/mangaalpha:v4.12.0`**）重建容器即可。建议生产环境始终固定具体版本标签升级，避免无意跟随滚动镜像。

- **旧镜像 `blacktal/fake-komga-115` 老用户无缝切换说明**：
  官方会继续向旧仓库 `blacktal/fake-komga-115` 同步推送完全相同的多架构镜像；当你准备切换至新镜像名 `xjogger/mangaalpha` 时，**只需保持原有的宿主机绑定目录或命名卷 `-v fake-komga-115-data:/data` 挂载不变**，即可零数据丢失无缝过渡：

```bash
docker stop fake-komga-115 && docker rm fake-komga-115
docker run -d \
  --name mangaalpha \
  --restart unless-stopped \
  -p 25600:25600 \
  -v fake-komga-115-data:/data \
  -v /share/manga:/manga:ro \
  -e TZ=Asia/Shanghai \
  xjogger/mangaalpha:v4.12.0
```

### 官方 Android 客户端覆盖安装

使用同包名（标准版 `io.github.xjogger.mangaalpha` 或墨水屏专版 `io.github.xjogger.mangaalpha.eink`）、同签名证书且 `versionCode` 更高的正式 APK（`v4.12.0` 为 `4120000`）直接覆盖安装，即可完整保留运行模式、远端地址、原生阅读器设置与本机内嵌书库数据（标准版与墨水屏专版可同机共存）。也可直接在「手机端设置」内检查更新并在通过 `SHA256SUMS` 校验后由 Shizuku / 第三方安装器或系统 `PackageInstaller` 确认覆盖安装。

---

## 四、Windows 老用户迁出 C 盘三步法

自 `v3.7.0` 起，Windows 新安装默认优先使用 `mangaalpha.exe` 同级的 `<exeDir>\data`；而老版本覆盖升级时，若系统检测到 C 盘 `%LOCALAPPDATA%\fake-komga-115\data` 已有主库 `fake-komga-115.db` 且 `<exeDir>\data` 尚未建库，会继续自动沿用 C 盘旧目录以防止“升级后库空了”。

如果你希望把数据从 C 盘迁出到程序所在盘符释放空间，请按以下三步操作：

1. **安全退出全部实例**：右键系统托盘中的 MangaAlpha 小鱼图标，点击退出，确保进程已完全关闭。
2. **完整复制数据目录**：将原 C 盘 `%LOCALAPPDATA%\fake-komga-115\data` 整个文件夹（连同可能存在的 `-wal`、`-shm` 文件以及 `thumbnails`、索引与缓存目录）完整复制到 `mangaalpha.exe` 同级目录，并确保新文件夹命名为 `data`（即 `<exeDir>\data\fake-komga-115.db`）。
3. **启动核验后再清理**：重新双击运行 `mangaalpha.exe`，登录 `/admin` 概览页面核对显示的「数据目录」路径已指向 `<exeDir>\data`，且账号、书库与阅读进度均正常后，再手动删除 C 盘旧目录释放空间。

---

## 五、Linux ↔ Docker 整目录搬家与跨盘迁移

自 `v3.7.0` 起，系统已统一修复缓存清理与 LRU 淘汰（`cache_entries`）、Kobo 上传记录（`kobo_uploads`，新记录存相对路径并兼容历史绝对路径）、扩展元数据 Sidecar 封面预览与离线包上传暂存（`<DataDir>/extmeta/tmp`）的路径解析，全面支持**跨盘与 Linux ↔ Docker 整目录无损搬家**。

1. **停服并复制完整数据目录**：停止原实例后，将整个数据目录（包含 `fake-komga-115.db`、`-wal`、`-shm`、索引与所有缓存子目录）完整复制到目标路径。
2. **Docker 挂载与权限要求**：若迁入 Docker，将该目录挂载到容器 `/data`，并确保宿主机目录对容器运行用户 UID **`10001`** 具备读写权限。
3. **本地/SMB 书库保留 ID 规则**：如果存在 `local` 本地或 SMB 书库且希望无损保留原有书库与系列 ID，请确保目标环境（例如容器内）映射的漫画挂载路径与数据库中既有 `root_path` 完全一致。

---

## 六、`v3.7.0` 数据库与运行参数变化速览

### 幂等迁移结构变化

- **新增表**：`user_devices`、`kobo_devices`、`kobo_device_entitlements`、`kobo_uploads`、`kobo_comic_page_maps`
- **新增列**：`users.low_bandwidth_mode`、`collections.kobo_sync`、`readlists.kobo_sync`
- **新增数据目录**：`<DataDir>/kobo-cache/`、`<DataDir>/kobo-uploads/`、`<DataDir>/extmeta/tmp/`

### 新库运行期默认参数与表单兜底对齐

| 配置键 | `v3.7.0` 默认值 | 说明 |
| --- | --- | --- |
| `api_rate_per_second` | `1`（req/s） | 115 接口调用速率上限 |
| `downurl_ttl_seconds` | `1200`（秒） | 115 短期 `downurl` 缓存有效期 |
| `range_block_size` | `1048576`（`1 MiB`） | Range 分块缓存单块大小 |
| `range_cache_max_bytes` | `10737418240`（`10 GiB`） | Range 分块缓存容量上限 |
| `page_cache_max_bytes` | `5368709120`（`5 GiB`） | 渲染与解压页图缓存容量上限 |
| `max_page_size` | `104857600`（`100 MiB`） | 单页图片读取体积上限 |
| `low_bandwidth_policy` | `off` | 全服省流策略（`off` / `default_on` / `force_on`） |
| `kobo_convert_qps` | `1` | Kobo 后台 KePub 转换速率 |
| `kobo_cache_max_gib` | `10`（`GiB`） | `<DataDir>/kobo-cache/` LRU 上限 |
| `kobo_upload_max_book_mib` | `200`（`MiB`） | `/kobo-send` 单本电子书上传上限 |
| `kobo_upload_user_quota_gib` | `5`（`GiB`） | `/kobo-send` 单用户总上传配额 |
| `kobo_offline_compat_enabled` | `false` | 实验性 Kobo 离线兼容桩开关 |

> 后台系统设置表单已同步对齐上述前 6 项兜底默认值，同时完整保留管理员显式填写的 `0` 值配置。详情可查阅 [v3.7.0 发布说明](/changelog/v3.7.0) 与 [系统设置](/manual/admin/settings)。
