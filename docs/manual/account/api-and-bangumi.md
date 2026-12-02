---
title: "API Key、Bangumi 追踪与油猴脚本"
description: "在 MangaAlpha 个人中心（/account）管理个人 API Key、配置 Bangumi OAuth 2.0 单向进度追踪器（含完读门槛与双进度），以及安装永久无密钥油猴脚本。"
---

# API Key、Bangumi 追踪与油猴脚本

<PageMetaBar role="所有已登录用户" entry="/account · /bgm/{subjectID}" since="v3.0+ (v3.6.0 增强)" />

在 `/account` 页面中，每位用户均可独立管理自己的接口访问凭证、Bangumi 进度追踪授权以及浏览器 `bgm.tv` 联动脚本。

---

## 一、个人 API Key 管理

### 1. 创建、使用与吊销

- **创建与展示**：在 `/account` 的 API Key 区域创建个人密钥并填写备注（主管理员还可在 `/admin?tab=security` 集中管理或配合 [AI Agent 一键授权流](/reference/agent-api) `/agent-auth/<requestId>` 签发）。明文 Key 仅在创建瞬间展示一次，数据库内仅存储 **`SHA-256(key)`** 摘要。
- **携带方式**：请求 Komga 兼容接口或第三方工具时支持两种标准认证头：

```http
Authorization: Bearer fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

或：

```http
X-API-Key: fk115_xxxxxxxxxxxxxxxxxxxxxxxx
```

- **权限边界与自动吊销**：个人 API Key 严格继承对应账号的 `UserScope`（书库白名单与 NSFW 授权），普通用户的 Key 访问 `/admin/api/*` 或 `/api/agent/v1/*` 会被 `requireAdmin` 拦截返回 `403`。修改或重置登录密码时，旧的个人 API Key 会自动全部吊销；也可随时在 `/account` 手动一键吊销单个密钥。

<ThemedShot id="web-account-api" caption="账号设置页（/account）集中展示阅读客户端接入地址、Bangumi 浏览器油猴脚本配对入口、个人 API Key 管理区与 Bangumi 进度追踪器。" />

---

## 二、Bangumi OAuth 2.0 单向进度追踪器

在 `/account` 绑定个人 Bangumi 账号（支持 OAuth 2.0 授权及令牌自动续期，也支持个人访问令牌 PAT）后，MangaAlpha 可在你读完漫画时自动同步更新 Bangumi 上的进度。所有追踪配置、令牌与同步状态均按账号完全隔离。

### 同步触发规则与双进度维度

| 规则项 | 具体行为 |
| --- | --- |
| **完读门槛** | 只有当某部作品**至少有一卷或一话**被标记为已读完（`completed = true`）后，追踪器才会计算并提交同步；仅翻阅未读完不会误触进度推进 |
| **双进度更新（`vol_status` / `ep_status`）** | 追踪器根据已读完条目识别出的卷号或话号，**分别**同步更新 Bangumi 收藏的卷进度（`vol_status`）与话进度（`ep_status`） |
| **只向前推进** | 同步前分别与 Bangumi 端当前已有的 `vol_status` 与 `ep_status` 对比，仅当本地已读进度更大时才向前更新，绝不覆盖 Bangumi 上更高的记录 |
| **状态查看** | 同步后的卷与话进度状态可在作品详情页与 `/account` 实时查看 |

此外，在作品详情页触发 Bangumi 实时检索时，若当前账号已绑定 Bangumi OAuth / PAT 且满足 `EffectiveShowNSFW()`，可携带个人授权检索并拉取 NSFW 条目及封面。

---

## 三、永久无密钥 Bangumi 油猴脚本配对

MangaAlpha 内置面向 `bgm.tv` 浏览场景的 Tampermonkey / Violentmonkey 油猴脚本生成器：

1. 在 `/account` 找到 **「Bangumi 油猴脚本」** 卡片，点击 **「一键安装油猴脚本」**。
2. 服务端会根据当前访问的协议、域名与端口（公网部署时依赖反代透传的 `Host` 与 `X-Forwarded-Proto`）动态生成脚本，自动填入服务器地址及 `// @connect <域名>` 白名单。
3. **无高权限密钥泄露风险**：生成的脚本内置专属的永久配对标识（而非把你的登录密码或通用 API Key 硬编码进浏览器扩展）。
4. **使用效果**：安装后，在浏览器访问 `bgm.tv` 任意漫画/书籍条目页时，脚本可实时查询你的 MangaAlpha 书库收录状态与阅读进度，并支持一键点击通过 **`/bgm/{subjectID}`** 路由在 MangaAlpha 中直接打开对应作品详情。

::: tip `bgm.tv` 个别条目提示“数据库中没有查询您所指定的条目”？
这是 Bangumi 官网针对部分条目的未登录访问限制，并非书库链接错误。只要在当前浏览器登录一次 `bgm.tv` 账号，重新打开对应链接即可正常查看。
:::
