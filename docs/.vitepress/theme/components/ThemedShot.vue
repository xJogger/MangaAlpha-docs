<script setup lang="ts">
import { useData, withBase } from 'vitepress'
import { computed, ref } from 'vue'
import manifest from '../../shots-manifest.json'

interface Shot {
  alt?: string
  caption?: string
  light?: string
  dark?: string
  mono?: string
  width?: number
  height?: number
}

const props = defineProps<Shot & { id: string }>()
const shots: Record<string, Shot> = manifest
const shot = computed(() => Object.hasOwn(shots, props.id) ? shots[props.id] : undefined)
const alt = computed(() => props.alt ?? shot.value?.alt ?? '')
const caption = computed(() => props.caption ?? shot.value?.caption)
const width = computed(() => props.width ?? shot.value?.width)
const height = computed(() => props.height ?? shot.value?.height)

const { isDark, lang } = useData()
const isEn = computed(() => lang.value.startsWith('en'))
const dialog = ref<HTMLDialogElement | null>(null)
const src = computed(() => {
  const light = props.light ?? shot.value?.light
  const dark = props.dark ?? shot.value?.dark
  const mono = props.mono ?? shot.value?.mono
  const source = mono || (isDark.value ? dark || light : light || dark)
  return source ? withBase(source) : undefined
})

function open() {
  dialog.value?.showModal()
}

function close() {
  dialog.value?.close()
}
</script>

<template>
  <figure v-if="src" :id="id" class="themed-shot">
    <button
      type="button"
      class="themed-shot__zoom"
      :aria-label="isEn ? `Zoom image: ${alt}` : `放大截图：${alt}`"
      @click="open"
    >
      <img :src="src" :alt="alt" :width="width" :height="height" loading="lazy" decoding="async">
    </button>
    <figcaption v-if="caption">{{ caption }}</figcaption>

    <dialog ref="dialog" :aria-label="alt" @click.self="close">
      <div class="themed-shot__lightbox">
        <button type="button" class="themed-shot__close" autofocus @click="close">{{ isEn ? 'Close' : '关闭' }}</button>
        <img :src="src" :alt="alt" :width="width" :height="height" loading="lazy" decoding="async">
      </div>
    </dialog>
  </figure>
</template>

<style scoped>
.themed-shot {
  margin: 24px 0;
}

.themed-shot__zoom {
  display: block;
  max-width: 100%;
  padding: 0;
  border: 1px solid var(--vp-c-divider);
  border-radius: 8px;
  overflow: hidden;
  cursor: zoom-in;
}

.themed-shot__zoom img {
  display: block;
  max-width: 100%;
  height: auto;
}

.themed-shot figcaption {
  margin-top: 8px;
  color: var(--vp-c-text-2);
  font-size: 0.875rem;
}

.themed-shot dialog {
  position: fixed;
  inset: 0;
  max-width: calc(100vw - 32px);
  max-height: calc(100dvh - 32px);
  margin: auto;
  padding: 0;
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
}

.themed-shot dialog::backdrop {
  background: rgb(0 0 0 / 70%);
}

.themed-shot__lightbox {
  display: grid;
  gap: 8px;
  padding: 8px;
}

.themed-shot__lightbox img {
  width: auto;
  max-width: 100%;
  height: auto;
  max-height: calc(100dvh - 92px);
  object-fit: contain;
}

.themed-shot__close {
  justify-self: end;
  padding: 2px 10px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 6px;
  background: var(--vp-c-bg-soft);
  cursor: pointer;
}

.themed-shot button:focus-visible {
  outline: 2px solid var(--vp-c-brand-1);
  outline-offset: 2px;
}
</style>
