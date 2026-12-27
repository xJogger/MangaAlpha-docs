import { isUtf8 } from 'node:buffer'
import { readdir, readFile } from 'node:fs/promises'
import { isIP } from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createMarkdownRenderer, resolveConfig } from 'vitepress'

const allowedDocCidrs = new Set([
  '10.0.0.0/8',
  '172.16.0.0/12',
  '192.168.0.0/16',
  '169.254.0.0/16',
  'fc00::/7',
  'fc00::/18',
  'fd00::/8',
  'fe80::/10',
])

const CHANGELOG_VERSION_RE = /^(?:en\/)?changelog\/v(\d+)\.(\d+)\.(\d+)\.md$/
const NON_MAJOR_CODENAME_RE =
  /(?:代号|「(?:誓言|长夜)」|\bCodename\b|\(\s*\*{0,2}"?(?:Oath|Vow|Long\s+Night)"?\*{0,2}\s*\)|（\s*\*{0,2}「?(?:誓言|长夜)」?\*{0,2}\s*）)/i
const ZH_FOOTER_CODENAME_RE = /<span\s+class="ma-codename">[^<\s][^<]*<\/span>/
const EN_FOOTER_CODENAME_RE = /\bCodename:\s*\S+/
const SEMVER_TAG_RE = /^v\d+\.\d+\.\d+$/
const DOCKER_TAG_RE = /\bxjogger\/mangaalpha:(v\d+\.\d+\.\d+)\b/g

function privateKinds(line) {
  const kinds = []
  if (/(?:[/\\](?:home|Users)[/\\][^\s/\\]+|\/root\/[^\s/]+)/i.test(line)) {
    kinds.push('local home path')
  }
  const ipv4 = line.match(/(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?:\/\d{1,2})?(?!\w|\.\d)/g) || []
  const ipv6 = line.match(/(?<![\da-f:])(?:f[cd][\da-f]{2}|fe[89ab][\da-f])[:\da-f.]+(?:\/\d{1,3})?(?![\da-f:])/gi) || []

  if (
    ipv4.some((token) => {
      if (allowedDocCidrs.has(token)) return false
      const ip = token.split('/')[0]
      return isIP(ip) === 4 && /^(?:10\.|172\.(?:1[6-9]|2\d|3[01])\.|192\.168\.|169\.254\.)/.test(ip)
    }) ||
    ipv6.some((token) => {
      if (allowedDocCidrs.has(token.toLowerCase())) return false
      const ip = token.split('/')[0].replace(/\.+$/, '')
      return isIP(ip) === 6
    })
  ) {
    kinds.push('private LAN IP')
  }
  return kinds
}

function* menuLinks(items) {
  if (!Array.isArray(items)) return
  for (const item of items) {
    if (item?.link) yield item.link
    if (item?.items) yield* menuLinks(item.items)
  }
}

function* flattenMenuItems(items) {
  if (!Array.isArray(items)) return
  for (const item of items) {
    if (!item || typeof item !== 'object') continue
    yield item
    if (Array.isArray(item.items)) yield* flattenMenuItems(item.items)
  }
}

function collectThemeMenus(themeConfig, prefix = '') {
  if (!themeConfig || typeof themeConfig !== 'object') return []
  const collected = []
  const label = (name) => (prefix ? `${prefix}:${name}` : name)
  if (Array.isArray(themeConfig.nav)) {
    collected.push([label('导航'), themeConfig.nav])
  }
  if (Array.isArray(themeConfig.sidebar)) {
    collected.push([label('侧栏'), themeConfig.sidebar])
  } else if (themeConfig.sidebar && typeof themeConfig.sidebar === 'object') {
    for (const [section, value] of Object.entries(themeConfig.sidebar)) {
      const items = Array.isArray(value) ? value : Array.isArray(value?.items) ? value.items : []
      collected.push([label(section), items])
    }
  }
  return collected
}

/**
 * Gate 1: Major-only generation codename boundary lock + footer codename lock.
 * - Only v<MAJOR>.0.0.md changelogs may display a generation codename.
 * - Both Chinese and English site footers MUST keep the generation codename permanently.
 */
export function validateCodenameBoundary({ changelogTexts, zhFooterMessage, enFooterMessage }) {
  const errs = []
  const entries = changelogTexts instanceof Map ? changelogTexts.entries() : Object.entries(changelogTexts || {})
  for (const [file, text] of entries) {
    const match = CHANGELOG_VERSION_RE.exec(file)
    if (!match) continue
    const [, , minor, patch] = match
    if (minor === '0' && patch === '0') continue
    const headLines = String(text || '').split(/\r?\n/).slice(0, 25)
    for (const [idx, line] of headLines.entries()) {
      if (NON_MAJOR_CODENAME_RE.test(line)) {
        errs.push(
          `docs/${file}:${idx + 1}: non-major changelog MUST NOT include a generation codename (only v<MAJOR>.0.0 may carry a codename): ${line.trim().slice(0, 120)}`,
        )
      }
    }
  }

  if (typeof zhFooterMessage !== 'string' || !ZH_FOOTER_CODENAME_RE.test(zhFooterMessage)) {
    errs.push('docs/.vitepress/config.mts (root footer): MUST retain generation codename in <span class="ma-codename">...</span>')
  }
  if (typeof enFooterMessage !== 'string' || !EN_FOOTER_CODENAME_RE.test(enFooterMessage)) {
    errs.push('docs/.vitepress/config.mts (en footer): MUST retain generation codename marker ("Codename: ...")')
  }
  return errs
}

/**
 * Gate 2: Single-source latest stable version lock against docs/public/releases/latest.json.
 * Verifies config.mts (zh/en nav changelog links, unique stable sidebar entries, zh/en footers)
 * and docs/index.md + docs/en/index.md (Hero download button/link, Docker tag, changelog map link)
 * all match latest.json.tagName.
 */
export function validateLatestVersionSync({
  latestJsonText,
  rootThemeConfig,
  enThemeConfig,
  pageSet,
  zhIndexText,
  enIndexText,
}) {
  const errs = []
  if (typeof latestJsonText !== 'string' || !latestJsonText.trim()) {
    return ['docs/public/releases/latest.json: missing or empty file']
  }

  let latest
  try {
    latest = JSON.parse(latestJsonText)
  } catch (err) {
    return [`docs/public/releases/latest.json: invalid JSON (${err.message})`]
  }

  const tagName = typeof latest?.tagName === 'string' ? latest.tagName.trim() : ''
  if (!SEMVER_TAG_RE.test(tagName)) {
    return [`docs/public/releases/latest.json: invalid tagName ${JSON.stringify(latest?.tagName)} (expected vX.Y.Z)`]
  }

  const pages = pageSet instanceof Set ? pageSet : new Set(pageSet || [])
  if (!pages.has(`changelog/${tagName}.md`)) {
    errs.push(`docs/public/releases/latest.json: missing Chinese changelog page docs/changelog/${tagName}.md`)
  }
  if (!pages.has(`en/changelog/${tagName}.md`)) {
    errs.push(`docs/public/releases/latest.json: missing English changelog page docs/en/changelog/${tagName}.md`)
  }

  const checkLocaleTheme = ({ localeLabel, themeConfig, navPrefix, sidebarKey, stableMarker }) => {
    const navItems = Array.isArray(themeConfig?.nav) ? themeConfig.nav : []
    const changelogNav = navItems.find(
      (item) => item?.activeMatch === `^${navPrefix}` || (typeof item?.link === 'string' && item.link.startsWith(navPrefix)),
    )
    const expectedLink = `${navPrefix}${tagName}`
    if (!changelogNav) {
      errs.push(`docs/.vitepress/config.mts (${localeLabel} nav): missing changelog nav item for ${expectedLink}`)
    } else if (changelogNav.link !== expectedLink) {
      errs.push(`docs/.vitepress/config.mts (${localeLabel} nav): changelog link is ${changelogNav.link}, expected ${expectedLink} (from latest.json)`)
    }

    const sidebarSection = themeConfig?.sidebar?.[sidebarKey]
    const rawItems = Array.isArray(sidebarSection)
      ? sidebarSection
      : Array.isArray(sidebarSection?.items)
        ? sidebarSection.items
        : []
    const allItems = [...flattenMenuItems(rawItems)]
    const stableItems = allItems.filter((item) => typeof item?.text === 'string' && item.text.includes(stableMarker))
    if (stableItems.length !== 1) {
      errs.push(
        `docs/.vitepress/config.mts (${localeLabel} sidebar ${sidebarKey}): expected exactly 1 item marked "${stableMarker}", found ${stableItems.length}`,
      )
    } else {
      const [stable] = stableItems
      if (stable.link !== expectedLink || !stable.text.includes(tagName)) {
        errs.push(
          `docs/.vitepress/config.mts (${localeLabel} sidebar ${sidebarKey}): stable item "${stable.text}" (${stable.link}) does not match latest.json ${tagName}`,
        )
      }
    }

    const footerMsg = themeConfig?.footer?.message
    if (typeof footerMsg !== 'string' || !footerMsg.includes(tagName)) {
      errs.push(
        `docs/.vitepress/config.mts (${localeLabel} footer): footer message does not include latest.json version ${tagName}`,
      )
    }
  }

  checkLocaleTheme({
    localeLabel: 'root',
    themeConfig: rootThemeConfig,
    navPrefix: '/changelog/',
    sidebarKey: '/changelog/',
    stableMarker: '当前稳定版',
  })
  checkLocaleTheme({
    localeLabel: 'en',
    themeConfig: enThemeConfig,
    navPrefix: '/en/changelog/',
    sidebarKey: '/en/changelog/',
    stableMarker: 'Latest Stable',
  })

  const checkIndexPage = ({ file, text, heroButtonText, changelogPath }) => {
    const body = String(text || '')
    const expectedReleaseUrl = `https://github.com/xJogger/MangaAlpha/releases/tag/${tagName}`
    if (!body.includes(heroButtonText)) {
      errs.push(`${file}: Hero download button text missing "${heroButtonText}" (expected to match latest.json ${tagName})`)
    }
    if (!body.includes(expectedReleaseUrl)) {
      errs.push(`${file}: Hero/release download link missing ${expectedReleaseUrl} (expected to match latest.json ${tagName})`)
    }
    const dockerMatches = [...body.matchAll(DOCKER_TAG_RE)]
    if (!dockerMatches.length) {
      errs.push(`${file}: missing Docker image tag xjogger/mangaalpha:${tagName}`)
    } else {
      for (const m of dockerMatches) {
        if (m[1] !== tagName) {
          errs.push(`${file}: Docker image tag xjogger/mangaalpha:${m[1]} does not match latest.json ${tagName}`)
        }
      }
    }
    if (!body.includes(changelogPath)) {
      errs.push(`${file}: missing changelog link ${changelogPath} matching latest.json ${tagName}`)
    }
  }

  checkIndexPage({
    file: 'docs/index.md',
    text: zhIndexText,
    heroButtonText: `下载 ${tagName}`,
    changelogPath: `/changelog/${tagName}`,
  })
  checkIndexPage({
    file: 'docs/en/index.md',
    text: enIndexText,
    heroButtonText: `Download ${tagName}`,
    changelogPath: `/en/changelog/${tagName}`,
  })

  return errs
}

function* markdownTokens(tokens) {
  for (const token of tokens) {
    yield token
    if (token.children) yield* markdownTokens(token.children)
  }
}

function parsePage(docs, markdown, file, text) {
  const anchors = new Set()
  const links = []
  const shotIds = []
  const leakedEmphasis = []
  const tokens = markdown.parse(text, { path: path.join(docs, file), relativePath: file })

  for (const token of markdownTokens(tokens)) {
    if (token.type === 'heading_open' && token.attrGet('id')) anchors.add(token.attrGet('id'))
    if (token.type === 'link_open') links.push(token.attrGet('href'))
    if (token.type === 'image') links.push(token.attrGet('src'))
    if (token.type === 'text' && /(\*\*|__|~~)/.test(token.content)) {
      leakedEmphasis.push(token.content.trim().slice(0, 80))
    }

    if (token.type === 'html_inline' || token.type === 'html_block') {
      const html = token.content.replace(/<!--[\s\S]*?-->|<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi, '')
      for (const [, tag, attributes] of html.matchAll(/<([\w-]+)((?:"[^"]*"|'[^']*'|[^'"<>])*)>/g)) {
        const attrs = new Map()
        for (const [, name, double, single, bare] of attributes.matchAll(/\s+([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/gi)) {
          attrs.set(name.toLowerCase(), double ?? single ?? bare)
        }
        const element = tag.toLowerCase()
        const idVal = attrs.get('id')
        const nameVal = attrs.get('name')
        const hrefVal = attrs.get('href')
        const srcVal = attrs.get('src')
        if (idVal) anchors.add(idVal)
        if (element === 'a' && nameVal) anchors.add(nameVal)
        if (element === 'a' && hrefVal) links.push(hrefVal)
        if (element === 'img' && srcVal) links.push(srcVal)
        if (element === 'themeddiagram' || element === 'themedshot') {
          for (const key of ['light', 'dark', 'mono']) {
            if (attrs.get(key)) links.push(attrs.get(key))
          }
        }
        if (element === 'themedshot' && idVal && !attrs.has('light') && !attrs.has('dark') && !attrs.has('mono')) {
          shotIds.push(idVal)
        }
      }
    }
  }

  return { anchors, links: links.filter(Boolean), shotIds, leakedEmphasis }
}

async function runDocsCheck() {
  const docs = fileURLToPath(new URL('../docs/', import.meta.url))
  const config = await resolveConfig(docs)
  const site = new URL(config.sitemap.hostname)
  const generated = new Set(['.vitepress/cache', '.vitepress/dist'])
  const errors = []

  async function* sourceFiles(dir = '') {
    const entries = await readdir(path.join(docs, dir), { withFileTypes: true })
    for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
      const file = path.posix.join(dir, entry.name)
      if (generated.has(file)) continue
      if (entry.isDirectory()) yield* sourceFiles(file)
      if (entry.isFile()) yield file
    }
  }

  const sourcePages = new Set(config.pages)
  const pages = new Map()
  const rawTexts = new Map()
  const files = new Set()
  const markdown = await createMarkdownRenderer(config.srcDir, config.markdown, config.site.base)

  for await (const file of sourceFiles()) {
    files.add(file)
    const contents = await readFile(path.join(docs, file))
    if (!isUtf8(contents) || contents.includes(0)) continue

    const text = contents.toString('utf8')
    for (const [index, line] of text.split(/\r?\n/).entries()) {
      for (const kind of privateKinds(line)) errors.push(`docs/${file}:${index + 1}: ${kind}`)
    }
    if (sourcePages.has(file)) {
      rawTexts.set(file, text)
      pages.set(file, parsePage(docs, markdown, file, text))
    }
  }

  function checkLink(link, from, pageOnly = false) {
    // The source scan reports private values by location alone.
    if (privateKinds(link).length) return

    const sourcePath = from.split('/').map(encodeURIComponent).join('/')
    let url
    let target
    let fragment
    try {
      url = new URL(link, new URL(`/${sourcePath}`, site))
      if (!['http:', 'https:'].includes(url.protocol) || url.hostname !== site.hostname || url.port !== site.port) return
      if (url.username || url.password) {
        errors.push(`${from}: site link contains URL credentials`)
        return
      }
      target = decodeURIComponent(url.pathname).slice(1)
      fragment = decodeURIComponent(url.hash.slice(1))
    } catch {
      errors.push(`${from}: invalid link URL`)
      return
    }

    const stem = target.replace(/\.(?:md|html)$/i, '')
    const candidates = !target || target.endsWith('/')
      ? [`${target}index.md`]
      : [`${stem}.md`, `${target}/index.md`]
    const page = candidates.find((candidate) => pages.has(candidate))
    if (page) {
      if (fragment && !pageOnly && !pages.get(page).anchors.has(fragment)) {
        errors.push(`${from}: missing anchor in ${link}`)
      }
      return
    }

    if (!pageOnly && (files.has(`public/${target}`) || (files.has(target) && !target.startsWith('.')))) return
    errors.push(`${from}: missing ${pageOnly ? 'Markdown page' : 'link target'} for ${link}`)
  }

  const menuTargets = new Map()
  const menus = [...collectThemeMenus(config.site.themeConfig)]
  for (const [localeKey, localeConfig] of Object.entries(config.site.locales || {})) {
    const prefix = localeKey === 'root' ? '' : localeKey
    if (localeConfig?.link) {
      menus.push([prefix ? `${prefix}:locale` : 'locale', [{ link: localeConfig.link }]])
    }
    menus.push(...collectThemeMenus(localeConfig?.themeConfig, prefix))
  }
  for (const [section, items] of menus) {
    for (const link of menuLinks(items)) {
      const sections = menuTargets.get(link) || []
      if (!sections.includes(section)) sections.push(section)
      menuTargets.set(link, sections)
    }
  }
  for (const [link, sections] of menuTargets) {
    checkLink(link, `docs/.vitepress/config.mts (${sections.join(', ')})`, true)
  }

  // Validate per-page locale switcher targets (every page's opposite locale path MUST either exist
  // as a Markdown page or be covered by an explicit redirect rule in docs/public/_redirects).
  const redirectsMap = new Map()
  if (files.has('public/_redirects')) {
    const redirectText = await readFile(path.join(docs, 'public/_redirects'), 'utf8')
    for (const [idx, rawLine] of redirectText.split(/\r?\n/).entries()) {
      const line = rawLine.trim()
      if (!line || line.startsWith('#')) continue
      const parts = line.split(/\s+/)
      if (parts.length < 2) {
        errors.push(`docs/public/_redirects:${idx + 1}: invalid redirect rule`)
        continue
      }
      const [fromPath, toPath] = parts
      redirectsMap.set(fromPath, toPath)
      checkLink(toPath, `docs/public/_redirects:${idx + 1}`, true)
    }
  }

  const localeKeys = Object.keys(config.site.locales || {})
  if (localeKeys.includes('root') && localeKeys.includes('en')) {
    for (const file of pages.keys()) {
      const isEn = file.startsWith('en/')
      const peerFile = isEn ? file.slice(3) : `en/${file}`
      if (pages.has(peerFile)) continue
      const peerRoute = peerFile === 'index.md'
        ? '/'
        : peerFile.endsWith('/index.md')
          ? `/${peerFile.slice(0, -'index.md'.length)}`
          : `/${peerFile.replace(/\.md$/i, '')}`
      if (!redirectsMap.has(peerRoute)) {
        errors.push(`docs/${file}: locale switcher target ${peerRoute} missing (add docs/${peerFile} or redirect in docs/public/_redirects)`)
      }
    }
  }

  let shotsManifest = {}
  if (files.has('.vitepress/shots-manifest.json')) {
    try {
      shotsManifest = JSON.parse(await readFile(path.join(docs, '.vitepress/shots-manifest.json'), 'utf8'))
    } catch (err) {
      errors.push(`docs/.vitepress/shots-manifest.json: invalid JSON (${err.message})`)
    }
    for (const [id, entry] of Object.entries(shotsManifest)) {
      for (const variant of ['light', 'dark', 'mono']) {
        const asset = entry?.[variant]
        if (!asset) continue
        const rel = `public/${asset.replace(/^\/+/, '')}`
        if (!files.has(rel)) errors.push(`docs/.vitepress/shots-manifest.json: missing asset for ${id}.${variant} (${asset})`)
      }
    }
  }

  let linkCount = 0
  let shotRefCount = 0
  for (const [file, { links, shotIds, leakedEmphasis }] of pages) {
    linkCount += links.length
    for (const link of links) checkLink(link, file)
    for (const id of shotIds) {
      shotRefCount += 1
      if (!Object.hasOwn(shotsManifest, id)) errors.push(`${file}: unknown ThemedShot id "${id}"`)
    }
    for (const snippet of leakedEmphasis) {
      errors.push(`docs/${file}: unparsed emphasis marker in rendered text: ${JSON.stringify(snippet)}`)
    }
  }

  // Gate 1: Generation codename boundary (major vX.0.0 only in changelogs; permanent in zh/en footers).
  const changelogTexts = new Map()
  for (const [file, text] of rawTexts) {
    if (CHANGELOG_VERSION_RE.test(file)) changelogTexts.set(file, text)
  }
  errors.push(
    ...validateCodenameBoundary({
      changelogTexts,
      zhFooterMessage: config.site.locales?.root?.themeConfig?.footer?.message,
      enFooterMessage: config.site.locales?.en?.themeConfig?.footer?.message,
    }),
  )

  // Gate 2: Single-source latest stable version sync against docs/public/releases/latest.json.
  const latestJsonText = files.has('public/releases/latest.json')
    ? await readFile(path.join(docs, 'public/releases/latest.json'), 'utf8')
    : ''
  errors.push(
    ...validateLatestVersionSync({
      latestJsonText,
      rootThemeConfig: config.site.locales?.root?.themeConfig,
      enThemeConfig: config.site.locales?.en?.themeConfig,
      pageSet: new Set(pages.keys()),
      zhIndexText: rawTexts.get('index.md') || '',
      enIndexText: rawTexts.get('en/index.md') || '',
    }),
  )

  if (errors.length) {
    console.error(`Documentation check failed (${errors.length} issue${errors.length === 1 ? '' : 's'}):`)
    for (const error of errors) console.error(`- ${error}`)
    process.exitCode = 1
  } else {
    console.log(`Documentation check passed (${menuTargets.size} navigation targets, ${pages.size} Markdown pages, ${linkCount} links and images, ${Object.keys(shotsManifest).length} shots / ${shotRefCount} refs, codename + latest.json sync verified).`)
  }
}

const isMain = Boolean(process.argv[1]) && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
if (isMain) {
  await runDocsCheck()
}
