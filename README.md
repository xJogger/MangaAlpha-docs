# MangaAlpha Docs

MangaAlpha 官方网站与文档中心，访问地址为 [malpha.cc](https://malpha.cc)。本地开发需要 Node.js 20 或以上版本。

```sh
npm ci && npm run docs:dev
npm run check         # 检查导航结构、站内链接和私有路径或 IP
npm run docs:build    # 构建到 docs/.vitepress/dist
npm run docs:preview  # 本地预览构建结果
```

GitHub Actions 会校验并构建发往 `main` 的拉取请求。`main` 上的推送或手动运行成功构建后，会将产物部署到 Cloudflare Pages 项目 `mangaalpha-docs`。在该项目中绑定自定义域名 `malpha.cc`，并在 GitHub 仓库中配置 Secrets `CLOUDFLARE_API_TOKEN` 和 `CLOUDFLARE_ACCOUNT_ID`。

文档截图可用 `python3 tools/docs-capture/run.py --binary mangaalpha --tier core` 重新生成。发行前可用 `check_drift.py` 对照对应版本的 Go 源码校验默认值和命令行选项。环境要求、截图目录和校验命令见 [截图流水线说明](tools/docs-capture/README.md)。
