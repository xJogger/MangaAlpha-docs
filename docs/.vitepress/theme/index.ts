import type { Theme } from 'vitepress'
import DefaultTheme from 'vitepress/theme-without-fonts'
import '@fontsource-variable/inter/wght.css'
import '@fontsource-variable/jetbrains-mono/wght.css'
import PageMetaBar from './components/PageMetaBar.vue'
import ThemedShot from './components/ThemedShot.vue'
import './custom.css'

export default {
  extends: DefaultTheme,
  enhanceApp({ app }) {
    app.component('PageMetaBar', PageMetaBar)
    app.component('ThemedShot', ThemedShot)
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
