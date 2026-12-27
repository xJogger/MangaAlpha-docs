import assert from 'node:assert/strict'
import test from 'node:test'

import { validateCodenameBoundary, validateLatestVersionSync } from './check-docs.mjs'

function makeHealthyLatestSyncInput(tag = 'v4.10.0') {
  return {
    latestJsonText: JSON.stringify({ tagName: tag }),
    rootThemeConfig: {
      nav: [{ text: '更新日志', link: `/changelog/${tag}`, activeMatch: '^/changelog/' }],
      sidebar: {
        '/changelog/': [
          {
            text: '更新日志',
            items: [
              { text: `${tag}（当前稳定版）`, link: `/changelog/${tag}` },
              { text: 'v4.9.0', link: '/changelog/v4.9.0' },
            ],
          },
        ],
      },
      footer: {
        message: `基于 MIT 许可开源 · 当前稳定版 ${tag} · <span class="ma-codename">誓言</span>`,
      },
    },
    enThemeConfig: {
      nav: [{ text: 'Changelog', link: `/en/changelog/${tag}`, activeMatch: '^/en/changelog/' }],
      sidebar: {
        '/en/changelog/': [
          {
            text: 'Changelog',
            items: [
              { text: `${tag} (Latest Stable)`, link: `/en/changelog/${tag}` },
              { text: 'v4.9.0', link: '/en/changelog/v4.9.0' },
            ],
          },
        ],
      },
      footer: {
        message: `Open-source under MIT License · Latest stable ${tag} · Codename: Oath`,
      },
    },
    pageSet: new Set([`changelog/${tag}.md`, `en/changelog/${tag}.md`]),
    zhIndexText: `text: 下载 ${tag}\nlink: https://github.com/xJogger/MangaAlpha/releases/tag/${tag}\nxjogger/mangaalpha:${tag}\n[发布说明](/changelog/${tag})`,
    enIndexText: `text: Download ${tag}\nlink: https://github.com/xJogger/MangaAlpha/releases/tag/${tag}\nxjogger/mangaalpha:${tag}\n[Changelog](/en/changelog/${tag})`,
  }
}

test('Gate 1 allows codename on vX.0.0 major releases and rejects codename on minor/patch releases', () => {
  const clean = validateCodenameBoundary({
    changelogTexts: new Map([
      ['changelog/v4.0.0.md', '---\ndescription: "MangaAlpha v4.0.0（代号：誓言）"\n---\n# `v4.0.0`「誓言」\n'],
      ['changelog/v4.10.0.md', '---\ndescription: "MangaAlpha v4.10.0 更新日志"\n---\n# `v4.10.0`\n`v4.10.0` 是一次升级。\n'],
      ['en/changelog/v4.10.0.md', '---\ndescription: "MangaAlpha v4.10.0 changelog"\n---\n# `v4.10.0`\n`v4.10.0` is a release.\n'],
    ]),
    zhFooterMessage: '基于 MIT 许可开源 · 当前稳定版 v4.10.0 · <span class="ma-codename">誓言</span>',
    enFooterMessage: 'Open-source under MIT License · Latest stable v4.10.0 · Codename: Oath',
  })
  assert.deepEqual(clean, [])

  const badMinor = validateCodenameBoundary({
    changelogTexts: new Map([
      ['changelog/v4.10.0.md', '---\ndescription: "MangaAlpha v4.10.0（代号：誓言）"\n---\n`v4.10.0`（代号 **「誓言」**）\n'],
      ['en/changelog/v4.10.0.md', '---\ndescription: "MangaAlpha v4.10.0 (Codename: Oath)"\n---\n`v4.10.0` (**Oath**)\n'],
    ]),
    zhFooterMessage: '基于 MIT 许可开源 · 当前稳定版 v4.10.0',
    enFooterMessage: 'Open-source under MIT License · Latest stable v4.10.0',
  })
  assert.ok(badMinor.some((e) => e.includes('changelog/v4.10.0.md') && e.includes('non-major changelog')))
  assert.ok(badMinor.some((e) => e.includes('en/changelog/v4.10.0.md') && e.includes('non-major changelog')))
  assert.ok(badMinor.some((e) => e.includes('root footer') && e.includes('ma-codename')))
  assert.ok(badMinor.some((e) => e.includes('en footer') && e.includes('Codename:')))
})

test('Gate 2 verifies single-source version sync against releases/latest.json and catches drift', () => {
  const healthy = makeHealthyLatestSyncInput('v4.10.0')
  assert.deepEqual(validateLatestVersionSync(healthy), [])

  const drifted = makeHealthyLatestSyncInput('v4.10.0')
  drifted.rootThemeConfig.nav[0].link = '/changelog/v4.9.0'
  drifted.rootThemeConfig.footer.message = '基于 MIT 许可开源 · 当前稳定版 v4.9.0 · <span class="ma-codename">誓言</span>'
  drifted.enThemeConfig.sidebar['/en/changelog/'][0].items[0].text = 'v4.10.0'
  drifted.enThemeConfig.sidebar['/en/changelog/'][0].items[1].text = 'v4.9.0 (Latest Stable)'
  drifted.zhIndexText = drifted.zhIndexText.replaceAll('v4.10.0', 'v4.9.0')
  drifted.enIndexText = drifted.enIndexText.replace('xjogger/mangaalpha:v4.10.0', 'xjogger/mangaalpha:v4.9.0')

  const errs = validateLatestVersionSync(drifted)
  assert.ok(errs.some((e) => e.includes('root nav')))
  assert.ok(errs.some((e) => e.includes('root footer')))
  assert.ok(errs.some((e) => e.includes('en sidebar')))
  assert.ok(errs.some((e) => e.includes('docs/index.md') && e.includes('下载 v4.10.0')))
  assert.ok(errs.some((e) => e.includes('docs/en/index.md') && e.includes('xjogger/mangaalpha:v4.9.0')))
})
