<script setup lang="ts">
import { useData } from 'vitepress'
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

const { lang } = useData()
const isEn = computed(() => lang.value.startsWith('en'))

interface TierLimits {
  tier: 'probation' | 'regular'
  maxPending: number
  maxPerDay: number
  maxPerHour: number
  maxImages: number
  maxImageBytes: number
  minDescChars: number
  maxDescChars: number
}

interface UserProfile {
  githubId: number
  githubLogin: string
  githubAvatarUrl: string
  githubCreatedAt: string
  displayName?: string
  accountOrigin?: 'github' | 'maintainer_issued'
  accountAgeDays: number
  status: 'active' | 'banned'
  banReason: string | null
  tier: 'probation' | 'regular'
  submittedCount: number
  adoptedCount: number
  rejectedCount: number
  activePending: number
  limits: TierLimits
}

interface ActiveCodeInfo {
  id: string
  codeTail: string
  maskedCode: string
  issuedBy?: 'self' | 'maintainer'
  autoTelemetryDefault?: boolean
  telemetryAllowed?: boolean
  telemetryExpiresAt?: string | null
  lastTelemetryAt?: string | null
  boundClientHint: string | null
  lastVerifiedAt: string | null
  lastSubmittedAt: string | null
  createdAt: string
}

interface MaintainerCodeItem {
  codeId: string
  githubId: number
  accountOrigin: 'github' | 'maintainer_issued'
  githubLogin: string
  displayName: string
  codeTail: string
  maskedCode: string
  status: 'active' | 'revoked'
  issuedBy: 'self' | 'maintainer'
  badges: BadgeItem[]
  autoTelemetryDefault: boolean
  telemetryAllowed: boolean
  telemetryExpiresAt: string | null
  lastTelemetryAt: string | null
  lastVerifiedAt: string | null
  lastSubmittedAt: string | null
  boundClientHint: string | null
  maintainerNote: string
  telemetryCount: number
  createdAt: string
}

interface BadgeItem {
  slug: string
  nameZh: string
  nameEn: string
  descriptionZh: string
  descriptionEn?: string
  tier: number
  iconKey: string
  awardedAt?: string
  isFeatured?: boolean
}

interface BadgeCatalogItem {
  slug: string
  nameZh: string
  nameEn: string
  descriptionZh: string
  descriptionEn?: string
  category: 'feedback' | 'hardware' | 'contribution' | 'special'
  tier: number
  iconKey: string
  ruleType: 'auto_threshold' | 'auto_condition' | 'manual_grant'
  targetMetric?: string
  targetCount?: number
}

interface AttachmentItem {
  id: string
  seq: number
  mimeType: string
  sizeBytes: number
  width: number | null
  height: number | null
  purged: boolean
}

interface SubmissionItem {
  id: string
  category: string
  title: string
  description: string
  appVersion: string
  os: string
  arch: string
  hasEinkProbe: boolean
  hasDiagnostics: boolean
  diagRawBytes: number
  diagGzBytes: number
  artifactsPurged: boolean
  status: string
  isAdopted: boolean
  maintainerReply: string
  githubIssueUrl: string
  createdAt: string
  updatedAt: string
  reviewedAt: string | null
  attachments: AttachmentItem[]
}

declare global {
  interface Window {
    turnstile?: {
      render: (
        el: HTMLElement,
        opts: {
          sitekey: string
          theme?: 'auto' | 'light' | 'dark'
          callback: (token: string) => void
          'expired-callback'?: () => void
          'error-callback'?: () => void
        }
      ) => string
      reset: (widgetId?: string) => void
      remove: (widgetId?: string) => void
    }
  }
}

const API_BASE = '/api/feedback/v1'

const loading = ref(true)
const authenticated = ref(false)
const turnstileSiteKey = ref('')
const user = ref<UserProfile | null>(null)
const isMaintainer = ref(false)
const availableBadges = ref<BadgeCatalogItem[]>([])
const activeCode = ref<ActiveCodeInfo | null>(null)
const badges = ref<BadgeItem[]>([])
const featuredBadgeSlug = ref<string | null>(null)
const badgeCatalog = ref<BadgeCatalogItem[]>([])
const showBadgeCatalog = ref(false)
const badgeSwitching = ref('')
const submissions = ref<SubmissionItem[]>([])
const errorMsg = ref('')
const infoMsg = ref('')
const authError = ref('')

const showCodePanel = ref(false)
const codeActionMode = ref<'issue' | 'rotate'>('issue')
const turnstileToken = ref('')
const turnstileEl = ref<HTMLElement | null>(null)
const turnstileWidgetId = ref<string | null>(null)
const turnstileLoading = ref(false)
const busy = ref(false)
const freshlyIssuedCode = ref('')
const copied = ref(false)
const highlightedId = ref('')

// 6A: Claim maintainer-issued code into current GitHub account
const showClaimPanel = ref(false)
const claimCodeInput = ref('')
const claimBusy = ref(false)
const claimTurnstileToken = ref('')
const claimTurnstileEl = ref<HTMLElement | null>(null)
const claimTurnstileWidgetId = ref<string | null>(null)
const claimTurnstileLoading = ref(false)

// 2A: Maintainer issuance & management panel
const maintainerCodes = ref<MaintainerCodeItem[]>([])
const maintainerLoading = ref(false)
const maintainerBusy = ref(false)
const maintainerFreshCode = ref('')
const maintainerFreshLabel = ref('')
const maintainerCopied = ref(false)
const maintainerDisplayName = ref('')
const maintainerSelectedBadges = ref<string[]>(['core_user'])
const maintainerTelemetryStrategy = ref<'permanent' | '14d' | '30d' | 'off'>('permanent')
const maintainerNote = ref('')
const maintainerTargetLogin = ref('')
const editingCodeId = ref('')
const editDisplayName = ref('')
const editBadges = ref<string[]>([])
const editTelemetryAllowed = ref(true)
const editAutoTelemetryDefault = ref(true)
const editNote = ref('')

const statusLabelMap = computed<Record<string, { text: string; cls: string }>>(() =>
  isEn.value
    ? {
        pending: { text: 'Pending', cls: 'st-pending' },
        triaging: { text: 'Triaging', cls: 'st-triaging' },
        adopted: { text: 'Adopted', cls: 'st-adopted' },
        resolved: { text: 'Resolved', cls: 'st-resolved' },
        rejected: { text: 'Not Adopted', cls: 'st-rejected' },
        spam: { text: 'Blocked', cls: 'st-spam' },
      }
    : {
        pending: { text: '待处理', cls: 'st-pending' },
        triaging: { text: '排查中', cls: 'st-triaging' },
        adopted: { text: '已采纳', cls: 'st-adopted' },
        resolved: { text: '已解决', cls: 'st-resolved' },
        rejected: { text: '未采纳', cls: 'st-rejected' },
        spam: { text: '已拦截', cls: 'st-spam' },
      }
)

const categoryLabelMap = computed<Record<string, string>>(() =>
  isEn.value
    ? {
        bug: 'Bug Report',
        eink: 'E-Ink Support',
        metadata: 'Metadata Scraping',
        perf: 'Performance',
        feature: 'Feature Request',
        other: 'Other',
      }
    : {
        bug: 'Bug 报错',
        eink: '墨水屏适配',
        metadata: '元数据刮削',
        perf: '性能与卡顿',
        feature: '功能建议',
        other: '其他问题',
      }
)

const badgeDescEnFallback: Record<string, string> = {
  maintainer: 'Core maintainer of MangaAlpha',
  core_user: 'Recognized MangaAlpha core user certified by maintainers',
  code_contributor: 'Contributed code PRs or official documentation improvements to MangaAlpha',
  first_adopted: 'First official feedback submission adopted by maintainers',
  first_blood: 'First official feedback submission adopted by maintainers',
  bug_hunter: '3 adopted bug reports or feedback submissions',
  alpha_guardian: '10 adopted high-quality feedback submissions',
  eink_pioneer: 'Submitted an adopted report with an E-Ink hardware probe snapshot',
}

function badgeName(b: { nameZh: string; nameEn?: string }): string {
  return isEn.value ? (b.nameEn || b.nameZh) : b.nameZh
}

function badgeDesc(b: {
  slug: string
  descriptionZh: string
  descriptionEn?: string
  iconKey?: string
  targetMetric?: string | null
  targetCount?: number | null
}): string {
  if (!isEn.value) return b.descriptionZh
  if (b.descriptionEn) return b.descriptionEn
  if (badgeDescEnFallback[b.slug]) return badgeDescEnFallback[b.slug]
  if (b.targetMetric === 'adopted_count' && typeof b.targetCount === 'number' && b.targetCount > 0) {
    return `${b.targetCount} adopted feedback ${b.targetCount === 1 ? 'submission' : 'submissions'}`
  }
  if (b.iconKey === 'shield') return 'Recognized high-impact MangaAlpha community guardian'
  return b.descriptionZh
}

const authErrorText = computed(() => {
  if (!authError.value) return ''
  const map: Record<string, string> = isEn.value
    ? {
        denied: 'You canceled GitHub authorization. You can sign in again anytime.',
        invalid_state: 'Sign-in verification expired or is invalid. Please start GitHub sign-in again.',
        token_exchange: 'Failed to exchange authorization token with GitHub. Please try again later.',
        token_missing: 'GitHub did not return a valid authorization token. Please try again later.',
        profile_fetch: 'Failed to fetch your GitHub profile. Please try again later.',
        profile_invalid: 'GitHub returned incomplete profile information. Please try again later.',
      }
    : {
        denied: '你取消了 GitHub 授权登录，可随时重新点击登录。',
        invalid_state: '登录态校验已过期或无效，请重新发起 GitHub 登录。',
        token_exchange: '与 GitHub 交换授权令牌失败，请稍后重试。',
        token_missing: 'GitHub 未返回有效授权令牌，请稍后重试。',
        profile_fetch: '读取 GitHub 账号信息失败，请稍后重试。',
        profile_invalid: 'GitHub 返回的账号资料不完整，请稍后重试。',
      }
  return map[authError.value] || (isEn.value ? 'GitHub sign-in did not complete. Please try again.' : 'GitHub 登录未完成，请重试。')
})

function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString(isEn.value ? 'en-US' : 'zh-CN', { hour12: false })
}

function fmtBytes(n: number): string {
  if (!n || n <= 0) return '0 B'
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KiB`
  return `${(n / (1024 * 1024)).toFixed(2)} MiB`
}

function badgeMonogram(b: { slug: string; iconKey: string }): string {
  if (b.slug === 'maintainer' || b.iconKey === 'maintainer') return 'M'
  if (b.slug === 'code_contributor' || b.iconKey === 'contributor') return 'C'
  if (b.slug === 'core_user' || b.iconKey === 'star') return '★'
  return ''
}

function badgeIcon(key: string): string {
  const m: Record<string, string> = {
    sparkles: '✨',
    bug: '🐞',
    shield: '🛡️',
    tablet: '📱',
    'git-pr': '🔀',
    star: '★',
  }
  return m[key] || '🏅'
}

function badgeTierClass(b: { slug: string; tier: number }): string {
  if (b.slug === 'maintainer' || b.tier >= 4) return 'is-maintainer'
  if (b.slug === 'core_user') return 'is-core-user'
  if (b.slug === 'code_contributor') return 'is-contributor'
  if (b.tier === 3) return 'is-gold'
  if (b.tier === 2) return 'is-silver'
  return 'is-bronze'
}

const ownedBadgeMap = computed(() => {
  const map = new Map<string, BadgeItem>()
  for (const b of badges.value) {
    map.set(b.slug, b)
  }
  return map
})

const featuredBadge = computed<BadgeItem | null>(() => {
  if (badges.value.length === 0) return null
  if (featuredBadgeSlug.value) {
    const matched = badges.value.find((b) => b.slug === featuredBadgeSlug.value)
    if (matched) return matched
  }
  const flagged = badges.value.find((b) => b.isFeatured)
  return flagged || badges.value[0] || null
})

function badgeProgress(item: BadgeCatalogItem): { text: string; pct: number | null } {
  if (item.targetMetric === 'adopted_count' && item.targetCount && item.targetCount > 0) {
    const cur = user.value?.adoptedCount ?? 0
    const clamped = Math.min(cur, item.targetCount)
    return {
      text: isEn.value
        ? `Progress: ${clamped} / ${item.targetCount} adopted submissions`
        : `当前进度：${clamped} / ${item.targetCount} 条已采纳反馈`,
      pct: Math.round((clamped / item.targetCount) * 100),
    }
  }
  if (item.ruleType === 'auto_condition') {
    return {
      text: isEn.value
        ? 'How to unlock: Submit adopted feedback with an E-Ink hardware probe snapshot'
        : '达成方式：提交含墨水屏硬件探测快照的反馈并获采纳',
      pct: null,
    }
  }
  if (item.slug === 'core_user') {
    return {
      text: isEn.value
        ? 'How to unlock: Granted by maintainers to recognized MangaAlpha core users'
        : '达成方式：由维护者认证授予的 MangaAlpha 核心用户',
      pct: null,
    }
  }
  if (item.slug === 'code_contributor') {
    return {
      text: isEn.value
        ? 'How to unlock: Granted by maintainers for code or official documentation PRs'
        : '达成方式：贡献代码 PR 或官方文档改进后由维护者授予',
      pct: null,
    }
  }
  return {
    text: isEn.value
      ? 'How to unlock: Granted manually by maintainers'
      : '达成方式：由维护者手动授予',
    pct: null,
  }
}

async function selectFeaturedBadge(slug: string) {
  if (badgeSwitching.value || !ownedBadgeMap.value.has(slug)) return
  if (featuredBadge.value?.slug === slug) return
  badgeSwitching.value = slug
  errorMsg.value = ''
  infoMsg.value = ''
  try {
    const resp = await fetch(`${API_BASE}/me/featured-badge`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ badgeSlug: slug }),
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      throw new Error(data.message || (isEn.value ? 'Failed to update featured badge' : '切换展示徽章失败'))
    }
    if (Array.isArray(data.badges)) {
      badges.value = data.badges
    }
    featuredBadgeSlug.value = data.featuredBadgeSlug || slug
    const picked = ownedBadgeMap.value.get(slug)
    infoMsg.value = picked
      ? (isEn.value ? `"${badgeName(picked)}" is now your featured badge.` : `已将「${picked.nameZh}」设为展示徽章。`)
      : (isEn.value ? 'Featured badge updated.' : '展示徽章已更新。')
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Failed to update featured badge' : '切换展示徽章失败')
  } finally {
    badgeSwitching.value = ''
  }
}

async function fetchMe() {
  loading.value = true
  errorMsg.value = ''
  try {
    const resp = await fetch(`${API_BASE}/me`, {
      credentials: 'same-origin',
      cache: 'no-store',
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      throw new Error(data.message || (isEn.value ? 'Failed to load Feedback Center status' : '加载反馈中心状态失败'))
    }
    authenticated.value = Boolean(data.authenticated)
    turnstileSiteKey.value = data.turnstileSiteKey || ''
    if (data.authenticated) {
      user.value = data.user
      isMaintainer.value = Boolean(data.isMaintainer)
      availableBadges.value = Array.isArray(data.availableBadges) ? data.availableBadges : []
      activeCode.value = data.activeCode || null
      badges.value = Array.isArray(data.badges) ? data.badges : []
      featuredBadgeSlug.value = data.featuredBadgeSlug || badges.value[0]?.slug || null
      badgeCatalog.value = Array.isArray(data.badgeCatalog) ? data.badgeCatalog : []
      submissions.value = Array.isArray(data.submissions) ? data.submissions : []
      if (isMaintainer.value) {
        void fetchMaintainerCodes()
      } else {
        maintainerCodes.value = []
      }
    } else {
      user.value = null
      isMaintainer.value = false
      availableBadges.value = []
      maintainerCodes.value = []
      activeCode.value = null
      badges.value = []
      featuredBadgeSlug.value = null
      badgeCatalog.value = []
      showBadgeCatalog.value = false
      submissions.value = []
    }
  } catch (err) {
    errorMsg.value = err instanceof Error
      ? err.message
      : (isEn.value ? 'Network error: unable to reach the Feedback Center API' : '网络异常，无法连接反馈中心接口')
  } finally {
    loading.value = false
  }
}

function ensureTurnstileScript(): Promise<void> {
  if (typeof window === 'undefined') return Promise.resolve()
  if (window.turnstile) return Promise.resolve()
  return new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[data-ma-turnstile]')
    if (existing) {
      existing.addEventListener('load', () => resolve(), { once: true })
      existing.addEventListener(
        'error',
        () => reject(new Error(isEn.value ? 'Failed to load Cloudflare Turnstile verification script' : '无法加载 Cloudflare Turnstile 验证脚本')),
        { once: true }
      )
      return
    }
    const script = document.createElement('script')
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
    script.async = true
    script.defer = true
    script.dataset.maTurnstile = '1'
    script.onload = () => resolve()
    script.onerror = () => reject(
      new Error(
        isEn.value
          ? 'Failed to load Cloudflare Turnstile script. Please check your network or ad blocker.'
          : '无法加载 Cloudflare Turnstile 验证脚本，请检查网络或广告拦截插件'
      )
    )
    document.head.appendChild(script)
  })
}

function cleanupTurnstile() {
  if (typeof window !== 'undefined' && window.turnstile && turnstileWidgetId.value) {
    try {
      window.turnstile.remove(turnstileWidgetId.value)
    } catch {
      // ignore
    }
  }
  turnstileWidgetId.value = null
  turnstileToken.value = ''
}

async function openCodeAction(mode: 'issue' | 'rotate') {
  errorMsg.value = ''
  infoMsg.value = ''
  codeActionMode.value = mode
  showCodePanel.value = true
  cleanupTurnstile()
  if (!turnstileSiteKey.value) {
    errorMsg.value = isEn.value
      ? 'Human verification config is missing. Please refresh the page and retry.'
      : '人机验证配置缺失，请刷新页面重试'
    return
  }
  turnstileLoading.value = true
  try {
    await ensureTurnstileScript()
    await nextTick()
    if (!turnstileEl.value || !window.turnstile) return
    const isDark = document.documentElement.classList.contains('dark')
    turnstileWidgetId.value = window.turnstile.render(turnstileEl.value, {
      sitekey: turnstileSiteKey.value,
      theme: isDark ? 'dark' : 'light',
      callback: (token: string) => {
        turnstileToken.value = token
      },
      'expired-callback': () => {
        turnstileToken.value = ''
      },
      'error-callback': () => {
        turnstileToken.value = ''
        errorMsg.value = isEn.value
          ? 'Human verification failed to load. Please retry or refresh the page.'
          : '人机验证加载失败，请点击重试或刷新页面'
      },
    })
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Human verification failed to load' : '人机验证加载失败')
  } finally {
    turnstileLoading.value = false
  }
}

async function submitCodeAction() {
  if (!turnstileToken.value) {
    errorMsg.value = isEn.value ? 'Please complete the human verification above first.' : '请先完成上方人机安全验证'
    return
  }
  busy.value = true
  errorMsg.value = ''
  infoMsg.value = ''
  try {
    const endpoint = codeActionMode.value === 'rotate' ? `${API_BASE}/code/rotate` : `${API_BASE}/code/issue`
    const resp = await fetch(endpoint, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ turnstileToken: turnstileToken.value }),
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      if (window.turnstile && turnstileWidgetId.value) {
        window.turnstile.reset(turnstileWidgetId.value)
      }
      turnstileToken.value = ''
      throw new Error(data.message || (isEn.value ? 'Failed to issue feedback code' : '签发反馈码失败'))
    }
    freshlyIssuedCode.value = data.code
    copied.value = false
    showCodePanel.value = false
    cleanupTurnstile()
    infoMsg.value = data.rotated
      ? (isEn.value
          ? 'New feedback code generated. Your previous code has been revoked immediately. Copy and save it now.'
          : '新反馈码已生成，旧反馈码已立即失效。请立即复制并保存。')
      : (isEn.value
          ? 'Your feedback code is ready! Copy and paste it into the MangaAlpha Admin Console to bind.'
          : '专属反馈码已生成！请立即复制并粘贴到 MangaAlpha 管理后台绑定。')
    await fetchMe()
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Failed to issue feedback code' : '签发反馈码失败')
  } finally {
    busy.value = false
  }
}

async function revokeCode() {
  const confirmMsg = isEn.value
    ? 'Revoke your current feedback code? Bound MangaAlpha instances will no longer be able to submit until you issue and bind a new code.'
    : '确认吊销当前反馈码？吊销后已绑定的 MangaAlpha 实例将无法继续提交，需重新生成并绑定。'
  if (!window.confirm(confirmMsg)) {
    return
  }
  busy.value = true
  errorMsg.value = ''
  infoMsg.value = ''
  try {
    const resp = await fetch(`${API_BASE}/code/revoke`, {
      method: 'POST',
      credentials: 'same-origin',
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      throw new Error(data.message || (isEn.value ? 'Revocation failed' : '吊销失败'))
    }
    freshlyIssuedCode.value = ''
    showCodePanel.value = false
    cleanupTurnstile()
    infoMsg.value = isEn.value ? 'Your feedback code has been revoked.' : '当前反馈码已吊销。'
    await fetchMe()
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Revocation failed' : '吊销失败')
  } finally {
    busy.value = false
  }
}

async function copyFreshCode() {
  if (!freshlyIssuedCode.value) return
  try {
    await navigator.clipboard.writeText(freshlyIssuedCode.value)
    copied.value = true
    setTimeout(() => {
      copied.value = false
    }, 2500)
  } catch {
    errorMsg.value = isEn.value
      ? 'Browser blocked automatic copy. Please select and copy the code above manually.'
      : '浏览器拦截了自动复制，请手动选中上方反馈码复制。'
  }
}

function cleanupClaimTurnstile() {
  if (typeof window !== 'undefined' && window.turnstile && claimTurnstileWidgetId.value) {
    try {
      window.turnstile.remove(claimTurnstileWidgetId.value)
    } catch {
      // ignore
    }
  }
  claimTurnstileWidgetId.value = null
  claimTurnstileToken.value = ''
}

async function toggleClaimPanel() {
  showClaimPanel.value = !showClaimPanel.value
  errorMsg.value = ''
  infoMsg.value = ''
  if (!showClaimPanel.value) {
    cleanupClaimTurnstile()
    return
  }
  if (!turnstileSiteKey.value) return
  claimTurnstileLoading.value = true
  try {
    await ensureTurnstileScript()
    await nextTick()
    if (!claimTurnstileEl.value || !window.turnstile) return
    cleanupClaimTurnstile()
    const isDark = document.documentElement.classList.contains('dark')
    claimTurnstileWidgetId.value = window.turnstile.render(claimTurnstileEl.value, {
      sitekey: turnstileSiteKey.value,
      theme: isDark ? 'dark' : 'light',
      callback: (token: string) => {
        claimTurnstileToken.value = token
      },
      'expired-callback': () => {
        claimTurnstileToken.value = ''
      },
      'error-callback': () => {
        claimTurnstileToken.value = ''
      },
    })
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Human verification failed to load' : '人机验证加载失败')
  } finally {
    claimTurnstileLoading.value = false
  }
}

async function submitClaimCode() {
  const code = claimCodeInput.value.trim()
  if (!code) {
    errorMsg.value = isEn.value
      ? 'Please paste the maintainer-issued MAFB- feedback code first.'
      : '请先粘贴维护者发放的 MAFB- 专属反馈码'
    return
  }
  if (turnstileSiteKey.value && !claimTurnstileToken.value) {
    errorMsg.value = isEn.value
      ? 'Please complete the human verification inside the claim panel first.'
      : '请先完成认领面板中的人机安全验证'
    return
  }
  claimBusy.value = true
  errorMsg.value = ''
  infoMsg.value = ''
  try {
    const resp = await fetch(`${API_BASE}/me/claim-code`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code,
        ...(claimTurnstileToken.value ? { turnstileToken: claimTurnstileToken.value } : {}),
      }),
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      if (window.turnstile && claimTurnstileWidgetId.value) {
        window.turnstile.reset(claimTurnstileWidgetId.value)
      }
      claimTurnstileToken.value = ''
      throw new Error(data.message || (isEn.value ? 'Failed to claim feedback code' : '认领专属反馈码失败'))
    }
    claimCodeInput.value = ''
    showClaimPanel.value = false
    cleanupClaimTurnstile()
    infoMsg.value = isEn.value
      ? 'Feedback code claimed and merged into your GitHub account! The code hash is unchanged—no need to re-bind your MangaAlpha instance.'
      : '专属反馈码已成功认领并合并至当前 GitHub 账号！原反馈码哈希不变，软件端无需重新绑定。'
    await fetchMe()
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Failed to claim feedback code' : '认领专属反馈码失败')
  } finally {
    claimBusy.value = false
  }
}

function toggleIssueBadge(slug: string) {
  const cur = maintainerSelectedBadges.value.slice()
  const idx = cur.indexOf(slug)
  if (idx >= 0) {
    cur.splice(idx, 1)
  } else {
    cur.push(slug)
  }
  maintainerSelectedBadges.value = cur
}

function toggleEditBadge(slug: string) {
  const cur = editBadges.value.slice()
  const idx = cur.indexOf(slug)
  if (idx >= 0) {
    cur.splice(idx, 1)
  } else {
    cur.push(slug)
  }
  editBadges.value = cur
}

async function fetchMaintainerCodes() {
  if (!isMaintainer.value) return
  maintainerLoading.value = true
  try {
    const resp = await fetch(`${API_BASE}/maintainer/codes`, {
      credentials: 'same-origin',
      cache: 'no-store',
    })
    const data = await resp.json()
    if (resp.ok && data.ok && Array.isArray(data.items)) {
      maintainerCodes.value = data.items
    }
  } catch {
    // non-fatal for main panel
  } finally {
    maintainerLoading.value = false
  }
}

async function submitMaintainerIssue() {
  const displayName = maintainerDisplayName.value.trim()
  const targetGithubLogin = maintainerTargetLogin.value.trim().replace(/^@+/, '')
  if (!targetGithubLogin && !displayName) {
    errorMsg.value = isEn.value
      ? 'Enter a display name for MangaAlpha (or an existing GitHub username to update).'
      : '请填写在 MangaAlpha 界面显示的名称（或填写要关联的已有 GitHub 用户名）'
    return
  }
  maintainerBusy.value = true
  errorMsg.value = ''
  infoMsg.value = ''
  try {
    const strategy = maintainerTelemetryStrategy.value
    const autoTelemetryDefault = strategy !== 'off'
    const telemetryAllowed = strategy !== 'off'
    const telemetryDays = strategy === '14d' ? 14 : strategy === '30d' ? 30 : null
    const resp = await fetch(`${API_BASE}/maintainer/codes/issue`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        displayName,
        badgeSlugs: maintainerSelectedBadges.value,
        autoTelemetryDefault,
        telemetryAllowed,
        telemetryDays,
        maintainerNote: maintainerNote.value.trim(),
        ...(targetGithubLogin ? { targetGithubLogin } : {}),
      }),
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      throw new Error(data.message || (isEn.value ? 'Failed to issue feedback code' : '签发专属反馈码失败'))
    }
    if (data.code) {
      maintainerFreshCode.value = data.code
      maintainerFreshLabel.value = data.displayName || (targetGithubLogin ? `@${targetGithubLogin}` : '')
      maintainerCopied.value = false
      infoMsg.value = isEn.value
        ? 'Dedicated feedback code issued! Copy and share it privately with the user (plaintext is shown once).'
        : '专属反馈码已签发！请立即复制并私下发给对应核心用户（此明文仅展示一次）。'
    } else {
      maintainerFreshCode.value = ''
      infoMsg.value = data.profileAndBadgesUpdated
        ? (isEn.value
            ? `Updated display name, badges, and telemetry permissions for @${targetGithubLogin} (security policy: plaintext codes are not issued on behalf of existing GitHub users).`
            : `已更新 @${targetGithubLogin} 的显示名、徽章与遥测许可（安全策略：网页端不会替已有 GitHub 用户签发或换发明文码；对方可自行领码，或留空用户名走免 GitHub 签发供其认领）。`)
        : (isEn.value
            ? `Updated display name, badges, and auto-telemetry policy for @${targetGithubLogin} (existing active code unchanged).`
            : `已更新 @${targetGithubLogin} 的显示名、徽章与自动回传策略（现有激活码保持不变）。`)
    }
    maintainerDisplayName.value = ''
    maintainerNote.value = ''
    maintainerTargetLogin.value = ''
    maintainerSelectedBadges.value = ['core_user']
    maintainerTelemetryStrategy.value = 'permanent'
    await fetchMaintainerCodes()
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Failed to issue feedback code' : '签发专属反馈码失败')
  } finally {
    maintainerBusy.value = false
  }
}

async function copyMaintainerFreshCode() {
  if (!maintainerFreshCode.value) return
  try {
    await navigator.clipboard.writeText(maintainerFreshCode.value)
    maintainerCopied.value = true
    setTimeout(() => {
      maintainerCopied.value = false
    }, 2500)
  } catch {
    errorMsg.value = isEn.value
      ? 'Browser blocked automatic copy. Please select and copy the code manually.'
      : '浏览器拦截了自动复制，请手动选中反馈码复制。'
  }
}

function startEditMaintainerCode(item: MaintainerCodeItem) {
  editingCodeId.value = item.codeId
  editDisplayName.value = item.displayName || ''
  editBadges.value = (item.badges || []).filter((b) => b.slug !== 'maintainer').map((b) => b.slug)
  editTelemetryAllowed.value = Boolean(item.telemetryAllowed)
  editAutoTelemetryDefault.value = Boolean(item.autoTelemetryDefault)
  editNote.value = item.maintainerNote || ''
}

async function saveEditMaintainerCode(item: MaintainerCodeItem) {
  maintainerBusy.value = true
  errorMsg.value = ''
  infoMsg.value = ''
  try {
    const resp = await fetch(`${API_BASE}/maintainer/codes/${encodeURIComponent(item.codeId)}/update`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        displayName: editDisplayName.value.trim(),
        badgeSlugs: editBadges.value,
        telemetryAllowed: editTelemetryAllowed.value,
        autoTelemetryDefault: editTelemetryAllowed.value ? editAutoTelemetryDefault.value : false,
        maintainerNote: editNote.value.trim(),
      }),
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      throw new Error(data.message || (isEn.value ? 'Failed to update feedback code' : '更新专属反馈码失败'))
    }
    editingCodeId.value = ''
    infoMsg.value = isEn.value ? 'Saved changes to this feedback code.' : '已保存该专属反馈码的配置变更。'
    await fetchMaintainerCodes()
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Failed to update feedback code' : '更新专属反馈码失败')
  } finally {
    maintainerBusy.value = false
  }
}

async function revokeMaintainerCode(item: MaintainerCodeItem) {
  const label = item.displayName || (item.githubLogin ? `@${item.githubLogin}` : (isEn.value ? `ending ${item.codeTail}` : `尾号 ${item.codeTail}`))
  const confirmMsg = isEn.value
    ? `Revoke feedback code for "${label}" (ending ${item.codeTail})? The bound instance will stop submitting feedback and auto-telemetry.`
    : `确认吊销「${label}」的反馈码（尾号 ${item.codeTail}）？吊销后该实例将无法继续提交或自动回传。`
  if (!window.confirm(confirmMsg)) {
    return
  }
  maintainerBusy.value = true
  errorMsg.value = ''
  infoMsg.value = ''
  try {
    const resp = await fetch(`${API_BASE}/maintainer/codes/${encodeURIComponent(item.codeId)}/update`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ revoke: true }),
    })
    const data = await resp.json()
    if (!resp.ok || !data.ok) {
      throw new Error(data.message || (isEn.value ? 'Revocation failed' : '吊销失败'))
    }
    infoMsg.value = isEn.value ? `Revoked feedback code for "${label}".` : `已吊销「${label}」的反馈码。`
    await fetchMaintainerCodes()
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : (isEn.value ? 'Revocation failed' : '吊销失败')
  } finally {
    maintainerBusy.value = false
  }
}

const OAUTH_RETURN_KEY = 'ma-fb-oauth-return'

function startGithubLogin() {
  if (typeof window !== 'undefined') {
    try {
      window.sessionStorage.setItem(OAUTH_RETURN_KEY, isEn.value ? '/en/feedback' : '/feedback')
    } catch {
      // Ignore storage failures in restricted browser privacy modes.
    }
    window.location.assign(`${API_BASE}/oauth/start`)
  }
}

async function logout() {
  busy.value = true
  try {
    await fetch(`${API_BASE}/logout`, {
      method: 'POST',
      credentials: 'same-origin',
    })
  } finally {
    busy.value = false
    freshlyIssuedCode.value = ''
    maintainerFreshCode.value = ''
    showCodePanel.value = false
    showClaimPanel.value = false
    cleanupTurnstile()
    cleanupClaimTurnstile()
    await fetchMe()
  }
}

onMounted(async () => {
  if (typeof window !== 'undefined') {
    let oauthReturn = ''
    try {
      oauthReturn = window.sessionStorage.getItem(OAUTH_RETURN_KEY) || ''
      if (oauthReturn) {
        window.sessionStorage.removeItem(OAUTH_RETURN_KEY)
      }
    } catch {
      oauthReturn = ''
    }
    if (oauthReturn === '/en/feedback' && !window.location.pathname.startsWith('/en/')) {
      window.location.replace(`/en/feedback${window.location.search}${window.location.hash}`)
      return
    }
    const params = new URLSearchParams(window.location.search)
    if (params.has('auth_error')) {
      authError.value = params.get('auth_error') || 'unknown'
      window.history.replaceState({}, '', window.location.pathname + window.location.hash)
    }
    if (window.location.hash && window.location.hash.startsWith('#fb_')) {
      highlightedId.value = window.location.hash.slice(1)
    }
  }
  await fetchMe()
  if (highlightedId.value && typeof document !== 'undefined') {
    await nextTick()
    const target = document.getElementById(highlightedId.value)
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }
})

onBeforeUnmount(() => {
  cleanupTurnstile()
  cleanupClaimTurnstile()
})
</script>

<template>
  <div class="ma-fb-root">
    <div v-if="authErrorText" class="ma-fb-alert ma-fb-alert-warn" role="alert">
      {{ authErrorText }}
    </div>
    <div v-if="errorMsg" class="ma-fb-alert ma-fb-alert-err" role="alert">
      {{ errorMsg }}
    </div>
    <div v-if="infoMsg" class="ma-fb-alert ma-fb-alert-ok" role="status">
      {{ infoMsg }}
    </div>

    <div v-if="loading" class="ma-fb-card ma-fb-loading">
      {{ isEn ? 'Connecting to Feedback Center…' : '正在连接官方反馈中心…' }}
    </div>

    <!-- 未登录引导 -->
    <template v-else-if="!authenticated">
      <section class="ma-fb-card ma-fb-hero">
        <div class="ma-fb-hero-head">
          <h2>{{ isEn ? 'Get Your Feedback Code with GitHub' : '使用 GitHub 账号领取专属反馈码' }}</h2>
          <p v-if="isEn">
            Bind a feedback code in the MangaAlpha Admin Console to report bugs or device issues with
            <strong>one-click sanitized diagnostic logs and screenshots</strong>—no manual log exports, and zero exposure of private library paths or credentials.
          </p>
          <p v-else>
            在 MangaAlpha 管理后台绑定反馈码后，遇到 Bug 或适配问题时可直接<strong>一键附带脱敏诊断日志与截图</strong>上报，无需手动复制导出，也不会泄露私人书库路径或凭据。
          </p>
        </div>
        <div class="ma-fb-hero-actions">
          <button type="button" class="ma-fb-btn ma-fb-btn-primary" @click="startGithubLogin">
            {{ isEn ? 'Sign in with GitHub' : '使用 GitHub 登录' }}
          </button>
          <a
            class="ma-fb-btn"
            href="https://github.com/xJogger/MangaAlpha/issues/new?template=feature_request.yml"
            target="_blank"
            rel="noopener noreferrer"
          >
            {{ isEn ? 'Public Feature Requests (GitHub Issues) ↗' : '提交公开功能建议（GitHub Issues）↗' }}
          </a>
        </div>
        <div class="ma-fb-rules-grid">
          <div class="ma-fb-rule-box">
            <strong>{{ isEn ? '🔒 Least-Privilege OAuth' : '🔒 最小权限授权' }}</strong>
            <p v-if="isEn">
              Only reads your public GitHub profile and account age—<strong>never requests repository access</strong>. Screenshots and diagnostic bundles stay in private storage visible only to you and maintainers.
            </p>
            <p v-else>
              仅读取 GitHub 公开身份与注册时间，<strong>绝不申请任何代码仓库读写权限</strong>；反馈截图与诊断日志保存在私有桶中，仅你本人登录此页与维护者可见。
            </p>
          </div>
          <div class="ma-fb-rule-box">
            <strong>{{ isEn ? '🛡️ Anti-Abuse & Fast Graduation' : '🛡️ 双轨防刷与即刻转正' }}</strong>
            <p v-if="isEn">
              GitHub accounts 30+ days old receive full quotas automatically (3/hour, 5/day, up to 3 screenshots of 3 MiB each). Newer accounts start with 1 pending slot and graduate immediately once their first report is adopted or after 30 days.
            </p>
            <p v-else>
              注册满 30 天自动享受正式额度（每小时 3 条 / 每日 5 条 / 每次最多 3 张 3 MiB 截图）；新注册账号先享 1 条待处理体验额度，首条反馈获采纳或满 30 天立即转正。
            </p>
          </div>
          <div class="ma-fb-rule-box">
            <strong>{{ isEn ? '🏅 Contributions & Badges' : '🏅 贡献统计与社区勋章' }}</strong>
            <p v-if="isEn">
              Permanently tracks your submissions and adopted fixes, automatically awarding community badges such as First Blood, Bug Hunter, and E-Ink Pioneer.
            </p>
            <p v-else>
              永久记录你的有效反馈与采纳次数，维护者采纳或修复你的问题时自动颁发「初露锋芒」「Bug 捕手」「墨水屏探测先锋」等社区勋章。
            </p>
          </div>
        </div>
      </section>
    </template>

    <!-- 已登录控制台 -->
    <template v-else-if="user">
      <section class="ma-fb-card ma-fb-profile">
        <div class="ma-fb-profile-top">
          <div class="ma-fb-user-meta">
            <img
              v-if="user.githubAvatarUrl"
              :src="user.githubAvatarUrl"
              :alt="user.githubLogin"
              class="ma-fb-avatar"
              width="48"
              height="48"
            />
            <div>
              <div class="ma-fb-user-name">
                <strong v-if="user.displayName">{{ user.displayName }}</strong>
                <span v-if="user.displayName && user.githubLogin" class="ma-fb-user-login-muted">@{{ user.githubLogin }}</span>
                <strong v-if="!user.displayName && user.githubLogin">@{{ user.githubLogin }}</strong>
                <button
                  v-if="featuredBadge"
                  type="button"
                  :class="['ma-fb-badge-chip', 'ma-fb-badge-inline', badgeTierClass(featuredBadge)]"
                  :title="isEn ? `${badgeDesc(featuredBadge)} (click to view all achievements)` : `${featuredBadge.descriptionZh}（点击查看全部成就）`"
                  @click="showBadgeCatalog = !showBadgeCatalog"
                >
                  <span v-if="badgeMonogram(featuredBadge)" class="ma-fb-badge-mono">{{ badgeMonogram(featuredBadge) }}</span>
                  <span v-else>{{ badgeIcon(featuredBadge.iconKey) }}</span>
                  <span>{{ badgeName(featuredBadge) }}</span>
                </button>
                <span v-else :class="['ma-fb-pill', user.tier === 'regular' ? 'pill-ok' : 'pill-warn']">
                  {{
                    user.tier === 'regular'
                      ? (isEn ? 'Regular' : '正式用户')
                      : (isEn ? 'Probation' : '新手观察期')
                  }}
                </span>
                <span v-if="user.status === 'banned'" class="ma-fb-pill pill-err">{{ isEn ? 'Restricted' : '已受限' }}</span>
              </div>
              <div v-if="isEn" class="ma-fb-user-sub">
                GitHub age: {{ user.accountAgeDays }}d · Quotas: {{ user.limits.maxPending }} pending · {{ user.limits.maxPerDay }}/day · up to {{ user.limits.maxImages }} images (≤ {{ Math.round(user.limits.maxImageBytes / 1048576) }} MiB each)
              </div>
              <div v-else class="ma-fb-user-sub">
                GitHub 账龄 {{ user.accountAgeDays }} 天 · 当前额度：待处理上限 {{ user.limits.maxPending }} 条 · 每日 {{ user.limits.maxPerDay }} 条 · 每次最多 {{ user.limits.maxImages }} 张截图（单张 ≤ {{ Math.round(user.limits.maxImageBytes / 1048576) }} MiB）
              </div>
            </div>
          </div>
          <button type="button" class="ma-fb-btn" :disabled="busy" @click="logout">{{ isEn ? 'Sign Out' : '退出登录' }}</button>
        </div>

        <div v-if="user.tier === 'probation' && user.status === 'active'" class="ma-fb-tip">
          <template v-if="isEn">
            Your GitHub account is under 30 days old and currently in <strong>probation</strong>: you can submit 1 pending report right away (including sanitized logs and 1 screenshot ≤ 1 MiB). Once your first submission is adopted/resolved or your account reaches 30 days, full quotas unlock automatically.
          </template>
          <template v-else>
            你的 GitHub 账号注册未满 30 天，当前处于<strong>新手观察期</strong>：可立即提交 1 条待处理反馈（含脱敏日志与 1 张 ≤ 1 MiB 截图）；一旦首条反馈被维护者采纳/解决，或账龄满 30 天，将自动升级为正式额度。
          </template>
        </div>
        <div v-if="user.status === 'banned'" class="ma-fb-alert ma-fb-alert-err" style="margin-top: 12px">
          <template v-if="isEn">
            Your account is currently restricted from using the Feedback Center{{ user.banReason ? ` (Reason: ${user.banReason})` : '' }}.
          </template>
          <template v-else>
            你的账号当前已被限制使用反馈中心{{ user.banReason ? `（原因：${user.banReason}）` : '' }}。
          </template>
        </div>

        <div class="ma-fb-kpi-grid">
          <div class="ma-fb-kpi">
            <span class="k">{{ isEn ? 'Submitted' : '累计提交' }}</span>
            <strong class="v">{{ user.submittedCount }}</strong>
          </div>
          <div class="ma-fb-kpi">
            <span class="k">{{ isEn ? 'Adopted' : '已采纳贡献' }}</span>
            <strong class="v accent">{{ user.adoptedCount }}</strong>
          </div>
          <div class="ma-fb-kpi">
            <span class="k">{{ isEn ? 'Pending / Triaging' : '排队 / 排查中' }}</span>
            <strong class="v">{{ user.activePending }} / {{ user.limits.maxPending }}</strong>
          </div>
          <button
            type="button"
            class="ma-fb-kpi ma-fb-kpi-btn"
            :aria-expanded="showBadgeCatalog"
            @click="showBadgeCatalog = !showBadgeCatalog"
          >
            <span class="ma-fb-kpi-head">
              <span class="k">{{ isEn ? 'Badges' : '已获勋章' }}</span>
              <span class="ma-fb-kpi-toggle">
                {{ showBadgeCatalog ? (isEn ? 'Hide ▴' : '收起 ▴') : (isEn ? 'All ▾' : '全部成就 ▾') }}
              </span>
            </span>
            <strong class="v">
              {{ badges.length }}<span v-if="badgeCatalog.length" class="ma-fb-kpi-total"> / {{ badgeCatalog.length }}</span>
            </strong>
          </button>
        </div>

        <div v-if="badges.length >= 2 && !showBadgeCatalog" class="ma-fb-badges">
          <span class="ma-fb-badges-label">{{ isEn ? 'Featured badge:' : '切换展示徽章：' }}</span>
          <button
            v-for="b in badges"
            :key="b.slug"
            type="button"
            :class="[
              'ma-fb-badge-chip',
              'ma-fb-badge-pick',
              badgeTierClass(b),
              { 'is-selected': featuredBadge?.slug === b.slug },
            ]"
            :disabled="Boolean(badgeSwitching)"
            :title="
              featuredBadge?.slug === b.slug
                ? (isEn ? `${badgeDesc(b)} (currently featured)` : `${b.descriptionZh}（当前展示中）`)
                : (isEn ? `${badgeDesc(b)} (click to feature)` : `${b.descriptionZh}（点击设为展示徽章）`)
            "
            @click="selectFeaturedBadge(b.slug)"
          >
            <span v-if="badgeMonogram(b)" class="ma-fb-badge-mono">{{ badgeMonogram(b) }}</span>
            <span v-else>{{ badgeIcon(b.iconKey) }}</span>
            <span>{{ badgeName(b) }}</span>
            <span v-if="featuredBadge?.slug === b.slug" class="ma-fb-badge-check" :aria-label="isEn ? 'Featured' : '当前展示'">✓</span>
          </button>
        </div>

        <div v-if="showBadgeCatalog && badgeCatalog.length" class="ma-fb-catalog">
          <div class="ma-fb-catalog-head">
            <div>
              <strong>{{ isEn ? 'Community Achievements' : '社区成就图鉴' }}</strong>
              <span class="ma-fb-catalog-sub">
                {{ isEn ? 'Click any unlocked badge to display it next to your name' : '点击已解锁的成就即可设为用户名旁边的展示徽章' }}
              </span>
            </div>
            <button type="button" class="ma-fb-btn ma-fb-btn-sm" @click="showBadgeCatalog = false">
              {{ isEn ? 'Collapse' : '收起' }}
            </button>
          </div>
          <div class="ma-fb-catalog-grid">
            <div
              v-for="item in badgeCatalog"
              :key="item.slug"
              :class="[
                'ma-fb-cat-card',
                badgeTierClass(item),
                {
                  'is-unlocked': ownedBadgeMap.has(item.slug),
                  'is-locked': !ownedBadgeMap.has(item.slug),
                  'is-selected': featuredBadge?.slug === item.slug,
                },
              ]"
            >
              <div class="ma-fb-cat-top">
                <span :class="['ma-fb-badge-chip', badgeTierClass(item), { 'is-muted': !ownedBadgeMap.has(item.slug) }]">
                  <span v-if="badgeMonogram(item)" class="ma-fb-badge-mono">{{ badgeMonogram(item) }}</span>
                  <span v-else>{{ badgeIcon(item.iconKey) }}</span>
                  <span>{{ badgeName(item) }}</span>
                </span>
                <button
                  v-if="ownedBadgeMap.has(item.slug)"
                  type="button"
                  :class="['ma-fb-cat-pick', { 'is-active': featuredBadge?.slug === item.slug }]"
                  :disabled="Boolean(badgeSwitching) || featuredBadge?.slug === item.slug"
                  @click="selectFeaturedBadge(item.slug)"
                >
                  {{
                    badgeSwitching === item.slug
                      ? (isEn ? 'Saving…' : '保存中…')
                      : featuredBadge?.slug === item.slug
                        ? (isEn ? '✓ Featured' : '✓ 展示中')
                        : (isEn ? 'Feature' : '设为展示')
                  }}
                </button>
                <span v-else class="ma-fb-cat-lock">{{ isEn ? 'Locked' : '未解锁' }}</span>
              </div>
              <p class="ma-fb-cat-desc">{{ badgeDesc(item) }}</p>
              <div v-if="ownedBadgeMap.has(item.slug)" class="ma-fb-cat-meta">
                {{ isEn ? 'Unlocked' : '解锁于' }} {{ fmtTime(ownedBadgeMap.get(item.slug)?.awardedAt) }}
              </div>
              <div v-else class="ma-fb-cat-progress">
                <span>{{ badgeProgress(item).text }}</span>
                <div v-if="badgeProgress(item).pct !== null" class="ma-fb-cat-bar">
                  <div class="ma-fb-cat-bar-fill" :style="{ width: `${badgeProgress(item).pct}%` }"></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 专属反馈码卡片 -->
      <section class="ma-fb-card">
        <div class="ma-fb-sec-head">
          <h3>{{ isEn ? 'Feedback Code Management' : '专属反馈码管理' }}</h3>
          <div v-if="user.status === 'active'" class="ma-fb-actions-row">
            <button
              v-if="!activeCode"
              type="button"
              class="ma-fb-btn ma-fb-btn-primary"
              :disabled="busy"
              @click="openCodeAction('issue')"
            >
              {{ isEn ? 'Generate Feedback Code' : '生成专属反馈码' }}
            </button>
            <template v-else>
              <button
                type="button"
                class="ma-fb-btn ma-fb-btn-primary"
                :disabled="busy"
                @click="openCodeAction('rotate')"
              >
                {{ isEn ? 'Rotate Code' : '换发新反馈码' }}
              </button>
              <button type="button" class="ma-fb-btn ma-fb-btn-danger" :disabled="busy" @click="revokeCode">
                {{ isEn ? 'Revoke Code' : '吊销反馈码' }}
              </button>
            </template>
          </div>
        </div>

        <!-- 一次性明文展示 -->
        <div v-if="freshlyIssuedCode" class="ma-fb-fresh-box">
          <div class="ma-fb-fresh-label">
            {{
              isEn
                ? '⚠️ Shown in full only once—the server stores an irreversible hash:'
                : '⚠️ 反馈码仅在此刻完整显示一次，服务端只保存不可逆哈希：'
            }}
          </div>
          <div class="ma-fb-fresh-row">
            <code class="ma-fb-code-plain">{{ freshlyIssuedCode }}</code>
            <button type="button" class="ma-fb-btn ma-fb-btn-primary" @click="copyFreshCode">
              {{ copied ? (isEn ? 'Copied ✓' : '已复制 ✓') : (isEn ? 'Copy Code' : '一键复制') }}
            </button>
          </div>
          <div v-if="isEn" class="ma-fb-fresh-hint">
            Open your MangaAlpha Admin Console → Cache &amp; Settings → <strong>Official Feedback Center</strong> card above Sanitized Diagnostics, and paste this code to bind.
          </div>
          <div v-else class="ma-fb-fresh-hint">
            打开你的 MangaAlpha 管理后台 →「缓存与设置」→「脱敏诊断日志」上方的<strong>官方反馈中心</strong>卡片，粘贴此码即可完成绑定。
          </div>
        </div>

        <!-- 现有反馈码掩码状态 -->
        <div v-if="activeCode" class="ma-fb-code-status">
          <div>
            {{ isEn ? 'Active feedback code:' : '当前活跃反馈码：' }}<code class="ma-fb-code-mask">{{ activeCode.maskedCode }}</code>
          </div>
          <div class="ma-fb-code-meta">
            <span>{{ isEn ? 'Created' : '创建于' }} {{ fmtTime(activeCode.createdAt) }}</span>
            <span v-if="activeCode.boundClientHint"> · {{ isEn ? 'Last client:' : '最近客户端：' }} {{ activeCode.boundClientHint }}</span>
            <span v-if="activeCode.lastSubmittedAt"> · {{ isEn ? 'Last submission:' : '最近提交：' }} {{ fmtTime(activeCode.lastSubmittedAt) }}</span>
          </div>
        </div>
        <div v-else class="ma-fb-empty">
          {{
            isEn
              ? 'You have not generated a feedback code yet. Click "Generate Feedback Code" above and complete verification to issue one.'
              : '你还没有生成专属反馈码。点击右上角「生成专属反馈码」，通过无感人机验证即可立即领取。'
          }}
        </div>

        <!-- Turnstile 人机验证面板 -->
        <div v-if="showCodePanel" class="ma-fb-turnstile-panel">
          <div class="ma-fb-turnstile-title">
            {{
              codeActionMode === 'rotate'
                ? (isEn ? 'Rotate feedback code (previous code will be revoked immediately) · Complete verification:' : '换发新反馈码（旧码将立即失效） · 请先完成人机安全验证：')
                : (isEn ? 'Generate your feedback code · Complete verification:' : '生成你的专属反馈码 · 请先完成人机安全验证：')
            }}
          </div>
          <div v-if="turnstileLoading" class="ma-fb-user-sub">
            {{ isEn ? 'Loading verification widget…' : '正在加载安全验证组件…' }}
          </div>
          <div ref="turnstileEl" class="ma-fb-turnstile-box"></div>
          <div class="ma-fb-actions-row" style="margin-top: 10px">
            <button
              type="button"
              class="ma-fb-btn ma-fb-btn-primary"
              :disabled="busy || !turnstileToken"
              @click="submitCodeAction"
            >
              {{ busy ? (isEn ? 'Generating…' : '正在生成…') : (isEn ? 'Confirm & Generate' : '确认生成反馈码') }}
            </button>
            <button
              type="button"
              class="ma-fb-btn"
              :disabled="busy"
              @click="showCodePanel = false; cleanupTurnstile()"
            >
              {{ isEn ? 'Cancel' : '取消' }}
            </button>
          </div>
        </div>

        <!-- 6A: 已有维护者发放的专属反馈码认领入口 -->
        <div v-if="user.status === 'active'" class="ma-fb-claim-wrap">
          <button
            type="button"
            class="ma-fb-claim-toggle"
            :aria-expanded="showClaimPanel"
            @click="toggleClaimPanel"
          >
            {{
              showClaimPanel
                ? (isEn ? '▾ Hide feedback code claim form' : '▾ 收起专属反馈码认领入口')
                : (isEn ? '▸ Have a maintainer-issued feedback code? Claim & link it to this GitHub account' : '▸ 已有维护者发放的专属反馈码？点此认领绑定到当前 GitHub 账号')
            }}
          </button>
          <div v-if="showClaimPanel" class="ma-fb-claim-panel">
            <p v-if="isEn" class="ma-fb-user-sub" style="margin: 0 0 10px">
              Claiming merges the code's display name, <strong>★ Core User</strong> badge, and submission history into your GitHub account. <strong>The code itself stays unchanged—no need to re-bind running MangaAlpha instances.</strong>
            </p>
            <p v-else class="ma-fb-user-sub" style="margin: 0 0 10px">
              认领后，该专属码对应的自定义名称、<strong>★ 核心用户</strong>徽章与历史记录会合并到当前 GitHub 账号下；<strong>原有反馈码保持不变，正在运行的 MangaAlpha 无需重新绑定</strong>。
            </p>
            <div class="ma-fb-claim-row">
              <input
                v-model="claimCodeInput"
                type="password"
                class="ma-fb-input"
                autocomplete="off"
                spellcheck="false"
                :placeholder="isEn ? 'Paste maintainer-issued MAFB-... code' : '粘贴维护者发放的 MAFB-... 专属反馈码'"
              />
              <button
                type="button"
                class="ma-fb-btn ma-fb-btn-primary"
                :disabled="claimBusy || !claimCodeInput.trim() || (Boolean(turnstileSiteKey) && !claimTurnstileToken)"
                @click="submitClaimCode"
              >
                {{ claimBusy ? (isEn ? 'Claiming…' : '正在认领…') : (isEn ? 'Claim & Merge' : '确认认领并合并') }}
              </button>
            </div>
            <div v-if="turnstileSiteKey" style="margin-top: 10px">
              <div v-if="claimTurnstileLoading" class="ma-fb-user-sub">
                {{ isEn ? 'Loading verification widget…' : '正在加载安全验证组件…' }}
              </div>
              <div ref="claimTurnstileEl" class="ma-fb-turnstile-box"></div>
            </div>
          </div>
        </div>
      </section>

      <!-- 2A: 维护者专属签发与管理台（仅 Maintainer 渲染） -->
      <section v-if="isMaintainer" class="ma-fb-card ma-fb-maintainer-card">
        <div class="ma-fb-sec-head">
          <div>
            <div class="ma-fb-m-title-row">
              <h3>{{ isEn ? 'Maintainer Issuance Console' : '维护者专属签发台' }}</h3>
              <span class="ma-fb-pill">{{ isEn ? 'Core Users & Telemetry' : '核心用户 & 遥测' }}</span>
            </div>
            <div class="ma-fb-user-sub">
              {{
                isEn
                  ? 'Issue GitHub-free feedback codes in one step, or configure display names, badges, and telemetry policies for existing GitHub users'
                  : '免 GitHub 一步签发专属反馈码，或为已有 GitHub 用户配置显示名、徽章与自动回传策略'
              }}
            </div>
          </div>
          <button type="button" class="ma-fb-btn ma-fb-btn-sm" :disabled="maintainerLoading" @click="fetchMaintainerCodes">
            {{ maintainerLoading ? (isEn ? 'Refreshing…' : '刷新中…') : (isEn ? 'Refresh' : '刷新列表') }}
          </button>
        </div>

        <div v-if="maintainerFreshCode" class="ma-fb-fresh-box">
          <div class="ma-fb-fresh-label">
            {{
              isEn
                ? `⚠️ One-time feedback code issued for "${maintainerFreshLabel || 'Core User'}" (shown once; server stores an irreversible hash):`
                : `⚠️ 已为「${maintainerFreshLabel || '核心用户'}」签发一次性专属反馈码（仅在此刻显示一次，服务端只存不可逆哈希）：`
            }}
          </div>
          <div class="ma-fb-fresh-row">
            <code class="ma-fb-code-plain">{{ maintainerFreshCode }}</code>
            <button type="button" class="ma-fb-btn ma-fb-btn-primary" @click="copyMaintainerFreshCode">
              {{ maintainerCopied ? (isEn ? 'Copied ✓' : '已复制 ✓') : (isEn ? 'Copy Code' : '一键复制') }}
            </button>
          </div>
          <div class="ma-fb-fresh-hint">
            {{
              isEn
                ? 'Share this code privately with the user. Pasting it into the MangaAlpha Admin Console activates their display name, badges, and telemetry policy.'
                : '将该反馈码私下发送给对方后，对方粘贴到 MangaAlpha 管理后台即可直接点亮自定义显示名与专属徽章，并自动应用所选遥测策略。'
            }}
          </div>
        </div>

        <form class="ma-fb-m-form" @submit.prevent="submitMaintainerIssue">
          <div class="ma-fb-m-grid">
            <label class="ma-fb-field">
              <span>{{ isEn ? 'Display name in MangaAlpha' : '在 MA 界面显示的名称' }}</span>
              <input
                v-model="maintainerDisplayName"
                type="text"
                class="ma-fb-input"
                maxlength="48"
                :placeholder="isEn ? 'e.g. Alex-NAS' : '例如：老王-群晖NAS'"
              />
            </label>
            <label class="ma-fb-field">
              <span>{{ isEn ? 'Existing GitHub username (optional; leave blank for GitHub-free code)' : '关联已有 GitHub 用户名（可选，留空即签发免 GitHub 码）' }}</span>
              <input
                v-model="maintainerTargetLogin"
                type="text"
                class="ma-fb-input"
                maxlength="39"
                :placeholder="isEn ? 'Leave blank to issue a GitHub-free code' : '留空则直接免 GitHub 签发'"
              />
            </label>
            <label class="ma-fb-field">
              <span>{{ isEn ? 'Auto-telemetry policy' : '自动回传策略' }}</span>
              <select v-model="maintainerTelemetryStrategy" class="ma-fb-input">
                <option value="permanent">{{ isEn ? 'Enable daily auto-telemetry by default (permanent, user can opt out)' : '默认开启每日自动回传（长期，用户可关）' }}</option>
                <option value="14d">{{ isEn ? 'Enable daily auto-telemetry by default (14 days)' : '默认开启每日自动回传（14 天）' }}</option>
                <option value="30d">{{ isEn ? 'Enable daily auto-telemetry by default (30 days)' : '默认开启每日自动回传（30 天）' }}</option>
                <option value="off">{{ isEn ? 'Do not enable auto-telemetry by default' : '不默认开启自动回传' }}</option>
              </select>
            </label>
            <label class="ma-fb-field">
              <span>{{ isEn ? 'Internal note (optional, maintainers only)' : '内部备注（可选，仅维护者可见）' }}</span>
              <input
                v-model="maintainerNote"
                type="text"
                class="ma-fb-input"
                maxlength="120"
                :placeholder="isEn ? 'e.g. Large NAS library beta tester' : '例如：群晖万卷库核心内测'"
              />
            </label>
          </div>

          <div class="ma-fb-field" style="margin-top: 10px">
            <span>{{ isEn ? 'Grant badges (multi-select; first badge becomes featured)' : '授予徽章（多选，首枚设为展示徽章）' }}</span>
            <div class="ma-fb-m-badges">
              <button
                v-for="b in availableBadges"
                :key="b.slug"
                type="button"
                :class="[
                  'ma-fb-badge-chip',
                  'ma-fb-badge-pick',
                  badgeTierClass(b),
                  { 'is-selected': maintainerSelectedBadges.includes(b.slug), 'is-muted': !maintainerSelectedBadges.includes(b.slug) },
                ]"
                @click="toggleIssueBadge(b.slug)"
              >
                <span v-if="badgeMonogram(b)" class="ma-fb-badge-mono">{{ badgeMonogram(b) }}</span>
                <span v-else>{{ badgeIcon(b.iconKey) }}</span>
                <span>{{ badgeName(b) }}</span>
                <span v-if="maintainerSelectedBadges.includes(b.slug)" class="ma-fb-badge-check">✓</span>
              </button>
            </div>
          </div>

          <div class="ma-fb-actions-row" style="margin-top: 12px">
            <button type="submit" class="ma-fb-btn ma-fb-btn-primary" :disabled="maintainerBusy">
              {{ maintainerBusy ? (isEn ? 'Issuing…' : '签发中…') : (isEn ? 'Issue Feedback Code' : '签发专属反馈码') }}
            </button>
          </div>
        </form>

        <div class="ma-fb-m-list-wrap">
          <div class="ma-fb-m-list-head">
            <strong>{{ isEn ? `Issued & Tracked Codes (${maintainerCodes.length})` : `已签发与受追踪反馈码（${maintainerCodes.length}）` }}</strong>
          </div>
          <div v-if="maintainerCodes.length === 0" class="ma-fb-empty">
            {{ isEn ? 'No maintainer-issued feedback codes yet.' : '暂无维护者签发的专属反馈码。' }}
          </div>
          <div v-else class="ma-fb-m-list">
            <div v-for="item in maintainerCodes" :key="item.codeId" class="ma-fb-m-row">
              <div class="ma-fb-m-row-top">
                <div class="ma-fb-user-name">
                  <strong>{{ item.displayName || (item.githubLogin ? `@${item.githubLogin}` : (isEn ? 'Unnamed user' : '未命名用户')) }}</strong>
                  <span v-if="item.githubLogin" class="ma-fb-user-login-muted">@{{ item.githubLogin }}</span>
                  <span v-else class="ma-fb-tag">{{ isEn ? 'GitHub-free' : '免 GitHub 签发' }}</span>
                  <code class="ma-fb-code-mask">····{{ item.codeTail }}</code>
                  <span :class="['ma-fb-pill', item.status === 'active' ? 'pill-ok' : 'pill-err']">
                    {{ item.status === 'active' ? (isEn ? 'Active' : '有效') : (isEn ? 'Revoked' : '已吊销') }}
                  </span>
                  <span
                    v-for="b in item.badges"
                    :key="b.slug"
                    :class="['ma-fb-badge-chip', 'ma-fb-badge-inline', badgeTierClass(b)]"
                  >
                    <span v-if="badgeMonogram(b)" class="ma-fb-badge-mono">{{ badgeMonogram(b) }}</span>
                    <span v-else>{{ badgeIcon(b.iconKey) }}</span>
                    <span>{{ badgeName(b) }}</span>
                  </span>
                </div>
                <div v-if="item.status === 'active'" class="ma-fb-actions-row" style="margin-top: 0">
                  <button
                    type="button"
                    class="ma-fb-btn ma-fb-btn-sm"
                    data-ma-fb-action="edit"
                    :disabled="maintainerBusy"
                    @click="editingCodeId === item.codeId ? (editingCodeId = '') : startEditMaintainerCode(item)"
                  >
                    {{
                      editingCodeId === item.codeId
                        ? (isEn ? 'Cancel Edit' : '取消编辑')
                        : (isEn ? 'Edit' : '编辑')
                    }}
                  </button>
                  <button
                    type="button"
                    class="ma-fb-btn ma-fb-btn-sm ma-fb-btn-danger"
                    :disabled="maintainerBusy"
                    @click="revokeMaintainerCode(item)"
                  >
                    {{ isEn ? 'Revoke' : '吊销' }}
                  </button>
                </div>
              </div>
              <div class="ma-fb-code-meta">
                <span>
                  {{ isEn ? 'Auto-telemetry: ' : '自动回传：' }}{{
                    item.telemetryAllowed
                      ? (item.autoTelemetryDefault ? (isEn ? 'Default on' : '默认开启') : (isEn ? 'Opt-in allowed' : '允许用户自启'))
                      : (isEn ? 'Disabled' : '已停用')
                  }}
                </span>
                <span v-if="item.telemetryExpiresAt">
                  {{ isEn ? ` (until ${fmtTime(item.telemetryExpiresAt)})` : `（截止 ${fmtTime(item.telemetryExpiresAt)}）` }}
                </span>
                <span> · {{ isEn ? `${item.telemetryCount} telemetry bundles` : `累计遥测 ${item.telemetryCount} 包` }}</span>
                <span v-if="item.lastTelemetryAt"> · {{ isEn ? 'Last upload' : '最近回传' }} {{ fmtTime(item.lastTelemetryAt) }}</span>
                <span v-if="item.boundClientHint"> · {{ isEn ? 'Client' : '客户端' }} {{ item.boundClientHint }}</span>
                <span v-if="item.maintainerNote"> · {{ isEn ? 'Note:' : '备注：' }} {{ item.maintainerNote }}</span>
              </div>

              <div v-if="editingCodeId === item.codeId" class="ma-fb-m-edit">
                <div class="ma-fb-m-grid">
                  <label class="ma-fb-field">
                    <span>{{ isEn ? 'Display name' : '显示名称' }}</span>
                    <input v-model="editDisplayName" type="text" class="ma-fb-input" maxlength="48" />
                  </label>
                  <label class="ma-fb-field">
                    <span>{{ isEn ? 'Internal note' : '内部备注' }}</span>
                    <input v-model="editNote" type="text" class="ma-fb-input" maxlength="120" />
                  </label>
                </div>
                <div class="ma-fb-m-badges" style="margin-top: 8px">
                  <button
                    v-for="b in availableBadges"
                    :key="b.slug"
                    type="button"
                    :class="[
                      'ma-fb-badge-chip',
                      'ma-fb-badge-pick',
                      badgeTierClass(b),
                      { 'is-selected': editBadges.includes(b.slug), 'is-muted': !editBadges.includes(b.slug) },
                    ]"
                    @click="toggleEditBadge(b.slug)"
                  >
                    <span v-if="badgeMonogram(b)" class="ma-fb-badge-mono">{{ badgeMonogram(b) }}</span>
                    <span v-else>{{ badgeIcon(b.iconKey) }}</span>
                    <span>{{ badgeName(b) }}</span>
                  </button>
                </div>
                <div class="ma-fb-actions-row" style="margin-top: 10px">
                  <label class="ma-fb-check">
                    <input v-model="editTelemetryAllowed" type="checkbox" />
                    <span>{{ isEn ? 'Allow auto-telemetry' : '允许自动遥测' }}</span>
                  </label>
                  <label v-if="editTelemetryAllowed" class="ma-fb-check">
                    <input v-model="editAutoTelemetryDefault" type="checkbox" />
                    <span>{{ isEn ? 'Default on for new bindings' : '新绑定默认开启' }}</span>
                  </label>
                  <button
                    type="button"
                    class="ma-fb-btn ma-fb-btn-sm ma-fb-btn-primary"
                    :disabled="maintainerBusy"
                    @click="saveEditMaintainerCode(item)"
                  >
                    {{ isEn ? 'Save Changes' : '保存修改' }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 我的反馈历史 -->
      <section class="ma-fb-card">
        <div class="ma-fb-sec-head">
          <h3>{{ isEn ? `My Submissions (${submissions.length})` : `我的反馈记录（${submissions.length}）` }}</h3>
          <span class="ma-fb-user-sub">
            {{ isEn ? 'Full descriptions, screenshots, and logs are private to your account' : '完整描述、私有截图与日志仅你本人登录此页可见' }}
          </span>
        </div>

        <div v-if="submissions.length === 0" class="ma-fb-empty">
          {{
            isEn
              ? 'No submissions yet. After binding your feedback code in MangaAlpha, all reports and maintainer replies will appear here in real time.'
              : '暂无提交记录。绑定反馈码后，在 MangaAlpha 后台提交的问题都会在这里实时同步处理进度与维护者回复。'
          }}
        </div>

        <div v-else class="ma-fb-sub-list">
          <article
            v-for="item in submissions"
            :id="item.id"
            :key="item.id"
            :class="['ma-fb-sub-item', { 'is-highlight': highlightedId === item.id }]"
          >
            <div class="ma-fb-sub-head">
              <div class="ma-fb-sub-badges">
                <span :class="['ma-fb-pill', statusLabelMap[item.status]?.cls || '']">
                  {{ statusLabelMap[item.status]?.text || item.status }}
                </span>
                <span v-if="item.isAdopted" class="ma-fb-pill pill-ok">{{ isEn ? '✓ Adopted' : '✓ 计入采纳' }}</span>
                <span class="ma-fb-tag">{{ categoryLabelMap[item.category] || item.category }}</span>
                <span class="ma-fb-tag">{{ item.appVersion }} · {{ item.os }}/{{ item.arch }}</span>
                <span v-if="item.hasEinkProbe" class="ma-fb-tag">{{ isEn ? 'E-Ink Probe' : '含 E-Ink 探测' }}</span>
              </div>
              <span class="ma-fb-sub-id">{{ item.id }} · {{ fmtTime(item.createdAt) }}</span>
            </div>

            <h4 v-if="item.title" class="ma-fb-sub-title">{{ item.title }}</h4>
            <p class="ma-fb-sub-desc">{{ item.description }}</p>

            <div v-if="item.maintainerReply || item.githubIssueUrl" class="ma-fb-reply">
              <strong>{{ isEn ? 'Maintainer Reply: ' : '维护者回复：' }}</strong>
              <span>{{ item.maintainerReply || (isEn ? 'Linked to tracking issue' : '已关联追踪条目') }}</span>
              <a
                v-if="item.githubIssueUrl"
                :href="item.githubIssueUrl"
                target="_blank"
                rel="noopener noreferrer"
                class="ma-fb-issue-link"
              >
                {{ isEn ? 'View Linked GitHub Issue ↗' : '查看关联 GitHub 追踪 ↗' }}
              </a>
            </div>

            <div v-if="item.attachments.length || item.hasDiagnostics || item.artifactsPurged" class="ma-fb-artifacts">
              <div v-if="item.attachments.length" class="ma-fb-thumbs">
                <template v-for="att in item.attachments" :key="att.id">
                  <a
                    v-if="!att.purged"
                    :href="`${API_BASE}/me/submissions/${item.id}/attachments/${att.id}`"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="ma-fb-thumb-link"
                    :title="isEn ? `View full image (${fmtBytes(att.sizeBytes)})` : `查看原图 (${fmtBytes(att.sizeBytes)})`"
                  >
                    <img
                      :src="`${API_BASE}/me/submissions/${item.id}/attachments/${att.id}`"
                      :alt="isEn ? 'Feedback screenshot' : '反馈截图'"
                      loading="lazy"
                    />
                  </a>
                  <span v-else class="ma-fb-tag">
                    {{ isEn ? 'Screenshot purged after 180-day retention' : '截图已满 180 天过期清理' }}
                  </span>
                </template>
              </div>
              <div class="ma-fb-diag-row">
                <a
                  v-if="item.hasDiagnostics"
                  :href="`${API_BASE}/me/submissions/${item.id}/diagnostics`"
                  download
                  target="_blank"
                  rel="noopener noreferrer external"
                  class="ma-fb-btn ma-fb-btn-sm"
                >
                  {{
                    isEn
                      ? `Download Sanitized Diagnostics (${fmtBytes(item.diagGzBytes)})`
                      : `下载当时附带的脱敏诊断包（${fmtBytes(item.diagGzBytes)}）`
                  }}
                </a>
                <span v-else-if="item.artifactsPurged" class="ma-fb-user-sub">
                  {{
                    isEn
                      ? 'Cloud log and screenshot attachments were automatically purged after 180 days (text records and contribution stats are kept permanently).'
                      : '该条反馈的云端日志与截图附件已随 180 天生命周期自动清理（文本记录与贡献统计永久保留）。'
                  }}
                </span>
              </div>
            </div>
          </article>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.ma-fb-root {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  margin-top: 12px;
}
.ma-fb-card {
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
  background: var(--vp-c-bg-soft);
  border: 1px solid var(--vp-c-divider);
  border-radius: 14px;
  padding: 20px;
}
.ma-fb-loading,
.ma-fb-empty {
  color: var(--vp-c-text-2);
  font-size: 14px;
  padding: 16px;
  text-align: center;
  border: 1px dashed var(--vp-c-divider);
  border-radius: 10px;
}
.ma-fb-alert {
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 14px;
  line-height: 1.55;
  border: 1px solid var(--vp-c-divider);
}
.ma-fb-alert-err {
  background: var(--vp-c-danger-soft);
  border-color: var(--vp-c-danger-2);
  color: var(--vp-c-danger-1);
}
.ma-fb-alert-warn {
  background: var(--vp-c-warning-soft);
  border-color: var(--vp-c-warning-2);
  color: var(--vp-c-warning-1);
}
.ma-fb-alert-ok {
  background: var(--vp-c-tip-soft);
  border-color: var(--vp-c-tip-2);
  color: var(--vp-c-tip-1);
}
.ma-fb-hero-head h2 {
  margin: 0 0 8px;
  border: none;
  padding: 0;
  font-size: 20px;
}
.ma-fb-hero-head p {
  margin: 0;
  color: var(--vp-c-text-2);
  font-size: 14.5px;
  line-height: 1.65;
}
.ma-fb-hero-actions,
.ma-fb-actions-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-top: 16px;
}
.ma-fb-sec-head .ma-fb-actions-row {
  margin-top: 0;
}
.ma-fb-rules-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
  margin-top: 18px;
}
.ma-fb-rule-box {
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  padding: 14px;
  font-size: 13.5px;
}
.ma-fb-rule-box p {
  margin: 6px 0 0;
  color: var(--vp-c-text-2);
  line-height: 1.6;
}
.ma-fb-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 8px;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
  font-size: 14px;
  font-weight: 500;
  text-decoration: none !important;
  cursor: pointer;
  transition: border-color 0.15s, background-color 0.15s;
}
.ma-fb-btn:hover:not(:disabled) {
  border-color: var(--vp-c-brand-1);
}
.ma-fb-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.ma-fb-btn-primary {
  background: var(--vp-c-brand-1);
  border-color: var(--vp-c-brand-1);
  color: #fff !important;
}
.ma-fb-btn-primary:hover:not(:disabled) {
  background: var(--vp-c-brand-2);
  border-color: var(--vp-c-brand-2);
}
.ma-fb-btn-danger {
  color: var(--vp-c-danger-1);
  border-color: var(--vp-c-danger-2);
}
.ma-fb-btn-sm {
  padding: 5px 11px;
  font-size: 12.5px;
}
.ma-fb-profile-top,
.ma-fb-sec-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.ma-fb-sec-head {
  margin-bottom: 14px;
}
.ma-fb-sec-head h3 {
  margin: 0;
  font-size: 17px;
}
.ma-fb-user-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  max-width: 100%;
}
.ma-fb-user-meta > div {
  min-width: 0;
  flex: 1;
}
.ma-fb-avatar {
  flex-shrink: 0;
  border-radius: 50%;
  border: 1px solid var(--vp-c-divider);
}
.ma-fb-user-name {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 16px;
}
.ma-fb-user-sub {
  font-size: 12.5px;
  color: var(--vp-c-text-2);
  margin-top: 3px;
}
.ma-fb-tip {
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--vp-c-warning-soft);
  color: var(--vp-c-text-1);
  font-size: 13px;
  line-height: 1.6;
}
.ma-fb-kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 10px;
  margin-top: 14px;
}
.ma-fb-kpi {
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.ma-fb-kpi .k {
  font-size: 12px;
  color: var(--vp-c-text-2);
}
.ma-fb-kpi .v {
  font-size: 20px;
  line-height: 1.2;
}
.ma-fb-kpi .v.accent {
  color: var(--vp-c-brand-1);
}
.ma-fb-kpi-btn {
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, background-color 0.15s;
}
.ma-fb-kpi-btn:hover {
  border-color: var(--vp-c-brand-1);
}
.ma-fb-kpi-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}
.ma-fb-kpi-toggle {
  font-size: 11.5px;
  color: var(--vp-c-brand-1);
  font-weight: 500;
}
.ma-fb-kpi-total {
  font-size: 13px;
  font-weight: 500;
  color: var(--vp-c-text-2);
}
.ma-fb-badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
}
.ma-fb-badges-label {
  font-size: 12px;
  color: var(--vp-c-text-2);
}
.ma-fb-badge-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 11px;
  border-radius: 999px;
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-brand-2);
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}
.ma-fb-badge-inline {
  padding: 2px 10px 2px 6px;
  font-size: 12px;
  cursor: pointer;
  transition: transform 0.12s, box-shadow 0.15s;
}
.ma-fb-badge-inline:hover {
  box-shadow: 0 0 0 2px var(--vp-c-brand-soft);
}
.ma-fb-badge-pick {
  cursor: pointer;
  transition: box-shadow 0.15s, opacity 0.15s;
}
.ma-fb-badge-pick:hover:not(:disabled) {
  box-shadow: 0 0 0 2px var(--vp-c-brand-soft);
}
.ma-fb-badge-pick.is-selected {
  box-shadow: 0 0 0 2px var(--vp-c-brand-1);
}
.ma-fb-badge-check {
  font-size: 11px;
  color: var(--vp-c-brand-1);
}
.ma-fb-badge-chip.is-muted {
  filter: grayscale(0.75);
  opacity: 0.72;
}
.ma-fb-catalog {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--vp-c-divider);
}
.ma-fb-catalog-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.ma-fb-catalog-sub {
  margin-left: 8px;
  font-size: 12.5px;
  color: var(--vp-c-text-2);
}
.ma-fb-catalog-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(225px, 1fr));
  gap: 10px;
}
.ma-fb-cat-card {
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ma-fb-cat-card.is-selected {
  border-color: var(--vp-c-brand-1);
  box-shadow: 0 0 0 1px var(--vp-c-brand-1);
}
.ma-fb-cat-card.is-locked {
  opacity: 0.78;
  border-style: dashed;
}
.ma-fb-cat-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.ma-fb-cat-pick {
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg-soft);
  color: var(--vp-c-text-1);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.ma-fb-cat-pick:hover:not(:disabled) {
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-brand-1);
}
.ma-fb-cat-pick.is-active {
  border-color: var(--vp-c-brand-1);
  background: var(--vp-c-brand-soft);
  color: var(--vp-c-brand-1);
  cursor: default;
}
.ma-fb-cat-lock {
  font-size: 11.5px;
  color: var(--vp-c-text-3);
  white-space: nowrap;
}
.ma-fb-cat-desc {
  margin: 0;
  font-size: 12.5px;
  color: var(--vp-c-text-2);
  line-height: 1.5;
}
.ma-fb-cat-meta {
  font-size: 11.5px;
  color: var(--vp-c-text-3);
}
.ma-fb-cat-progress {
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 11.5px;
  color: var(--vp-c-text-2);
}
.ma-fb-cat-bar {
  height: 5px;
  border-radius: 999px;
  background: var(--vp-c-default-soft);
  overflow: hidden;
}
.ma-fb-cat-bar-fill {
  height: 100%;
  background: var(--vp-c-brand-1);
  border-radius: 999px;
  transition: width 0.2s;
}
.ma-fb-badge-mono {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  font-size: 11px;
  font-weight: 800;
  font-family: var(--vp-font-family-mono);
  line-height: 1;
}
.ma-fb-badge-chip.is-maintainer {
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.16), rgba(245, 158, 11, 0.16));
  border-color: rgba(139, 92, 246, 0.65);
  color: var(--vp-c-text-1);
}
.ma-fb-badge-chip.is-maintainer .ma-fb-badge-mono {
  background: linear-gradient(135deg, #7c3aed, #d97706);
  color: #ffffff;
}
.ma-fb-badge-chip.is-contributor {
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.15), rgba(59, 130, 246, 0.15));
  border-color: rgba(16, 185, 129, 0.65);
  color: var(--vp-c-text-1);
}
.ma-fb-badge-chip.is-contributor .ma-fb-badge-mono {
  background: linear-gradient(135deg, #059669, #2563eb);
  color: #ffffff;
}
.ma-fb-badge-chip.is-core-user {
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.2), rgba(217, 119, 6, 0.14));
  border-color: rgba(217, 119, 6, 0.72);
  color: var(--vp-c-text-1);
}
.ma-fb-badge-chip.is-core-user .ma-fb-badge-mono {
  background: linear-gradient(135deg, #f59e0b, #b45309);
  color: #ffffff;
}
.ma-fb-badge-chip.is-gold {
  border-color: rgba(245, 158, 11, 0.65);
  background: rgba(245, 158, 11, 0.1);
}
.ma-fb-user-login-muted {
  font-size: 13px;
  color: var(--vp-c-text-2);
  font-weight: 500;
}
.ma-fb-claim-wrap {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--vp-c-divider);
}
.ma-fb-claim-toggle {
  background: none;
  border: none;
  padding: 0;
  color: var(--vp-c-brand-1);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
}
.ma-fb-claim-toggle:hover {
  text-decoration: underline;
}
.ma-fb-claim-panel {
  margin-top: 10px;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
}
.ma-fb-claim-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.ma-fb-claim-row .ma-fb-input {
  flex: 1 1 220px;
  width: auto;
}
.ma-fb-input {
  width: 100%;
  min-width: 0;
  height: 38px;
  box-sizing: border-box;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
  font-size: 13.5px;
  line-height: 1.4;
}
.ma-fb-input:focus {
  outline: none;
  border-color: var(--vp-c-brand-1);
  box-shadow: 0 0 0 2px var(--vp-c-brand-soft);
}
.ma-fb-maintainer-card {
  border-color: rgba(139, 92, 246, 0.45);
}
.ma-fb-m-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.ma-fb-m-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 12px 14px;
}
.ma-fb-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--vp-c-text-2);
}
.ma-fb-m-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.ma-fb-m-list-wrap {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--vp-c-divider);
}
.ma-fb-m-list-head {
  margin-bottom: 10px;
  font-size: 14px;
}
.ma-fb-m-list {
  display: grid;
  gap: 10px;
}
.ma-fb-m-row {
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  padding: 12px 14px;
}
.ma-fb-m-row-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.ma-fb-m-edit {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--vp-c-divider);
}
.ma-fb-check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  cursor: pointer;
}
.ma-fb-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  background: var(--vp-c-default-soft);
  color: var(--vp-c-text-2);
}
.pill-ok,
.st-adopted,
.st-resolved {
  background: var(--vp-c-tip-soft);
  color: var(--vp-c-tip-1);
}
.pill-warn,
.st-pending,
.st-triaging {
  background: var(--vp-c-warning-soft);
  color: var(--vp-c-warning-1);
}
.pill-err,
.st-rejected,
.st-spam {
  background: var(--vp-c-danger-soft);
  color: var(--vp-c-danger-1);
}
.ma-fb-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 12px;
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  color: var(--vp-c-text-2);
}
.ma-fb-fresh-box {
  background: var(--vp-c-warning-soft);
  border: 1px solid var(--vp-c-warning-2);
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 14px;
}
.ma-fb-fresh-label {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 8px;
}
.ma-fb-fresh-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}
.ma-fb-code-plain {
  font-family: var(--vp-font-family-mono);
  font-size: 15px;
  font-weight: 700;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  word-break: break-all;
}
.ma-fb-fresh-hint {
  font-size: 12.5px;
  color: var(--vp-c-text-2);
  margin-top: 8px;
  line-height: 1.55;
}
.ma-fb-code-status {
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 14px;
}
.ma-fb-code-mask {
  font-family: var(--vp-font-family-mono);
  font-weight: 600;
}
.ma-fb-code-meta {
  font-size: 12.5px;
  color: var(--vp-c-text-2);
  margin-top: 6px;
}
.ma-fb-turnstile-panel {
  margin-top: 14px;
  padding: 14px;
  border-radius: 10px;
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-brand-2);
}
.ma-fb-turnstile-title {
  font-size: 13.5px;
  font-weight: 600;
  margin-bottom: 10px;
}
.ma-fb-turnstile-box {
  min-height: 66px;
}
.ma-fb-sub-list {
  display: grid;
  gap: 12px;
}
.ma-fb-sub-item {
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  padding: 14px;
}
.ma-fb-sub-item.is-highlight {
  border-color: var(--vp-c-brand-1);
  box-shadow: 0 0 0 2px var(--vp-c-brand-soft);
}
.ma-fb-sub-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.ma-fb-sub-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}
.ma-fb-sub-id {
  font-family: var(--vp-font-family-mono);
  font-size: 12px;
  color: var(--vp-c-text-2);
}
.ma-fb-sub-title {
  margin: 10px 0 4px;
  font-size: 15px;
}
.ma-fb-sub-desc {
  margin: 8px 0 0;
  font-size: 14px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}
.ma-fb-reply {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--vp-c-tip-soft);
  font-size: 13.5px;
  line-height: 1.6;
}
.ma-fb-issue-link {
  margin-left: 8px;
  font-weight: 600;
}
.ma-fb-artifacts {
  margin-top: 10px;
  display: grid;
  gap: 10px;
}
.ma-fb-thumbs {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.ma-fb-thumb-link {
  display: block;
  width: 112px;
  height: 112px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg-soft);
}
.ma-fb-thumb-link img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.ma-fb-diag-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
</style>
