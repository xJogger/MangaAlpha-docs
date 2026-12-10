---
title: "实验进阶：Kobo 离线兼容与 kobopatch"
description: "面向具备救砖能力用户的实验性说明：对比常规 Kobo api_endpoint 同步与进阶离线兼容方案（malpha.cc 等长兼容域名、自建 Nginx/Worker 兼容服务与 kobopatch libnickel.so.1.0.0.yaml 示例）。"
---

# 实验进阶：Kobo 离线兼容与 `kobopatch`

<PageMetaBar role="进阶用户 / 管理员" entry="/account#kobo · Kobo eReader.conf" since="v3.7.0 (实验性)" />

::: danger 高风险免责声明（未经真机实测）
1. 本页说明的 **`kobopatch` 固件补丁**与 **`malpha.cc` 等长兼容域名**均属于**可选进阶功能**，**尚未经过全系列 Kobo 固件与硬件真机实测**（自 `v4.2.0` 起，`/account#kobo` 已移除旧版在线 YAML 表单，统一引导至本教程页面阅读风险说明与操作步骤）。
2. 对 Kobo 固件核心二进制（`libnickel.so.1.0.0`）执行原地补丁存在**无法开机、无限重启、变砖及设备数据丢失风险**；不同固件版本（`4.x.xxxxx`）的字符串布局与解析逻辑均可能变化，**切勿将某一固件的补丁用于其他版本**。
3. **常规 Kobo 无线书库同步只需修改 `Kobo eReader.conf` 中的 `api_endpoint`，完全无需开启离线兼容桩或刷写固件补丁**。
4. 以下进阶内容**仅限已完整备份设备数据、下载对应原厂固件且具备真机救砖 / 重刷原厂固件能力的用户自担风险尝试**！
:::

---

## 两条同步路径如何选择

| 路径 | 适用前提 | 改动位置 | 风险等级 |
| --- | --- | --- | --- |
| **路径一：普通方式（推荐）** | 设备已完成官方激活登录，且同步时可以直连 Kobo 官方辅助服务 | 仅修改 `.kobo/Kobo/Kobo eReader.conf` 的 `api_endpoint` | 低（纯配置修改，可随时恢复） |
| **路径二：进阶实验方式** | 设备处于无法或不想访问 Kobo 官方辅助接口的离线/受限环境，同步时频繁报“无法联网”或弹出官方登录 | 需在自建/托管兼容服务基础上配合 `kobopatch` 修改同版本固件 `libnickel.so.1.0.0` | **高（涉及固件二进制修补，存在变砖风险）** |

---

## 一、路径一：普通方式（直连 Kobo 官方，无需补丁）

如果你只是希望把 MangaAlpha 上的漫画和 EPUB 同步到 Kobo 阅读，**绝大多数场景只需走此路径**：

1. 让 Kobo 连接可访问官方服务的网络，完成**首次开机激活与官方账号登录**；
2. 通过 USB 连接电脑，先完整备份 `.kobo/KoboReader.sqlite` 与 `.kobo/Kobo/Kobo eReader.conf`；
3. 保持后台 `kobo_offline_compat_enabled` 为默认开启（`v4.1.0+` 起默认开启，由 MangaAlpha 本机自给自足处理初始化模板与辅助接口，无需额外补丁；如希望所有辅助请求直连 Kobo 官方，可在系统设置随时切回 `false`）；
4. 仅在 `.kobo/Kobo/Kobo eReader.conf` 的 `[OneStoreServices]` 段写入 [Kobo 无线同步](/manual/account/kobo-sync) 生成的 `api_endpoint`：

```ini
[OneStoreServices]
api_endpoint=https://manga.example.com/kobo/<你的设备令牌>
```

5. 安全弹出设备并在 Kobo 点击同步即可。

---

## 二、路径二：进阶实验方式（离线兼容与 `kobopatch`）

### 实验背景与重要前提

即便修改了 `api_endpoint`，部分 Kobo 固件在点击同步时仍会额外校验：
1. **初始化 JSON 下发的辅助域名**：如 `storeapi.kobo.com`、`oauth.kobo.com`、`auth.kobo.com` 等（可在开启管理员实验开关 `kobo_offline_compat_enabled` 后，配合兼容服务端或反代 `sub_filter` 改写为兼容地址）；
2. **固件二进制写死的 6 条联网与升级 URL**：位于 `libnickel.so.1.0.0` 内部，无法通过 `api_endpoint` 或服务器返回值修改，必须由 `kobopatch` 按**字节长度完全一致**的原则进行原地替换。

::: warning 必须先完成的准备与备份
- **无法替代首次激活**：本实验方案不模拟首次开机激活或真实 Kobo 账号注册登录，设备**必须先完成一次官方首次激活并保持登录状态**。
- **动手前至少完整备份以下内容**：
  1. `.kobo/Kobo/Kobo eReader.conf`；
  2. `.kobo/KoboReader.sqlite`（Kobo 本地数据库）；
  3. 当前设备精确对应版本的原厂 `KoboRoot.tgz` 固件压缩包及原始 `libnickel.so.1.0.0`；
  4. MangaAlpha 服务器配置与设备同步链接。
:::

### 两种兼容服务方案

实施离线兼容时，可选择以下任一后端承载非核心辅助接口（联网检测 `/buildinfo.xml`、`/version`、`UpgradeCheck`、OIDC/OAuth 占位及空操作 Store API）：

1. **方案 A：自建 Nginx / Cloudflare Worker 兼容服务器**
   - 完整 Nginx 模板与实施笔记可参考开源实验模板仓库：[**`xJogger/kobo-komga-selfhosted-sync`**](https://github.com/xJogger/kobo-komga-selfhosted-sync)（内含 `nginx_komga.conf`、`nginx_kobo.conf`、`nginx_kobo_locations.inc` 及 `libnickel.so.1.0.0.yaml` 参考模板）；
   - 自建域名若与官方域名长度不同，须自行设计子域名或路径填充（如 `buildinf.xml`、`00001.0`），确保 `Find` 与 `Replace` 字节数完全相同，并在 `nginx_komga.conf` 设置 `proxy_set_header Accept-Encoding "";` 与带边界的 `sub_filter`（先匹配 `oauth.kobo.com`，避免裸替换 `auth.kobo.com` 误伤）。
2. **方案 B：使用 `malpha.cc` 托管的 4 个零魔改等长兼容域名（实验性）**
   - 若不想单独申请和折腾补齐字节长度的多个子域名，实验向导提供了 4 个与 Kobo 官方域名**字符长度严格相等**的托管兼容域名：
     - `kb.malpha.cc`（`12` 字节，对应 `www.kobo.com`）
     - `koboapi.malpha.cc`（`17` 字节，对应 `api.kobobooks.com`）
     - `kobo-upgrade.malpha.cc`（`22` 字节，对应 `api.ereaderupgrade.com`）
     - `kobo-upgrades.malpha.cc`（`23` 字节，对应 `api.ereaderupgrades.com`）
   - 因为域名部分字节数一模一样，后续路径 `/buildinfo.xml` 与 `/1.0/UpgradeCheck/%1/%2/%3/%4/%5` **无需任何魔改补齐**。

### `malpha.cc` 兼容域名精确字节数对照表

`kobopatch` 的 `FindReplaceString` 属于二进制原地覆盖，替换前后**必须一字节不差**：

| 原始固件写死字符串 | `malpha.cc` 等长替换字符串 | 等长字节 | 域名长度对照 |
| --- | --- | --- | --- |
| `http://www.kobo.com/buildinfo.xml` | `http://kb.malpha.cc/buildinfo.xml` | `33` = `33` | `www.kobo.com` (`12`) → `kb.malpha.cc` (`12`) |
| `http://api.ereaderupgrade.com` | `http://kobo-upgrade.malpha.cc` | `29` = `29` | `api.ereaderupgrade.com` (`22`) → `kobo-upgrade.malpha.cc` (`22`) |
| `http://api.ereaderupgrades.com` | `http://kobo-upgrades.malpha.cc` | `30` = `30` | `api.ereaderupgrades.com` (`23`) → `kobo-upgrades.malpha.cc` (`23`) |
| `https://api.ereaderupgrade.com` | `https://kobo-upgrade.malpha.cc` | `30` = `30` | `api.ereaderupgrade.com` (`22`) → `kobo-upgrade.malpha.cc` (`22`) |
| `https://api.ereaderupgrades.com` | `https://kobo-upgrades.malpha.cc` | `31` = `31` | `api.ereaderupgrades.com` (`23`) → `kobo-upgrades.malpha.cc` (`23`) |
| `https://api.kobobooks.com/1.0/UpgradeCheck/%1/%2/%3/%4/%5` | `https://koboapi.malpha.cc/1.0/UpgradeCheck/%1/%2/%3/%4/%5` | `57` = `57` | `api.kobobooks.com` (`17`) → `koboapi.malpha.cc` (`17`) |

---

## 三、完整 `kobopatch` 打补丁与刷包步骤（可选进阶）

以下步骤仅适用于确有屏蔽官方固件硬编码域名需求的进阶用户；开始前请务必先完成上方全部备份：

1. **核对设备精确固件版本**：在 Kobo 设备进入「设置 → 设备信息」记录完整 3 段固件版本号（例如 `4.38.23171`），同时确认机器型号代号（如 Clara BW / Libra Colour / Forma 等）。
2. **下载同版本原厂固件与对应 `kobopatch` 工具包**：
   - 从 Kobo 固件归档下载与本机**完全一致版本号**的原厂固件压缩包（`kobo-update-4.x.xxxxx.zip`，内含 `KoboRoot.tgz`）；
   - 下载对应固件版本的 `kobopatch` 发行包（版本不匹配绝不可强刷）。
3. **编辑 `src/libnickel.so.1.0.0.yaml` 并启用所需条目**：将下方模板加入 `kobopatch` 的 `src/libnickel.so.1.0.0.yaml`，按需将确认要替换的条目改为 `Enabled: yes`（`Find` 与 `Replace` 必须保持**一字节不差**）。
4. **本地构建生成补丁 `KoboRoot.tgz`**：运行 `kobopatch` 构建脚本（如 `./kobopatch.sh` 或 `kobopatch.bat`），仔细检查构建日志中每一条启用补丁均为 `applied`、无报错无警告，取得 `out/KoboRoot.tgz`。
5. **刷入设备并安全重启**：通过 USB 连接 Kobo，将 `out/KoboRoot.tgz` 复制到设备根目录的 `.kobo/` 文件夹内（切勿自行解压），在电脑端**安全弹出设备**后拔线，等待 Kobo 自动重启应用补丁完成即可。

### `libnickel.so.1.0.0.yaml` 示例（默认全部 `Enabled: no`）

下例将所有补丁条目默认置为 `Enabled: no` 防止误刷。实际使用前必须在**完全一致的原厂固件版本**对应的 `kobopatch` 环境中逐项核对构建日志，确认每条字符串在当前 `libnickel.so.1.0.0` 中的唯一性与字节等长后再按需启用：

<ThemedShot id="web-kobo-patch-wizard" caption="管理后台 Kobo 设备配置与离线补丁参考示例（v4.2.0 起 /account#kobo 已精简为本教程引导入口，避免直接在界面误操作生成过时配置）。" />

```yaml
# 实验性示例模板：默认全部禁用（Enabled: no）
# 必须先完整备份设备数据及同版本原厂固件，自担风险评估后再手动启用

Replace Kobo BuildInfo URL:
  - Enabled: no
  - FindReplaceString:
      Find: "http://www.kobo.com/buildinfo.xml"
      Replace: "http://kb.malpha.cc/buildinfo.xml"

Replace Kobo Upgrade HTTP URL:
  - Enabled: no
  - FindReplaceString:
      Find: "http://api.ereaderupgrade.com"
      Replace: "http://kobo-upgrade.malpha.cc"

Replace Kobo Upgrades HTTP URL:
  - Enabled: no
  - FindReplaceString:
      Find: "http://api.ereaderupgrades.com"
      Replace: "http://kobo-upgrades.malpha.cc"

Replace Kobo Upgrade HTTPS URL:
  - Enabled: no
  - FindReplaceString:
      Find: "https://api.ereaderupgrade.com"
      Replace: "https://kobo-upgrade.malpha.cc"

Replace Kobo Upgrades HTTPS URL:
  - Enabled: no
  - FindReplaceString:
      Find: "https://api.ereaderupgrades.com"
      Replace: "https://kobo-upgrades.malpha.cc"

Replace Kobo UpgradeCheck URL:
  - Enabled: no
  - FindReplaceString:
      Find: "https://api.kobobooks.com/1.0/UpgradeCheck/%1/%2/%3/%4/%5"
      Replace: "https://koboapi.malpha.cc/1.0/UpgradeCheck/%1/%2/%3/%4/%5"
```

---

## 四、关键核对边界与回退方式

1. **绝不把真实书库同步转到兼容服务**：`/kobo/<token>/v1/library/sync`、`thumbnail` 与 `download` 必须始终由你的 MangaAlpha 实例处理，兼容端点仅负责官方辅助接口的空操作/最小合法响应。
2. **后台开关默认状态（v4.1.0+）**：`kobo_offline_compat_enabled` 自 `v4.1.0` 起默认开启（`true`），负责在 `/v1/initialization` 阶段下发完整兼容模板并由本机处理辅助端点；若希望完全交由 Kobo 官方辅助服务，可在 [系统设置](/manual/admin/settings) 随时关闭。
3. **固件升级后必须重审**：每次 Kobo 升级系统固件后，官方写死字符串、返回格式与二进制偏移都可能变化，升级前应撤销补丁或准备重新匹配新固件重制补丁。
4. **异常回退步骤**：若打完补丁出现无法同步、反复弹登录或界面异常，请**重刷相同版本的原厂 `KoboRoot.tgz` 固件**覆盖恢复原始 `libnickel.so.1.0.0`，并将之前备份的 `.kobo/KoboReader.sqlite` 与 `.kobo/Kobo/Kobo eReader.conf` 还原回设备。
5. **参考资料**：完整 Nginx 配置样例与端点故障排查笔记见 [`xJogger/kobo-komga-selfhosted-sync`](https://github.com/xJogger/kobo-komga-selfhosted-sync)。
