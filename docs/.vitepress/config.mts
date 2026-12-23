import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { copyFile, mkdir, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import path from 'node:path'
import { defineConfig } from 'vitepress'

const SITE_ORIGIN = 'https://malpha.cc'
const OG_IMAGE_URL = `${SITE_ORIGIN}/og-cover-v2.png`

function prepareLxgwScreenAssets() {
  const require = createRequire(import.meta.url)
  const pkgDir = path.dirname(require.resolve('lxgw-wenkai-screen-webfont/package.json'))
  const rawCss = readFileSync(path.join(pkgDir, 'lxgwwenkaiscreen.css'), 'utf8')
  const fontFiles = new Map<string, string>()

  const rewrittenCss = rawCss
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/url\(['"]?\.\/files\/(lxgwwenkaiscreen-subset-\d+\.woff2)['"]?\)/g, (_match, file: string) => {
      const srcPath = path.join(pkgDir, 'files', file)
      const hash = createHash('sha256').update(readFileSync(srcPath)).digest('hex').slice(0, 8)
      const hashedName = file.replace(/\.woff2$/, `.${hash}.woff2`)
      fontFiles.set(hashedName, srcPath)
      return `url('./${hashedName}')`
    })
    .replace(/\s*\n\s*/g, '')
    .trim()

  const cssHash = createHash('sha256').update(rewrittenCss).digest('hex').slice(0, 8)
  const cssFileName = `lxgwwenkaiscreen.${cssHash}.css`
  return {
    cssFileName,
    cssHref: `/assets/${cssFileName}`,
    cssContent: rewrittenCss,
    fontFiles
  }
}

const lxgwAssets = prepareLxgwScreenAssets()

// VitePress serializes this function for the browser, so keep it self-contained.
function tokenizeSearch(text: string): string[] {
  const pieces = text.split(/((?:--)?[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*)/u)
  const segmenter = typeof Intl.Segmenter === 'function'
    ? new Intl.Segmenter('zh-CN', { granularity: 'word' })
    : undefined
  const tokens: string[] = []

  for (const [index, piece] of pieces.entries()) {
    if (index % 2 === 1) {
      tokens.push(piece)
      continue
    }

    if (segmenter) {
      for (const { segment, isWordLike } of segmenter.segment(piece)) {
        if (isWordLike) tokens.push(segment)
      }
    } else {
      tokens.push(...piece.split(/[^\p{L}\p{N}\p{M}]+/u).filter(Boolean))
    }

    // Share Han bigrams across build and browser even if their word breaks differ.
    for (const run of piece.matchAll(/\p{Script=Han}+/gu)) {
      const characters = Array.from(run[0])
      for (let i = 1; i < characters.length; i++) {
        tokens.push(characters[i - 1] + characters[i])
      }
    }
  }

  return tokens
}

export default defineConfig({
  lang: 'zh-CN',
  title: 'MangaAlpha',
  titleTemplate: ':title · MangaAlpha',
  description: '自托管多源漫画服务器与全平台阅读生态文档中心（兼容 Komga / OPDS / Kobo / 电纸书）',
  cleanUrls: true,
  lastUpdated: true,
  sitemap: { hostname: 'https://malpha.cc' },
  head: [
    ['script', {}, `(()=>{try{const v=localStorage.getItem('ma-font-size');document.documentElement.dataset.maFontSize=(v==='small'||v==='normal'||v==='large'||v==='xlarge')?v:'normal'}catch{document.documentElement.dataset.maFontSize='normal'}})()`],
    ['link', { rel: 'icon', href: '/mangaalpha-icon.png' }],
    ['link', { rel: 'icon', href: '/mangaalpha-icon.png', media: '(prefers-color-scheme: light)' }],
    ['link', { rel: 'icon', href: '/mangaalpha-icon-dark.png', media: '(prefers-color-scheme: dark)' }],
    ['link', { rel: 'preload', href: '/codename-subset.woff2?v=4', as: 'font', type: 'font/woff2', crossorigin: '' }],
    ['link', { rel: 'stylesheet', href: lxgwAssets.cssHref, media: 'print', onload: "this.media='all'", 'data-lxgw-font': '' }],
    ['noscript', {}, `<link rel="stylesheet" href="${lxgwAssets.cssHref}">`],
    ['meta', { name: 'theme-color', content: '#4f8cff' }],
    ['meta', { property: 'og:site_name', content: 'MangaAlpha' }],
    ['meta', { property: 'og:type', content: 'website' }]
  ],
  vite: {
    build: {
      assetsInlineLimit(filePath) {
        if (filePath.endsWith('.woff2')) return false
        return undefined
      }
    },
    plugins: [
      {
        name: 'mangaalpha-lxgw-screen-dev',
        configureServer(server) {
          server.middlewares.use((req, res, next) => {
            const urlPath = req.url?.split('?')[0]
            if (!urlPath?.startsWith('/assets/lxgwwenkaiscreen')) return next()
            if (urlPath === lxgwAssets.cssHref) {
              res.setHeader('Content-Type', 'text/css; charset=utf-8')
              res.end(lxgwAssets.cssContent)
              return
            }
            const fileName = urlPath.slice('/assets/'.length)
            const srcPath = lxgwAssets.fontFiles.get(fileName)
            if (srcPath) {
              res.setHeader('Content-Type', 'font/woff2')
              res.end(readFileSync(srcPath))
              return
            }
            next()
          })
        }
      }
    ]
  },
  transformHead({ pageData, siteData }) {
    const rel = pageData.relativePath.replace(/\\/g, '/')
    const cleanPath = rel === 'index.md'
      ? '/'
      : rel.endsWith('/index.md')
        ? `/${rel.slice(0, -'index.md'.length)}`
        : `/${rel.replace(/\.md$/i, '')}`
    const canonicalUrl = `${SITE_ORIGIN}${cleanPath}`
    const isHome = rel === 'index.md'
    const rawTitle = (pageData.title || '').trim()
    const pageTitle = isHome
      ? 'MangaAlpha · 自托管多源漫画服务器与阅读生态'
      : rawTitle && rawTitle !== 'MangaAlpha'
        ? `${rawTitle} · MangaAlpha`
        : 'MangaAlpha · 自托管多源漫画服务器与阅读生态'
    const fmDesc = typeof pageData.frontmatter?.description === 'string'
      ? pageData.frontmatter.description.trim()
      : ''
    const pageDesc = fmDesc || (pageData.description || '').trim() || siteData.description

    return [
      ['link', { rel: 'canonical', href: canonicalUrl }],
      ['meta', { property: 'og:title', content: pageTitle }],
      ['meta', { property: 'og:description', content: pageDesc }],
      ['meta', { property: 'og:url', content: canonicalUrl }],
      ['meta', { property: 'og:image', content: OG_IMAGE_URL }],
      ['meta', { property: 'og:image:secure_url', content: OG_IMAGE_URL }],
      ['meta', { property: 'og:image:type', content: 'image/png' }],
      ['meta', { property: 'og:image:width', content: '1200' }],
      ['meta', { property: 'og:image:height', content: '630' }],
      ['meta', { property: 'og:image:alt', content: pageTitle }],
      ['meta', { property: 'og:locale', content: 'zh_CN' }],
      ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
      ['meta', { name: 'twitter:title', content: pageTitle }],
      ['meta', { name: 'twitter:description', content: pageDesc }],
      ['meta', { name: 'twitter:image', content: OG_IMAGE_URL }]
    ]
  },
  transformHtml(code) {
    // Prevent Cloudflare Pages from auto-harvesting <link rel="preload..."> into HTTP Link headers on /
    return code.replace(
      /<link\s+(?=[^>]*\brel="(?:preload stylesheet|modulepreload|preload)")(?![^>]*\bdata-cf-no-link\b)/gi,
      '<link data-cf-no-link="" '
    )
  },
  async buildEnd(siteConfig) {
    const assetsDir = path.join(siteConfig.outDir, 'assets')
    await mkdir(assetsDir, { recursive: true })
    await Promise.all([
      writeFile(path.join(assetsDir, lxgwAssets.cssFileName), lxgwAssets.cssContent, 'utf8'),
      ...Array.from(lxgwAssets.fontFiles.entries(), ([hashedName, srcPath]) =>
        copyFile(srcPath, path.join(assetsDir, hashedName))
      )
    ])
  },
  themeConfig: {
    logo: { light: '/mangaalpha-icon.png', dark: '/mangaalpha-icon-dark.png', alt: 'MangaAlpha' },
    siteTitle: 'MangaAlpha',
    nav: [
      { text: '快速上手', link: '/guide/overview', activeMatch: '^/guide/' },
      { text: '功能手册', link: '/manual/bookshelf/home-and-browse', activeMatch: '^/manual/' },
      { text: '客户端生态', link: '/clients/android', activeMatch: '^/clients/' },
      { text: '技术参考', link: '/reference/cli-and-env', activeMatch: '^/reference/' },
      { text: '更新日志', link: '/changelog/v4.9.0', activeMatch: '^/changelog/' },
      { text: '反馈中心', link: '/feedback', activeMatch: '^/feedback' }
    ],
    sidebar: {
      '/guide/': [
        {
          text: '快速上手',
          items: [
            { text: '概述与零隐式拆包', link: '/guide/overview' },
            { text: '安装与首次启动', link: '/guide/installation' },
            { text: '公网反向代理与 HTTPS', link: '/guide/reverse-proxy' },
            { text: '存储源与联合书库', link: '/guide/storage-and-libraries' },
            { text: '实时文件监控与 CD2 订阅', link: '/guide/realtime-watch' },
            { text: '元数据刮削链', link: '/guide/metadata-scraping' },
            { text: '客户端选型指南', link: '/guide/clients-choice' },
            { text: '升级、自升级与搬家', link: '/guide/upgrade-and-migration' },
            { text: '常见问题排查（FAQ）', link: '/guide/faq' }
          ]
        }
      ],
      '/manual/': [
        {
          text: '书架与阅读',
          items: [
            { text: '首页、筛选与分页', link: '/manual/bookshelf/home-and-browse' },
            { text: '作品与单卷详情', link: '/manual/bookshelf/series-and-books' },
            { text: '收藏夹、阅读列表与历史', link: '/manual/bookshelf/collections-and-history' },
            { text: '内置网页阅读器', link: '/manual/bookshelf/web-reader' }
          ]
        },
        {
          text: '个人中心',
          items: [
            { text: '账号偏好与 NSFW 隔离', link: '/manual/account/profile-and-nsfw' },
            { text: '省流模式与原图下载', link: '/manual/account/low-bandwidth' },
            { text: 'API Key 与 Bangumi 追踪', link: '/manual/account/api-and-bangumi' },
            { text: '设备登记与 Web /eink', link: '/manual/account/eink-mode' },
            { text: 'Kobo 同步与发送到 Kobo', link: '/manual/account/kobo-sync' },
            { text: '实验进阶：Kobo 离线与补丁', link: '/manual/account/kobo-offline-patch' }
          ]
        },
        {
          text: '管理后台',
          items: [
            { text: '概览、诊断与自升级', link: '/manual/admin/overview' },
            { text: '存储源管理', link: '/manual/admin/sources' },
            { text: '书库与定时流水线', link: '/manual/admin/libraries' },
            { text: '元数据刮削中心', link: '/manual/admin/metadata' },
            { text: '后台任务与转换队列', link: '/manual/admin/jobs' },
            { text: '缓存与系统设置字典', link: '/manual/admin/settings' },
            { text: '用户管理与权限', link: '/manual/admin/users' }
          ]
        }
      ],
      '/clients/': [
        {
          text: '客户端生态',
          items: [
            { text: '官方 Android 客户端', link: '/clients/android' },
            { text: '官方 KOReader 插件', link: '/clients/koreader' },
            { text: 'Kobo 同步与机型预设', link: '/clients/kobo' },
            { text: '墨水屏与双入口 OPDS', link: '/clients/eink-and-opds' },
            { text: '第三方 Komga 客户端', link: '/clients/third-party' }
          ]
        }
      ],
      '/reference/': [
        {
          text: '技术参考',
          items: [
            { text: '命令行参数与环境变量', link: '/reference/cli-and-env' },
            { text: '系统架构与性能优化', link: '/reference/architecture' },
            { text: '安全与隐私边界', link: '/reference/security' },
            { text: '元数据仓库与映射规范', link: '/reference/metadata-spec' },
            { text: 'AI Agent API 与反馈契约', link: '/reference/agent-api' }
          ]
        }
      ],
      '/changelog/': [
        {
          text: '更新日志',
          items: [
            { text: 'v4.9.0（最新稳定版）', link: '/changelog/v4.9.0' },
            { text: 'v4.8.0', link: '/changelog/v4.8.0' },
            { text: 'v4.7.2', link: '/changelog/v4.7.2' },
            { text: 'v4.7.1', link: '/changelog/v4.7.1' },
            { text: 'v4.6.0', link: '/changelog/v4.6.0' },
            { text: 'v4.5.1', link: '/changelog/v4.5.1' },
            { text: 'v4.5.0', link: '/changelog/v4.5.0' },
            { text: 'v4.4.3', link: '/changelog/v4.4.3' },
            { text: 'v4.4.2', link: '/changelog/v4.4.2' },
            { text: 'v4.4.1', link: '/changelog/v4.4.1' },
            { text: 'v4.4.0', link: '/changelog/v4.4.0' },
            { text: 'v4.3.0', link: '/changelog/v4.3.0' },
            { text: 'v4.2.0', link: '/changelog/v4.2.0' },
            { text: 'v4.1.0', link: '/changelog/v4.1.0' },
            { text: 'v4.0.0', link: '/changelog/v4.0.0' },
            { text: 'v3.9.0', link: '/changelog/v3.9.0' },
            { text: 'v3.8.4', link: '/changelog/v3.8.4' },
            { text: 'v3.8.3', link: '/changelog/v3.8.3' },
            { text: 'v3.8.2', link: '/changelog/v3.8.2' },
            { text: 'v3.8.1', link: '/changelog/v3.8.1' },
            { text: 'v3.8.0', link: '/changelog/v3.8.0' },
            { text: 'v3.7.0', link: '/changelog/v3.7.0' },
            { text: 'v3.0 ~ v3.6.3 历史归档', link: '/changelog/history' }
          ]
        }
      ]
    },
    search: {
      provider: 'local',
      options: {
        miniSearch: { options: { tokenize: tokenizeSearch } },
        translations: {
          button: { buttonText: '搜索文档', buttonAriaLabel: '搜索文档' },
          modal: {
            displayDetails: '显示详细结果',
            resetButtonTitle: '清空搜索',
            backButtonTitle: '关闭搜索',
            noResultsText: '未找到相关结果',
            footer: {
              selectText: '选择',
              selectKeyAriaLabel: '回车键',
              navigateText: '切换',
              navigateUpKeyAriaLabel: '向上箭头',
              navigateDownKeyAriaLabel: '向下箭头',
              closeText: '关闭',
              closeKeyAriaLabel: '退出键'
            }
          }
        }
      }
    },
    docFooter: { prev: '上一页', next: '下一页' },
    outline: { label: '本页目录', level: [2, 3] },
    lastUpdated: { text: '最后更新' },
    returnToTopLabel: '返回顶部',
    sidebarMenuLabel: '目录',
    darkModeSwitchLabel: '外观',
    lightModeSwitchTitle: '切换到浅色模式',
    darkModeSwitchTitle: '切换到深色模式',
    socialLinks: [{ icon: 'github', link: 'https://github.com/xJogger/MangaAlpha' }],
    editLink: {
      pattern: 'https://github.com/xJogger/MangaAlpha-docs/edit/main/docs/:path',
      text: '在 GitHub 上改进此页'
    },
    footer: {
      message: '基于 MIT 许可开源 · 当前稳定版 v4.9.0 · <span class="ma-codename">誓言</span>',
      copyright: 'MangaAlpha Documentation'
    }
  }
})
