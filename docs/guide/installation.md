---
title: "安装与首次启动"
description: "在 Windows、Linux、macOS、Docker 或源码环境部署 MangaAlpha v4.10.0，并完成首次管理员账号初始化。"
---

# 安装与首次启动

<PageMetaBar role="管理员 / 部署者" entry="mangaalpha / docker run" since="v3.7.0" />

MangaAlpha 为纯 Go（`CGO_ENABLED=0`）单文件产物，无任何外部数据库或系统运行时依赖。你可以根据运行环境选择以下四种部署方式之一。

::: tip 官方加速直链（`dl.malpha.cc`）+ GitHub Releases 双源下载与 `Ed25519` 离线验签
- **双渠道下载**：所有官方安装包均提供 **官方加速直链**（`dl.malpha.cc`，国内与全球免代理直连）与 **GitHub Releases 官方源兜底**，可按网络环境任选其一；最新版本元数据可查询 [`https://dl.malpha.cc/releases/latest.json`](https://dl.malpha.cc/releases/latest.json)。
- **离线 `Ed25519` 验签与校验**：版本目录同址提供 [`SHA256SUMS`](https://dl.malpha.cc/releases/latest/SHA256SUMS) 与 `Ed25519` 离线签名 [`SHA256SUMS.sig`](https://dl.malpha.cc/releases/latest/SHA256SUMS.sig)（`v4.10.0+` 起随发布产物提供，绑定仓库与精确版本号防止跨版本降级重放），下载后可离线核对完整性。
- **托管范围声明**：`dl.malpha.cc` **仅托管 MangaAlpha 官方自有服务端包、双签名 Android APK 与官方 KOReader 插件**（严格文件白名单，单文件 `<= 160 MiB`），绝不包含任何第三方大型离线标签数据库或社区归档包。
:::

## 方式一：Windows 下载即用

1. 下载 Windows 桌面便携包（`x86_64`）并解压到独立目录（例如磁盘空间充足的非系统盘文件夹）：
   - **官方加速直链（免代理直连）**：按版本号下载 `https://dl.malpha.cc/releases/v4.10.0/mangaalpha_v4.10.0_windows_amd64.zip`（或按 [`latest.json`](https://dl.malpha.cc/releases/latest.json) 指向的 `https://dl.malpha.cc/releases/latest/mangaalpha_v<X.Y.Z>_windows_amd64.zip`）
   - **GitHub Releases 官方源兜底**：前往 [GitHub Releases](https://github.com/xJogger/MangaAlpha/releases/latest)（当前稳定版 [v4.10.0](https://github.com/xJogger/MangaAlpha/releases/tag/v4.10.0)）下载 `mangaalpha_v<X.Y.Z>_windows_amd64.zip`
   - **完整性校验**：同目录提供 `SHA256SUMS` 与 `SHA256SUMS.sig`（`Ed25519` 离线签名），可用 `certutil -hashfile <压缩包> SHA256` 比对摘要或使用官方 `releasesign verify` 离线验签。
2. 双击运行 **`mangaalpha.exe`**：
   - 程序以无控制台窗口模式启动并常驻系统托盘，默认自动在浏览器打开 `http://127.0.0.1:25600/` 引导首次管理员设置。
   - 单击托盘小鱼图标可随时打开网页书架；右键托盘菜单可快捷进入管理后台、打开数据目录、查看运行日志（`mangaalpha.log`）或安全退出服务。
   - 若需要作为命令行进程或配合 Windows 服务管理工具运行，可附加 `--no-tray` 参数禁用托盘图标。

::: info Windows 默认数据目录策略（v3.7.0+）
在未显式传入 `--data-dir` 或 `FK115_DATA_DIR` 时：
- **全新安装**：优先在 `mangaalpha.exe` 同级目录创建并使用 `<exeDir>\data`（避免长期占用 C 盘系统分区空间）；若安装目录不可写（例如置于 `C:\Program Files\` 下）或处于临时目录，则自动回退至 `%LOCALAPPDATA%\fake-komga-115\data`。
- **老版本覆盖升级**：若旧版 C 盘目录 `%LOCALAPPDATA%\fake-komga-115\data` 中已存在主数据库 `fake-komga-115.db` 且 `<exeDir>\data` 尚无主库，程序会自动沿用旧目录以确保零数据丢失。若 `<exeDir>\data` 已存在主库但目录权限异常，程序将明确报错而不会静默切换数据库。

如需将旧版 C 盘数据迁出至便携目录，请参考 [升级与数据目录迁移](/guide/upgrade-and-migration)。
:::

---

## 方式二：Linux / macOS 单二进制运行

1. 下载对应系统与架构的单二进制压缩包（支持 `linux` / `darwin` × `amd64` / `arm64`）并解压得到 `mangaalpha`：
   - **官方加速直链（免代理直连）**：`https://dl.malpha.cc/releases/v4.10.0/mangaalpha_v4.10.0_<os>_<arch>.tar.gz`（亦可从 `https://dl.malpha.cc/releases/latest/mangaalpha_v<X.Y.Z>_<os>_<arch>.tar.gz` 获取最新版本，最新版本号见 [`latest.json`](https://dl.malpha.cc/releases/latest.json)）
   - **GitHub Releases 官方源兜底**：前往 [GitHub Releases](https://github.com/xJogger/MangaAlpha/releases/latest)（当前稳定版 [v4.10.0](https://github.com/xJogger/MangaAlpha/releases/tag/v4.10.0)）下载对应 `mangaalpha_v<X.Y.Z>_<os>_<arch>.tar.gz`
   - **完整性校验**：同目录下载 `SHA256SUMS` 与 `SHA256SUMS.sig`（`Ed25519` 离线签名），可执行 `sha256sum -c --ignore-missing SHA256SUMS` 校验文件摘要，或通过官方 `releasesign verify` 完成离线公钥验签。
2. 赋予执行权限并启动：

```bash
chmod +x mangaalpha
./mangaalpha
```

Linux / macOS 未指定 `--data-dir` 时默认使用当前工作目录下的 `./data`。若通过 `systemd` 或后台服务托管，**强烈建议显式传入绝对路径**：

```bash
./mangaalpha --data-dir /var/lib/mangaalpha
```

---

## 方式三：Docker / Docker Compose 部署

官方推荐统一使用品牌同名多架构镜像 **`xjogger/mangaalpha`**（包含 `linux/amd64` 与 `linux/arm64` 双架构）；历史镜像名 `blacktal/fake-komga-115` 会继续同步推送完全一致的构建产物，容器入口、`FK115_*` 环境变量及默认数据卷路径 `/data` 均保持 100% 向后兼容。

### 使用 `docker run`

若需读取宿主机本地磁盘或宿主机已挂载的 SMB 共享目录（例如 `/share/manga`），将其以 `:ro` 只读模式挂载进容器即可：

```bash
docker run -d \
  --name mangaalpha \
  --restart unless-stopped \
  -p 25600:25600 \
  -v mangaalpha-data:/data \
  -v /share/manga:/manga:ro \
  -e TZ=Asia/Shanghai \
  xjogger/mangaalpha:v4.10.0
```

### 使用 `docker-compose.yml`

```yaml
services:
  mangaalpha:
    image: xjogger/mangaalpha:v4.10.0
    container_name: mangaalpha
    restart: unless-stopped
    ports:
      - "25600:25600"
    environment:
      TZ: Asia/Shanghai
      FK115_HOST: 0.0.0.0
      FK115_PORT: "25600"
      FK115_DATA_DIR: /data
      FK115_OPEN_BROWSER: "false"
    volumes:
      - mangaalpha-data:/data
      # 若需要挂载宿主机漫画目录，取消下行注释：
      # - /share/manga:/manga:ro

volumes:
  mangaalpha-data:
```

启动容器：

```bash
docker compose up -d
```

::: tip 旧镜像 `blacktal/fake-komga-115` 老用户平滑切换
`blacktal/fake-komga-115` 会继续同步接收相同版本的多架构镜像推送。老用户切换到 `xjogger/mangaalpha` 时，只需保持原有的宿主机数据目录或命名卷挂载不变（即保留 `-v fake-komga-115-data:/data`，切勿新建空白卷覆盖 `/data`），即可零数据丢失无缝过渡。
:::

::: warning 公网或同机反向代理建议
若该容器仅由同机反向代理转发而不直接对局域网暴露，建议将 `ports` 收紧为 `"127.0.0.1:25600:25600"`；若反向代理与 MangaAlpha 位于同一 Docker 网络，甚至可移除 `ports` 并直接转发到 `http://mangaalpha:25600`。
:::

---

## 方式四：从源码构建

完整构建（含内置 Suwayomi 阅读器前端静态包与 `tsc --noEmit` 类型校验）需要：
- Go `1.26+`
- Node.js `24+`
- Python 3
- `pnpm`（或启用 `corepack`）

```bash
git clone https://github.com/xJogger/MangaAlpha.git
cd MangaAlpha
make build
./mangaalpha
```

---

## 首次启动与管理员初始化

首次启动且数据库尚未创建管理员时，所有业务页面会重定向至 `/setup`，接口返回 `401 SETUP_REQUIRED`。

1. **网页交互初始化**：打开 `http://127.0.0.1:25600/`，设置主管理员用户名与强密码后，`/setup` 与 `/api/v1/claim` 接口将**永久锁定**。
2. **无人值守初始化（推荐公网部署使用）**：在首次启动容器或二进制前预设以下两个环境变量，服务将在数据库为空时自动创建主管理员并立即锁定注册入口，消除公网服务上线瞬间的抢注窗口：

```bash
FK115_ADMIN_USERNAME=your_admin_name
FK115_ADMIN_PASSWORD=your_strong_password
```

初始化完成后，这两个环境变量在后续重启时会被忽略，可以从配置中安全移除。

<ThemedShot id="web-setup" caption="首次启动时的管理员初始化页面（/setup）：创建首位主管理员后，初始化入口即永久锁定。" />

- **① 管理员用户名输入框**：填写首位主管理员账号名称（2-64 个字符），下方需输入并确认至少 8 位的登录密码。
- **②「完成初始化并进入书架」按钮**：校验密码并写入管理员账号后自动跳转进入书架。

---

## 常用命令行参数与环境变量

| 参数 | 环境变量 | `v3.7.0` 默认值 | 说明 |
| --- | --- | --- | --- |
| `--host` | `FK115_HOST` | `0.0.0.0` | HTTP 监听地址（配合反代建议设为 `127.0.0.1`） |
| `--port` | `FK115_PORT` | `25600` | HTTP 监听端口 |
| `--data-dir` | `FK115_DATA_DIR` | Windows: 优先 `<exeDir>\data`（已有 C 盘旧库沿用旧目录，无写权限回退 `%LOCALAPPDATA%\fake-komga-115\data`）<br>Linux / macOS: `./data`<br>Docker: `/data` | SQLite 主库、Bangumi 索引、扩展元数据、封面与缓存目录 |
| `--open-browser` | `FK115_OPEN_BROWSER` | Windows: `true` / 其他: `false` | 启动后是否自动打开默认浏览器 |
| `--no-tray` | `FK115_NO_TRAY` | `false` | 仅 Windows 生效：禁用系统托盘图标，以无界面后台模式运行 |
| `--trusted-proxies` | `FK115_TRUSTED_PROXIES` | 默认信任本机回环与常见私网段 | 逗号分隔的可信反代 IP/CIDR 或预设词（支持 `default`、`cloudflare`，传 `none` 禁用） |
| `--version` | — | — | 打印版本号并退出 |
| — | `FK115_ADMIN_USERNAME` | — | 仅首次未初始化时生效的主管理员用户名 |
| — | `FK115_ADMIN_PASSWORD` | — | 仅首次未初始化时生效的主管理员密码 |

完整参数细节可参阅 [CLI 与环境变量参考](/reference/cli-and-env)。

---

## 下一步

- 需要通过域名在公网访问：继续阅读 [公网反向代理与 HTTPS](/guide/reverse-proxy)
- 准备连接 115、本地/SMB 或 WebDAV：继续阅读 [存储源与联合书库](/guide/storage-and-libraries)
