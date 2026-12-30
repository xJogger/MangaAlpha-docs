---
title: "实时文件监控与 CloudDrive2 订阅"
description: "在真本地磁盘开启零轮询实时监控、在跨机 SMB 存算分离的 NAS 上部署轻量 watch-agent 容器，以及接入 CloudDrive2 gRPC-Web PushMessage 主动实时订阅的完整指南。"
---

# 实时文件监控与 CloudDrive2 订阅

<PageMetaBar role="管理员 / 运维" entry="/admin (书库管理 / 存储源)" since="v4.5.1" />

从 `v4.5.1` 起，MangaAlpha 新增**真本地磁盘实时文件监控**、面向跨机 SMB 存算分离场景的同核轻量 **`watch-agent`** 模式，以及 **CloudDrive2 `gRPC-Web PushMessage` 主动订阅**。新增或更新漫画文件后，系统经统一防抖管道自动仅扫描变动子目录并联动联合书库刷新，无需等待每日定时任务，也不必全库重扫。

全链路依旧严守两项底层承诺：**只读挂载**与**零隐式拆包**（实时监控仅通知增量目录扫描与元数据索引更新，绝不偷偷拆开归档内部字节）。

---

## 一、先选对方案：什么存储能开实时监控？

系统内置纯 Go 挂载类型自动探测（`localfs.ProbeMount`），先对照你的实际部署形态选择对应方案：

| 你的存储形态 | 是否支持内核实时监控 | 推荐方案 |
| --- | --- | --- |
| **Linux / NAS / Docker 同机直挂本地盘**（`ext4` / `xfs` / `btrfs` / `zfs` / `ntfs-3g` / Unraid `shfs` / `mergerfs`） | 支持（Linux `inotify` `IN_CLOSE_WRITE`） | 直接在管理后台开启书库实时监控（见第二节） |
| **Windows 本机磁盘**（`NTFS` / `ReFS` / `exFAT` / 本地盘符） | 支持（根目录单句柄 `ReadDirectoryChanges`，绝不锁死子目录改名删除） | 直接在管理后台开启书库实时监控（见第二节） |
| **A 机跑 MangaAlpha + B 机（NAS）通过 SMB / NFS 共享漫画** | SMB 客户端无法接收远端内核事件（后台会自动探测并诚实置灰，绝不降级成唤醒休眠硬盘的后台轮询） | 在 **NAS 宿主机**部署同镜像轻量 **`watch-agent`**（见第三节），或使用定时扫描 |
| **CloudDrive2 挂载的 115 / 云盘书库**（无论 MangaAlpha 经 115 原生、本地 CD2 挂载还是 WebDAV 接入） | 云盘 FUSE 不支持本地 `inotify` | 启用 **CloudDrive2 实时变动订阅**（见 [第四节](#clouddrive2)） |
| **macOS 本机 / WSL2 `9p` / OpenList WebDAV / 普通 115 直连** | 暂不支持可靠内核事件推送 | 使用「管理后台 → 书库管理」定时自动化流水线或手动一键「扫库」 |

::: tip 为什么不对 SMB 共享做“定时轮询假实时”？
对数万册漫画的 SMB 共享每隔几秒遍历目录，会持续阻止 NAS 机械硬盘休眠并制造大量无效网络元数据请求。因此 MangaAlpha 拒绝伪装实时监控，改为在 SMB 挂载上诚实提示原因，并提供约 `16 ~ 30 MiB` 内存占用的存算分离 `watch-agent` 方案。
:::

---

## 二、同机本地盘：开启实时监控与 NAS 必调参数

### 1. 两处开启入口

- **首次点击「扫库」时顺手开启**：在「管理后台 → 书库管理」首次对本地物理书库（或包含本地物理子库的联合书库）点击 **扫库** 时，若底层系统挂载支持内核监控，选项弹窗会自动展示 **同时开启文件实时监控** 复选框（联合库可对各本地子库单独勾选），确认后即刻生效。
- **书库新建 / 编辑随时调整**：在新建或编辑本地书库弹窗中，输入路径后经 `400ms` 防抖或失焦自动探测挂载类型；支持时可直接勾选 **文件实时监控**，开启后书库卡片上会展示 `实时监控` 徽标（`v4.6.0` 起按健康状态显示三态指示）。

### 2. 防半成品与防风暴保护

- **Linux 原生监听 `IN_CLOSE_WRITE`**：向 NAS 拷贝几百 MB 的 `.cbz` / `.pdf` 时，文件写入期间几乎零事件风暴，仅在写入方关闭文件句柄或改名移入后触发；父目录整体改名时会自动原子重写整棵子树的监控路径映射，无需重启服务。
- **统一防抖与大包顺延**：本地事件默认经 `2.5 秒` 静默防抖（上限 `12 秒`）合并批量拷贝；若某目录仍检测到活跃写入增长，会自动顺延等待（最长 `30 分钟`）且不扣减重试次数，避免扫入半成品压缩包。

### 3. 各大 NAS 系统注意事项

- **群晖 DSM（必调 `max_user_watches`）**：群晖默认 `fs.inotify.max_user_watches` 往往只有 `8192`，漫画目录超过几千个文件夹时新目录将无法被监听（日志会记录 `INOTIFY_ENOSPC` 告警）。建议在「控制面板 → 任务计划 → 新增 → 触发的任务 → 用户定义的脚本」添加一条 **开机** 以 `root` 运行的脚本：

```bash
sysctl -w fs.inotify.max_user_watches=524288
sysctl -w fs.inotify.max_user_instances=1024
```

- **威联通 QNAP**：系统已内置自动忽略网络回收站 `@recycle` 目录，避免删书移入回收站触发多余扫描；同样建议检查宿主机 `fs.inotify.max_user_watches` 是否足够覆盖书库子目录总数。
- **Unraid（`shfs`）与 `mergerfs` 本地聚合盘**：系统会自动识别并允许开启实时监控，但请务必确保下载器（如 qBittorrent / 整理脚本）与 MangaAlpha **都通过同一聚合挂载路径**（如 Unraid 的 `/mnt/user/...`）读写；绕过聚合层直接往 `/mnt/disk1/...` 写文件时，聚合层不会收到 `inotify` 事件。

---

## 三、跨机 SMB 存算分离：部署轻量 `watch-agent`

当你的 MangaAlpha 主服务跑在软路由、迷你主机或云服务器，而漫画文件存放在另一台 NAS 上并通过 SMB 挂载给主服务时，可在 **存放漫画磁盘的 NAS 宿主机** 上直接拉起官方主镜像的 `watch-agent` 轻量模式。

### 工作原理与资源占用

- **复用同一二进制与 Docker 镜像**：无需下载额外程序，设置 `FK115_MODE=watch-agent` 或以 `mangaalpha watch-agent` 子命令启动即可；程序在入口第一行早分流，彻底跳过数据库、前端静态资源与 AI 模型加载，Linux 实测常驻内存仅约 **`16 ~ 20 MiB`**。
- **只读挂载 + 免手工路径映射**：只需告知每个书库的 `libraryID` 与该书库在 NAS 里的本地路径；当 NAS 本地新增或改名漫画时，`watch-agent` 直接计算书库**相对路径**并经主站 `/api/agent/v1/libraries/{id}/ingest` 推送增量通知，主站按自己的 SMB 挂载根拼接后局部扫描，完全免去手工维护跨机路径前缀映射。

### 准备信息（两步）

1. **创建管理员 API Key**：用主管理员账号登录 MangaAlpha 网页，进入「个人中心 → API Key」，新建一把专用于 `watch-agent` 的 API Key 并复制保存（例如 `ma_xxxx`）。
2. **获取目标物理书库 ID（`libraryID`）**：进入「管理后台 → 书库管理」，在对应物理书库卡片点击编辑或展开联合库的物理子库，从浏览器地址或「管理后台 → 概览 / 书库列表」查看该物理书库的 `libraryID`（形如 `lib_xxxx`，注意必须是**物理书库 ID** 而非联合库 ID）。

### 方式 A：NAS 上通过 Docker Compose 部署（推荐）

直接复用官方镜像 `xjogger/mangaalpha:v4.12.0`（内建 `HEALTHCHECK` 已自动适配 `FK115_MODE=watch-agent` 心跳检测）：

```yaml
services:
  mangaalpha-watch-agent:
    image: xjogger/mangaalpha:v4.12.0
    container_name: mangaalpha-watch-agent
    restart: unless-stopped
    environment:
      TZ: Asia/Shanghai
      FK115_MODE: watch-agent
      FK115_WATCH_SERVER: http://<主站IP或域名>:25600
      FK115_WATCH_API_KEY: "<你的主管理员 API Key>"
      # 多个书库用英文逗号分隔，格式为 <libraryID>:<容器内挂载路径>
      FK115_WATCH_TARGETS: "lib_abc123:/manga/jp,lib_def456:/manga/cn"
    volumes:
      # 全程严格只读挂载（:ro），切勿挂载整块硬盘根目录以免耗尽 inotify 配额
      - /volume1/manga/jp:/manga/jp:ro
      - /volume1/manga/cn:/manga/cn:ro
```

::: warning 容器运行用户 UID 与权限提醒
官方镜像默认以非 root 用户 UID `10001`（`fakekomga`）运行。在群晖、威联通、TrueNAS 或 Unraid 上部署时，请确保漫画宿主机目录对其他用户具备只读遍历权限（`o+rX`），或在 `docker-compose.yml` 中按需补充 `user: "<你的NAS UID>:<你的NAS GID>"`（同时确保 `/tmp` 可写用于写入健康检查心跳文件）。
:::

### 方式 B：Linux / Windows 宿主机直接运行单二进制

如果存放漫画的机器本身是 Windows 电脑或不使用 Docker 的 Linux 主机，直接下载对应平台的官方二进制运行即可：

::: code-group

```bash [Linux]
./mangaalpha watch-agent \
  --server "http://<主站IP或域名>:25600" \
  --api-key "<你的主管理员 API Key>" \
  --watch "lib_abc123:/data/manga/jp" \
  --watch "lib_def456:/data/manga/cn"
```

```powershell [Windows]
.\mangaalpha.exe watch-agent `
  --server "http://<主站IP或域名>:25600" `
  --api-key "<你的主管理员 API Key>" `
  --watch "lib_abc123:D:\Manga\JP" `
  --watch "lib_def456:E:\Manga\CN" `
  --log-file ".\watch-agent.log"
```

:::

::: tip Windows 无控制台后台运行提示
`mangaalpha.exe` 默认以 Windows 桌面子系统编译；以 `watch-agent` 启动时会自动尝试附着父终端，若通过任务计划程序无控制台静默启动，建议显式附加 `--log-file` 记录运行日志（未指定且启动报错时会自动落盘到 `%LOCALAPPDATA%\fake-komga-115\watch-agent-error.log`）。
:::

### 常用 `watch-agent` 参数与环境变量一览

| 命令行参数 | 环境变量 | 说明 |
| --- | --- | --- |
| 子命令 `watch-agent` | `FK115_MODE=watch-agent` | 启动轻量监控代理模式（跳过主站数据库与模型） |
| `--server` | `FK115_WATCH_SERVER` | MangaAlpha 主站根地址（`http://` 或 `https://`） |
| `--api-key` | `FK115_WATCH_API_KEY` | 主管理员 API Key（经 `Authorization: Bearer` 鉴权） |
| `--watch <id>:<dir>`（可重复） | `FK115_WATCH_TARGETS`（逗号分隔） | 监听目标列表；若路径本身包含英文逗号 `,`，请改用可重复的 `--watch` 参数或单库 `FK115_WATCH_LIBRARY_ID` + `FK115_WATCH_ROOT` |
| `--log-file` | `FK115_WATCH_LOG_FILE` | 可选日志输出文件路径 |
| `--heartbeat-file` | `FK115_WATCH_HEARTBEAT_FILE` | 可选心跳文件路径（`v4.6.0` 新增；默认位于系统临时目录，异常降级时自动停止刷新心跳） |
| `--healthcheck` | — | 校验心跳文件鲜活度（Docker `HEALTHCHECK` 自动调用，配合 `--heartbeat-file` / `FK115_WATCH_HEARTBEAT_FILE` 可校验自定义心跳文件） |

---

## 四、CloudDrive2 实时变动订阅 {#clouddrive2}

如果你使用 **CloudDrive2（CD2）** 挂载了 115 或其他网盘，无论是通过 **115 原生书库**、**本地 CD2 挂载目录** 还是 **WebDAV** 接入 MangaAlpha，都可以开启内置的 **CloudDrive2 `gRPC-Web PushMessage` 主动订阅**。

系统纯 Go 零额外依赖直连 CD2 官方 `PushMessage` 实时事件流，无需开启任何不安全的被动 Webhook 端口，也无需轮询网盘目录。

### 1. 在 CloudDrive2 中创建专用 API Token

1. 登录 CloudDrive2 网页管理端（默认端口 `19798`）；
2. 进入账户 / API Token 管理页面，新建一个 API Token；
3. 权限中**务必勾选 `Push Messages`**（以及允许读取挂载点信息的只读权限），无需授予文件写入或删除权限；
4. 复制生成的 API Token 备用。

### 2. 在 MangaAlpha 管理后台配置并测试

1. 进入 MangaAlpha「管理后台 → 存储源」，滚动到页面底部，展开默认折叠的 **CloudDrive2 实时变动订阅** 卡片；
2. 勾选 **启用 CloudDrive2 实时变动订阅**；
3. 填写 **CloudDrive2 地址**（例如 `http://<CD2宿主机IP>:19798`；若使用自签内网 HTTPS 可勾选跳过证书校验）与刚才创建的 **API Token**（Token 保存在独立机密配置键中，保存后界面永不回显明文；修改连接主机时为防凭据泄漏需重新填入 Token）；
4. 点击 **测试连接**：服务端会连接 CD2 并拉取已挂载目录列表作为路径参考；
5. 添加 **路径前缀 → 目标物理书库** 映射行：
   - **CD2 路径前缀**：填写 CD2 中的虚拟路径前缀（例如 `/115/Manga`）；
   - **目标物理书库**：从下拉列表选择对应的物理书库（支持 `115`、`local`、`webdav` 物理书库，**联合书库自动排除**——若该物理书库属于联合库，增量入库后会自动触发所属联合库静默刷新）；
   - 点击 **保存并应用** 即可立即建立长连接订阅。

### 3. 反代配置、探活与防风控说明

- **Nginx / 反向代理穿透提醒**：如果 MangaAlpha 与 CloudDrive2 之间隔着 Nginx 等反向代理，请务必在反代对应 `location` 中关闭响应缓冲并放大读超时，避免 `PushMessage` 长流被截断或攒包：

```nginx
proxy_buffering off;
proxy_request_buffering off;
proxy_read_timeout 3600s;
```

- **空闲旁路探活**：为防止路由器 NAT 或反代静默掐断空闲长连接导致“假在线”，订阅器每空闲 `5 分钟` 自动执行一次轻量 `GetSystemInfo` 旁路探活，异常时立即重连。
- **115 目标自动宽窗口防风控**：当映射目标书库为 `115` 网盘类型时，统一防抖管道自动将聚合静默窗口从本地的 `2.5s / 12s` 放宽至 **`8s / 25s`**，将连续搬运整理合并为单次增量扫描，平稳保护 115 接口额度。
- **CD2 VFS 事件边界**：CloudDrive2 的 `PushMessage` 主要推送经由 CD2 自身或其挂载盘写入/改名/移动触发的 VFS 变更事件；若你在外部网页端或手机 115 App 直接操作了远端网盘文件，CD2 未感知到远端变动前不会主动下发推送，此时仍需依赖定时任务或手动一键「扫库」兜底。

---

## 相关页面

- [存储源与联合书库](/guide/storage-and-libraries)
- [存储源管理](/manual/admin/sources)
- [书库管理与定时流水线](/manual/admin/libraries)
- [命令行参数与环境变量](/reference/cli-and-env)
- [v4.12.0 更新日志](/changelog/v4.12.0)
- [v4.11.0 更新日志](/changelog/v4.11.0)
- [v4.10.0 更新日志](/changelog/v4.10.0)
- [v4.9.0 更新日志](/changelog/v4.9.0)
- [v4.8.0 更新日志](/changelog/v4.8.0)
- [v4.7.2 更新日志](/changelog/v4.7.2)
- [v4.6.0 更新日志](/changelog/v4.6.0)
- [v4.5.1 更新日志](/changelog/v4.5.1)
