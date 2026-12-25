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

function isEnglishPath(pathname: string): boolean {
  return pathname === '/en' || pathname.startsWith('/en/')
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
      const prevAfterRouteChanged = router.onAfterRouteChanged
      router.onAfterRouteChanged = (to: string) => {
        prevAfterRouteChanged?.(to)
        ensureChineseFontForRoute(to)
      }
    }
  }
} satisfies Theme
