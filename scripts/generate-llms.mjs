import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { isIP } from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { resolveConfig } from 'vitepress'

const DEFAULT_DOCS_DIR = fileURLToPath(new URL('../docs/', import.meta.url))
const DEFAULT_OUT_DIR = fileURLToPath(new URL('../docs/.vitepress/dist/', import.meta.url))

export const ALLOWED_DOC_CIDRS = new Set([
  '10.0.0.0/8',
  '172.16.0.0/12',
  '192.168.0.0/16',
  '169.254.0.0/16',
  'fc00::/7',
  'fc00::/18',
  'fd00::/8',
  'fe80::/10',
])

const SECRET_PATTERNS = [
  /\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b/,
  /\bgithub_pat_[A-Za-z0-9_]{20,}\b/,
  /\bAKIA[0-9A-Z]{16}\b/,
  /\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{24,}\b/,
  /-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP |ENCRYPTED )?PRIVATE KEY-----/,
  /\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/,
]

function hasRealFk115Token(line) {
  for (const match of line.matchAll(/\bfk115_([A-Za-z0-9_-]{20,})\b/g)) {
    const suffix = match[1]
    // Ignore obvious documentation placeholders like fk115_xxxxxxxxxxxxxxxxxxxxxxxx.
    if (/^([A-Za-z0-9_-])\1+$/.test(suffix)) continue
    if (/^(?:example|placeholder|sample|dummy|test|your[_-]?token|redacted)/i.test(suffix)) continue
    if (/[A-Za-z]/.test(suffix) && /\d/.test(suffix)) return true
  }
  return false
}

/**
 * Privacy scanner matching scripts/check-docs.mjs plus secret/token leak guards.
 * Returns violation kind labels without echoing raw matched values.
 */
export function privateKinds(line) {
  const kinds = []
  if (/(?:[/\\](?:home|Users)[/\\][^\s/\\]+|\/root\/[^\s/]+)/i.test(line)) {
    kinds.push('local home path')
  }

  const ipv4 = line.match(/(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?:\/\d{1,2})?(?!\w|\.\d)/g) || []
  const ipv6 = line.match(/(?<![\da-f:])(?:f[cd][\da-f]{2}|fe[89ab][\da-f])[:\da-f.]+(?:\/\d{1,3})?(?![\da-f:])/gi) || []

  if (
    ipv4.some((token) => {
      if (ALLOWED_DOC_CIDRS.has(token)) return false
      const ip = token.split('/')[0]
      return isIP(ip) === 4 && /^(?:10\.|172\.(?:1[6-9]|2\d|3[01])\.|192\.168\.|169\.254\.)/.test(ip)
    }) ||
    ipv6.some((token) => {
      if (ALLOWED_DOC_CIDRS.has(token.toLowerCase())) return false
      const ip = token.split('/')[0].replace(/\.+$/, '')
      return isIP(ip) === 6
    })
  ) {
    kinds.push('private LAN IP')
  }

  if (SECRET_PATTERNS.some((pattern) => pattern.test(line)) || hasRealFk115Token(line)) {
    kinds.push('secret or token')
  }

  return kinds
}

export function scanPrivacy(text, label) {
  const violations = []
  const lines = text.split(/\r?\n/)
  for (let i = 0; i < lines.length; i++) {
    for (const kind of privateKinds(lines[i])) {
      violations.push(`${label}:${i + 1}: ${kind}`)
    }
  }
  return violations
}

function unquoteYamlScalar(raw) {
  const trimmed = raw.trim()
  if (trimmed.length >= 2 && trimmed.startsWith('"') && trimmed.endsWith('"')) {
    return trimmed
      .slice(1, -1)
      .replace(/\\"/g, '"')
      .replace(/\\\\/g, '\\')
      .replace(/\\n/g, ' ')
  }
  if (trimmed.length >= 2 && trimmed.startsWith("'") && trimmed.endsWith("'")) {
    return trimmed.slice(1, -1).replace(/''/g, "'")
  }
  return trimmed
}

/**
 * Extracts YAML frontmatter fields used by VitePress docs (title, description,
 * layout, hero, features) and returns the remaining Markdown body.
 */
export function parseFrontmatter(raw) {
  const normalized = raw.replace(/\r\n/g, '\n')
  const match = normalized.match(/^---\n([\s\S]*?)\n---(?:\n|$)/)
  if (!match) {
    return { frontmatter: {}, body: normalized }
  }

  const fmText = match[1]
  const body = normalized.slice(match[0].length)
  const frontmatter = {}
  const lines = fmText.split('\n')

  let section = null
  let currentFeature = null

  for (const line of lines) {
    if (!line.trim() || /^\s*#/.test(line)) continue

    const topMatch = line.match(/^([A-Za-z0-9_-]+):(?:\s*(.*))?$/)
    if (topMatch) {
      const [, key, rest = ''] = topMatch
      currentFeature = null
      if (key === 'hero' && !rest.trim()) {
        section = 'hero'
        frontmatter.hero = {}
      } else if (key === 'features' && !rest.trim()) {
        section = 'features'
        frontmatter.features = []
      } else {
        section = null
        frontmatter[key] = unquoteYamlScalar(rest)
      }
      continue
    }

    if (section === 'hero') {
      const heroField = line.match(/^  ([A-Za-z0-9_-]+):\s+(.+)$/)
      if (heroField && !['image', 'actions'].includes(heroField[1])) {
        frontmatter.hero[heroField[1]] = unquoteYamlScalar(heroField[2])
      }
      continue
    }

    if (section === 'features') {
      const itemStart = line.match(/^  -\s+([A-Za-z0-9_-]+):\s+(.+)$/)
      if (itemStart) {
        currentFeature = { [itemStart[1]]: unquoteYamlScalar(itemStart[2]) }
        frontmatter.features.push(currentFeature)
        continue
      }
      const itemProp = line.match(/^    ([A-Za-z0-9_-]+):\s+(.+)$/)
      if (itemProp && currentFeature) {
        currentFeature[itemProp[1]] = unquoteYamlScalar(itemProp[2])
      }
    }
  }

  return { frontmatter, body }
}

function parseTagAttributes(attrSource) {
  const attrs = new Map()
  for (const match of attrSource.matchAll(/\s+([:@\w-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s/>]+)))?/g)) {
    const name = match[1].replace(/^:/, '').toLowerCase()
    const value = match[2] ?? match[3] ?? match[4] ?? ''
    attrs.set(name, value)
  }
  return attrs
}

function normalizeCleanUrl(rawHref, pageRoute, siteOrigin) {
  const trimmed = rawHref.trim()
  if (!trimmed) return trimmed
  if (
    trimmed.startsWith('#') ||
    /^(?:https?:|mailto:|tel:|data:)/i.test(trimmed)
  ) {
    return trimmed
  }

  try {
    const base = new URL(pageRoute || '/', siteOrigin)
    const resolved = new URL(trimmed, base)
    if (resolved.origin !== new URL(siteOrigin).origin) {
      return resolved.href
    }
    let pathname = resolved.pathname
    if (pathname.endsWith('/index.md') || pathname.endsWith('/index.html')) {
      pathname = pathname.replace(/\/index\.(?:md|html)$/i, '/')
    } else if (/\.(?:md|html)$/i.test(pathname)) {
      pathname = pathname.replace(/\.(?:md|html)$/i, '')
    }
    return `${resolved.origin}${pathname}${resolved.search}${resolved.hash}`
  } catch {
    return trimmed
  }
}

function transformOutsideInlineCode(text, transformFn) {
  let out = ''
  let i = 0
  let plainStart = 0

  while (i < text.length) {
    if (text[i] === '`') {
      let tickCount = 0
      while (i + tickCount < text.length && text[i + tickCount] === '`') {
        tickCount += 1
      }
      const fence = '`'.repeat(tickCount)
      const closeIndex = text.indexOf(fence, i + tickCount)
      if (closeIndex !== -1) {
        if (i > plainStart) {
          out += transformFn(text.slice(plainStart, i))
        }
        out += text.slice(i, closeIndex + tickCount)
        i = closeIndex + tickCount
        plainStart = i
        continue
      }
      i += tickCount
      continue
    }
    i += 1
  }

  if (plainStart < text.length) {
    out += transformFn(text.slice(plainStart))
  }
  return out
}

function splitCodeFences(markdown) {
  const lines = markdown.split('\n')
  const segments = []
  let buffer = []
  let activeFence = null

  const flush = (type) => {
    if (buffer.length > 0) {
      segments.push({ type, text: buffer.join('\n') })
      buffer = []
    }
  }

  for (const line of lines) {
    if (!activeFence) {
      const open = line.match(/^([ \t]{0,3})(`{3,}|~{3,})/)
      if (open) {
        flush('prose')
        activeFence = { char: open[2][0], len: open[2].length }
        buffer.push(line)
        continue
      }
      buffer.push(line)
    } else {
      buffer.push(line)
      const closeRe = new RegExp(`^[ \\t]{0,3}${activeFence.char}{${activeFence.len},}[ \\t]*$`)
      if (closeRe.test(line)) {
        flush('code')
        activeFence = null
      }
    }
  }

  flush(activeFence ? 'code' : 'prose')
  return segments
}

function formatPageMetaBar(attrs, isEn) {
  const fields = isEn
    ? [
        ['Audience', attrs.get('role')],
        ['Entry', attrs.get('entry')],
        ['Since', attrs.get('since')],
        ['Prerequisites', attrs.get('prereq')],
      ]
    : [
        ['适用角色', attrs.get('role')],
        ['操作入口', attrs.get('entry')],
        ['起始版本', attrs.get('since')],
        ['前置条件', attrs.get('prereq')],
      ]
  const parts = fields
    .filter(([, value]) => Boolean(value && value.trim()))
    .map(([label, value]) => (isEn ? `${label}: ${value.trim()}` : `${label}：${value.trim()}`))
  return parts.length > 0 ? `> ${parts.join(' | ')}` : ''
}

function formatFigureComponent(tagName, attrs, shotsManifest) {
  const id = (attrs.get('id') || '').trim()
  const manifestEntry =
    tagName.toLowerCase() === 'themedshot' && id && shotsManifest && Object.hasOwn(shotsManifest, id)
      ? shotsManifest[id]
      : undefined
  const caption = (attrs.get('caption') || manifestEntry?.caption || '').trim()
  const alt = (attrs.get('alt') || manifestEntry?.alt || '').trim()
  const description = caption || alt
  if (!description) return ''
  return `[Figure: ${description}]`
}

function rewriteMarkdownLinks(text, pageRoute, siteOrigin) {
  let out = ''
  let i = 0

  while (i < text.length) {
    // Skip inline code spans verbatim.
    if (text[i] === '`') {
      let ticks = 0
      while (i + ticks < text.length && text[i + ticks] === '`') ticks += 1
      const fence = '`'.repeat(ticks)
      const closeIdx = text.indexOf(fence, i + ticks)
      if (closeIdx !== -1) {
        out += text.slice(i, closeIdx + ticks)
        i = closeIdx + ticks
        continue
      }
      out += fence
      i += ticks
      continue
    }

    const isImage = text[i] === '!' && text[i + 1] === '['
    if (isImage || text[i] === '[') {
      const start = i
      let j = isImage ? i + 2 : i + 1
      let depth = 1
      let foundClose = -1

      while (j < text.length && depth > 0) {
        if (text[j] === '`') {
          let ticks = 0
          while (j + ticks < text.length && text[j + ticks] === '`') ticks += 1
          const fence = '`'.repeat(ticks)
          const closeCode = text.indexOf(fence, j + ticks)
          if (closeCode !== -1) {
            j = closeCode + ticks
            continue
          }
          j += ticks
          continue
        }
        if (text[j] === '\\' && j + 1 < text.length) {
          j += 2
          continue
        }
        if (text[j] === '\n') break
        if (text[j] === '[') depth += 1
        else if (text[j] === ']') {
          depth -= 1
          if (depth === 0) {
            foundClose = j
            break
          }
        }
        j += 1
      }

      if (foundClose !== -1 && text[foundClose + 1] === '(') {
        const destStart = foundClose + 2
        let k = destStart
        let parenDepth = 1
        while (k < text.length && parenDepth > 0) {
          if (text[k] === '\\' && k + 1 < text.length) {
            k += 2
            continue
          }
          if (text[k] === '\n') break
          if (text[k] === '(') parenDepth += 1
          else if (text[k] === ')') parenDepth -= 1
          k += 1
        }

        if (parenDepth === 0) {
          const inner = text.slice(destStart, k - 1)
          const destMatch = inner.match(/^(\s*)(<[^>]+>|[^\s]+)(\s+"[^"]*"|\s+'[^']*')?(\s*)$/)
          if (destMatch) {
            const [, lead, rawDest, title = '', trail] = destMatch
            const unwrapped = rawDest.startsWith('<') && rawDest.endsWith('>') ? rawDest.slice(1, -1) : rawDest
            const resolved = normalizeCleanUrl(unwrapped, pageRoute, siteOrigin)
            const formattedDest = rawDest.startsWith('<') && rawDest.endsWith('>') ? `<${resolved}>` : resolved
            out += `${text.slice(start, foundClose + 1)}(${lead}${formattedDest}${title}${trail})`
            i = k
            continue
          }
        }
      }
    }

    out += text[i]
    i += 1
  }

  return out
}

function cleanProseBlock(prose, options, containerStack) {
  const { isEn, pageRoute, siteOrigin, shotsManifest } = options

  let text = prose

  // 1. Strip <script>...</script>, <style>...</style>, and HTML comments.
  text = text.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '')
  text = text.replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, '')
  text = text.replace(/<!--[\s\S]*?-->/g, '')

  // 2. Transform custom Vue components and HTML elements outside inline code spans.
  text = transformOutsideInlineCode(text, (chunk) => {
    let out = chunk

    // <PageMetaBar ... />
    out = out.replace(
      /<PageMetaBar\b((?:"[^"]*"|'[^']*'|[^'"<>])*)(?:\/>|>[\s\S]*?<\/PageMetaBar>)/gi,
      (_match, attrSource) => formatPageMetaBar(parseTagAttributes(attrSource), isEn)
    )

    // <ThemedShot ... /> and <ThemedDiagram ... />
    out = out.replace(
      /<(ThemedShot|ThemedDiagram)\b((?:"[^"]*"|'[^']*'|[^'"<>])*)(?:\/>|>[\s\S]*?<\/\1>)/gi,
      (_match, tagName, attrSource) => formatFigureComponent(tagName, parseTagAttributes(attrSource), shotsManifest)
    )

    // <FeedbackCenter ... />
    out = out.replace(
      /<FeedbackCenter\b((?:"[^"]*"|'[^']*'|[^'"<>])*)(?:\/>|>[\s\S]*?<\/FeedbackCenter>)/gi,
      () =>
        isEn
          ? `[Interactive component: Official Feedback Center — available at ${siteOrigin}/en/feedback]`
          : `[交互组件：官方反馈中心，请在网页端访问 ${siteOrigin}/feedback 使用]`
    )

    // <Badge ... /> or <VPBadge ... />
    out = out.replace(
      /<(?:VP)?Badge\b((?:"[^"]*"|'[^']*'|[^'"<>])*)(?:\/>|>([\s\S]*?)<\/(?:VP)?Badge>)/gi,
      (_match, attrSource, inner = '') => {
        const attrs = parseTagAttributes(attrSource)
        const label = (attrs.get('text') || inner).trim()
        return label ? `[${label}]` : ''
      }
    )

    // <details> / <summary>
    out = out.replace(/<summary\b[^>]*>([\s\S]*?)<\/summary>/gi, (_match, inner) => {
      const label = inner.trim()
      return label ? `**${label}**` : ''
    })
    out = out.replace(/<\/?details\b[^>]*>/gi, '')

    // <img ...>
    out = out.replace(/<img\b((?:"[^"]*"|'[^']*'|[^'"<>])*)\/?>/gi, (_match, attrSource) => {
      const alt = (parseTagAttributes(attrSource).get('alt') || '').trim()
      return alt ? `[Figure: ${alt}]` : ''
    })

    // <a href="...">text</a>
    out = out.replace(
      /<a\b((?:"[^"]*"|'[^']*'|[^'"<>])*)>([\s\S]*?)<\/a>/gi,
      (_match, attrSource, inner) => {
        const href = (parseTagAttributes(attrSource).get('href') || '').trim()
        const label = inner.trim()
        if (!href) return label
        const resolved = normalizeCleanUrl(href, pageRoute, siteOrigin)
        return label ? `[${label}](${resolved})` : resolved
      }
    )

    // Unwrap benign visual HTML wrapper tags without touching placeholders like <DataDir>.
    out = out.replace(
      /<\/?(?:div|span|figure|figcaption|section|article|aside|header|footer|p|kbd|sup|sub|mark|small|center)\b[^>]*>/gi,
      ''
    )

    return out
  })

  // 3. Rewrite Markdown links/images (supporting inline code spans inside link labels).
  text = rewriteMarkdownLinks(text, pageRoute, siteOrigin)

  // 4. Line-by-line cleanup for <br> (table-safe) and VitePress ::: containers.
  const lines = text.split('\n')
  const cleanedLines = []

  const CALLOUT_LABELS = {
    tip: isEn ? 'Tip' : '提示',
    info: isEn ? 'Info' : '说明',
    warning: isEn ? 'Warning' : '注意',
    danger: isEn ? 'Danger' : '警告',
    details: isEn ? 'Details' : '详情',
  }

  for (const rawLine of lines) {
    const openContainer = rawLine.match(/^(\s*(?:(?:[-*+]|\d+\.)\s+)?):::\s*(code-group|tip|info|warning|danger|details)(?:\s+(.*))?$/i)
    if (openContainer) {
      const prefix = openContainer[1] || ''
      const kind = openContainer[2].toLowerCase()
      const title = (openContainer[3] || '').trim()
      containerStack.push(kind)
      if (kind !== 'code-group') {
        const label = CALLOUT_LABELS[kind] || kind.toUpperCase()
        const callout = title ? `**${label}: ${title}**` : `**${label}**`
        cleanedLines.push(`${prefix}${callout}`)
        if (!prefix.trim()) {
          cleanedLines.push('')
        }
      }
      continue
    }

    if (/^\s*:::\s*$/.test(rawLine) && containerStack.length > 0) {
      containerStack.pop()
      continue
    }

    const isTableRow = /^\s*\|.*\|\s*$/.test(rawLine)
    const brFixed = transformOutsideInlineCode(rawLine, (chunk) =>
      chunk.replace(/<br\s*\/?>/gi, isTableRow ? '; ' : '\n')
    )
    cleanedLines.push(brFixed)
  }

  return cleanedLines.join('\n')
}

function buildHomeHeroMarkdown(frontmatter, isEn, pageRoute, siteOrigin) {
  const parts = []
  const hero = frontmatter.hero || {}
  const heading = (hero.name || frontmatter.title || 'MangaAlpha').trim()
  const subtitle = (hero.text || '').trim()
  const tagline = (hero.tagline || '').trim()

  parts.push(`# ${subtitle ? `${heading} — ${subtitle}` : heading}`)
  if (tagline) parts.push('', tagline)

  if (Array.isArray(frontmatter.features) && frontmatter.features.length > 0) {
    parts.push('', isEn ? '## Core Capabilities' : '## 核心特性', '')
    for (const feature of frontmatter.features) {
      const title = (feature.title || '').trim()
      const details = (feature.details || '').trim()
      const link = feature.link ? normalizeCleanUrl(feature.link, pageRoute, siteOrigin) : ''
      if (!title && !details) continue
      const linkSuffix = link ? ` ([${feature.linkText || (isEn ? 'Learn more' : '查看详情')}](${link}))` : ''
      parts.push(`- **${title}**: ${details}${linkSuffix}`)
    }
  }

  return parts.join('\n')
}

/**
 * Cleans a raw VitePress Markdown file into readable plain Markdown suitable
 * for llms-full.txt while preserving headings, tables, CLI flags, CIDRs, and
 * fenced code blocks verbatim.
 */
export function cleanMarkdownForLlms(raw, options = {}) {
  const {
    isEn = false,
    pageRoute = '/',
    siteOrigin = 'https://malpha.cc',
    shotsManifest = {},
  } = options

  const { frontmatter, body } = parseFrontmatter(raw)
  const segments = splitCodeFences(body)
  const containerStack = []

  const transformedSegments = segments.map((segment) => {
    if (segment.type === 'code') return segment
    const cleaned = cleanProseBlock(segment.text, { isEn, pageRoute, siteOrigin, shotsManifest }, containerStack)
    return { type: 'prose', text: cleaned.replace(/\n{3,}/g, '\n\n') }
  })

  // Re-join segments without introducing >1 consecutive blank line at prose/code boundaries,
  // while preserving leading horizontal indentation on list-continuation lines.
  const parts = []
  for (const seg of transformedSegments) {
    if (seg.type === 'prose') {
      const stripped = seg.text.replace(/^(?:[ \t]*\n)+|(?:\n[ \t]*)+$/g, '')
      if (!stripped.trim()) continue
      parts.push(stripped)
    } else {
      parts.push(seg.text)
    }
  }
  let cleanedBody = parts.join('\n\n').replace(/^(?:[ \t]*\n)+|(?:\n[ \t]*)+$/g, '')

  if (frontmatter.layout === 'home') {
    const heroBlock = buildHomeHeroMarkdown(frontmatter, isEn, pageRoute, siteOrigin)
    cleanedBody = cleanedBody ? `${heroBlock}\n\n${cleanedBody}` : heroBlock
  }

  let heading = ''
  let bodyWithoutH1 = cleanedBody
  const h1Match = cleanedBody.match(/^#\s+(.+?)(?:\n+|$)/)
  if (h1Match) {
    heading = h1Match[1].replace(/`/g, '').trim()
    bodyWithoutH1 = cleanedBody.slice(h1Match[0].length).trim()
  }

  const title = (frontmatter.title || heading || pageRoute).trim()
  const description = (frontmatter.description || '').trim()

  return {
    title,
    heading: heading || title,
    description,
    frontmatter,
    markdown: cleanedBody,
    bodyWithoutH1,
  }
}

export function fileToRoute(relFile) {
  const posix = relFile.replace(/\\/g, '/')
  if (posix === 'index.md') return '/'
  if (posix.endsWith('/index.md')) return `/${posix.slice(0, -'index.md'.length)}`
  return `/${posix.replace(/\.md$/i, '')}`
}

function linkToPageFile(link, pageSet) {
  if (!link || /^(?:https?:|mailto:|tel:)/i.test(link)) return null
  const cleanPath = link.split(/[?#]/, 1)[0].replace(/^\/+/, '')
  if (!cleanPath) return pageSet.has('index.md') ? 'index.md' : null
  const stem = cleanPath.replace(/\/+$/, '').replace(/\.(?:md|html)$/i, '')
  const candidates = cleanPath.endsWith('/')
    ? [`${cleanPath}index.md`, `${stem}.md`]
    : [`${stem}.md`, `${stem}/index.md`]
  return candidates.find((candidate) => pageSet.has(candidate)) || null
}

function extractSidebarGroups(sidebarEntry, fallbackTitle) {
  if (Array.isArray(sidebarEntry)) {
    const groups = []
    for (const item of sidebarEntry) {
      if (Array.isArray(item?.items)) {
        groups.push({ title: item.text || fallbackTitle, items: item.items })
      } else if (item?.link) {
        groups.push({ title: fallbackTitle, items: [item] })
      }
    }
    return groups
  }
  if (sidebarEntry && Array.isArray(sidebarEntry.items)) {
    return [{ title: sidebarEntry.text || fallbackTitle, items: sidebarEntry.items }]
  }
  return []
}

function* flattenMenuItems(items) {
  if (!Array.isArray(items)) return
  for (const item of items) {
    if (item?.link) yield item
    if (Array.isArray(item?.items)) yield* flattenMenuItems(item.items)
  }
}

/**
 * Orders all Markdown pages for a locale ('root' or 'en') deterministically
 * following VitePress nav + sidebar hierarchy, followed by any remaining pages
 * sorted lexicographically.
 */
export function collectLocaleSections(config, localeKey, allPages) {
  const isEn = localeKey === 'en'
  const localePages = allPages
    .filter((file) => (isEn ? file.startsWith('en/') : !file.startsWith('en/')))
    .sort((a, b) => (a < b ? -1 : a > b ? 1 : 0))
  const pageSet = new Set(localePages)
  const seen = new Set()
  const sections = []

  const addSection = (title, entries) => {
    const filtered = []
    for (const entry of entries) {
      if (!entry.file || seen.has(entry.file) || !pageSet.has(entry.file)) continue
      seen.add(entry.file)
      filtered.push(entry)
    }
    if (filtered.length > 0) {
      sections.push({ title, pages: filtered })
    }
  }

  // 1. Locale Home page first.
  const homeFile = isEn ? 'en/index.md' : 'index.md'
  if (pageSet.has(homeFile)) {
    addSection(isEn ? 'Home' : '首页', [{ file: homeFile, navTitle: isEn ? 'MangaAlpha Home' : 'MangaAlpha 首页' }])
  }

  const localeTheme = config.site?.locales?.[localeKey]?.themeConfig || {}
  const nav = Array.isArray(localeTheme.nav) ? localeTheme.nav : []
  const sidebarObj =
    localeTheme.sidebar && !Array.isArray(localeTheme.sidebar) && typeof localeTheme.sidebar === 'object'
      ? localeTheme.sidebar
      : {}
  const sidebarKeys = Object.keys(sidebarObj)
  const consumedSidebarKeys = new Set()

  const consumeSidebarKey = (sbKey, fallbackTitle) => {
    if (consumedSidebarKeys.has(sbKey)) return
    consumedSidebarKeys.add(sbKey)
    const groups = extractSidebarGroups(sidebarObj[sbKey], fallbackTitle)
    for (const group of groups) {
      const entries = []
      for (const item of flattenMenuItems(group.items)) {
        const file = linkToPageFile(item.link, pageSet)
        if (file) entries.push({ file, navTitle: item.text })
      }
      addSection(group.title || fallbackTitle, entries)
    }
  }

  // 2. Follow nav order to pick sidebar sections and top-level pages (e.g. /feedback).
  for (const navItem of nav) {
    if (!navItem?.link) continue
    const matchingKey = sidebarKeys
      .filter((key) => navItem.link.startsWith(key))
      .sort((a, b) => b.length - a.length)[0]

    if (matchingKey) {
      consumeSidebarKey(matchingKey, navItem.text || matchingKey)
    } else {
      const file = linkToPageFile(navItem.link, pageSet)
      if (file) {
        addSection(navItem.text || file, [{ file, navTitle: navItem.text }])
      }
    }
  }

  // 3. Any remaining sidebar sections not directly linked from nav.
  for (const sbKey of sidebarKeys) {
    if (!consumedSidebarKeys.has(sbKey)) {
      consumeSidebarKey(sbKey, sbKey)
    }
  }

  // 4. Any remaining Markdown pages in deterministic lexicographical order.
  const leftovers = localePages
    .filter((file) => !seen.has(file))
    .map((file) => ({ file, navTitle: '' }))
  if (leftovers.length > 0) {
    addSection(isEn ? 'Additional Documentation' : '其他文档', leftovers)
  }

  return sections
}

function renderIndexFile({ siteOrigin, zhSections, enSections, pageMap, siteDescriptionZh, siteDescriptionEn }) {
  const lines = [
    '# MangaAlpha',
    '',
    `> ${siteDescriptionZh}`,
    `> ${siteDescriptionEn}`,
    '',
    '## Full Documentation Compendiums',
    '',
    `- [中文完整文档（Full Chinese Documentation）](${siteOrigin}/llms-full.txt): 完整简体中文 Markdown 文档合集，按官网导航与侧边栏顺序聚合全部中文页面。`,
    `- [Complete English Documentation](${siteOrigin}/en/llms-full.txt): Complete English Markdown documentation compendium ordered by navigation and sidebar hierarchy.`,
    '',
    `## 中文文档（默认 · ${siteOrigin}/）`,
  ]

  for (const section of zhSections) {
    lines.push('', `### ${section.title}`, '')
    for (const item of section.pages) {
      const doc = pageMap.get(item.file)
      const label = item.navTitle || doc.title
      const desc = doc.description ? `: ${doc.description}` : ''
      lines.push(`- [${label}](${doc.url})${desc}`)
    }
  }

  lines.push('', `## English Documentation (${siteOrigin}/en/)`)

  for (const section of enSections) {
    lines.push('', `### ${section.title}`, '')
    for (const item of section.pages) {
      const doc = pageMap.get(item.file)
      const label = item.navTitle || doc.title
      const desc = doc.description ? `: ${doc.description}` : ''
      lines.push(`- [${label}](${doc.url})${desc}`)
    }
  }

  lines.push('')
  return lines.join('\n')
}

function renderFullCompendium({ isEn, siteOrigin, sections, pageMap, siteDescription }) {
  const header = isEn
    ? [
        '# MangaAlpha Complete Documentation (English)',
        '',
        `> ${siteDescription}`,
        `> Site: ${siteOrigin}/en/`,
        `> Index: ${siteOrigin}/llms.txt`,
        `> Chinese Full Docs: ${siteOrigin}/llms-full.txt`,
      ]
    : [
        '# MangaAlpha 完整中文文档（Full Documentation）',
        '',
        `> ${siteDescription}`,
        `> Site: ${siteOrigin}/`,
        `> Index: ${siteOrigin}/llms.txt`,
        `> English Full Docs: ${siteOrigin}/en/llms-full.txt`,
      ]

  const blocks = [header.join('\n')]

  for (const section of sections) {
    for (const item of section.pages) {
      const doc = pageMap.get(item.file)
      const metaLines = [
        `# ${doc.heading}`,
        '',
        `- URL: ${doc.url}`,
        `- ${isEn ? 'Section' : '所属栏目'}: ${section.title}`,
      ]
      if (doc.description) {
        metaLines.push(`- ${isEn ? 'Summary' : '摘要'}: ${doc.description}`)
      }
      if (doc.bodyWithoutH1) {
        metaLines.push('', doc.bodyWithoutH1)
      }
      blocks.push(metaLines.join('\n'))
    }
  }

  return `${blocks.join('\n\n---\n\n')}\n`
}

function findLeakedVueTags(markdown) {
  const leaked = []
  for (const segment of splitCodeFences(markdown)) {
    if (segment.type === 'code') continue
    transformOutsideInlineCode(segment.text, (chunk) => {
      for (const match of chunk.matchAll(/<(PageMetaBar|ThemedShot|ThemedDiagram|FeedbackCenter|script\s+setup)\b/gi)) {
        leaked.push(match[1])
      }
      return chunk
    })
    for (const line of segment.text.split('\n')) {
      if (/^\s*(?:(?:[-*+]|\d+\.)\s+)?:::(?:\s|$)/.test(line)) {
        leaked.push(':::')
      }
    }
  }
  return leaked
}

export function validateLlmsArtifacts(artifacts, { siteOrigin, zhPages, enPages }) {
  const errors = []

  for (const [relPath, content] of Object.entries(artifacts)) {
    if (typeof content !== 'string' || content.trim().length === 0) {
      errors.push(`${relPath}: generated output is empty`)
      continue
    }
    for (const violation of scanPrivacy(content, relPath)) {
      errors.push(`privacy violation: ${violation}`)
    }
    const leakedTags = findLeakedVueTags(content)
    if (leakedTags.length > 0) {
      errors.push(`${relPath}: leaked raw Vue/VitePress tag(s): ${[...new Set(leakedTags)].join(', ')}`)
    }
  }

  const indexText = artifacts['llms.txt'] || ''
  const zhFull = artifacts['llms-full.txt'] || ''
  const enFull = artifacts['en/llms-full.txt'] || ''

  if (!indexText.includes(`${siteOrigin}/llms-full.txt`)) {
    errors.push('llms.txt: missing link to /llms-full.txt')
  }
  if (!indexText.includes(`${siteOrigin}/en/llms-full.txt`)) {
    errors.push('llms.txt: missing link to /en/llms-full.txt')
  }

  if (zhPages.length === 0) errors.push('no Chinese Markdown pages found')
  if (enPages.length === 0) errors.push('no English Markdown pages found')

  for (const doc of zhPages) {
    if (!indexText.includes(`(${doc.url})`)) {
      errors.push(`llms.txt: missing Chinese page URL ${doc.url}`)
    }
    if (!zhFull.includes(`- URL: ${doc.url}\n`)) {
      errors.push(`llms-full.txt: missing Chinese page ${doc.url}`)
    }
  }

  for (const doc of enPages) {
    if (!indexText.includes(`(${doc.url})`)) {
      errors.push(`llms.txt: missing English page URL ${doc.url}`)
    }
    if (!enFull.includes(`- URL: ${doc.url}\n`)) {
      errors.push(`en/llms-full.txt: missing English page ${doc.url}`)
    }
  }

  // Enforce strict locale separation in page headers.
  const zhHeaderUrls = [...zhFull.matchAll(/^- URL: (.+)$/gm)].map((m) => m[1])
  for (const url of zhHeaderUrls) {
    if (url.startsWith(`${siteOrigin}/en/`)) {
      errors.push(`llms-full.txt: English page leaked into Chinese compendium (${url})`)
    }
  }
  const enHeaderUrls = [...enFull.matchAll(/^- URL: (.+)$/gm)].map((m) => m[1])
  for (const url of enHeaderUrls) {
    if (!url.startsWith(`${siteOrigin}/en/`)) {
      errors.push(`en/llms-full.txt: non-English page leaked into English compendium (${url})`)
    }
  }

  return errors
}

export async function buildLlmsArtifacts({ docsDir = DEFAULT_DOCS_DIR } = {}) {
  const resolvedDocsDir = path.resolve(docsDir)
  const config = await resolveConfig(resolvedDocsDir)
  const siteOrigin = new URL(config.sitemap?.hostname || 'https://malpha.cc').origin

  let shotsManifest = {}
  const manifestPath = path.join(resolvedDocsDir, '.vitepress', 'shots-manifest.json')
  try {
    shotsManifest = JSON.parse(await readFile(manifestPath, 'utf8'))
  } catch {
    shotsManifest = {}
  }

  const allPages = [...config.pages].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0))
  const zhSections = collectLocaleSections(config, 'root', allPages)
  const enSections = collectLocaleSections(config, 'en', allPages)

  const pageMap = new Map()
  for (const file of allPages) {
    const isEn = file.startsWith('en/')
    const route = fileToRoute(file)
    const url = `${siteOrigin}${route}`
    const raw = await readFile(path.join(resolvedDocsDir, file), 'utf8')
    const cleaned = cleanMarkdownForLlms(raw, {
      isEn,
      pageRoute: route,
      siteOrigin,
      shotsManifest,
    })
    pageMap.set(file, {
      file,
      route,
      url,
      isEn,
      ...cleaned,
    })
  }

  const zhPages = zhSections.flatMap((section) => section.pages.map((p) => pageMap.get(p.file)))
  const enPages = enSections.flatMap((section) => section.pages.map((p) => pageMap.get(p.file)))

  const siteDescriptionZh =
    config.site?.locales?.root?.description || config.site?.description || 'MangaAlpha Documentation'
  const siteDescriptionEn =
    config.site?.locales?.en?.description || config.site?.description || 'MangaAlpha Documentation'

  const artifacts = {
    'llms.txt': renderIndexFile({
      siteOrigin,
      zhSections,
      enSections,
      pageMap,
      siteDescriptionZh,
      siteDescriptionEn,
    }),
    'llms-full.txt': renderFullCompendium({
      isEn: false,
      siteOrigin,
      sections: zhSections,
      pageMap,
      siteDescription: siteDescriptionZh,
    }),
    'en/llms-full.txt': renderFullCompendium({
      isEn: true,
      siteOrigin,
      sections: enSections,
      pageMap,
      siteDescription: siteDescriptionEn,
    }),
  }

  const errors = validateLlmsArtifacts(artifacts, { siteOrigin, zhPages, enPages })
  return {
    artifacts,
    errors,
    stats: {
      siteOrigin,
      zhPageCount: zhPages.length,
      enPageCount: enPages.length,
      totalPageCount: zhPages.length + enPages.length,
      sizes: Object.fromEntries(
        Object.entries(artifacts).map(([key, value]) => [key, Buffer.byteLength(value, 'utf8')])
      ),
    },
  }
}

export async function generateLlms({ docsDir = DEFAULT_DOCS_DIR, outDir = DEFAULT_OUT_DIR, checkOnly = false } = {}) {
  const result = await buildLlmsArtifacts({ docsDir })
  if (result.errors.length > 0) {
    const err = new Error(
      `LLMs generation check failed (${result.errors.length} issue${result.errors.length === 1 ? '' : 's'}):\n` +
        result.errors.map((issue) => `- ${issue}`).join('\n')
    )
    err.issues = result.errors
    throw err
  }

  if (!checkOnly) {
    const resolvedOutDir = path.resolve(outDir)
    for (const [relPath, content] of Object.entries(result.artifacts)) {
      const targetPath = path.join(resolvedOutDir, relPath)
      await mkdir(path.dirname(targetPath), { recursive: true })
      await writeFile(targetPath, content, 'utf8')
    }
  }

  return result
}

export function parseCliArgs(argv) {
  const parsed = { checkOnly: false, outDir: DEFAULT_OUT_DIR, docsDir: DEFAULT_DOCS_DIR }
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i]
    if (arg === '--check') {
      parsed.checkOnly = true
    } else if (arg === '--out-dir') {
      const next = argv[++i]
      if (!next) throw new Error('--out-dir requires a directory argument')
      parsed.outDir = path.resolve(next)
    } else if (arg.startsWith('--out-dir=')) {
      parsed.outDir = path.resolve(arg.slice('--out-dir='.length))
    } else if (arg === '--docs-dir') {
      const next = argv[++i]
      if (!next) throw new Error('--docs-dir requires a directory argument')
      parsed.docsDir = path.resolve(next)
    } else if (arg.startsWith('--docs-dir=')) {
      parsed.docsDir = path.resolve(arg.slice('--docs-dir='.length))
    } else {
      throw new Error(`Unknown argument: ${arg}`)
    }
  }
  return parsed
}

async function main() {
  const opts = parseCliArgs(process.argv.slice(2))
  const { stats } = await generateLlms(opts)
  const modeLabel = opts.checkOnly ? 'LLMs check passed' : `LLMs files generated in ${opts.outDir}`
  console.log(
    `${modeLabel} (${stats.zhPageCount} zh + ${stats.enPageCount} en pages; ` +
      `llms.txt=${stats.sizes['llms.txt']}B, ` +
      `llms-full.txt=${stats.sizes['llms-full.txt']}B, ` +
      `en/llms-full.txt=${stats.sizes['en/llms-full.txt']}B; 0 privacy issues).`
  )
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
if (isMain) {
  main().catch((err) => {
    console.error(err instanceof Error ? err.message : String(err))
    process.exitCode = 1
  })
}
