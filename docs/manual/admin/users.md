---
title: 多用户分权与管理
description: MangaAlpha 1 主管理员 + N 普通用户角色模型、书库白名单 fail-closed 授权、NSFW 双重访问开关以及账号级数据与凭证隔离机制。
---

# 多用户分权与管理

<PageMetaBar role="主管理员" entry="/admin" since="v2.0.0" />

MangaAlpha 采用 **1 主管理员 + N 普通用户** 的强鉴权分权架构，适合家庭共享或小型私人阅读群体在同一个服务端上隔离管理阅读权限、收藏与客户端设备。

## 角色模型与权限边界

| 能力范围 | 主管理员 | 普通用户 |
| --- | --- | --- |
| 首次初始化账号创建 | 通过 `/setup` 或 `FK115_ADMIN_*` 环境变量创建，完成后锁定 | 不支持公开自助注册，仅由主管理员在后台创建与启用 |
| 修改用户名 | — | 禁止普通用户自行修改用户名 |
| 管理后台（`/admin` 与 `/admin/api/*`） | 完全访问 | 被 `requireAdmin` 强制拦截并返回 `403` |
| 存储源、书库、刮削、任务与诊断日志 | 完全管理 | 禁止访问 |
| 明文加密归档密码本查看/清空 | 仅主管理员可查看与清空 | 禁止查看（仅可在阅读器解锁并按目录自动复用） |
| 系统设置与 Kobo 转换队列（`/admin/api/kobo/queue`） | 完全读写与监控 | 禁止访问 |
| AI Agent API（`/api/agent/v1/*`） | 仅管理员签发的 API Key 可调用 | 禁止调用 |
| 个人设置与设备（`/account`、`/admin/api/me/*`、`/admin/api/kobo-send/*`） | 支持（按自身账号隔离） | 支持（按 `UserScope` 严格隔离自身数据） |

<ThemedShot id="admin-users" caption="「用户管理」标签页展示主管理员与普通读者账号列表、书库访问范围、NSFW 权限状态、活跃会话/Key 数量与快捷操作。" />

## 按用户授权书库白名单

管理员可在「管理后台 → 用户与安全」中为每位普通用户单独勾选允许访问的顶层书库白名单：

- **Strict fail-closed 策略**：若普通用户的书库白名单为空，所有书架、检索、详情、封面与客户端接口均返回空结果或 `404`/`403`，**绝不默认暴露任何书库**。
- **隐藏书库叠加隔离**：管理员在书库管理中设为隐藏（`enabled = 0`）的书库，即使位于某用户的白名单内，也会在前台书架、Komga API、OPDS 与阅读器直链中统一返回 `404`。
- **联合书库子库隔离**：作为联合书库物理层的子库默认对前台隐藏，用户仅直接访问合并后的逻辑联合书库（在联合书库内产生的阅读进度会按系统规则双向回写至对应物理副本）。
- **上游三层远端挂载授权（`v4.10.0` 新增）**：当本机作为上游向另一台 MangaAlpha 实例提供 `remote_ma` 挂载时，需先在「系统设置」开启全局总开关（默认关闭，关闭时 `/api/v1/mount/*` 硬返回 `403 REMOTE_MOUNT_DISABLED`；开启时提示下游将整库同步获准物理库的目录元数据，且主管理员账号开启后默认可导出自身物理书库）。普通子账号默认 **`can_mount = 0`（Fail-Closed）**，仅在管理员于「用户管理」的书库白名单中为对应书库双勾选「允许访问」与「允许远端挂载（`can_mount`）」后，下游才可使用该子账号的 API Key 导出目录快照（自动继承相同的书库范围与 NSFW 过滤边界）；物理书库卡片底部同步提供只读反向权限透视徽章（实际授权仍在「用户管理」统一维护，绝不设第二套冲突开关）。
- **下游远端书库子账号分配边界（`v4.10.0` 新增）**：作为下游实例时，同族 **`remote_ma` 书库严格仅限下游主管理员可见**（在用户书库白名单弹窗中隐藏/置灰且后端跨 `all_libraries`、检索、OPDS 与 Kobo 全面拦截，防止未经上游许可越权二次分发）；自建的 **`suwayomi` 书库**则允许管理员按需勾选授权给下游普通子账号访问。

<ThemedShot id="admin-user-create" caption="点击「+ 新建普通用户」可在弹窗中设置用户名、初始密码，并勾选「全部可见书库」或「仅允许指定书库」及 NSFW 访问授权。" />

## NSFW 访问权限双重控制

MangaAlpha 对 NSFW 作品采用**管理员授权 + 用户个人视图**双开关控制（`EffectiveShowNSFW()`）：

1. **管理员授权开关（`allow_nsfw`）**：主管理员决定某位普通用户是否拥有查看 NSFW 作品的资格；未勾选 `allow_nsfw` 时，该用户无法在任何页面、检索或客户端中开启或看到 NSFW 条目。
2. **个人视图开关（`show_nsfw`）**：拥有权限的用户（含主管理员）默认仍隐藏 NSFW，需主动在个人账号设置（`/account`）开启「显示 NSFW 内容」后，当前会话、OPDS、Komga 与原生客户端才会显示相应条目（满足 `allow_nsfw = 1 && show_nsfw = 1`）。
3. **跨层安全隔离**：
   - Bangumi NSFW 授权搜索与封面拉取受 5 道防泄露防线保护，先校验用户 `UserScope` 再访问上游，且封面强制 `Cache-Control: private, no-store`；
   - 未带作用域 `?u=<userId>&v=<coverVer>` 或开启 NSFW 显示的账号请求受保护真实封面时，返回 `private, no-cache` + `ETag`（确保权限被管理员收回后立即失效，不从浏览器磁盘缓存泄漏）。

## 多用户数据、设备与凭据隔离

所有业务逻辑均通过 `database.UserScope` 执行按 `user_id` 的硬隔离，不同账号之间互不干扰：

- **阅读与书单数据**：单册阅读进度、90 天进度重置墓碑（`book_read_progress_tombstones`）、阅读历史时间线（`/history`）、收藏夹（`/collections`）、阅读列表（`/readlists`）完全按账号独立存储。
- **端内偏好与省流设置**：网页阅读器设置、官方 Android 原生阅读器配置（常规 `android.reader.*` 与电纸书 `android.reader.eink.*` 命名空间）及个人省流开关（`users.low_bandwidth_mode`）按账号隔离。
- **设备与 Kobo 配额**：电纸书设备登记表（`user_devices`）、Kobo 同步设备及令牌（`kobo_devices`）、`/kobo-send` 上传电子书与 `5 GiB` 默认用户配额（`kobo_uploads`）完全按用户隔离。
- **Bangumi 追踪与油猴脚本**：每个账号可独立绑定个人 Bangumi OAuth / PAT 账号进行单向卷/话进度追踪，以及生成专属油猴脚本配对凭据（OAuth 刷新与借用逻辑严格限定隔离边界）。
- **切号防错写校验**：SPA 与内置阅读器发出的状态变更请求附带 `X-FK115-User-Id` 请求头，防止同浏览器切换账号后将阅读进度或配置错写到旧账号下（不匹配返回 `409`）。

## 认证凭据、API Key 与会话安全

- **密码哈希与防爆破**：用户密码使用 `argon2id` 哈希存储（受并发信号量上限控制防 OOM DoS，无效用户名执行等耗时校验防枚举）；登录与 HTTP Basic Auth 内置双层（Per-IP + Per-Account）失败限流与渐进退避。
- **无明文令牌存储**：浏览器 Session Cookie（`fk115_session` / `KOMGA-SESSION`，`HttpOnly` + `SameSite=Lax`，可信反代 HTTPS 下自动启用 `Secure`）、`X-API-Key` / `Authorization: Bearer` 与 Kobo 设备同步令牌（`/kobo/{token}/...`）在 SQLite 中均仅存 `SHA-256` 摘要。
- **密码重置与账号停用联动**：在后台重置某用户密码时，系统会自动吊销该用户的其他活跃会话与旧 API Key；停用账号会即时拒绝其关联的 `/kobo/{token}/...` 设备同步与所有 API 访问。

## 相关页面

- [个人资料与 NSFW 开关](/manual/account/profile-and-nsfw)
- [API Key 与 Bangumi 追踪](/manual/account/api-and-bangumi)
- [安全模型与脱敏边界](/reference/security)
- [第三方 Komga 客户端接入](/clients/third-party)
- [管理后台概览](/manual/admin/overview)
