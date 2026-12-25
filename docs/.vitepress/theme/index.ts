import type { Theme } from 'vitepress'
import DefaultTheme from 'vitepress/theme-without-fonts'
import '@fontsource-variable/inter/wght.css'
import '@fontsource-variable/jetbrains-mono/wght.css'
import FeedbackCenter from './components/FeedbackCenter.vue'
import FontSizeSwitch from './components/FontSizeSwitch.vue'
import PageMetaBar from './components/PageMetaBar.vue'
import ThemeLayout from './components/ThemeLayout.vue'
import ThemedDiagram from './components/ThemedDiagram.vue'
import ThemedShot from './components/ThemedShot.vue'
import './custom.css'

declare const __MA_LXGW_CSS_HREF__: string | undefined

function stripQueryAndHash(rawPath: string): string {
  const clean = rawPath.split(/[?#]/, 1)[0] || '/'
  return clean.replace(/\.html$/i, '')
}

function isEnglishPath(rawPath: string): boolean {
  const pathname = stripQueryAndHash(rawPath)
  return pathname === '/en' || pathname.startsWith('/en/')
}

function resolveAsymmetricLocaleFallback(rawPath: string): string | null {
  const pathname = stripQueryAndHash(rawPath).replace(/\/+$/, '') || '/'
  if (pathname === '/changelog/milestones') {
    return '/changelog/history'
  }
  if (
    pathname === '/en/changelog/history' ||
    /^\/en\/changelog\/v(?:3\.\d+\.\d+|4\.[0-8]\.\d+)$/i.test(pathname)
  ) {
    return '/en/changelog/milestones'
  }
  return null
}

export default {
  extends: DefaultTheme,
  Layout: ThemeLayout,
  enhanceApp({ app, router }) {
    app.component('PageMetaBar', PageMetaBar)
    app.component('ThemedShot', ThemedShot)
    app.component('ThemedDiagram', ThemedDiagram)
    app.component('FontSizeSwitch', FontSizeSwitch)
    app.component('FeedbackCenter', FeedbackCenter)
    if (typeof document !== 'undefined') {
      const promoteFontLink = () => {
        const link = document.querySelector<HTMLLinkElement>('link[data-lxgw-font]')
        if (link && link.media !== 'all' && link.sheet) {
          link.media = 'all'
        }
      }
      const ensureChineseFontForRoute = (to: string) => {
        if (isEnglishPath(to)) return
        const existing = document.querySelector<HTMLLinkElement>('link[data-lxgw-font]')
        if (existing) {
          promoteFontLink()
          return
        }
        const href = typeof __MA_LXGW_CSS_HREF__ === 'string' ? __MA_LXGW_CSS_HREF__ : ''
        if (!href) return
        const link = document.createElement('link')
        link.rel = 'stylesheet'
        link.href = href
        link.setAttribute('data-lxgw-font', '')
        document.head.appendChild(link)
      }
      if (document.readyState === 'complete') {
        promoteFontLink()
      } else {
        window.addEventListener('load', promoteFontLink, { once: true })
      }

      const prevBeforeRouteChange = router.onBeforeRouteChange
      router.onBeforeRouteChange = (to: string) => {
        const fallback = resolveAsymmetricLocaleFallback(to)
        if (fallback && stripQueryAndHash(to) !== fallback) {
          queueMicrotask(() => {
            void router.go(fallback)
          })
          return false
        }
        return prevBeforeRouteChange?.(to)
      }

      const prevAfterRouteChange = router.onAfterRouteChange ?? router.onAfterRouteChanged
      router.onAfterRouteChange = (to: string) => {
        prevAfterRouteChange?.(to)
        ensureChineseFontForRoute(to)
      }
    }
  }
} satisfies Theme
