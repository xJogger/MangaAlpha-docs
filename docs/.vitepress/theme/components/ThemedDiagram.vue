<script setup lang="ts">
import { useData, withBase } from 'vitepress'
import { computed, ref } from 'vue'

const props = defineProps<{
  id?: string
  light: string
  dark?: string
  alt: string
  caption?: string
  width?: number
  height?: number
}>()

const { isDark, lang } = useData()
const isEn = computed(() => lang.value.startsWith('en'))
const dialog = ref<HTMLDialogElement | null>(null)

const src = computed(() => {
  const chosen = isDark.value ? (props.dark || props.light) : props.light
  return withBase(chosen)
})

function open() {
  dialog.value?.showModal()
}

function close() {
  dialog.value?.close()
}
</script>

<template>
  <figure :id="id" class="themed-diagram">
    <button
      type="button"
      class="themed-diagram__zoom"
      :aria-label="isEn ? `Zoom image: ${alt}` : `放大架构图：${alt}`"
      @click="open"
    >
      <img :src="src" :alt="alt" :width="width" :height="height" loading="lazy" decoding="async">
    </button>
    <figcaption v-if="caption">{{ caption }}</figcaption>

    <dialog ref="dialog" :aria-label="alt" @click.self="close">
      <div class="themed-diagram__lightbox">
        <div class="themed-diagram__bar">
          <span class="themed-diagram__title">{{ alt }}</span>
          <button type="button" class="themed-diagram__close" autofocus @click="close">{{ isEn ? 'Close' : '关闭' }}</button>
        </div>
        <img :src="src" :alt="alt" :width="width" :height="height" decoding="async">
      </div>
    </dialog>
  </figure>
</template>

<style scoped>
.themed-diagram {
  margin: 22px 0;
}

.themed-diagram__zoom {
  display: block;
  width: 100%;
  max-width: 100%;
  padding: 0;
  border: 1px solid var(--vp-c-divider);
  border-radius: 12px;
  background: var(--vp-c-bg-soft);
  overflow: hidden;
  cursor: zoom-in;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.themed-diagram__zoom:hover {
  border-color: var(--vp-c-brand-1);
  box-shadow: var(--vp-shadow-2);
}

.themed-diagram__zoom img {
  display: block;
  width: 100%;
  max-width: 100%;
  height: auto;
}

.themed-diagram figcaption {
  margin-top: 8px;
  color: var(--vp-c-text-2);
  font-size: 0.875rem;
  line-height: 1.6;
  text-align: center;
}

.themed-diagram dialog {
  position: fixed;
  inset: 0;
  max-width: calc(100vw - 32px);
  max-height: calc(100dvh - 32px);
  margin: auto;
  padding: 0;
  border: 1px solid var(--vp-c-divider);
  border-radius: 12px;
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
  box-shadow: var(--vp-shadow-5);
}

.themed-diagram dialog::backdrop {
  background: rgb(0 0 0 / 72%);
}

.themed-diagram__lightbox {
  display: grid;
  gap: 8px;
  padding: 12px;
}

.themed-diagram__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.themed-diagram__title {
  color: var(--vp-c-text-2);
  font-size: 0.875rem;
  font-weight: 500;
}

.themed-diagram__lightbox img {
  width: min(1240px, calc(100vw - 64px));
  max-width: 100%;
  height: auto;
  max-height: calc(100dvh - 96px);
  object-fit: contain;
}

.themed-diagram__close {
  padding: 3px 12px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 6px;
  background: var(--vp-c-bg-soft);
  color: var(--vp-c-text-1);
  font-size: 0.85rem;
  cursor: pointer;
}

.themed-diagram button:focus-visible {
  outline: 2px solid var(--vp-c-brand-1);
  outline-offset: 2px;
}
</style>
