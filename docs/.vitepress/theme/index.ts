import type { Theme } from 'vitepress'
import DefaultTheme from 'vitepress/theme'
import PageMetaBar from './components/PageMetaBar.vue'
import ThemedShot from './components/ThemedShot.vue'
import './custom.css'

export default {
  extends: DefaultTheme,
  enhanceApp({ app }) {
    app.component('PageMetaBar', PageMetaBar)
    app.component('ThemedShot', ThemedShot)
  }
} satisfies Theme
