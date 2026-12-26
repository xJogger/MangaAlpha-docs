import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { mkdtemp, readFile, rm, stat } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'
import {
  cleanMarkdownForLlms,
  parseFrontmatter,
  privateKinds,
  scanPrivacy,
  validateLlmsArtifacts,
} from './generate-llms.mjs'

const execFileAsync = promisify(execFile)
const REPO_ROOT = fileURLToPath(new URL('../', import.meta.url))
const GENERATOR_SCRIPT = path.join(REPO_ROOT, 'scripts', 'generate-llms.mjs')

test('cleanMarkdownForLlms strips frontmatter, Vue components, script/style, and containers while preserving code & tables', () => {
  const sample = `---
title: Sample Guide
description: "Concise summary of the sample guide."
---

<script setup lang="ts">
const secret = 'not-rendered'
</script>

<style scoped>
.demo { color: red; }
</style>

<!-- Internal reviewer comment that must be stripped -->

# Sample Guide

<PageMetaBar role="Operators" entry="/admin" since="v4.9.0" />

Use \`<DataDir>\` with \`--trusted-proxies\` and \`FK115_DATA_DIR\`.
Read [CLI Reference](/en/reference/cli-and-env) and [\`mangaalpha.koplugin\`](../clients/koreader.md).

<ThemedShot
  id="demo-shot"
  alt="Fallback alt text"
  caption="Desktop bookshelf screenshot in light and dark themes."
/>

<ThemedShot id="manifest-only-shot" />

<ThemedDiagram
  id="arch-demo"
  light="/diagrams/arch-light.svg"
  :width="1140"
  alt="System architecture diagram"
  caption="Layered multi-source architecture diagram."
/>

<details>
<summary>More details</summary>

<ThemedShot id="empty-shot" />

</details>

::: code-group

\`\`\`bash [Linux]
# Fenced code must stay verbatim, including tags like <ThemedShot id="inside-code" />
./mangaalpha --port 25600 --trusted-proxies 10.0.0.0/8,192.168.0.0/16
\`\`\`

\`\`\`powershell [Windows]
.\\mangaalpha.exe --no-tray
\`\`\`

:::

::: warning Security Notice
Never expose port \`25600\` without TLS.
:::

5. ::: tip Same-domain backend switch
   Clear cached tokens when switching servers on the same hostname.
   :::

| Flag | Env | Default |
| --- | --- | --- |
| \`--data-dir\` | \`FK115_DATA_DIR\` | Windows: \`<exeDir>\\data\`<br>Linux: \`./data\` |
`

  const cleaned = cleanMarkdownForLlms(sample, {
    isEn: true,
    pageRoute: '/en/guide/sample',
    siteOrigin: 'https://malpha.cc',
    shotsManifest: {
      'manifest-only-shot': {
        alt: 'Manifest alt',
        caption: 'Caption loaded from shots manifest.',
      },
    },
  })

  assert.equal(cleaned.title, 'Sample Guide')
  assert.equal(cleaned.description, 'Concise summary of the sample guide.')

  const text = cleaned.markdown
  assert.doesNotMatch(text, /^---\n/m)
  assert.doesNotMatch(text, /<script\b/i)
  assert.doesNotMatch(text, /not-rendered/)
  assert.doesNotMatch(text, /<style\b/i)
  assert.doesNotMatch(text, /Internal reviewer comment/)
  assert.doesNotMatch(text, /<PageMetaBar\b/)
  assert.doesNotMatch(text, /<ThemedDiagram\b/)
  assert.doesNotMatch(text, /<\/?details\b/)
  assert.doesNotMatch(text, /<\/?summary\b/)
  assert.doesNotMatch(text, /^:::/m)
  assert.doesNotMatch(text, /<br\s*\/?>/i)

  assert.match(text, /> Audience: Operators \| Entry: \/admin \| Since: v4\.9\.0/)
  assert.match(text, /\[Figure: Desktop bookshelf screenshot in light and dark themes\.\]/)
  assert.match(text, /\[Figure: Caption loaded from shots manifest\.\]/)
  assert.match(text, /\[Figure: Layered multi-source architecture diagram\.\]/)
  assert.match(text, /\*\*More details\*\*/)
  assert.match(text, /\*\*Warning: Security Notice\*\*/)

  // Links resolved against https://malpha.cc (including links with inline code labels)
  assert.match(text, /\[CLI Reference\]\(https:\/\/malpha\.cc\/en\/reference\/cli-and-env\)/)
  assert.match(text, /\[`mangaalpha\.koplugin`\]\(https:\/\/malpha\.cc\/en\/clients\/koreader\)/)

  // Placeholders, tables, CLI flags, CIDRs, and fenced code blocks preserved verbatim
  assert.match(text, /`<DataDir>`/)
  assert.match(text, /<ThemedShot id="inside-code" \/>/)
  assert.match(text, /\.\/mangaalpha --port 25600 --trusted-proxies 10\.0\.0\.0\/8,192\.168\.0\.0\/16/)
  assert.match(text, /\| `--data-dir` \| `FK115_DATA_DIR` \| Windows: `<exeDir>\\data`; Linux: `\.\/data` \|/)
})

test('parseFrontmatter extracts home hero and features into clean Markdown', () => {
  const homeSample = `---
layout: home
title: "MangaAlpha"
description: "Self-hosted manga server"
hero:
  name: "MangaAlpha"
  text: "Reading Ecosystem"
  tagline: "Pure Go single binary"
features:
  - title: Union Libraries
    details: Layered read-only mounts.
    link: /en/guide/storage-and-libraries
    linkText: Explore storage
---

## Quick Start

Run \`./mangaalpha\`.
`
  const { frontmatter } = parseFrontmatter(homeSample)
  assert.equal(frontmatter.layout, 'home')
  assert.equal(frontmatter.hero.name, 'MangaAlpha')
  assert.equal(frontmatter.features.length, 1)

  const cleaned = cleanMarkdownForLlms(homeSample, {
    isEn: true,
    pageRoute: '/en/',
    siteOrigin: 'https://malpha.cc',
  })
  assert.match(cleaned.markdown, /^# MangaAlpha — Reading Ecosystem/)
  assert.match(cleaned.markdown, /Pure Go single binary/)
  assert.match(
    cleaned.markdown,
    /- \*\*Union Libraries\*\*: Layered read-only mounts\. \(\[Explore storage\]\(https:\/\/malpha\.cc\/en\/guide\/storage-and-libraries\)\)/
  )
})

test('privateKinds rejects synthetic local paths, private LAN IPs, and tokens while allowing documented CIDRs', () => {
  // Synthetic local home/user/root paths
  assert.deepEqual(privateKinds('mount ' + '/' + 'home/alice/manga'), ['local home path'])
  assert.deepEqual(privateKinds('path ' + '/' + 'Users/bob/Library'), ['local home path'])
  assert.deepEqual(privateKinds('C:' + '\\' + 'Users\\carol\\manga'), ['local home path'])
  assert.deepEqual(privateKinds('file ' + '/' + 'root/secret.env'), ['local home path'])

  // Synthetic private LAN IPv4 / IPv6 addresses
  assert.deepEqual(privateKinds('server http://' + '192.168' + '.55.9:25600'), ['private LAN IP'])
  assert.deepEqual(privateKinds('nas ' + '10.20' + '.30.40'), ['private LAN IP'])
  assert.deepEqual(privateKinds('lan ' + '172.16' + '.8.12'), ['private LAN IP'])
  assert.deepEqual(privateKinds('ipv6 ' + 'fd12:3456:789a::1'), ['private LAN IP'])

  // Synthetic secret / token leaks
  assert.deepEqual(privateKinds('token=' + 'ghp_' + 'A1b2C3d4E5f6G7h8I9j0K1l2'), ['secret or token'])
  assert.deepEqual(privateKinds('key=' + 'fk115_' + '9a8b7c6d5e4f3a2b1c0d9e8f'), ['secret or token'])

  // Documented RFC1918 / ULA / link-local CIDRs and safe placeholders must pass
  for (const safeLine of [
    'Trusted CIDRs: 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.0.0/16',
    'IPv6 CIDRs: fc00::/7, fc00::/18, fd00::/8, fe80::/10',
    'Local loopback: http://127.0.0.1:25600/ and ::1/128',
    'Authorization: Bearer fk115_xxxxxxxxxxxxxxxxxxxxxxxx',
    'localStorage key: fk115_ui_lang and fk115_merge_bangumi',
  ]) {
    assert.deepEqual(privateKinds(safeLine), [], `Expected safe line to pass: ${safeLine}`)
  }

  // Validator must fail closed when privacy violations exist
  const badErrors = validateLlmsArtifacts(
    {
      'llms.txt': 'https://malpha.cc/llms-full.txt https://malpha.cc/en/llms-full.txt (https://malpha.cc/) (https://malpha.cc/en/)',
      'llms-full.txt': '- URL: https://malpha.cc/\nHost ' + '192.168' + '.55.9\n',
      'en/llms-full.txt': '- URL: https://malpha.cc/en/\nClean\n',
    },
    {
      siteOrigin: 'https://malpha.cc',
      zhPages: [{ url: 'https://malpha.cc/' }],
      enPages: [{ url: 'https://malpha.cc/en/' }],
    }
  )
  assert.ok(badErrors.some((msg) => msg.includes('privacy violation: llms-full.txt:2: private LAN IP')))
})

test('end-to-end CLI generates valid, privacy-clean bilingual llms.txt + llms-full.txt + en/llms-full.txt into temp --out-dir', async () => {
  const tempOut = await mkdtemp(path.join(tmpdir(), 'mangaalpha-llms-test-'))
  try {
    const { stdout } = await execFileAsync(process.execPath, [GENERATOR_SCRIPT, '--out-dir', tempOut], {
      cwd: REPO_ROOT,
    })
    assert.match(stdout, /0 privacy issues/)

    const indexPath = path.join(tempOut, 'llms.txt')
    const zhFullPath = path.join(tempOut, 'llms-full.txt')
    const enFullPath = path.join(tempOut, 'en', 'llms-full.txt')

    const [indexText, zhFullText, enFullText] = await Promise.all([
      readFile(indexPath, 'utf8'),
      readFile(zhFullPath, 'utf8'),
      readFile(enFullPath, 'utf8'),
    ])

    // Non-empty outputs
    assert.ok(indexText.length > 5000, 'llms.txt should contain full bilingual index')
    assert.ok(zhFullText.length > 100000, 'llms-full.txt should contain full Chinese docs')
    assert.ok(enFullText.length > 100000, 'en/llms-full.txt should contain full English docs')

    // Index links to both full compendiums and both locales
    assert.match(indexText, /https:\/\/malpha\.cc\/llms-full\.txt/)
    assert.match(indexText, /https:\/\/malpha\.cc\/en\/llms-full\.txt/)
    assert.match(indexText, /https:\/\/malpha\.cc\/guide\/overview/)
    assert.match(indexText, /https:\/\/malpha\.cc\/en\/guide\/overview/)
    assert.match(indexText, /https:\/\/malpha\.cc\/reference\/cli-and-env/)
    assert.match(indexText, /https:\/\/malpha\.cc\/en\/reference\/cli-and-env/)

    // Strict locale separation in page headers
    const zhUrls = [...zhFullText.matchAll(/^- URL: (.+)$/gm)].map((m) => m[1])
    const enUrls = [...enFullText.matchAll(/^- URL: (.+)$/gm)].map((m) => m[1])
    assert.ok(zhUrls.length >= 50, `expected >= 50 Chinese pages, got ${zhUrls.length}`)
    assert.ok(enUrls.length >= 35, `expected >= 35 English pages, got ${enUrls.length}`)
    assert.ok(zhUrls.every((u) => !u.startsWith('https://malpha.cc/en/')), 'Chinese compendium must not include /en/ pages')
    assert.ok(enUrls.every((u) => u.startsWith('https://malpha.cc/en/')), 'English compendium must only include /en/ pages')

    // Deterministic sidebar ordering: Home -> Quick Start -> Overview before Reference
    assert.equal(zhUrls[0], 'https://malpha.cc/')
    assert.ok(
      zhUrls.indexOf('https://malpha.cc/guide/overview') <
        zhUrls.indexOf('https://malpha.cc/reference/cli-and-env')
    )
    assert.equal(enUrls[0], 'https://malpha.cc/en/')
    assert.ok(
      enUrls.indexOf('https://malpha.cc/en/guide/overview') <
        enUrls.indexOf('https://malpha.cc/en/reference/cli-and-env')
    )

    // Real technical content (headings, CLI flags, env vars, CIDRs) preserved verbatim
    for (const content of [zhFullText, enFullText]) {
      assert.match(content, /--trusted-proxies/)
      assert.match(content, /FK115_DATA_DIR/)
      assert.match(content, /10\.0\.0\.0\/8/)
      assert.match(content, /192\.168\.0\.0\/16/)
    }

    // Zero privacy hits across all three outputs
    assert.deepEqual(scanPrivacy(indexText, 'llms.txt'), [])
    assert.deepEqual(scanPrivacy(zhFullText, 'llms-full.txt'), [])
    assert.deepEqual(scanPrivacy(enFullText, 'en/llms-full.txt'), [])
  } finally {
    await rm(tempOut, { recursive: true, force: true })
  }
})

test('--check mode validates in memory with zero side effects on out-dir', async () => {
  const untouchedDir = path.join(tmpdir(), `mangaalpha-llms-check-unused-${Date.now()}-${process.pid}`)
  const { stdout } = await execFileAsync(
    process.execPath,
    [GENERATOR_SCRIPT, '--check', '--out-dir', untouchedDir],
    { cwd: REPO_ROOT }
  )
  assert.match(stdout, /LLMs check passed/)
  await assert.rejects(stat(untouchedDir), { code: 'ENOENT' })
})
