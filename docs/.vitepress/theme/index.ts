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

export default {
  extends: DefaultTheme,
  Layout: ThemeLayout,
  enhanceApp({ app }) {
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
      if (document.readyState === 'complete') {
        promoteFontLink()
      } else {
        window.addEventListener('load', promoteFontLink, { once: true })
      }
    }
  }
} satisfies Theme
