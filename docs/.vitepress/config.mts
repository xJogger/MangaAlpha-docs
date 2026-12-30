import { createHash } from 'node:crypto'
import { existsSync, readFileSync } from 'node:fs'
import { copyFile, mkdir, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, type HeadConfig } from 'vitepress'

const DOCS_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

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

// VitePress serializes these functions for the browser, so keep each self-contained.
function tokenizeSearchIndex(text: string): string[] {
  const pieces = text.split(/((?:--)?[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*)/u)
  const segmenter = typeof Intl.Segmenter === 'function'
    ? new Intl.Segmenter('zh-CN', { granularity: 'word' })
    : undefined
  const tokens: string[] = []

  for (const [index, piece] of pieces.entries()) {
    if (index % 2 === 1) {
      tokens.push(piece)
      // Also emit alphanumeric sub-tokens for hyphen/underscore/dot compounds,
      // including single-char prefix compounds such as "E-Ink", "5-Tab", "0-based", "X-API-Key".
      const rawParts = piece.replace(/^-+/, '').split(/[._-]+/u).filter(Boolean)
      if (rawParts.length > 1) {
        for (const sub of rawParts) {
          if (sub.length >= 2 && sub !== piece) tokens.push(sub)
        }
      }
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

function tokenizeSearchQuery(text: string): string[] {
  const pieces = text.split(/((?:--)?[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*)/u)
  const segmenter = typeof Intl.Segmenter === 'function'
    ? new Intl.Segmenter('zh-CN', { granularity: 'word' })
    : undefined
  const tokens: string[] = []

  for (const [index, piece] of pieces.entries()) {
    if (index % 2 === 1) {
      if (!piece.startsWith('--') && /[-_]/u.test(piece) && !piece.includes('.')) {
        const subParts = piece.split(/[-_]+/u).filter((part) => part.length >= 2)
        if (subParts.length >= 2) {
          tokens.push(...subParts)
          continue
        }
      }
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
    ['link', { rel: 'alternate', type: 'text/plain', title: 'LLMs Index', href: '/llms.txt' }],
    ['meta', { name: 'theme-color', content: '#4f8cff' }],
    ['meta', { property: 'og:site_name', content: 'MangaAlpha' }],
    ['meta', { property: 'og:type', content: 'website' }]
  ],
  vite: {
    define: {
      __MA_LXGW_CSS_HREF__: JSON.stringify(lxgwAssets.cssHref)
    },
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
    const isEn = rel.startsWith('en/')
    const cleanPath = rel === 'index.md'
      ? '/'
      : rel.endsWith('/index.md')
        ? `/${rel.slice(0, -'index.md'.length)}`
        : `/${rel.replace(/\.md$/i, '')}`
    const canonicalUrl = `${SITE_ORIGIN}${cleanPath}`
    const isHome = rel === 'index.md' || rel === 'en/index.md'
    const defaultHomeTitle = isEn
      ? 'MangaAlpha · Self-Hosted Multi-Source Manga Server & Reading Ecosystem'
      : 'MangaAlpha · 自托管多源漫画服务器与阅读生态'
    const rawTitle = (pageData.title || '').trim()
    const pageTitle = isHome
      ? defaultHomeTitle
      : rawTitle && rawTitle !== 'MangaAlpha'
        ? `${rawTitle} · MangaAlpha`
        : defaultHomeTitle
    const localeDesc = isEn
      ? siteData.locales?.en?.description
      : siteData.locales?.root?.description
    const fmDesc = typeof pageData.frontmatter?.description === 'string'
      ? pageData.frontmatter.description.trim()
      : ''
    const pageDesc = fmDesc || (pageData.description || '').trim() || localeDesc || siteData.description

    const head: HeadConfig[] = [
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
      ['meta', { property: 'og:locale', content: isEn ? 'en_US' : 'zh_CN' }],
      ...(existsSync(path.join(DOCS_DIR, isEn ? rel.slice(3) : `en/${rel}`))
        ? [['meta', { property: 'og:locale:alternate', content: isEn ? 'zh_CN' : 'en_US' }] as HeadConfig]
        : []),
      ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
      ['meta', { name: 'twitter:title', content: pageTitle }],
      ['meta', { name: 'twitter:description', content: pageDesc }],
      ['meta', { name: 'twitter:image', content: OG_IMAGE_URL }]
    ]

    // Keep English pages free of heavyweight CJK webfont downloads (Inter + JetBrains Mono only).
    if (!isEn) {
      head.push(
        ['link', { rel: 'preload', href: '/codename-subset.woff2?v=4', as: 'font', type: 'font/woff2', crossorigin: '' }],
        ['link', { rel: 'stylesheet', href: lxgwAssets.cssHref, media: 'print', onload: "this.media='all'", 'data-lxgw-font': '' }],
        ['noscript', {}, `<link rel="stylesheet" href="${lxgwAssets.cssHref}">`]
      )
    }

    return head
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
  locales: {
    root: {
      label: '简体中文',
      lang: 'zh-CN',
      title: 'MangaAlpha',
      description: '自托管多源漫画服务器与全平台阅读生态文档中心（兼容 Komga / OPDS / Kobo / 电纸书）',
      themeConfig: {
        nav: [
          { text: '快速上手', link: '/guide/overview', activeMatch: '^/guide/' },
          { text: '功能手册', link: '/manual/bookshelf/home-and-browse', activeMatch: '^/manual/' },
          { text: '客户端生态', link: '/clients/android', activeMatch: '^/clients/' },
          { text: '技术参考', link: '/reference/cli-and-env', activeMatch: '^/reference/' },
          { text: '更新日志', link: '/changelog/v4.12.0', activeMatch: '^/changelog/' },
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
                { text: '设备登记与原生电纸书', link: '/manual/account/eink-mode' },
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
                { text: '墨水屏生态与双入口 OPDS', link: '/clients/eink-and-opds' },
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
                { text: 'v4.12.0（当前稳定版）', link: '/changelog/v4.12.0' },
                { text: 'v4.11.0', link: '/changelog/v4.11.0' },
                { text: 'v4.10.0', link: '/changelog/v4.10.0' },
                { text: 'v4.9.0', link: '/changelog/v4.9.0' },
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
        docFooter: { prev: '上一页', next: '下一页' },
        outline: { label: '本页目录', level: [2, 3] },
        lastUpdated: { text: '最后更新' },
        returnToTopLabel: '返回顶部',
        sidebarMenuLabel: '目录',
        darkModeSwitchLabel: '外观',
        lightModeSwitchTitle: '切换到浅色模式',
        darkModeSwitchTitle: '切换到深色模式',
        langMenuLabel: '切换语言',
        editLink: {
          pattern: 'https://github.com/xJogger/MangaAlpha-docs/edit/main/docs/:path',
          text: '在 GitHub 上改进此页'
        },
        footer: {
          message: '基于 MIT 许可开源 · 当前稳定版 v4.12.0 · <span class="ma-codename">誓言</span>',
          copyright: 'MangaAlpha Documentation'
        }
      }
    },
    en: {
      label: 'English',
      lang: 'en-US',
      link: '/en/',
      title: 'MangaAlpha',
      description: 'Self-hosted multi-source manga server and cross-platform reading ecosystem documentation (Komga / OPDS / Kobo / E-Ink)',
      themeConfig: {
        nav: [
          { text: 'Quick Start', link: '/en/guide/overview', activeMatch: '^/en/guide/' },
          { text: 'User Manual', link: '/en/manual/bookshelf/home-and-browse', activeMatch: '^/en/manual/' },
          { text: 'Clients', link: '/en/clients/android', activeMatch: '^/en/clients/' },
          { text: 'Reference', link: '/en/reference/cli-and-env', activeMatch: '^/en/reference/' },
          { text: 'Changelog', link: '/en/changelog/v4.12.0', activeMatch: '^/en/changelog/' },
          { text: 'Feedback', link: '/en/feedback', activeMatch: '^/en/feedback' }
        ],
        sidebar: {
          '/en/guide/': [
            {
              text: 'Quick Start',
              items: [
                { text: 'Overview & Zero Implicit Extraction', link: '/en/guide/overview' },
                { text: 'Installation & First Launch', link: '/en/guide/installation' },
                { text: 'Reverse Proxy & HTTPS', link: '/en/guide/reverse-proxy' },
                { text: 'Storage Sources & Union Libraries', link: '/en/guide/storage-and-libraries' },
                { text: 'Real-Time File Watch & CD2', link: '/en/guide/realtime-watch' },
                { text: 'Metadata Scraping Pipeline', link: '/en/guide/metadata-scraping' },
                { text: 'Choosing a Client', link: '/en/guide/clients-choice' },
                { text: 'Upgrading, Self-Update & Migration', link: '/en/guide/upgrade-and-migration' },
                { text: 'Troubleshooting (FAQ)', link: '/en/guide/faq' }
              ]
            }
          ],
          '/en/manual/': [
            {
              text: 'Bookshelf & Reader',
              items: [
                { text: 'Home, Filtering & Pagination', link: '/en/manual/bookshelf/home-and-browse' },
                { text: 'Series & Volume Details', link: '/en/manual/bookshelf/series-and-books' },
                { text: 'Collections, Readlists & History', link: '/en/manual/bookshelf/collections-and-history' },
                { text: 'Built-in Web Reader', link: '/en/manual/bookshelf/web-reader' }
              ]
            },
            {
              text: 'Account Center',
              items: [
                { text: 'Profile Preferences & NSFW Isolation', link: '/en/manual/account/profile-and-nsfw' },
                { text: 'Low-Bandwidth Mode & Raw Downloads', link: '/en/manual/account/low-bandwidth' },
                { text: 'API Keys & Bangumi Tracking', link: '/en/manual/account/api-and-bangumi' },
                { text: 'Devices & Native E-Ink', link: '/en/manual/account/eink-mode' },
                { text: 'Kobo Sync & Send to Kobo', link: '/en/manual/account/kobo-sync' },
                { text: 'Experimental: Kobo Offline & Patch', link: '/en/manual/account/kobo-offline-patch' }
              ]
            },
            {
              text: 'Admin Console',
              items: [
                { text: 'Overview, Diagnostics & Self-Update', link: '/en/manual/admin/overview' },
                { text: 'Storage Sources', link: '/en/manual/admin/sources' },
                { text: 'Libraries & Scheduled Pipelines', link: '/en/manual/admin/libraries' },
                { text: 'Metadata Scraping Center', link: '/en/manual/admin/metadata' },
                { text: 'Background Jobs & Conversion Queue', link: '/en/manual/admin/jobs' },
                { text: 'Cache & System Settings Reference', link: '/en/manual/admin/settings' },
                { text: 'Users & Permissions', link: '/en/manual/admin/users' }
              ]
            }
          ],
          '/en/clients/': [
            {
              text: 'Client Ecosystem',
              items: [
                { text: 'Official Android App', link: '/en/clients/android' },
                { text: 'Official KOReader Plugin', link: '/en/clients/koreader' },
                { text: 'Kobo Sync & Device Presets', link: '/en/clients/kobo' },
                { text: 'E-Ink Ecosystem & Dual OPDS', link: '/en/clients/eink-and-opds' },
                { text: 'Third-Party Komga Clients', link: '/en/clients/third-party' }
              ]
            }
          ],
          '/en/reference/': [
            {
              text: 'Technical Reference',
              items: [
                { text: 'CLI Flags & Environment Variables', link: '/en/reference/cli-and-env' },
                { text: 'Architecture & Performance', link: '/en/reference/architecture' },
                { text: 'Security & Privacy Boundaries', link: '/en/reference/security' },
                { text: 'Metadata Repository & Mapping Spec', link: '/en/reference/metadata-spec' },
                { text: 'AI Agent API & Feedback Contract', link: '/en/reference/agent-api' }
              ]
            }
          ],
          '/en/changelog/': [
            {
              text: 'Changelog',
              items: [
                { text: 'v4.12.0 (Latest Stable)', link: '/en/changelog/v4.12.0' },
                { text: 'v4.11.0', link: '/en/changelog/v4.11.0' },
                { text: 'v4.10.0', link: '/en/changelog/v4.10.0' },
                { text: 'v4.9.0', link: '/en/changelog/v4.9.0' },
                { text: 'Release Milestones & Archive', link: '/en/changelog/milestones' }
              ]
            }
          ]
        },
        docFooter: { prev: 'Previous page', next: 'Next page' },
        outline: { label: 'On this page', level: [2, 3] },
        lastUpdated: { text: 'Last updated' },
        returnToTopLabel: 'Return to top',
        sidebarMenuLabel: 'Menu',
        darkModeSwitchLabel: 'Appearance',
        lightModeSwitchTitle: 'Switch to light theme',
        darkModeSwitchTitle: 'Switch to dark theme',
        langMenuLabel: 'Change language',
        editLink: {
          pattern: 'https://github.com/xJogger/MangaAlpha-docs/edit/main/docs/:path',
          text: 'Edit this page on GitHub'
        },
        footer: {
          message: 'Open-source under MIT License · Latest stable v4.12.0 · Codename: Oath',
          copyright: 'MangaAlpha Documentation'
        }
      }
    }
  },
  themeConfig: {
    logo: { light: '/mangaalpha-icon.png', dark: '/mangaalpha-icon-dark.png', alt: 'MangaAlpha' },
    siteTitle: 'MangaAlpha',
    socialLinks: [{ icon: 'github', link: 'https://github.com/xJogger/MangaAlpha' }],
    search: {
      provider: 'local',
      options: {
        miniSearch: {
          options: { tokenize: tokenizeSearchIndex },
          searchOptions: { tokenize: tokenizeSearchQuery }
        },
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
        },
        locales: {
          en: {
            translations: {
              button: { buttonText: 'Search docs', buttonAriaLabel: 'Search docs' },
              modal: {
                displayDetails: 'Display detailed list',
                resetButtonTitle: 'Reset search',
                backButtonTitle: 'Close search',
                noResultsText: 'No results for',
                footer: {
                  selectText: 'to select',
                  selectKeyAriaLabel: 'enter',
                  navigateText: 'to navigate',
                  navigateUpKeyAriaLabel: 'up arrow',
                  navigateDownKeyAriaLabel: 'down arrow',
                  closeText: 'to close',
                  closeKeyAriaLabel: 'escape'
                }
              }
            }
          }
        }
      }
    }
  }
})
