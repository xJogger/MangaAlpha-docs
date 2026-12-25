<script setup lang="ts">
import { useData } from 'vitepress'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

type FontSizePreset = 'small' | 'normal' | 'large' | 'xlarge'

const STORAGE_KEY = 'ma-font-size'
const SYNC_EVENT = 'ma-font-size-change'

const { lang } = useData()
const isEn = computed(() => lang.value.startsWith('en'))

const presets = computed<readonly { id: FontSizePreset; label: string; desc: string }[]>(() =>
  isEn.value
    ? [
        { id: 'small', label: 'S', desc: 'Small font size (15.5px)' },
        { id: 'normal', label: 'M', desc: 'Default font size (Desktop 17px / Mobile 16px)' },
        { id: 'large', label: 'L', desc: 'Large font size (18.5px)' },
        { id: 'xlarge', label: 'XL', desc: 'Extra-large font size (20px)' }
      ]
    : [
        { id: 'small', label: '小', desc: '小字号 (15.5px)' },
        { id: 'normal', label: '标准', desc: '标准字号 (桌面 17px / 移动 16px)' },
        { id: 'large', label: '大', desc: '大字号 (18.5px)' },
        { id: 'xlarge', label: '特大', desc: '特大字号 (20px)' }
      ]
)

defineProps<{
  screen?: boolean
}>()

const current = ref<FontSizePreset>('normal')
const popoverOpen = ref(false)
const rootEl = ref<HTMLElement | null>(null)

function isValidPreset(val: unknown): val is FontSizePreset {
  return val === 'small' || val === 'normal' || val === 'large' || val === 'xlarge'
}

function readCurrent(): FontSizePreset {
  if (typeof document !== 'undefined') {
    const attr = document.documentElement.dataset.maFontSize
    if (isValidPreset(attr)) return attr
  }
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (isValidPreset(saved)) return saved
  } catch {
    // Ignore storage access errors in restricted browsers.
  }
  return 'normal'
}

function selectPreset(preset: FontSizePreset) {
  current.value = preset
  popoverOpen.value = false
  if (typeof document !== 'undefined') {
    document.documentElement.dataset.maFontSize = preset
  }
  try {
    localStorage.setItem(STORAGE_KEY, preset)
  } catch {
    // Ignore storage quota / privacy mode errors.
  }
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent<FontSizePreset>(SYNC_EVENT, { detail: preset }))
  }
}

function onSync(event: Event) {
  const detail = (event as CustomEvent<FontSizePreset>).detail
  if (isValidPreset(detail)) {
    current.value = detail
  } else {
    current.value = readCurrent()
  }
}

function onStorage(event: StorageEvent) {
  if (event.key === STORAGE_KEY) {
    const next = isValidPreset(event.newValue) ? event.newValue : 'normal'
    current.value = next
    if (typeof document !== 'undefined') {
      document.documentElement.dataset.maFontSize = next
    }
  }
}

function onPointerDownOutside(event: MouseEvent) {
  if (!popoverOpen.value) return
  const target = event.target as Node | null
  if (rootEl.value && target && !rootEl.value.contains(target)) {
    popoverOpen.value = false
  }
}

function onKeyDown(event: KeyboardEvent) {
  if (event.key === 'Escape' && popoverOpen.value) {
    popoverOpen.value = false
  }
}

onMounted(() => {
  const initial = readCurrent()
  current.value = initial
  document.documentElement.dataset.maFontSize = initial
  window.addEventListener(SYNC_EVENT, onSync)
  window.addEventListener('storage', onStorage)
  document.addEventListener('mousedown', onPointerDownOutside)
  document.addEventListener('keydown', onKeyDown)
})

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener(SYNC_EVENT, onSync)
    window.removeEventListener('storage', onStorage)
  }
  if (typeof document !== 'undefined') {
    document.removeEventListener('mousedown', onPointerDownOutside)
    document.removeEventListener('keydown', onKeyDown)
  }
})
</script>

<template>
  <div v-if="screen" class="ma-font-screen" role="group" :aria-label="isEn ? 'Adjust reading font size' : '正文字号调节'">
    <span class="ma-font-screen__label">{{ isEn ? 'Font Size' : '阅读字号' }}</span>
    <div class="ma-font-seg">
      <button
        v-for="item in presets"
        :key="item.id"
        type="button"
        class="ma-font-seg__btn"
        :class="{ 'is-active': current === item.id }"
        :data-font-size="item.id"
        :aria-pressed="current === item.id"
        :title="item.desc"
        @click="selectPreset(item.id)"
      >
        {{ item.label }}
      </button>
    </div>
  </div>

  <div v-else ref="rootEl" class="ma-font-nav">
    <!-- Desktop inline segmented switcher (>= 1100px) -->
    <div class="ma-font-seg ma-font-nav__inline" role="group" :aria-label="isEn ? 'Adjust reading font size' : '正文字号调节'">
      <span class="ma-font-seg__icon" aria-hidden="true">Aa</span>
      <button
        v-for="item in presets"
        :key="item.id"
        type="button"
        class="ma-font-seg__btn"
        :class="{ 'is-active': current === item.id }"
        :data-font-size="item.id"
        :aria-pressed="current === item.id"
        :title="item.desc"
        @click="selectPreset(item.id)"
      >
        {{ item.label }}
      </button>
    </div>

    <!-- Compact trigger + popover for narrower viewports (< 1100px) -->
    <div class="ma-font-nav__compact">
      <button
        type="button"
        class="ma-font-trigger"
        aria-haspopup="true"
        :aria-expanded="popoverOpen"
        :aria-label="isEn ? 'Adjust font size' : '调整正文字号'"
        :title="isEn ? 'Adjust font size' : '调整正文字号'"
        @click="popoverOpen = !popoverOpen"
      >
        <span class="ma-font-trigger__aa">Aa</span>
      </button>
      <div v-if="popoverOpen" class="ma-font-popover" role="group" :aria-label="isEn ? 'Font size presets' : '正文字号预设'">
        <button
          v-for="item in presets"
          :key="item.id"
          type="button"
          class="ma-font-popover__btn"
          :class="{ 'is-active': current === item.id }"
          :data-font-size="item.id"
          :aria-pressed="current === item.id"
          @click="selectPreset(item.id)"
        >
          <span>{{ item.label }}</span>
          <small>{{ item.id === 'small' ? '15.5px' : item.id === 'normal' ? '17px' : item.id === 'large' ? '18.5px' : '20px' }}</small>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ma-font-nav {
  position: relative;
  display: flex;
  align-items: center;
  margin-left: 12px;
  padding-left: 12px;
}

.ma-font-nav::before {
  position: absolute;
  left: 0;
  width: 1px;
  height: 22px;
  background-color: var(--vp-c-divider);
  content: '';
}

.ma-font-seg {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 999px;
  background: var(--vp-c-bg-alt);
}

.ma-font-seg__icon {
  padding: 0 5px 0 7px;
  color: var(--vp-c-text-3);
  font-size: 12px;
  font-weight: 600;
  line-height: 1;
  user-select: none;
}

.ma-font-seg__btn {
  padding: 3px 8px;
  border-radius: 999px;
  color: var(--vp-c-text-2);
  font-size: 12px;
  font-weight: 500;
  line-height: 1.35;
  white-space: nowrap;
  transition: color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease;
}

.ma-font-seg__btn:hover {
  color: var(--vp-c-text-1);
}

.ma-font-seg__btn.is-active {
  background: var(--vp-c-bg-elv);
  color: var(--vp-c-brand-1);
  font-weight: 600;
  box-shadow: 0 1px 2px rgb(0 0 0 / 8%);
}

.ma-font-seg__btn:focus-visible,
.ma-font-trigger:focus-visible,
.ma-font-popover__btn:focus-visible {
  outline: 2px solid var(--vp-c-brand-1);
  outline-offset: 2px;
}

.ma-font-nav__inline {
  display: none;
}

.ma-font-nav__compact {
  position: relative;
  display: flex;
  align-items: center;
}

@media (min-width: 1100px) {
  .ma-font-nav__inline {
    display: inline-flex;
  }

  .ma-font-nav__compact {
    display: none;
  }
}

@media (max-width: 767px) {
  .ma-font-nav {
    margin-left: 4px;
    padding-left: 8px;
  }
}

.ma-font-trigger {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 30px;
  padding: 0 9px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 999px;
  background: var(--vp-c-bg-alt);
  color: var(--vp-c-text-2);
  font-size: 12.5px;
  font-weight: 600;
  transition: color 0.18s ease, border-color 0.18s ease;
}

.ma-font-trigger:hover {
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-text-1);
}

.ma-font-popover {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  z-index: 60;
  display: grid;
  gap: 3px;
  min-width: 132px;
  padding: 6px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  background: var(--vp-c-bg-elv);
  box-shadow: var(--vp-shadow-3);
}

.ma-font-popover__btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 5px 10px;
  border-radius: 6px;
  color: var(--vp-c-text-2);
  font-size: 13px;
  text-align: start;
}

.ma-font-popover__btn small {
  color: var(--vp-c-text-3);
  font-size: 11px;
}

.ma-font-popover__btn:hover {
  background: var(--vp-c-default-soft);
  color: var(--vp-c-text-1);
}

.ma-font-popover__btn.is-active {
  background: var(--vp-c-brand-soft);
  color: var(--vp-c-brand-1);
  font-weight: 600;
}

.ma-font-popover__btn.is-active small {
  color: var(--vp-c-brand-1);
}

.ma-font-screen {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  background-color: var(--vp-c-bg-soft);
}

.ma-font-screen__label {
  color: var(--vp-c-text-2);
  font-size: 12px;
  font-weight: 500;
}
</style>
